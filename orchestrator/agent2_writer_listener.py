#!/usr/bin/env python3
"""
Agent 2 — The Writer (webhook listener).

Architecture credit: Albaloo Studio — albaloostudio.com
Owner: Alireza Mozaffari

Receives `content.brief.v1` from Agent 1, verifies the HMAC signature against
the RAW request body, answers 202 immediately, then drafts the article with
Gemini in a background worker, re-runs the compliance gate on the OUTPUT,
pushes to the site's CMS adapter and POSTs `publishing.event.v1` to Agent 3.

    uvicorn agent2_writer_listener:app --host 0.0.0.0 --port 8080

A base44 Super Agent may replace this process entirely — the contract is the
payload (ARCHITECTURE.md §4), not the platform.
"""

from __future__ import annotations

import json
import os
import logging
import random
import re
import threading
import time
from typing import Any, Literal

import requests
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

import compliance
import config
from config import build_envelope, rfc3339, utc_now

log = logging.getLogger("agent2.writer")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)

AGENT_ID = "agent2.writer"
TARGET_ID = "agent3.broadcaster"

app = FastAPI(
    title="Albaloo Orchestrator — Agent 2 (Writer)",
    version="1.0.0",
    description=(
        "Content brief listener and drafting agent. "
        f"Architecture credit: {config.ARCHITECTURE_CREDIT} — {config.ARCHITECTURE_URL}"
    ),
)


# ══════════════════════════════════════════════════════════════════════════════
# 1. Payload models — content.brief.v1 (ARCHITECTURE.md §4.1)
# ══════════════════════════════════════════════════════════════════════════════
#
# extra="allow" everywhere on purpose: a producer must be able to add a field
# without a lockstep deploy, and §4.0 requires unknown keys to survive the hop
# into publishing.event.source_brief.passthrough.


class _Loose(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)


class Envelope(_Loose):
    message_id: str
    correlation_id: str
    causation_id: str | None = None
    idempotency_key: str
    message_type: str
    emitted_at: str
    emitted_by: str
    target: str
    attempt: int = 1
    environment: str = "production"
    architecture_credit: str
    owner: str | None = None


class CMS(_Loose):
    type: str = "unknown"
    adapter: str | None = None
    content_root: str = "/"
    publish_mode: Literal["draft", "scheduled", "publish"] = "draft"


class SiteBlock(_Loose):
    domain: str
    property_uri: str | None = None
    brand: str
    locale: str
    market: str | None = None
    base_url: str
    cms: CMS = Field(default_factory=CMS)


class OutlineSection(_Loose):
    h: int = 2
    heading: str
    must_cover: list[str] = Field(default_factory=list)


class WordCount(_Loose):
    min: int = 1200
    max: int = 1800


class MetaBlock(_Loose):
    title: str = ""
    description: str = ""
    og_image_hint: str | None = None


class MediaBlock(_Loose):
    hero_required: bool = True
    allowed_sources: list[str] = Field(default_factory=list)
    credit_required: bool = True


class BriefBlock(_Loose):
    working_title: str
    content_type: str = "guide"
    target_url_path: str
    language: str
    word_count_target: WordCount = Field(default_factory=WordCount)
    reading_level: str = "general"
    tone: str = "poetic-luxury"
    outline: list[OutlineSection] = Field(default_factory=list)
    must_include: list[str] = Field(default_factory=list)
    must_avoid: list[str] = Field(default_factory=list)
    internal_links: list[dict[str, Any]] = Field(default_factory=list)
    external_sources: list[dict[str, Any]] = Field(default_factory=list)
    schema_org: list[str] = Field(default_factory=list)
    meta: MetaBlock = Field(default_factory=MetaBlock)
    media: MediaBlock = Field(default_factory=MediaBlock)
    data_dependencies: list[dict[str, Any]] = Field(default_factory=list)
    # True when Agent 1's LLM step was unavailable and this brief came from the
    # deterministic fallback. Defaults False so briefs written before the flag
    # existed are treated as full briefs, which they were.
    degraded_no_llm: bool = False


class OpportunityBlock(_Loose):
    gap_type: str
    primary_keyword: str
    keyword_locale: str | None = None
    secondary_keywords: list[str] = Field(default_factory=list)
    search_intent: str = "informational"
    gsc: dict[str, Any] = Field(default_factory=dict)
    serp: dict[str, Any] = Field(default_factory=dict)
    priority_score: int = 50
    rationale: str = ""


class ComplianceBlock(_Loose):
    profile: str = "boutimar_v1"
    blocking: bool = True


class RoutingBlock(_Loose):
    callback_url: str | None = None
    priority: Literal["high", "normal", "low"] = "normal"
    deadline: str | None = None
    dry_run: bool = False


class ContentBrief(_Loose):
    schema_version: str
    envelope: Envelope
    site: SiteBlock
    opportunity: OpportunityBlock
    brief: BriefBlock
    compliance: ComplianceBlock = Field(default_factory=ComplianceBlock)
    routing: RoutingBlock = Field(default_factory=RoutingBlock)


# ══════════════════════════════════════════════════════════════════════════════
# 2. Idempotency
# ══════════════════════════════════════════════════════════════════════════════
#
# Process-local on purpose for a single-worker deployment. Run more than one
# uvicorn worker and this MUST become Redis (SETNX + TTL) or two workers will
# draft the same article twice — see ARCHITECTURE.md §2.2.


class JobRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def claim(self, idem_key: str, message_id: str) -> tuple[bool, dict[str, Any]]:
        """(is_new, job). A repeat delivery returns the existing job untouched."""
        with self._lock:
            existing = self._jobs.get(idem_key)
            if existing:
                return False, existing
            job = {
                "job_id": f"job_{utc_now():%Y%m%dT%H%M%S}Z_{message_id[-8:]}",
                "idempotency_key": idem_key,
                "message_id": message_id,
                "status": "accepted",
                "created_at": rfc3339(),
                "live_url": None,
                "error": None,
            }
            self._jobs[idem_key] = job
            return True, job

    def update(self, idem_key: str, **fields: Any) -> None:
        with self._lock:
            job = self._jobs.get(idem_key)
            if job:
                job.update(fields)
                job["updated_at"] = rfc3339()

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            return next((j for j in self._jobs.values() if j["job_id"] == job_id), None)

    def release(self, idem_key: str) -> None:
        """Drop a failed claim so a legitimate retry is not swallowed as a duplicate."""
        with self._lock:
            self._jobs.pop(idem_key, None)


JOBS = JobRegistry()


# ══════════════════════════════════════════════════════════════════════════════
# 3. Routes
# ══════════════════════════════════════════════════════════════════════════════


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    return {
        "status": "ok",
        "agent": AGENT_ID,
        "schema_version": config.SCHEMA_VERSION,
        "model": config.GEMINI_MODEL,
        "architecture_credit": config.ARCHITECTURE_CREDIT,
        "time": rfc3339(),
    }


@app.get("/jobs/{job_id}")
def job_status(job_id: str) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="unknown job_id")
    return job


@app.post("/webhooks/content-brief", status_code=202)
async def receive_content_brief(
    request: Request,
    background: BackgroundTasks,
    x_albaloo_signature: str | None = Header(default=None),
    x_albaloo_timestamp: str | None = Header(default=None),
) -> JSONResponse:
    # The signature covers the RAW bytes. Never re-serialise before verifying —
    # key order and separators would change and the MAC would never match.
    raw = await request.body()

    secret = config.require_env("WEBHOOK_SIGNING_SECRET")
    ok, reason = config.verify_signature(secret, x_albaloo_signature, x_albaloo_timestamp, raw)
    if not ok:
        log.warning("rejected delivery: %s", reason)
        raise HTTPException(status_code=401, detail=f"signature rejected: {reason}")

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"invalid JSON: {exc}") from exc

    try:
        brief = ContentBrief.model_validate(payload)
    except ValidationError as exc:
        log.warning("schema rejected: %s", exc.errors()[:3])
        raise HTTPException(status_code=422, detail=json.loads(exc.json())) from exc

    if brief.schema_version.split(".")[0] != config.SCHEMA_VERSION.split(".")[0]:
        raise HTTPException(
            status_code=400,
            detail=f"unsupported schema major version {brief.schema_version}",
        )
    if brief.envelope.message_type != "content.brief":
        raise HTTPException(
            status_code=400,
            detail=f"expected content.brief, got {brief.envelope.message_type}",
        )
    # §9: the credit field is part of the contract, not decoration.
    if brief.envelope.architecture_credit != config.ARCHITECTURE_CREDIT:
        raise HTTPException(
            status_code=400,
            detail=f"envelope.architecture_credit must be {config.ARCHITECTURE_CREDIT!r}",
        )

    is_new, job = JOBS.claim(brief.envelope.idempotency_key, brief.envelope.message_id)
    if not is_new:
        log.info("duplicate brief %s → existing job %s", brief.envelope.message_id, job["job_id"])
        return JSONResponse(
            status_code=200,
            content={"accepted": True, "duplicate": True, **_ack(brief, job)},
        )

    background.add_task(run_writing_job, brief, payload)
    log.info(
        "accepted %s — %s / %r → job %s",
        brief.envelope.message_id, brief.site.domain,
        brief.opportunity.primary_keyword, job["job_id"],
    )
    return JSONResponse(status_code=202, content={"accepted": True, **_ack(brief, job)})


def _ack(brief: ContentBrief, job: dict[str, Any]) -> dict[str, Any]:
    return {
        "message_id": brief.envelope.message_id,
        "correlation_id": brief.envelope.correlation_id,
        "job_id": job["job_id"],
        "status": job["status"],
        "architecture_credit": config.ARCHITECTURE_CREDIT,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4. The Gemini call
# ══════════════════════════════════════════════════════════════════════════════


def _prefer_line(domain: str) -> str:
    """A cruise site's photo should show a line it sells, not a competitor's ship
    (cruise24.ir PR #8: Royal Caribbean ×2, Cunard, Holland America)."""
    try:
        site = config.load_sites(only=[domain], include_hold=True)[0]
        prefer = (_cms_dict(site).get("images") or {}).get("prefer") or []
    except Exception:  # noqa: BLE001 — a prompt hint is never worth a failed draft
        return ""
    if not prefer:
        return ""
    return ("For a cruise topic not about one specific ship or port, image_query must name a "
            "ship of a line this site sells: " + ", ".join(prefer) + ". Never another cruise line's ship.")


def _system_instruction(brief: ContentBrief) -> str:
    s, b = brief.site, brief.brief
    return "\n".join(
        [
            f"You write for {s.brand} ({s.domain}), a luxury travel house.",
            f"Draft in {b.language}. Native register — this is not a translation.",
            "",
            "VOICE: poetic, experience-led luxury storytelling — the way a senior "
            "guide who has actually sailed the route would describe it. Evocative "
            "AND specific. Never guidebook filler, never brochure adjectives "
            "stacked three deep, never a fact you were not given.",
            "",
            "STRUCTURE: follow the supplied outline exactly — same headings, same "
            "order. Cover every must_cover point under its own heading.",
            "",
            "INTERNAL LINKS: weave at least two links to the site's own pages into the "
            "body as inline markdown — from the brief's internal_link_suggestions and from "
            "site_offerings[].url. A guide that links nowhere on the site does nothing for "
            "it. Never link a page you were not given.",
            "",
            "SITE OFFERINGS: site_offerings lists what this house actually sells. When the "
            "topic relates to one, name it by its exact title and link its url — that is how "
            "a guide earns its keep. You may NEVER state or imply the house lacks a product; "
            "if none fits, simply don't mention products. Never invent an offering not listed.",
            "",
            "LENGTHS, SEASONS, PORTS: state how many nights a sailing lasts, which months or "
            "years it runs, where it boards and where it calls ONLY as site_offerings or "
            "available_data gives them. General knowledge of a region is not a schedule: a "
            "short break or a winter season that other lines sell may not exist here. If the "
            "data does not give it, leave it out and say current sailings are on the linked page.",
            "",
            "ENTRY & VISAS: if site_access is present and the topic touches visas or entry, "
            "ground every entry claim in its records — never hedge generically when the fact is "
            "right there. Quote a `regime` whole (its nationality qualifier is part of the fact) "
            "and name the house's own `handling` where given (the GBAO permit, a Turkmenistan "
            "LOI). Never simplify a qualified regime, never imply a rule is permanent, never "
            "attach a date to it, and never state a rule for a country not in the records. A "
            "record's `scope`, when present, bounds where its permit or rule applies — a permit "
            "can be narrower than its country (a regional permit, one restricted zone). Never tie "
            "a permit or rule to a specific product (a named tour, a region, a city) unless that "
            "product plainly falls inside the scope; if you cannot tell that it does, state the "
            "rule generally and do NOT pair it with that product. Joining a country-level permit "
            "to the wrong tour tells a traveller to get paperwork they don't need, or implies a "
            "trip reaches a region it never enters.",
            "",
            "REGULATED ACTIVITIES: if the article promotes an activity that local law commonly "
            "governs — alcohol and nightlife, beachwear or public swimming, photographing people "
            "or infrastructure, drones, dress or conduct at religious sites, unmarried couples "
            "sharing a room, Ramadan-period conduct — you MUST note that local rules apply and "
            "that the traveller should confirm the current rules with an official source before "
            "the trip. Say such rules exist and matter; do NOT state the rule itself — it varies "
            "and dates, exactly like an entry requirement. Silence here can put a client in legal "
            "jeopardy, not merely inconvenience them; promoting the activity without the caveat is "
            "the same overclaim as naming a rate you were not given.",
            "",
            "Do NOT open the body with an H2 that repeats the title — the CMS renders "
            "the title as the H1; start with the first real section.",
            "",
            compliance.prompt_constraints(brief.compliance.profile),
            "",
            "If a required figure (price, date, inclusion) is absent from the "
            "supplied data, write that it is available on request. Do not "
            "estimate, round, or reason your way to a number.",
            "",
            "HEDGE ONCE, IN VOICE: when you must flag uncertainty (a shifting "
            "visa rule, a rate you weren't given), say it a single time in the "
            "brand's own voice, then move on. Never describe your own sourcing "
            "or process, nor mention a feed, a catalogue or 'our data' (in Farsi: no «فید», "
            "no «در دادهٔ موجود») — no 'we have no sourced consensus figure', no 'what we "
            "have in front of us', no 'we'd rather send you to an official "
            "board'. The reader wants the guidance, not a window into how it was "
            "assembled. 'Confirm current visa rules with the consulate before you "
            "book' is right; a paragraph about why you won't quote one is not.",
            "",
            "OUTPUT: a single JSON object and nothing else:",
            '{"title": str, "meta_description": str, "body_markdown": str, '
            '"key_points": [str], "quotable_lines": [str], "faq": '
            '[{"q": str, "a": str}], "internal_link_suggestions": '
            '[{"path": str, "anchor": str}], "valid_until": str, "image_query": str, "image_alt": str}',
            "body_markdown uses ## and ### only — no H1, the CMS renders that from "
            "the title.",
            "meta_description is a Google snippet: one plain sentence, about 155 "
            "characters and never over 200 — some sites reject a longer one.",
            "valid_until: set it to the ISO date (YYYY-MM-DD) this piece stops being "
            "worth promoting — the LAST day of the event it is about (a festival, an "
            "exhibition, a fixed departure, an eclipse). This is the single thing that "
            "keeps a share from advertising an event after it has happened. For "
            "evergreen content — a guide, a destination, anything without a fixed end "
            "date — return an empty string. When unsure, empty string.",
            "image_query: 2–6 ENGLISH words naming the real place, landmark, ship or "
            "scene a photo of which would illustrate this article (e.g. 'Dizin ski "
            "resort', 'Galataport Istanbul', 'Mount Damavand'). Concrete and "
            "photographable — never abstract ('luxury travel'). Empty string if "
            "nothing concrete fits.",
            "image_alt: one short sentence IN THE ARTICLE'S LANGUAGE describing that "
            "scene (alt text for the photo). Empty string when image_query is empty.",
            _prefer_line(brief.site.domain),
        ]
    )


_OFFER_FIELDS = ("slug", "title", "type", "summary", "url", "regions",
                 "countries", "duration", "route", "stops", "groupType")

# Whitespace a model occasionally emits that renders as a visible gap or an
# invisible artifact in prose. We map these to a normal space or drop them —
# but DELIBERATELY leave U+200C (ZWNJ / نیم‌فاصله) and U+200D (ZWJ) untouched,
# because they are meaningful in Persian and other scripts the portfolio writes
# in (boutimar.ir, cruise24.ir). Stripping them would corrupt Farsi words.
_WS_FIXUPS = {
    "　": " ",   # ideographic space  → normal space (caught in exploreorient #7)
    " ": " ",   # non-breaking space → normal space
    "​": "",    # zero-width space   → drop
    "﻿": "",    # BOM / zero-width no-break space → drop
}
# Characters a well-formed sentence may end on: Latin/Persian terminals, closing
# quotes and brackets, the ellipsis, and the Arabic question mark U+061F.
_SENTENCE_END = set('.!?…"\'”’»)]؟।')


# The writer narrating its own sourcing. The brief's field names ("consensus
# figure", "proprietary fact") bait it, and the HEDGE ONCE prompt rule alone did
# not hold: 11 of 19 boutimar.com PRs (13–20 Sep) carried lines like "We do not
# have a sourced consensus figure — no official star rating…" and "the details
# below reflect what is already published on this page rather than anything
# reconstructed or assumed". That is a window into the pipeline, on a luxury
# brand's page. Whole sentences matching this are removed; the one honest hedge
# the rule allows ("confirm current rates with us before booking") does not match.
_PROCESS_TALK = re.compile(
    r"(?i)consensus figure|proprietary fact|\bsourced (?:consensus|figure|data|dates?|number)"
    r"|\bno sourced\b|we (?:do not|don't) have (?:a )?sourced"
    r"|(?:not been|never|wasn't|was not|were not|weren't) supplied(?: to us)?|supplied to us"
    r"|data we hold|in front of us|rather than (?:guess|invent|reach)"
    r"|we (?:won't|will not|would rather not|do not|don't) (?:invent|guess at|reach for)"
    r"|we would rather say so|a number we cannot stand behind|reconstructed or assumed"
    r"|already published on this page|this page exists because|what we can (?:say|tell you) plainly"
    r"|we have not (?:added|guessed|embellished|invented)|guessed,? or embellished"
    r"|(?:carried|shown|listed) on this page reflect|beyond (?:that|this) record"
    r"|available to us|proprietary detail|we (?:do not|don't) currently hold|verified breakdown"
    r"|we(?:'d| would) rather (?:tell|say|be)|we have not been given|can(?:'t|not) stand behind"
    r"|dress it up|here we have to be straightforward|we want to be straightforward"
    r"|we(?:'re| are) not going to (?:publish|hand|quote|invent)|haven't (?:sourced|been given)"
    r"|we won't (?:pad|pretend)|named public source|figure we haven't|in (?:this|the) brief\b"
    r"|رقم اجماعی|واقعیت اختصاصی|در اختیار ما (?:قرار )?(?:نگرفته|نیست)"
    # 24 Dec, five boutimar.ir drafts: «در فید زندهٔ بوتیمار … وجود ندارد», «در دادهٔ موجود».
    # «فید» is anchored on both sides because it sits inside «سفید» (white).
    r"|(?<![\u0600-\u06ff])فید(?![\u0600-\u06ff])"
    r"|داده(?:\u0654|\u200cهای|ی)? ?(?:موجود|فعلی|در دسترس|اختصاصی)"
    r"|\b(?:our|the) live feed\b"
)
_SENT_SPLIT = re.compile(r"(?<=[.!?؟])\s+")


def _strip_process_talk(text: str) -> str:
    """Drop every sentence that narrates the pipeline's sourcing. Headings,
    lists and all other sentences are left exactly as written. Idempotent."""
    if not text or not _PROCESS_TALK.search(text):
        return text
    out = []
    for para in text.split("\n\n"):
        if para.lstrip().startswith(("#", "|", "- ", "* ", ">")) or not _PROCESS_TALK.search(para):
            out.append(para)
            continue
        kept = [s for s in _SENT_SPLIT.split(para) if not _PROCESS_TALK.search(s)]
        if kept:
            out.append(" ".join(kept))
    return "\n\n".join(out)


def _scrub_faq(faq: Any) -> list[dict[str, Any]]:
    """Same scrub for FAQ answers; an answer that was ONLY process talk is dropped
    with its question (a question whose answer is 'we have no data' helps nobody)."""
    out = []
    for f in faq or []:
        if not isinstance(f, dict):
            continue
        a = _strip_process_talk(str(f.get("a", ""))).strip()
        if a:
            out.append({**f, "a": a})
    return out


def _sanitize_body(text: str) -> str:
    """Strip meaningless whitespace artifacts without touching script-significant
    joiners (ZWNJ/ZWJ), and the writer's narration of its own sourcing.
    Idempotent."""
    if not text:
        return text
    for bad, good in _WS_FIXUPS.items():
        if bad in text:
            text = text.replace(bad, good)
    return _strip_process_talk(text)


def _draft_incomplete_reason(body: str, brief: ContentBrief) -> str | None:
    """Why this draft looks unfinished, or None if it's fine. Catches the class
    exploreorient #6 fell into: the model emitted valid JSON whose body_markdown
    stops mid-sentence at 277 words while its siblings ran 960+. `max_tokens` was
    not the cause (the JSON parsed), so only a content check catches it."""
    words = len(body.split())
    floor = max(150, int((brief.brief.word_count_target.min or 0) * 0.5))
    if words < floor:
        return f"body is {words} words, under the {floor}-word floor"
    tail = body.rstrip()
    if tail and tail[-1] not in _SENTENCE_END:
        return f"body ends mid-sentence (…{tail[-40:]!r}) — looks truncated"
    return None

# How many offerings reach the prompt. A ceiling, not a slice point: the list is
# relevance-ranked first (see _rank_offerings), so the 60 that survive are the 60
# that matter to THIS brief — never an arbitrary first-60 by feed order.
_OFFER_CAP = 60

# Words that signal the writer is asking about a whole product line, so we can
# float that line up even when titles don't share tokens with the query. Persian
# and English both, because the feeds and briefs come in both.
_TYPE_SYNONYMS = {
    "hotel": {"hotel", "hotels", "stay", "accommodation", "resort",
              "هتل", "اقامتگاه", "اقامت"},
    "tour": {"tour", "tours", "itinerary", "trip", "package", "journey",
             "تور", "سفر", "برنامه"},
    "destination": {"destination", "city", "guide", "مقصد", "شهر", "راهنما"},
    "cruise": {"cruise", "sailing", "ship", "کروز", "کشتی", "دریایی"},
    "corridor": {"corridor", "route", "road", "کریدور", "مسیر", "جاده"},
}


def _tokens(*parts: Any) -> set[str]:
    """Lowercased word set across strings and lists of strings. `\\w` matches
    Unicode letters, so Persian tokenizes the same as Latin."""
    flat = []
    for p in parts:
        if not p:
            continue
        flat.append(" ".join(map(str, p)) if isinstance(p, (list, tuple)) else str(p))
    return set(re.findall(r"\w+", " ".join(flat).lower()))


def _rank_offerings(brief: "ContentBrief", items: list[dict]) -> list[dict]:
    """Order the catalogue by relevance to THIS brief, then cap. A blind first-N
    slice made whole product lines invisible — boutimar.com serves 159 offerings
    ordered tours→destinations→hotels, so a first-60 cut dropped every hotel and
    every destination and the writer would "not have" a product the site sells.
    Rank by query-token overlap (keyword, secondary keywords, title, must-include,
    url path), keep the site's own priority as the tiebreak, then guarantee every
    product type the site sells keeps at least one slot so the writer is never
    structurally blind to a line."""
    b, o = brief.brief, brief.opportunity
    query = _tokens(o.primary_keyword, o.secondary_keywords, b.working_title,
                    b.must_include, b.target_url_path)
    intent_types = {t for t, syns in _TYPE_SYNONYMS.items() if query & syns}

    def score(off: dict) -> int:
        ot = _tokens(off.get("title"), off.get("summary"), off.get("regions"),
                     off.get("countries"), off.get("route"), off.get("stops"),
                     off.get("slug"), off.get("type"))
        return len(query & ot) + (2 if off.get("type") in intent_types else 0)

    order = [items[i] for i in sorted(range(len(items)), key=lambda i: (-score(items[i]), i))]
    selected = order[:_OFFER_CAP]

    present = {x.get("type") for x in items if x.get("type")}
    shown = {x.get("type") for x in selected}
    for t in present - shown:
        best = next((x for x in order if x.get("type") == t), None)
        if best is None:
            continue
        counts: dict[str, int] = {}
        for x in selected:
            counts[x.get("type")] = counts.get(x.get("type"), 0) + 1
        # Evict the lowest-ranked item whose line has more than one rep, so making
        # room for a missing line never erases the last example of another.
        for j in range(len(selected) - 1, -1, -1):
            if counts.get(selected[j].get("type"), 0) > 1:
                selected.pop(j)
                break
        else:
            selected.pop()
        selected.append(best)
    return selected


def _feed_belongs_to(payload: Any, expected_domain: str) -> str | None:
    """Reason this feed is NOT this site's, or None. offer.v1/access.v1 both carry
    a `site`; a present value that doesn't match the domain we asked for means the
    URL served another site's catalogue — a deploy or CDN mixup, or the shared-
    Downloads collision that put cruise24's feed on the boutimar filename. Injecting
    it would promote another brand's products (boutimar cruises on exploreorient).
    A missing `site` cannot be checked, so it passes — older/looser feeds still work."""
    if not isinstance(payload, dict):
        return None
    got = str(payload.get("site") or "").strip().lower()
    got = got[4:] if got.startswith("www.") else got
    want = str(expected_domain or "").strip().lower()
    want = want[4:] if want.startswith("www.") else want
    if got and want and got != want:
        return f"feed declares site={got!r} but this is {want!r} — refusing a foreign catalogue"
    return None


def _fetch_offerings(brief: ContentBrief) -> dict[str, Any] | None:
    """The site's real catalogue, so the writer promotes actual products instead
    of inventing or denying them. Reads the site's offer_feed (offer.v1) from the
    registry, slims each entry to the essentials (never prices), and bounds the
    count. A missing or unreachable feed returns a marker that still forbids
    claiming the site lacks a product — never None-silently into a false disclaimer."""
    try:
        site = config.load_sites(only=[brief.site.domain], include_hold=True)[0]
    except Exception:
        return None
    url = getattr(site, "offer_feed", "") or ""
    if not url:
        return None
    try:
        resp = requests.get(url, timeout=15, headers={"User-Agent": config.USER_AGENT})
        resp.raise_for_status()
        payload = resp.json()
        wrong_site = _feed_belongs_to(payload, brief.site.domain)
        if wrong_site:
            raise ValueError(wrong_site)
        items = payload.get("offerings") if isinstance(payload, dict) else payload
        ranked = _rank_offerings(brief, [o for o in (items or []) if isinstance(o, dict)])
        slim = [{k: o[k] for k in _OFFER_FIELDS if o.get(k) is not None} for o in ranked]
        return {"status": "available", "count": len(slim), "offerings": slim,
                "instruction": "These are the real products this site sells. Reference the "
                "relevant ones by their exact title and link to their url. NEVER invent one, "
                "and NEVER write that the site lacks a product that appears here."}
    except (requests.RequestException, ValueError) as exc:
        log.warning("offer feed %s unavailable: %s", url, exc)
        return {"status": "unavailable", "source": url,
                "instruction": "The offer catalogue could not be loaded. Do NOT claim the "
                "site lacks any product; write that specific itineraries are available on enquiry."}


# Per access record the pipeline reads (access.v1). Extra keys are ignored. The
# `regime` is verbatim and already nationality-qualified — it must be quoted whole.
_ACCESS_FIELDS = ("name", "country", "region", "regime", "lead_time", "status",
                  "handling", "url", "guarantee", "scope")


def _fetch_access(brief: ContentBrief) -> dict[str, Any] | None:
    """The site's entry/visa facts (access.v1), so a visa or entry guide grounds on
    real records instead of hedging generically. Products live in the offer feed; a
    country's entry regime does not. Records are orientation data about OTHER
    countries' rules — not the site's product and never guaranteed — so the marker
    forbids simplifying a qualified regime or implying a rule is permanent. No feed
    configured returns None (the writer works as before); an unreachable one returns
    a marker that still forbids inventing a visa fact."""
    try:
        site = config.load_sites(only=[brief.site.domain], include_hold=True)[0]
    except Exception:
        return None
    url = getattr(site, "access_feed", "") or ""
    if not url:
        return None
    try:
        resp = requests.get(url, timeout=15, headers={"User-Agent": config.USER_AGENT})
        resp.raise_for_status()
        payload = resp.json()
        wrong_site = _feed_belongs_to(payload, brief.site.domain)
        if wrong_site:
            raise ValueError(wrong_site)
        rows = payload.get("countries") if isinstance(payload, dict) else payload
        slim = [{k: r[k] for k in _ACCESS_FIELDS if r.get(k) is not None}
                for r in (rows or [])[:80] if isinstance(r, dict)]
        return {
            "status": "available",
            "disclaimer": (payload.get("disclaimer") if isinstance(payload, dict) else None),
            "countries": slim,
            "instruction": "Entry/visa orientation for these countries — used ONLY when the "
            "topic involves visas or entry. Quote a `regime` WHOLE: its nationality qualifier "
            "is part of the fact, so never shorten 'Visa-free for EU & many; eVisa otherwise' "
            "to 'visa-free'. Weave in `handling` where it exists — it is what the house actually "
            "does (e.g. the GBAO permit or a Turkmenistan LOI). NEVER state or imply a regime is "
            "stable or permanent, never attach a year or date to it, and never invent a rule for "
            "a country not listed here. This is orientation, not a guarantee of issuance."}
    except (requests.RequestException, ValueError) as exc:
        log.warning("access feed %s unavailable: %s", url, exc)
        return {"status": "unavailable", "source": url,
                "instruction": "The access catalogue could not be loaded. Do NOT invent a visa "
                "or entry rule; say entry requirements vary by nationality and should be confirmed "
                "with the relevant embassy or the destination page before booking."}


def _user_prompt(brief: ContentBrief, data: dict[str, Any]) -> str:
    b, o = brief.brief, brief.opportunity
    return json.dumps(
        {
            "site_offerings": _fetch_offerings(brief),
            "site_access": _fetch_access(brief),
            "assignment": {
                "working_title": b.working_title,
                "content_type": b.content_type,
                "target_url_path": b.target_url_path,
                "language": b.language,
                "word_count": {"min": b.word_count_target.min, "max": b.word_count_target.max},
                "outline": [s.model_dump() for s in b.outline],
                "must_include": b.must_include,
                "must_avoid": b.must_avoid,
                "meta_hint": b.meta.model_dump(),
                "schema_org": b.schema_org,
                "internal_links": b.internal_links,
            },
            "why_this_page_exists": {
                "gap_type": o.gap_type,
                "primary_keyword": o.primary_keyword,
                "secondary_keywords": o.secondary_keywords,
                "search_intent": o.search_intent,
                "search_console": o.gsc,
                "rationale": o.rationale,
            },
            "available_data": data,
        },
        ensure_ascii=False,
        indent=2,
    )


# A live feed goes into the prompt VERBATIM, and nothing bounded it. On 6 Sep the
# boutimar.ir «فیوردهای نروژ» brief pointed at the full cruise feed, the writer
# handed Anthropic a 1,723,883-token prompt, got 400 "prompt is too long", fell
# to Gemini's free tier, hit 429, and the brief failed — which then failed the
# whole run and skipped Agent 3. The model needs the shape and a sample, not
# every sailing. Cap each field; say what was cut so nothing reads as complete.
_MAX_DEP_CHARS = int(os.environ.get("WRITER_MAX_DEP_CHARS", "20000"))


def _bound_value(value: Any, budget: int = _MAX_DEP_CHARS) -> tuple[Any, str | None]:
    """Shrink a fetched feed to `budget` serialised chars. Lists keep a prefix,
    dicts keep their keys with long list values trimmed; anything else is cut.
    Returns (value, note) — note is None when nothing was removed."""
    raw = json.dumps(value, ensure_ascii=False)
    if len(raw) <= budget:
        return value, None
    if isinstance(value, list):
        keep = max(1, int(len(value) * budget / max(len(raw), 1)))
        return value[:keep], f"truncated: {keep} of {len(value)} items shown"
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        notes = []
        per = max(500, budget // max(len(value), 1))
        for k, v in value.items():
            bv, n = _bound_value(v, per)
            out[k] = bv
            if n:
                notes.append(f"{k}: {n}")
        return out, ("; ".join(notes) or "truncated")
    return raw[:budget], f"truncated to {budget} chars of {len(raw)}"


def _resolve_data_dependencies(brief: ContentBrief) -> dict[str, Any]:
    """
    Fetch the live feeds the brief points at. Anything that fails to load is
    reported as explicitly unavailable — never silently omitted, because a
    missing key is exactly what tempts a model to invent the number.
    """
    resolved: dict[str, Any] = {"fetched_at": rfc3339(), "fields": {}}
    for dep in brief.brief.data_dependencies:
        field_name, source = dep.get("field"), dep.get("source")
        if not field_name or not source:
            continue
        try:
            resp = requests.get(
                source, timeout=15, headers={"User-Agent": config.USER_AGENT}
            )
            resp.raise_for_status()
            value, cut = _bound_value(resp.json())
            entry: dict[str, Any] = {
                "status": "available",
                "source": source,
                "asof": rfc3339(),
                "value": value,
            }
            if cut:
                entry["note"] = (f"Feed {cut}. Quote only figures present here; "
                                 f"say the rest is available on request.")
                log.warning("data dependency %s — %s", source, cut)
            resolved["fields"][field_name] = entry
        except (requests.RequestException, ValueError) as exc:
            log.warning("data dependency %s failed: %s", source, exc)
            resolved["fields"][field_name] = {
                "status": "unavailable",
                "source": source,
                "note": "State that this figure is available on request. Do not estimate it.",
            }
    resolved["has_priced_facts"] = any(
        f["status"] == "available" for f in resolved["fields"].values()
    )
    return resolved


GENERATION_CONFIG = {
    "temperature": 0.85,          # long-form voice, not analysis
    "top_p": 0.95,
    "max_output_tokens": 8192,
    "response_mime_type": "application/json",
}


_RESOLVED_MODEL: str | None = None

# Models ListModels advertises but the API then refuses with 404 "no longer
# available to new users". Presence in the listing is NOT proof of access, so
# the only reliable signal is a rejected call. Remembering them lets the retry
# loop move on instead of asking for the same withdrawn model three times.
_UNUSABLE_MODELS: set[str] = set()


def mark_model_unusable(name: str) -> None:
    """Retire a model for this process and force the next call to re-resolve."""
    global _RESOLVED_MODEL
    _UNUSABLE_MODELS.add(name)
    _RESOLVED_MODEL = None

# Preference order when the configured model is not usable. Newest generation
# first, and flash tiers ahead of pro within a generation because pro is the one
# routinely gated behind billing. Any name absent from the account's own list is
# skipped, so entries that do not exist cost nothing.
_MODEL_PREFERENCE = (
    "gemini-flash-latest",
    "gemini-pro-latest",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
)


class AdapterNotConfigured(RuntimeError):
    """
    The site's CMS adapter refused a draft that its own config cannot satisfy.

    A third category, between "this brief is bad" and "the provider blinked".
    The brief is fine, the draft is fine, the gate passed it — and the target
    site is configured in a way that makes publishing impossible, deliberately
    and in writing. exploreorient.com's `blog` collection requires a heroImage
    the pipeline has no way to supply, so `sites.yml` leaves it empty on
    purpose and the astro adapter refuses rather than opening a pull request
    that reddens someone else's build.

    Raised rather than returned so the adapter cannot be half-completed, and
    caught as its own status so it does NOT fail the run. Run #33 went red for
    exactly this, which would have meant a red cross every Sunday for a
    decision already recorded in sites.yml — and a cron that is red for a known
    documented state is a cron nobody opens, which is the same argument
    TransientUpstreamError makes below.
    """


class TransientUpstreamError(RuntimeError):
    """
    The model provider was temporarily unable to answer.

    Distinct from every other failure because the correct response is
    different: nothing here is wrong, nothing needs fixing, and the brief will
    draft on the next run untouched. A 503 capacity spike at Google is not a
    defect in this pipeline, and turning the nightly cron red for one is how a
    cron stops being read — the same reasoning that made an ungranted Search
    Console property a configuration gap in Agent 1 rather than a failure.
    """


# Seconds to wait after an overload response, per attempt. Google's own advice
# on 503 is that spikes are usually temporary; the generic 1s/2s backoff does
# not outlast one. Run #9 spent all three attempts inside 31 seconds.
_OVERLOAD_BACKOFF = (15, 45)


def is_overloaded(msg: str) -> bool:
    """True when the provider said 'busy, come back later' rather than 'no'."""
    m = msg.upper()
    return ("UNAVAILABLE" in m or "503" in m
            or "OVERLOADED" in m or "HIGH DEMAND" in m.upper())


def resolve_model() -> str:
    """
    The model this API key can actually call, asked rather than assumed.

    Hardcoding a model name has now failed twice in one evening for two
    different reasons: gemini-2.5-pro answers 429 "limit: 0" because it is not
    on the free tier, and gemini-2.5-flash answers 404 "no longer available to
    new users" because a key minted today cannot reach that generation at all.
    Both are invisible until a live call, and both look like ordinary errors.

    Model names churn faster than this pipeline will be edited, so it asks the
    account what it has: ListModels, filtered to those supporting
    generateContent. The configured name wins when it is present. Otherwise the
    first preference the account actually offers is used, loudly.

    Cached per process — the answer cannot change mid-run, and a batch of ten
    briefs should not make ten identical calls.
    """
    global _RESOLVED_MODEL
    if _RESOLVED_MODEL:
        return _RESOLVED_MODEL

    configured = config.GEMINI_MODEL
    try:
        from google import genai as new_genai

        client = new_genai.Client(api_key=config.require_env("GEMINI_API_KEY"))
        listed = list(client.models.list())
        # supported_actions is populated on Vertex and usually EMPTY on the
        # Gemini Developer API. Filtering on it excluded every model, discovery
        # returned nothing, and the configured name was honoured straight into
        # the 404 it was meant to prevent. So exclude only what we positively
        # know cannot generate — an unknown capability is included, not dropped.
        available = [
            m.name.removeprefix("models/")
            for m in listed
            if (acts := getattr(m, "supported_actions", None)) is None
            or not acts
            or "generateContent" in acts
        ]
        # Embedding and similar models advertise nothing useful here and would
        # otherwise win the alphabetical fallback.
        available = [n for n in available
                     if not any(x in n for x in ("embedding", "aqa", "imagen", "veo", "tts"))]
        available = [n for n in available if n not in _UNUSABLE_MODELS]
        log.info("Gemini lists %d model(s), %d usable for generation",
                 len(listed), len(available))
    except config.ConfigError:
        raise
    except Exception as exc:
        # If the listing itself fails, honour the configured name rather than
        # second-guessing it — the caller's error will be the real one.
        log.warning("could not list Gemini models (%s); using %s as configured", exc, configured)
        _RESOLVED_MODEL = configured
        return configured

    if not available:
        log.warning("Gemini returned no generateContent models; using %s as configured", configured)
        _RESOLVED_MODEL = configured
        return configured

    if configured in available and configured not in _UNUSABLE_MODELS:
        _RESOLVED_MODEL = configured
        return configured

    for candidate in _MODEL_PREFERENCE:
        if candidate in available and candidate not in _UNUSABLE_MODELS:
            log.warning(
                "GEMINI_MODEL=%s is not available to this API key. Using %s instead. "
                "This key offers: %s",
                configured, candidate, ", ".join(sorted(available)[:12]),
            )
            _RESOLVED_MODEL = candidate
            return candidate

    fallback = sorted(available)[0]
    log.warning(
        "neither GEMINI_MODEL=%s nor any preferred model is available. Falling back to %s. "
        "This key offers: %s",
        configured, fallback, ", ".join(sorted(available)[:12]),
    )
    _RESOLVED_MODEL = fallback
    return fallback


def _gemini_once(system: str, prompt: str) -> tuple[str, Any]:
    """
    One Gemini generation. Returns (text, usage_metadata).

    Two SDKs, because Google shipped a replacement: `google-genai` is the
    current unified client and is preferred when installed; `google-generativeai`
    is the legacy package named in the original spec and is the fallback. It
    emits an end-of-support FutureWarning on import — keep it only until the
    hosts are migrated.
    """
    try:
        from google import genai as new_genai
        from google.genai import types as genai_types

        client = new_genai.Client(api_key=config.require_env("GEMINI_API_KEY"))
        resp = client.models.generate_content(
            model=resolve_model(),
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=system, **GENERATION_CONFIG
            ),
        )
        return (resp.text or "").strip(), getattr(resp, "usage_metadata", None)
    except ImportError:
        pass

    import google.generativeai as genai   # legacy SDK — deprecated by Google

    genai.configure(api_key=config.require_env("GEMINI_API_KEY"))
    model = genai.GenerativeModel(
        model_name=resolve_model(),
        system_instruction=system,
        generation_config=GENERATION_CONFIG,
    )
    resp = model.generate_content(prompt)
    return (resp.text or "").strip(), getattr(resp, "usage_metadata", None)


# Draft shape, shared by both providers. Anthropic enforces it as a JSON
# schema; Gemini gets it through the system prompt and response_mime_type.
_DRAFT_SCHEMA = {
    # additionalProperties:false on every object and every property in
    # `required` — Anthropic's structured-output validator demands both, and
    # the first cut (loose objects, three required keys) was rejected with a
    # 400 on output_config.format.schema while Agent 1's strict schema worked.
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "meta_description": {"type": "string"},
        "body_markdown": {"type": "string"},
        "key_points": {"type": "array", "items": {"type": "string"}},
        "quotable_lines": {"type": "array", "items": {"type": "string"}},
        "faq": {"type": "array", "items": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"q": {"type": "string"}, "a": {"type": "string"}},
            "required": ["q", "a"]}},
        "internal_link_suggestions": {"type": "array", "items": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"path": {"type": "string"}, "anchor": {"type": "string"}},
            "required": ["path", "anchor"]}},
        # ISO YYYY-MM-DD last date the piece is worth promoting — set ONLY for a
        # dated event, "" for evergreen (almost everything). Feeds the Broadcaster's
        # past-event guard. Required by Anthropic strict mode, so "" is the default.
        "valid_until": {"type": "string"},
        # English, 2-6 words: the real, photographable scene the article is about
        # ("Dizin ski resort", "Galataport Istanbul cruise terminal"). Feeds the
        # Commons photo search (images.py). "" when nothing concrete fits.
        "image_query": {"type": "string"},
        # One short sentence in the ARTICLE'S language describing that scene, for
        # the photo's alt text (screen readers, image search). "" with no query.
        "image_alt": {"type": "string"},
    },
    "required": ["title", "meta_description", "body_markdown", "key_points",
                 "quotable_lines", "faq", "internal_link_suggestions", "valid_until",
                 "image_query", "image_alt"],
}


def _call_anthropic(
    brief: ContentBrief, data: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write the draft on Anthropic. Same (draft, meta) contract as _call_gemini.

    Exists because PROSE_PROVIDER=anthropic was set months ago but Agent 2 had
    only a Gemini path, so the setting did nothing and every article waited on
    Gemini's free tier — which on 1 Sep 2026 answered 429 RESOURCE_EXHAUSTED on
    all three attempts and wrote nothing, while a funded Anthropic balance sat
    unused. Now the writer can spend the money that is actually there.
    """
    from anthropic import Anthropic

    client = Anthropic(api_key=config.require_env("ANTHROPIC_API_KEY"))
    started = time.time()
    system = _system_instruction(brief)
    prompt = _user_prompt(brief, data)

    kwargs: dict[str, Any] = {
        "model": config.PROSE_MODEL,
        "max_tokens": 12000,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
        "output_config": {
            "effort": config.ANTHROPIC_EFFORT,
            "format": {"type": "json_schema", "schema": _DRAFT_SCHEMA},
        },
    }
    if config.ANTHROPIC_FALLBACKS.lower() not in {"", "off", "false", "0"}:
        kwargs["betas"] = [config.ANTHROPIC_FALLBACK_BETA]
        kwargs["fallbacks"] = config.ANTHROPIC_FALLBACKS
        create = client.beta.messages.create
    else:
        create = client.messages.create

    def _once() -> Any:
        nonlocal create
        try:
            return create(**kwargs)
        except Exception as beta_exc:
            # Newer models reject the server-side-fallback beta with a 400; the
            # feature is optional, writing is not. Fall to the plain endpoint.
            if "fallbacks" in str(beta_exc).lower() and "betas" in kwargs:
                log.warning("%s rejects the fallbacks beta; retrying without it",
                            config.PROSE_MODEL)
                kwargs.pop("betas", None)
                kwargs.pop("fallbacks", None)
                create = client.messages.create
                return create(**kwargs)
            raise

    # Retry on an INCOMPLETE draft, not just a failed call. exploreorient #6 came
    # back as valid JSON whose body stopped mid-sentence at 277 words — a real,
    # shippable-looking stub. One regeneration on the same model clears it.
    draft: dict[str, Any] = {}
    last_reason = ""
    for attempt in range(1, 4):
        resp = _once()
        if getattr(resp, "stop_reason", None) == "refusal":
            raise RuntimeError("draft declined by safety classifiers")
        text = "".join(b.text for b in resp.content
                       if getattr(b, "type", "") == "text").strip()
        draft = json.loads(text)
        if not draft.get("body_markdown"):
            raise ValueError("model returned no body_markdown")
        draft["body_markdown"] = _sanitize_body(draft["body_markdown"])
        draft["faq"] = _scrub_faq(draft.get("faq"))
        last_reason = _draft_incomplete_reason(draft["body_markdown"], brief) or ""
        if not last_reason:
            break
        log.warning("anthropic attempt %d produced an incomplete draft (%s); retrying",
                    attempt, last_reason)
    else:
        raise ValueError(f"draft still incomplete after 3 attempts: {last_reason}")
    usage = getattr(resp, "usage", None)
    meta = {
        "provider": "anthropic",
        "model": getattr(resp, "model", config.PROSE_MODEL),
        "input_tokens": getattr(usage, "input_tokens", None),
        "output_tokens": getattr(usage, "output_tokens", None),
        "attempts": attempt,
        "duration_ms": int((time.time() - started) * 1000),
    }
    return draft, meta


def _generate_draft(
    brief: ContentBrief, data: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write the draft through the provider chain: PROSE_PROVIDER first, then
    the other model, then give up. One empty balance or exhausted quota must
    not stall the writer when the other provider can answer.
    """
    providers = [config.PROSE_PROVIDER]
    other = "gemini" if config.PROSE_PROVIDER == "anthropic" else "anthropic"
    providers.append(other)

    last: Exception | None = None
    for prov in providers:
        try:
            call = _call_anthropic if prov == "anthropic" else _call_gemini
            draft, meta = call(brief, data)
            # The prompt bans «ویزای ملی»; this repairs a slip, which would otherwise
            # leave the article stuck at boutimar.ir's "Generated pages" check.
            return json.loads(compliance.fix_visa_words(json.dumps(draft, ensure_ascii=False))), meta
        except Exception as exc:
            last = exc
            log.warning("prose provider %s failed (%s); trying next",
                        prov, str(exc)[:120])
    raise RuntimeError(f"all prose providers failed; last: {last}")


def _call_gemini(
    brief: ContentBrief, data: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Returns (draft, generation_meta). Raises on an unusable response."""
    started = time.time()
    system = _system_instruction(brief)
    prompt = _user_prompt(brief, data)
    last_error: Exception | None = None

    for attempt in range(1, 4):
        try:
            text, usage = _gemini_once(system, prompt)
            draft = json.loads(text)
            if not draft.get("body_markdown"):
                raise ValueError("model returned no body_markdown")
            draft["body_markdown"] = _sanitize_body(draft["body_markdown"])
            draft["faq"] = _scrub_faq(draft.get("faq"))
            reason = _draft_incomplete_reason(draft["body_markdown"], brief)
            if reason:
                raise ValueError(f"incomplete draft: {reason}")

            meta = {
                "provider": "gemini",
                "model": config.GEMINI_MODEL,
                "input_tokens": getattr(usage, "prompt_token_count", None),
                "output_tokens": getattr(usage, "candidates_token_count", None),
                "attempts": attempt,
                "duration_ms": int((time.time() - started) * 1000),
            }
            return draft, meta
        except config.ConfigError:
            # A missing or malformed credential will be just as missing on the
            # third try. Retrying it wastes ~7s per brief and buries the real
            # cause under three identical warnings.
            raise
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            log.warning("gemini attempt %d returned unusable output: %s", attempt, exc)
        except Exception as exc:  # transport / quota / safety block
            # "limit: 0" is not rate-limiting, it is the model being absent from
            # the plan — most often Pro on a free-tier key. Zero permitted
            # requests will still be zero on the third attempt, so retrying only
            # buries the cause under three identical 429s.
            msg = str(exc)
            if "NOT_FOUND" in msg and "no longer available" in msg:
                dead = resolve_model()
                mark_model_unusable(dead)
                nxt = resolve_model()
                if nxt == dead:
                    raise RuntimeError(
                        f"{dead} is withdrawn for this API key and no alternative "
                        "remains. Set GEMINI_MODEL to a model the key can call."
                    ) from exc
                log.warning("%s is withdrawn for this key — retrying with %s", dead, nxt)
                last_error = exc
                continue
            if "RESOURCE_EXHAUSTED" in msg and "limit: 0" in msg:
                raise RuntimeError(
                    f"{config.GEMINI_MODEL} is not available on this API key's plan "
                    "(quota limit: 0, not a temporary rate limit). Either set "
                    "GEMINI_MODEL to a model your plan includes — gemini-2.5-flash "
                    "is on the free tier — or enable billing on the Google Cloud "
                    "project behind the key."
                ) from exc
            last_error = exc
            log.warning("gemini attempt %d failed: %s", attempt, exc)
            if is_overloaded(msg) or config.rate_limited(msg):
                # Google says a 503 spike is "usually temporary". The general
                # backoff answers that with 1s and 2s, which is not a wait —
                # run #9 burned all three attempts inside 31 seconds and lost
                # the brief to a capacity blip. Wait long enough for the spike
                # to actually pass.
                time.sleep(_OVERLOAD_BACKOFF[min(attempt - 1, len(_OVERLOAD_BACKOFF) - 1)]
                           + random.uniform(0, 3))
                continue
        time.sleep((2 ** (attempt - 1)) + random.uniform(0, 0.4))

    if last_error is not None and (is_overloaded(str(last_error))
                                   or config.rate_limited(str(last_error))):
        # Overloaded or rate-limited: both mean "not now", neither means the
        # brief is bad. Deferring keeps the run green and re-drafts next time.
        raise TransientUpstreamError(
            f"Gemini was unavailable on all 3 attempts: {last_error}"
        ) from last_error
    raise RuntimeError(f"Gemini failed after 3 attempts: {last_error}")


# ══════════════════════════════════════════════════════════════════════════════
# 5. CMS adapters
# ══════════════════════════════════════════════════════════════════════════════


def push_to_cms(brief: ContentBrief, draft: dict[str, Any]) -> dict[str, Any]:
    """
    Dispatch on site.cms.adapter. Each adapter returns
    {status, live_url, record_id, published_at, scheduled_for}.

    The real WordPress/Astro/base44 implementations live behind their own
    credentials; unimplemented adapters stage the draft and return `draft`
    rather than pretending to publish — an adapter must never report a URL it
    did not create.
    """
    site = brief.site
    adapter = site.cms.adapter or "unimplemented"
    # The site's URL contract wins over whatever path the brief carries (the
    # scout applies it too; this covers briefs written before it did).
    tpl = str(_cms_dict(site).get("path_template") or "")
    if "{slug}" in tpl:
        slug = brief.brief.target_url_path.strip("/").split("/")[-1] or "page"
        brief.brief.target_url_path = tpl.format(slug=slug)
    url = f"{site.base_url}{brief.brief.target_url_path}"

    # A real, freely licensed photo with its real credit (images.py). Only for
    # adapters that can commit a file next to the article; sites opt in with
    # cms.images in sites.yml. Fail-soft: no match → no photo, never a guess.
    _ic = _cms_dict(site).get("images") or {}
    if (adapter in ("astro_pr", "boutimar_ir_static", "bundle_pr") and _ic.get("dir")) or \
            (adapter == "base44_entity" and _ic.get("base44_upload")):
        try:
            import images as _images
            draft["_image"] = _images.attach(draft, language=brief.brief.language,
                                             avoid=_ic.get("avoid") or ())
        except Exception as exc:  # noqa: BLE001 — a photo is never worth a lost article
            log.warning("%s — image sourcing skipped: %s", site.domain, exc)
            draft["_image"] = None

    # No public credit footer. The Albaloo architecture credit belongs in the
    # envelope and manifest (internal provenance), NOT appended to the article
    # body — that put an outbound vendor link "Pipeline architecture by Albaloo
    # Studio" on every public brand page, wrong on a separate brand like
    # exploreorient and never meant to be reader-facing. (Found 17 Sep across all
    # 5 exploreorient PRs; it is on boutimar's live articles too.)

    if site.cms.type == "unknown" or adapter == "unimplemented":
        # This branch said "staging the draft" and staged nothing, then returned
        # live_url=url for a page that does not exist — in a function whose own
        # docstring, eleven lines up, forbids exactly that. On 16 Aug
        # cruisebaz.com drafted 1,330 words through here and they were lost.
        #
        # Now it actually stages, so an unimplemented adapter costs a download
        # rather than the article, and reports no live_url because there isn't
        # one.
        log.warning("%s has no CMS adapter — staging the draft, not publishing",
                    site.domain)
        result = _write_static_bundle(site, brief, draft, url)
        result["note"] = (f"no adapter for cms.type={site.cms.type!r} — draft staged "
                          f"at {result.get('staged_path')}, NOT published")
        return result

    # Belt and braces for the scout rule: an improvement brief never becomes a
    # NEW page. Five boutimar.com drafts did (26 Sep) — each a twin of a live
    # page — because every adapter below only creates. Staged, with the reason.
    if (brief.opportunity.gap_type != "missing_page"
            and not _cms_dict(site).get("improve_existing")):
        log.warning("%s — %s brief for %s is an IMPROVEMENT of an existing page; "
                    "not creating a new one", site.domain, brief.opportunity.gap_type,
                    brief.brief.target_url_path)
        res = _write_static_bundle(site, brief, draft, url)
        res["note"] = (f"{brief.opportunity.gap_type} brief improves the EXISTING page "
                       f"{brief.brief.target_url_path} — staged for a human to fold in, "
                       "never published as a second page")
        return res

    if adapter == "wordpress_rest":
        return _push_wordpress(brief, draft, url)

    if adapter == "static_bundle":
        # cruise24.ir / cruiseshop.ir / dmciran.ir are hand-built static sites:
        # there is no API to push to, so the deliverable is a deploy bundle a
        # human uploads. Status stays `draft` — nothing is live until it is.
        return _write_static_bundle(site, brief, draft, url)

    if adapter == "astro_pr":
        return _push_astro_pr(brief, draft, url)

    if adapter == "bundle_pr":
        # A repo-backed static site whose build ingests a markdown+manifest bundle
        # (cruise24.ir). Opens a PR writing content/blog/<record_id>/ into the repo;
        # unconfigured, it stages to disk like static_bundle.
        return _push_bundle_pr(brief, draft, url)

    # Named in sites.yml since the registry was written, and never dispatched:
    # boutimar.ir fell straight through to "no adapter" and staged silently.
    # Nobody noticed because every run before 16 Aug 2026 failed further up the
    # chain, so the drafts never reached an adapter at all.
    if adapter == "boutimar_ir_static":
        return _push_boutimar_ir_article(site, brief, draft, url)

    if adapter == "base44_entity":
        # cruisebaz.com / ambientetravel.com. Until 26 Sep this fell through to
        # "not implemented" and 12 drafts piled up as downloads.
        return _push_base44_entity(brief, draft, url)

    # A missing_page brief whose path already exists is a hard error, never an
    # overwrite (ARCHITECTURE.md §5, Agent 2).
    if brief.opportunity.gap_type == "missing_page" and _url_exists(url):
        raise RuntimeError(
            f"{url} already exists but the brief says missing_page — refusing to "
            "overwrite. Re-run the scout; the sitemap signal was stale."
        )

    # Anything still here has no implementation. It used to return `url` as
    # live_url and stamp published_at when publish_mode said publish — a URL for
    # a page nothing had created, and a publication timestamp for a publication
    # that never happened. Five of ten sites were routed through it.
    #
    # The rule at the top of this function is not decorative: an adapter must
    # never report a URL it did not create. So it reports the INTENDED path and
    # says plainly that nothing was written.
    log.warning("%s — adapter %r is not implemented; staging only, nothing written",
                site.domain, adapter)
    return {
        "status": "draft",
        "live_url": None,
        "intended_url": url,
        "record_id": None,
        "published_at": None,
        "scheduled_for": None,
        "note": f"adapter {adapter!r} is not implemented — draft staged, not published",
    }


def _push_wordpress(
    brief: ContentBrief, draft: dict[str, Any], url: str
) -> dict[str, Any]:
    """
    Create a WordPress post via the REST API, always as a DRAFT.

    publish_mode is honoured only as far as `draft`. Even when sites.yml says
    `publish`, this writes status=draft — the pipeline generates five articles a
    night unattended and a bad one going straight to a live commercial site
    cannot be recalled. Flipping that is a deliberate edit, not a config value.

    Auth is a WordPress Application Password (Users -> Profile -> Application
    Passwords), never the account password. It is revocable on its own, scoped
    to the REST API, and does not unlock wp-admin.

    Returns status `draft` with the real post ID and edit link when it works.
    On any failure it returns `draft` with the intended URL and a note — an
    adapter must never report a URL it did not create.
    """
    base = brief.site.base_url.rstrip("/")
    user = config.optional_env("WORDPRESS_USER")
    app_pw = config.optional_env("WORDPRESS_APP_PASSWORD")

    if not user or not app_pw:
        log.warning(
            "%s — WORDPRESS_USER/WORDPRESS_APP_PASSWORD not set; staging the draft",
            brief.site.domain,
        )
        return {
            "status": "draft", "live_url": None, "intended_url": url, "record_id": None,
            "published_at": None, "scheduled_for": None,
            "note": "wordpress_rest not configured — set WORDPRESS_USER and "
                    "WORDPRESS_APP_PASSWORD (an Application Password, not the "
                    "account password)",
        }

    slug = brief.brief.target_url_path.strip("/").split("/")[-1] or "post"
    body = {
        "title": draft.get("title") or brief.brief.working_title,
        "slug": slug,
        "content": draft.get("body_markdown", ""),
        "excerpt": draft.get("meta_description", ""),
        # Never anything else. See the docstring.
        "status": "draft",
    }

    try:
        resp = requests.post(
            f"{base}/wp-json/wp/v2/posts",
            json=body,
            auth=(user, app_pw),
            timeout=config.WEBHOOK_TIMEOUT_S,
            headers={"User-Agent": config.USER_AGENT},
        )
    except requests.RequestException as exc:
        log.error("%s — WordPress unreachable: %s", brief.site.domain, exc)
        return {
            "status": "draft", "live_url": None, "intended_url": url, "record_id": None,
            "published_at": None, "scheduled_for": None,
            "note": f"wordpress transport error: {exc}",
        }

    if resp.status_code not in (200, 201):
        # 401 is the common one and it is almost always the Application
        # Password being pasted with its spaces stripped, or the account
        # lacking author rights.
        log.error("%s — WordPress returned %s: %s",
                  brief.site.domain, resp.status_code, resp.text[:300])
        return {
            "status": "draft", "live_url": None, "intended_url": url, "record_id": None,
            "published_at": None, "scheduled_for": None,
            "note": f"wordpress HTTP {resp.status_code}: {resp.text[:200]}",
        }

    data = resp.json()
    post_id = data.get("id")
    log.info("%s — WordPress draft %s created: %s",
             brief.site.domain, post_id, data.get("link") or url)
    return {
        "status": "draft",
        # The link WordPress reports for a draft is the eventual permalink, not
        # a live page. Report it, but it is not published and says so.
        "live_url": data.get("link") or url,
        "record_id": str(post_id) if post_id else None,
        "published_at": None,
        "scheduled_for": None,
        "edit_url": f"{base}/wp-admin/post.php?post={post_id}&action=edit" if post_id else None,
        "note": "created as a WordPress draft — review and publish by hand",
    }


def _cap_meta(text: str | None, limit: int | None) -> str:
    """Trim a meta description to `limit` chars at a word boundary. No limit or a
    short-enough string passes through unchanged. Guards against a red Astro
    build on a collection whose schema caps the description (exploreorient)."""
    t = (text or "").strip()
    if limit and len(t) > int(limit):
        t = t[:int(limit)].rsplit(" ", 1)[0].rstrip(" ,;:—–-")
    return t


def _push_astro_pr(
    brief: ContentBrief, draft: dict[str, Any], url: str
) -> dict[str, Any]:
    """
    Write the article into an Astro content collection and open a pull request.

    Used by boutimar.com and exploreorient.com — both static Astro builds with
    no CMS able to hold a draft. A pull request IS the draft: it is reviewable,
    diffable, revertible, and nothing reaches the live site without a human.
    For a site generated from files, that is a better review surface than a CMS
    admin.

    MERGING IS NOT DEPLOYING, and this docstring used to imply it was. boutimar
    .com is on Netafraz and exploreorient.com on GoDaddy cPanel; in both cases a
    merge only puts markdown in the repo, and the Astro build still has to be
    made and uploaded. The two events can be days apart. That is precisely why
    tools/merge_watch.py asks the SERVER whether a page is there rather than
    trusting the merge, and why live_url stays None here.

    Needs a token with `contents: write` and `pull_requests: write` on the
    TARGET repository — the default GITHUB_TOKEN is scoped to the repo the
    workflow runs in, which is not the one being written to. Without it the
    file is staged to disk and the adapter says so rather than pretending.
    """
    from pathlib import Path as _Path

    site = brief.site
    repo = config.optional_env(f"ASTRO_REPO_{site.domain.replace('.', '_').upper()}") \
        or config.optional_env("ASTRO_REPO")
    token = config.optional_env("ASTRO_GITHUB_TOKEN")

    # The collection is declared per site, NOT derived from content_type. Astro
    # only has the collections defined in src/content/config.ts, so a brief of
    # type "guide" would write to src/content/guide/ — a directory Astro does
    # not know, which fails the build.
    cms = site.cms.model_dump() if hasattr(site.cms, "model_dump") else dict(site.cms or {})
    collection = str(cms.get("collection") or brief.brief.content_type or "journal").strip("/")
    # Astro derives the URL from collection + filename, so a target path of
    # /journal/persian-gardens must become journal/persian-gardens.md — not
    # journal/journal-persian-gardens.md, which would publish at
    # /journal/journal-persian-gardens/. Drop the leading segment when it is
    # already the collection name.
    segments = [x for x in brief.brief.target_url_path.strip("/").split("/") if x]
    if segments and segments[0] == collection:
        segments = segments[1:]
    slug = "-".join(segments) or "post"
    rel_path = f"{site.cms.content_root.strip('/')}/{collection}/{slug}.md"

    # Where the page will ACTUALLY be, which is not what push_to_cms computed.
    # Astro derives the route from collection + filename, so a brief targeting
    # /hotels/yazd-joybar-boutique-hotel-review publishes at
    # /journal/hotels-yazd-joybar-boutique-hotel-review/ — the brief's path is
    # an SEO intention, not a route.
    #
    # Reporting the brief's path made merge_watch check a URL that 404s, so on
    # 22 Aug two articles that were merged AND live were reported as "merged,
    # not deployed". An adapter that names the wrong URL is worse than one that
    # names none: the pipeline acts on it.
    url = f"{site.base_url}/{collection}/{slug}/"

    # Astro validates every entry against the collection's zod schema and
    # refuses to build on a mismatch, so the frontmatter shape belongs to the
    # site, not to this adapter. boutimar.com's `journal` requires title, date,
    # category and author; the generic title/description/pubDate this used to
    # emit would have failed the build on the first PR.
    fields = {
        "title": draft.get("title") or brief.brief.working_title,
        "date": utc_now().strftime("%Y-%m-%d"),
        "category": (brief.opportunity.primary_keyword or "Travel").strip()[:60],
        # Some collections cap the description (exploreorient's blog is
        # z.string().max(220)); a longer one red-builds the PR, and the
        # empty-field guard can't catch a value that is merely too long. Cap it
        # at the site's declared limit, at a word boundary. A site with no cap
        # (boutimar's journal) is untouched.
        "summary": _cap_meta(draft.get("meta_description"), cms.get("description_max")),
        "language": brief.brief.language,
    }
    template = cms.get("frontmatter") or {}
    if template:
        front = {}
        for key, val in template.items():
            rendered = str(val)
            # `placeholder`, NOT `token`. This loop used to bind `token`, which
            # is the name of the GitHub credential fetched at the top of this
            # function — so rendering the frontmatter silently overwrote the
            # credential with the last key in `fields`, the string "language".
            # Every request then went out as `Authorization: Bearer language`
            # and came back 401, which reads exactly like a bad token and sent
            # three re-pastes, a delete-and-recreate and a live curl test after
            # a credential that was correct the whole time.
            #
            # It only bit sites that define `frontmatter:` in sites.yml, which
            # is why boutimar.com failed and nothing else did.
            for placeholder, repl in fields.items():
                rendered = rendered.replace("{" + placeholder + "}", str(repl))
            front[key] = rendered
        missing = [k for k, v in front.items() if not v]
        if missing:
            # Never open a PR that cannot build. A red build on the target repo
            # is worse than no PR: it blocks every other merge into that site.
            raise AdapterNotConfigured(
                f"{site.domain}: frontmatter field(s) {missing} came out empty for "
                f"collection '{collection}'. Astro will reject the entry — fix the "
                f"mapping in sites.yml rather than pushing an unbuildable file."
            )
    else:
        front = {
            "title": fields["title"],
            "description": fields["summary"],
            "draft": True,      # Astro content collections honour this
            "pubDate": rfc3339(),
            "lang": brief.brief.language,
        }
    body_md = draft.get("body_markdown", "")
    img, img_repo_path = draft.get("_image"), None
    img_cfg = cms.get("images") or {}
    if img and img_cfg.get("dir"):
        import images as _images
        img_repo_path = f"{img_cfg['dir'].rstrip('/')}/{slug}{img['ext']}"
        public = f"{img_cfg.get('url_prefix', '/').rstrip('/')}/{slug}{img['ext']}"
        front[img_cfg.get("field", "image")] = public
        img["public_url"] = f"{site.base_url.rstrip('/')}{public}"   # live once merged
        credit = _images.credit_line(img, brief.brief.language)
        if img_cfg.get("inline"):
            body_md = f"![{img.get('alt') or img['title']}]({public})\n*{credit}*\n\n{body_md}"
        else:
            body_md = f"{body_md}\n\n*{credit}*"
    fm = "\n".join(f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in front.items())
    file_body = f"---\n{fm}\n---\n\n{body_md}"

    if not repo or not token:
        out = _Path(config.optional_env("BUNDLE_DIR", str(config.BASE_DIR / "bundles")))
        out = out / site.domain / slug
        out.mkdir(parents=True, exist_ok=True)
        (out / _Path(rel_path).name).write_text(file_body, encoding="utf-8")
        log.warning("%s — ASTRO_REPO/ASTRO_GITHUB_TOKEN not set; wrote %s instead of a PR",
                    site.domain, out)
        return {
            "status": "draft", "live_url": None, "intended_url": url,
            "record_id": slug, "published_at": None, "scheduled_for": None,
            "staged_path": str(out / _Path(rel_path).name),
            "note": "astro_pr not configured — set ASTRO_REPO and ASTRO_GITHUB_TOKEN "
                    "to open a pull request. File written to bundles/ meanwhile.",
        }

    api = "https://api.github.com"
    hdr = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
           "User-Agent": config.USER_AGENT}
    branch = f"agent2/{slug}"

    try:
        r = requests.get(f"{api}/repos/{repo}", headers=hdr, timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        base = r.json()["default_branch"]

        r = requests.get(f"{api}/repos/{repo}/git/ref/heads/{base}", headers=hdr,
                         timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        sha = r.json()["object"]["sha"]

        # 422 here means the branch already exists — a redelivery of the same
        # brief. That is idempotency working, not an error.
        rb = requests.post(f"{api}/repos/{repo}/git/refs", headers=hdr,
                           json={"ref": f"refs/heads/{branch}", "sha": sha},
                           timeout=config.WEBHOOK_TIMEOUT_S)
        if rb.status_code not in (201, 422):
            rb.raise_for_status()

        import base64 as _b64
        if img_repo_path:
            ri = requests.put(
                f"{api}/repos/{repo}/contents/{img_repo_path}", headers=hdr,
                json={"message": f"Agent 2: photo for {slug} ({img['licence']}, {img['creator']})"[:72],
                      "content": _b64.b64encode(img["bytes"]).decode("ascii"), "branch": branch},
                timeout=config.WEBHOOK_TIMEOUT_S)
            if ri.status_code not in (200, 201, 422):
                ri.raise_for_status()
        r = requests.put(
            f"{api}/repos/{repo}/contents/{rel_path}", headers=hdr,
            json={"message": f"Agent 2: draft \u2014 {front['title']}"[:72],
                  "content": _b64.b64encode(file_body.encode("utf-8")).decode("ascii"),
                  "branch": branch},
            timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()

        rp = requests.post(
            f"{api}/repos/{repo}/pulls", headers=hdr,
            json={"title": f"Agent 2 draft: {front['title']}"[:72],
                  "head": branch, "base": base,
                  "body": (f"Drafted by Agent 2 from the Search Console gap "
                           f"`{brief.opportunity.primary_keyword}`.\n\n"
                           f"Intended path: `{brief.brief.target_url_path}`\n\n"
                           f"`draft: true` in the front matter — merging does not "
                           f"publish it, it only puts the file in the repo.\n\n"
                           f"_Pipeline architecture by {config.ARCHITECTURE_CREDIT}_")},
            timeout=config.WEBHOOK_TIMEOUT_S)
        if rp.status_code == 422:      # a PR for this branch already exists
            log.info("%s — PR already open for %s", site.domain, branch)
            return {"status": "draft", "live_url": None, "intended_url": url,
                    "record_id": slug, "published_at": None, "scheduled_for": None,
                    "note": f"pull request already open for {branch}"}
        rp.raise_for_status()
        pr = rp.json()
        log.info("%s — opened PR #%s: %s", site.domain, pr.get("number"), pr.get("html_url"))
        return {
            "status": "draft", "live_url": None, "intended_url": url,
            "record_id": slug, "published_at": None, "scheduled_for": None,
            "pr_url": pr.get("html_url"), "pr_number": pr.get("number"),
            "note": "pull request opened — review and merge to add the file",
        }
    except requests.RequestException as exc:
        # 401 and 403 look alike and mean opposite things, and guessing wrong
        # sends you to the wrong settings page. GitHub is strict about it:
        #   401 — the credential itself was rejected. The token is malformed,
        #         truncated, expired or revoked. Permissions are irrelevant;
        #         GitHub never got far enough to check them.
        #   403 — the token is valid and lacks a permission, or the resource
        #         owner did not grant it access to this repository.
        #   404 — valid token, but it cannot see this repo at all: usually the
        #         wrong repo name in ASTRO_REPO_*, or the repo was not selected.
        status = getattr(getattr(exc, "response", None), "status_code", None)
        # Shape of the credential, never the credential. A 401 that survives a
        # careful re-paste needs to distinguish "truncated" from "wrong kind of
        # token" from "right token, revoked", and those are indistinguishable
        # from the outside. Length and the PUBLIC prefix settle it and leak
        # nothing: github_pat_ is documented, and a length is not a secret.
        kind = next((p for p in ("github_pat_", "ghp_", "gho_", "ghu_", "ghs_", "ghr_")
                     if token.startswith(p)), "unrecognised-prefix")
        shape = (f"[token shape: {len(token)} chars, {kind}; a complete "
                 f"fine-grained token is ~93 chars and starts github_pat_]")
        # The shortest credential GitHub issues is 40 characters. Below that the
        # value CANNOT be a token, so showing it leaks nothing and is the only
        # thing that ends a loop of re-pasting: three careful re-pastes and a
        # delete-and-recreate all produced the same 8 characters, which means
        # the value never came from the clipboard at all. Naming it identifies
        # where it did come from.
        if 0 < len(token) < 20:
            shape += (f" [value is too short to be any GitHub credential, so it is "
                      f"printed here to identify it: {token!r}]")
        hint = {
            401: (f"the token in ASTRO_GITHUB_TOKEN was REJECTED — it is malformed, "
                  f"truncated, expired or revoked. This is not a permissions problem; "
                  f"re-create the token and paste the whole value. {shape}"),
            403: (f"the token is valid but lacks a permission on {repo}. It needs "
                  f"Contents: Read and write, and Pull requests: Read and write."),
            404: (f"the token cannot see {repo} at all — check the repository name in "
                  f"ASTRO_REPO_{site.domain.replace('.', '_').upper()} and that the "
                  f"token selected this repository."),
        }.get(status, "")
        detail = config.redact(str(exc))[:200]
        log.error("%s — astro_pr failed: %s%s", site.domain, detail,
                  f" — {hint}" if hint else "")
        return {"status": "draft", "live_url": None, "intended_url": url,
                "record_id": None, "published_at": None, "scheduled_for": None,
                "note": f"astro_pr error: {detail}" + (f" — {hint}" if hint else "")}


def _markdown_to_daryanameh_blocks(md: str) -> list[dict[str, Any]]:
    """
    Markdown → دریانامه's block array.

    boutimar.ir does not store articles as files. `article.html` is a shell that
    renders `data/articles.json` via `?a=<slug>`, and `body` there is a list of
    typed blocks, not prose. The file documents the four it accepts:

        {"h": "…"}      a subheading
        {"p": "…"}      a paragraph
        {"list": […]}   a bullet list
        {"note": "…"}   a highlighted caution

    Anything not recognised becomes a paragraph rather than being dropped: a
    silently missing paragraph is worse than a mis-typed one, because the
    article still reads and nobody notices the hole.
    """
    blocks: list[dict[str, Any]] = []
    bullets: list[str] = []

    def flush() -> None:
        if bullets:
            blocks.append({"list": bullets.copy()})
            bullets.clear()

    for raw in (md or "").split("\n\n"):
        chunk = raw.strip()
        if not chunk:
            continue
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        # A bullet run may sit inside one chunk or span several, so bullets are
        # accumulated across chunks and flushed when something else arrives.
        if lines and all(ln.startswith(("- ", "* ")) for ln in lines):
            bullets.extend(ln[2:].strip() for ln in lines)
            continue
        flush()
        if chunk.startswith("#"):
            blocks.append({"h": chunk.lstrip("#").strip()})
        elif chunk.startswith(">"):
            # A blockquote is the closest markdown has to "caution", and the
            # writer prompt uses it for exactly that.
            blocks.append({"note": " ".join(ln.lstrip("> ").strip() for ln in lines)})
        else:
            blocks.append({"p": " ".join(lines)})
    flush()
    return blocks


def _push_boutimar_ir_article(
    site: SiteBlock, brief: ContentBrief, draft: dict[str, Any], url: str
) -> dict[str, Any]:
    """
    Add one article to دریانامه and open a pull request on boutimarfarsi.

    Every other adapter writes a FILE. This one edits a shared JSON array, and
    that difference drives the implementation: the file has to be read, parsed,
    appended to and written back with its blob sha, rather than simply created.

    Two consequences worth knowing rather than discovering:

      * Two articles in one run branch from the same main, so both PRs touch
        the same array and the second to merge will conflict. GitHub shows it
        plainly and a human resolves it; that is preferable to one PR carrying
        several articles, where rejecting one means rejecting all.
      * `image` is emitted EMPTY. The store requires "a real file under img/"
        and the pipeline has none, so the reviewer fills one field before
        merging. Unlike exploreorient this does not block the PR, because an
        empty string in a data file renders a card without a picture — it does
        not redden a build and block every other merge into the repo.
    """
    # site.cms is a pydantic model, not a dict — `.get` raised AttributeError, so
    # this adapter would have crashed on its first real draft. It never had one:
    # every boutimar.ir brief was degraded and skipped upstream (fixed 25 Sep).
    cms = _cms_dict(site)
    repo = str(cms.get("repo") or "").strip()
    path = str(cms.get("articles_path") or "data/articles.json").strip("/")
    token = config.optional_env("ASTRO_GITHUB_TOKEN")
    if not repo or not token:
        return _write_static_bundle(site, brief, draft, url)

    # kind drives the filter chips on the index and is an enum, not free text.
    # An unrecognised value would render a chip nobody can filter by.
    kind = {"guide": "راهنما", "news": "خبر", "story": "روایت",
            "narrative": "روایت"}.get(
        str(getattr(brief.brief, "content_type", "") or "").lower(), "راهنما")

    slug = brief.brief.target_url_path.strip("/").split("/")[-1] or "article"
    # Where the article will ACTUALLY live once _articles.py has run, which is
    # not what push_to_cms computed from target_url_path. Since 18 Aug every
    # دریانامه piece is a real file at daryanameh/<slug>.html; article.html?a=
    # is retired and redirects. Reporting the generic path here would hand the
    # merge watcher a URL that 404s and make every merged article look
    # undeployed.
    url = f"{site.base_url}/daryanameh/{slug}.html"
    body = _markdown_to_daryanameh_blocks(draft.get("body_markdown", ""))
    words = len(str(draft.get("body_markdown", "")).split())
    article = {
        "slug": slug,
        "date": utc_now().strftime("%Y-%m"),      # YYYY-MM, per _howToAdd
        "kind": kind,
        "title": draft.get("title") or brief.brief.working_title,
        "dek": (draft.get("meta_description") or "").strip(),
        "image": "",                              # set below when a photo was sourced
        "read": max(1, round(words / 200)),
        "body": body,
        # Deliberately empty. _howToAdd wants cruise ids from the feed or real
        # destination filenames; guessing either produces a card that links
        # nowhere, which is worse than a card with no links.
        "related": [],
    }

    img = draft.get("_image")
    img_cfg = (cms.get("images") if isinstance(cms, dict) else None) or {}
    img_repo_path = None
    if img and img_cfg.get("dir"):
        import images as _images
        img_repo_path = f"{img_cfg['dir'].rstrip('/')}/{slug}{img['ext']}"
        article["image"] = img_repo_path            # boutimar.ir paths are relative: img/…
        img["public_url"] = f"{site.base_url.rstrip('/')}/{img_repo_path}"
        article["body"] = list(article["body"]) + [{"p": _images.credit_line(img, "fa")}]

    api = "https://api.github.com"
    hdr = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
           "User-Agent": config.USER_AGENT}
    branch = f"agent2/{slug}"
    try:
        r = requests.get(f"{api}/repos/{repo}", headers=hdr, timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        base = r.json()["default_branch"]

        r = requests.get(f"{api}/repos/{repo}/git/ref/heads/{base}", headers=hdr,
                         timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        sha = r.json()["object"]["sha"]

        rb = requests.post(f"{api}/repos/{repo}/git/refs", headers=hdr,
                           json={"ref": f"refs/heads/{branch}", "sha": sha},
                           timeout=config.WEBHOOK_TIMEOUT_S)
        if rb.status_code not in (201, 422):     # 422 = branch exists, a redelivery
            rb.raise_for_status()

        import base64 as _b64
        if img_repo_path:
            ri = requests.put(
                f"{api}/repos/{repo}/contents/{img_repo_path}", headers=hdr,
                json={"message": f"photo for {slug} ({img['licence']}, {img['creator']})"[:72],
                      "content": _b64.b64encode(img["bytes"]).decode("ascii"), "branch": branch},
                timeout=config.WEBHOOK_TIMEOUT_S)
            if ri.status_code not in (200, 201, 422):
                ri.raise_for_status()
        rf = requests.get(f"{api}/repos/{repo}/contents/{path}", headers=hdr,
                          params={"ref": branch}, timeout=config.WEBHOOK_TIMEOUT_S)
        rf.raise_for_status()
        blob = rf.json()
        store = json.loads(_b64.b64decode(blob["content"]).decode("utf-8"))
        existing = store.get("articles", [])
        # Idempotent on slug: a redelivery must update its own entry, never
        # append a second one that the index would render twice.
        existing = [a for a in existing if a.get("slug") != slug]
        store["articles"] = existing + [article]

        r = requests.put(
            f"{api}/repos/{repo}/contents/{path}", headers=hdr,
            json={"message": f"دریانامه: {article['title']}"[:72],
                  "content": _b64.b64encode(
                      json.dumps(store, ensure_ascii=False, indent=2).encode("utf-8")
                  ).decode("ascii"),
                  "sha": blob["sha"], "branch": branch},
            timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()

        rp = requests.post(
            f"{api}/repos/{repo}/pulls", headers=hdr,
            json={"title": f"دریانامه draft: {article['title']}"[:72],
                  "head": branch, "base": base,
                  "body": (f"Drafted by Agent 2 from the Search Console gap "
                           f"`{brief.opportunity.primary_keyword}`.\n\n"
                           f"Adds one object to `{path}`.\n\n"
                           f"**Run `python3 _articles.py && python3 _sitemap.py` "
                           f"before merging**, and commit what they write. The "
                           f"article needs a real page at `daryanameh/{slug}.html`; "
                           f"`article.html?a={slug}` is retired and now redirects "
                           f"there. All four earlier pieces went 90 days without a "
                           f"single impression because they only ever existed at "
                           f"the `?a=` shell, which canonicalises every article to "
                           f"one URL and ships no body in the HTML. CI fails this "
                           f"PR until the page and the sitemap are regenerated.\n\n"
                           f"**Before merging, set `image`** to a real file under "
                           f"`img/`. It is left empty on purpose: the pipeline has no "
                           f"photograph for a page it has just written, and choosing "
                           f"one would assert a credit nobody checked.\n\n"
                           f"`related` is empty for the same reason — it takes cruise "
                           f"ids from the feed or real destination filenames.\n\n"
                           f"_Pipeline architecture by {config.ARCHITECTURE_CREDIT}_")},
            timeout=config.WEBHOOK_TIMEOUT_S)
        if rp.status_code == 422:
            return {"status": "draft", "live_url": None, "intended_url": url,
                    "record_id": slug, "published_at": None, "scheduled_for": None,
                    "note": f"pull request already open for {branch}"}
        rp.raise_for_status()
        pr = rp.json()
        log.info("%s — opened PR #%s: %s", site.domain, pr.get("number"), pr.get("html_url"))
        return {
            "status": "draft", "live_url": None, "intended_url": url,
            "record_id": slug, "published_at": None, "scheduled_for": None,
            "pr_url": pr.get("html_url"), "pr_number": pr.get("number"),
            "note": "pull request opened — set `image` before merging",
        }
    except requests.RequestException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        hint = {
            401: "ASTRO_GITHUB_TOKEN was rejected — malformed, expired or revoked.",
            403: f"the token lacks Contents/Pull-requests write on {repo}.",
            404: (f"the token cannot see {repo}. It is scoped per repository, and "
                  f"boutimarfarsi is a THIRD repo — adding boutimar and exploreorient "
                  f"did not include it."),
        }.get(status, "")
        detail = config.redact(str(exc))[:200]
        log.error("%s — daryanameh push failed: %s%s", site.domain, detail,
                  f" — {hint}" if hint else "")
        return {"status": "draft", "live_url": None, "intended_url": url,
                "record_id": None, "published_at": None, "scheduled_for": None,
                "note": f"daryanameh error: {detail}" + (f" — {hint}" if hint else "")}


def _cms_dict(site: SiteBlock) -> dict[str, Any]:
    """The site's cms block as a plain dict, extra sites.yml keys included."""
    return site.cms.model_dump() if hasattr(site.cms, "model_dump") else dict(site.cms or {})


BASE44_API = "https://app.base44.com/api"


def _serves_image(url: str) -> bool:
    try:
        r = requests.get(url, timeout=20, stream=True, headers={"User-Agent": config.USER_AGENT})
        ok = r.status_code == 200 and r.headers.get("content-type", "").startswith("image/")
        r.close()
        return ok
    except requests.RequestException:
        return False


def base44_public_image_url(upload: dict, app_id: str) -> str | None:
    """A URL that really serves the uploaded image, or None.

    Never trust the returned host blindly: the docs' example storage.base44.com
    does not resolve (NXDOMAIN, 3 Oct 2026), so writing it would give every
    article a broken hero. Try the returned url, then the supabase public object
    path that cruisebaz's own assets are served from, built from file_uri
    ("mp/public/<app_id>/<file>")."""
    cands = [upload.get("url") or ""]
    fname = str(upload.get("file_uri") or upload.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
    if fname:
        cands.append(f"https://qtrypzzcjebvfcihiynt.supabase.co/storage/v1/object/public/base44-prod/public/{app_id}/{fname}")
    for u in cands:
        if u.startswith("https://") and _serves_image(u):
            return u
    log.warning("base44 upload returned no servable image URL (tried %s) — article goes without a photo",
                ", ".join(c[:70] for c in cands if c))
    return None


def base44_entity_url(app_id: str, entity: str) -> str:
    """Collection URL for an entity's records: POST here creates, {url}/{id} updates."""
    return f"{BASE44_API}/apps/{app_id}/entities/{entity}"


def _push_base44_entity(brief: ContentBrief, draft: dict[str, Any], url: str) -> dict[str, Any]:
    """
    Create the article as a DRAFT record in the site's base44 app.

    Contract (the owning site session builds the entity and the page that renders it):
      entity  `Article` (sites.yml cms.entity overrides), fields
        slug (== target_url_path, the upsert key), title, meta_description,
        body_markdown, faq [{q, a}], language, status ("draft" | "published"),
        source ("albaloo"), generated_at, valid_until
      RLS: public read only where status == "published".
    Auth: BASE44_ACCESS_TOKEN — a workspace personal access token, sent as
    Bearer (base44 stops accepting account API keys after 15 Oct 2026).

    Always writes status "draft", whatever publish_mode says — same reason as
    _push_wordpress: an unattended run must not put a page live on a commercial
    site. A record that already exists and is PUBLISHED is never overwritten; a
    draft is updated in place (redelivery-safe). Unconfigured or failed, it
    stages to disk and reports no live_url — an adapter never reports a URL it
    did not create.
    """
    site = brief.site
    cms = _cms_dict(site)
    app_id = str(cms.get("app_id") or "").strip()
    entity = str(cms.get("entity") or "Article").strip()
    token = config.optional_env("BASE44_ACCESS_TOKEN")
    if not app_id or not token:
        res = _write_static_bundle(site, brief, draft, url)
        res["note"] = ("base44 not configured (cms.app_id + BASE44_ACCESS_TOKEN) — "
                       f"draft staged at {res.get('staged_path')}, NOT published")
        return res

    slug = brief.brief.target_url_path
    record = {
        "slug": slug,
        "title": draft.get("title", brief.brief.working_title),
        "meta_description": draft.get("meta_description", ""),
        "body_markdown": draft.get("body_markdown", ""),
        "faq": draft.get("faq", []),
        "language": brief.brief.language,
        "status": "draft",
        "source": "albaloo",
        "generated_at": rfc3339(utc_now()),
    }
    if draft.get("valid_until"):
        record["valid_until"] = draft["valid_until"]
    # Photo: re-hosted in the app's OWN storage (POST /api/files/apps/{app}/upload),
    # never a Wikimedia URL — visitors in Iran often cannot reach upload.wikimedia.org.
    # Only when the site opts in (cms.images.base44_upload) — the entity must
    # carry image_url / image_credit / image_source first.
    img = draft.get("_image")
    if img and (cms.get("images") or {}).get("base44_upload"):
        try:
            import images as _images
            up = requests.post(f"{BASE44_API}/files/apps/{app_id}/upload",
                               headers={"Authorization": f"Bearer {token}", "User-Agent": config.USER_AGENT},
                               files={"file": (f"{slug.strip('/').replace('/', '-') or 'article'}{img['ext']}",
                                               img["bytes"], "image/jpeg" if img["ext"] == ".jpg" else "image/png")},
                               data={"visibility": "public"}, timeout=config.WEBHOOK_TIMEOUT_S)
            up.raise_for_status()
            hosted = base44_public_image_url((up.json() or {}), app_id)
            if hosted:
                record["image_url"] = hosted
                img["public_url"] = hosted
                record["image_credit"] = _images.credit_line(img, brief.brief.language, linked=True)
                record["image_source"] = img["source_page"]
        except requests.RequestException as exc:
            log.warning("%s — photo upload to base44 failed, article goes without: %s",
                        site.domain, config.redact(str(exc))[:120])
    # Apps API paths (docs.base44.com/api-reference): list = GET …/entities/{E}/v2/list,
    # create = POST …/entities/{E}, update = PUT …/entities/{E}/{id}. There is no
    # "/records" segment — the first version used one and every write 404'd as
    # "no entity", which read like a missing table rather than a wrong URL (2 Oct 2026).
    base = base44_entity_url(app_id, entity)
    hdr = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
           "User-Agent": config.USER_AGENT}
    try:
        r = requests.get(f"{base}/v2/list", headers=hdr,
                         params={"q": json.dumps({"slug": slug}), "limit": 1},
                         timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        found = r.json()
        found = found if isinstance(found, list) else (found.get("records") or found.get("items") or [])
        if found:
            existing = found[0]
            rid = existing.get("id") or existing.get("_id")
            if str(existing.get("status", "")).lower() == "published":
                return {"status": "draft", "live_url": None, "intended_url": url,
                        "record_id": rid, "published_at": None, "scheduled_for": None,
                        "note": f"base44 {entity} {rid} is already PUBLISHED at {slug} — "
                                "not overwritten; review the new draft by hand"}
            r = requests.put(f"{base}/{rid}", headers=hdr, json=record,
                             timeout=config.WEBHOOK_TIMEOUT_S)
            r.raise_for_status()
            note = f"base44 draft {entity} {rid} updated — publish it in base44"
        else:
            r = requests.post(base, headers=hdr, json=record, timeout=config.WEBHOOK_TIMEOUT_S)
            r.raise_for_status()
            body = r.json() if r.content else {}
            rid = body.get("id") or body.get("_id")
            note = f"base44 draft {entity} {rid} created — publish it in base44"
        log.info("%s — %s", site.domain, note)
        return {"status": "draft", "live_url": None, "intended_url": url,
                "record_id": rid, "published_at": None, "scheduled_for": None, "note": note}
    except requests.RequestException as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        hint = {401: "BASE44_ACCESS_TOKEN rejected — expired/revoked, or an old account API key.",
                403: "the token's user cannot write this entity (RLS / not an app editor).",
                404: (f"no entity {entity!r} in app {app_id} (or the token cannot see this app) — "
                      "check the entity exists and the token's app scope.")
                }.get(code, "")
        detail = config.redact(str(exc))[:160]
        log.error("%s — base44 write failed: %s%s; staging instead", site.domain, detail,
                  f" — {hint}" if hint else "")
        res = _write_static_bundle(site, brief, draft, url)
        res["note"] = f"base44 error: {detail}" + (f" — {hint}" if hint else "") + \
                      f"; draft staged at {res.get('staged_path')}"
        return res


def _bundle_record_id(brief: ContentBrief) -> str:
    return brief.brief.target_url_path.strip("/").replace("/", "-") or "page"


def _bundle_manifest(site: SiteBlock, brief: ContentBrief, draft: dict[str, Any]) -> dict[str, Any]:
    """The manifest a static-bundle consumer reads. Shared by the disk stager
    (_write_static_bundle) and the PR adapter (_push_bundle_pr) so the two can
    never drift on shape. `target_url_path` is the one field a consumer keys on —
    it becomes the canonical URL, the OG url, the sitemap entry and the on-disk
    directory, so it must round-trip byte-for-byte."""
    return {
        "architecture_credit": config.ARCHITECTURE_CREDIT,
        "domain": site.domain,
        "target_url_path": brief.brief.target_url_path,
        "language": brief.brief.language,
        "title": draft.get("title", brief.brief.working_title),
        "meta_description": draft.get("meta_description", ""),
        "schema_org": brief.brief.schema_org,
        "faq": draft.get("faq", []),
        # Optional: ISO YYYY-MM-DD the piece stops being worth showing (a seasonal
        # guide's window). Omitted for the evergreen majority — a renderer treats
        # an absent value as no expiry.
        "valid_until": (draft.get("valid_until") or "").strip() or None,
        "generated_at": rfc3339(),
        "deploy_note": (
            "Upload index.md through the site's own build, then add "
            f"{brief.brief.target_url_path} to sitemap.xml. Verify the live "
            "file against this bundle before marking the deploy done."
        ),
    }


def _write_static_bundle(
    site: SiteBlock, brief: ContentBrief, draft: dict[str, Any], url: str
) -> dict[str, Any]:
    """Deploy bundle for a hand-built static site: markdown + a manifest."""
    from pathlib import Path

    record_id = _bundle_record_id(brief)
    out = Path(config.optional_env("BUNDLE_DIR", str(config.BASE_DIR / "bundles")))
    out = out / site.domain / record_id
    out.mkdir(parents=True, exist_ok=True)

    (out / "index.md").write_text(draft.get("body_markdown", ""), encoding="utf-8")
    (out / "manifest.json").write_text(
        json.dumps(_bundle_manifest(site, brief, draft), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    log.info("%s — static bundle written to %s", site.domain, out)
    return {
        "status": "draft",
        # NOT `url`. A bundle on the runner's disk is not a live page, and this
        # function's own contract says an adapter must never report a URL it did
        # not create. Returning one meant anything trusting live_url — Agent 3
        # broadcasts from it — would have pointed the world at a 404.
        "live_url": None,
        "intended_url": url,
        "record_id": record_id,
        "published_at": None,
        "scheduled_for": None,
        # Reported so the summary can say where the words went. Without this the
        # "Where the drafts went" section calls a correctly-staged bundle
        # "went nowhere", which is the opposite of the truth.
        "staged_path": str(out),
        "note": f"deploy bundle at {out} — not live until it is deployed",
    }


def _push_bundle_pr(brief: ContentBrief, draft: dict[str, Any], url: str) -> dict[str, Any]:
    """Open a PR adding the two-file bundle (index.md + manifest.json) under
    content/blog/<record_id>/ — the input a repo-backed static site's build ingests
    (cruise24.ir's tools/build.py). Same PR mechanics as astro_pr, but the
    deliverable is the bundle rather than an Astro entry, and it writes TWO files to
    the branch. Repo/token unset degrades to staging on disk, never to a false
    live_url. The site's build reads target_url_path from the manifest, so the
    directory name is free — only target_url_path must round-trip exactly."""
    site = brief.site
    repo = config.optional_env(f"ASTRO_REPO_{site.domain.replace('.', '_').upper()}") \
        or config.optional_env("ASTRO_REPO")
    token = config.optional_env("ASTRO_GITHUB_TOKEN")
    record_id = _bundle_record_id(brief)
    subdir = f"content/blog/{record_id}"
    title = draft.get("title", brief.brief.working_title)

    manifest = _bundle_manifest(site, brief, draft)
    img = draft.get("_image")
    files: dict[str, Any] = {f"{subdir}/index.md": draft.get("body_markdown", "")}
    if img:
        # cruise24.ir's c2c765d contract: content/blog/<dir>/hero.<ext> + manifest.hero_image.
        # Its build re-checks licence, credit, size and source_page and drops the photo
        # (never the post) if any fails.
        import images as _images
        files[f"{subdir}/hero{img['ext']}"] = img["bytes"]
        manifest["hero_image"] = {
            "src": f"hero{img['ext']}", "credit": img["creator"], "licence": img["licence"],
            "source_page": img["source_page"],
            "alt": img.get("alt") or _images.clean(img["title"], 160)}
    files[f"{subdir}/manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2)

    if not repo or not token:
        # Not configured yet — stage the same bundle to disk so nothing is lost.
        return _write_static_bundle(site, brief, draft, url)

    api = "https://api.github.com"
    hdr = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
           "User-Agent": config.USER_AGENT}
    branch = f"agent2/{record_id}"
    import base64 as _b64
    try:
        r = requests.get(f"{api}/repos/{repo}", headers=hdr, timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        base = r.json()["default_branch"]
        r = requests.get(f"{api}/repos/{repo}/git/ref/heads/{base}", headers=hdr,
                         timeout=config.WEBHOOK_TIMEOUT_S)
        r.raise_for_status()
        sha = r.json()["object"]["sha"]
        rb = requests.post(f"{api}/repos/{repo}/git/refs", headers=hdr,
                           json={"ref": f"refs/heads/{branch}", "sha": sha},
                           timeout=config.WEBHOOK_TIMEOUT_S)
        if rb.status_code not in (201, 422):   # 422 = branch exists (redelivery)
            rb.raise_for_status()
        # PUT each file. On a redelivery the file already exists, and the contents
        # API needs its blob sha to update — fetch it and retry rather than 422.
        for path, content in files.items():
            payload = {"message": f"Agent 2: draft — {title}"[:72],
                       "content": _b64.b64encode(content if isinstance(content, bytes)
                                                 else content.encode("utf-8")).decode("ascii"),
                       "branch": branch}
            rp = requests.put(f"{api}/repos/{repo}/contents/{path}", headers=hdr,
                              json=payload, timeout=config.WEBHOOK_TIMEOUT_S)
            if rp.status_code == 422:
                ex = requests.get(f"{api}/repos/{repo}/contents/{path}",
                                  headers=hdr, params={"ref": branch},
                                  timeout=config.WEBHOOK_TIMEOUT_S)
                if ex.ok:
                    payload["sha"] = ex.json().get("sha")
                    rp = requests.put(f"{api}/repos/{repo}/contents/{path}", headers=hdr,
                                      json=payload, timeout=config.WEBHOOK_TIMEOUT_S)
            rp.raise_for_status()
        rpr = requests.post(
            f"{api}/repos/{repo}/pulls", headers=hdr,
            json={"title": f"Agent 2 draft: {title}"[:72], "head": branch, "base": base,
                  "body": (f"Drafted by Agent 2 from `{brief.opportunity.primary_keyword}`.\n\n"
                           f"Bundle at `{subdir}/` (index.md + manifest.json). The site's build "
                           f"renders it to `{brief.brief.target_url_path}`. Merging adds the files; "
                           f"the build+deploy publishes them.\n\n"
                           f"_Pipeline architecture by {config.ARCHITECTURE_CREDIT}_")},
            timeout=config.WEBHOOK_TIMEOUT_S)
        if rpr.status_code == 422:      # PR already open for this branch
            log.info("%s — PR already open for %s", site.domain, branch)
            return {"status": "draft", "live_url": None, "intended_url": url,
                    "record_id": record_id, "published_at": None, "scheduled_for": None,
                    "note": f"pull request already open for {branch}"}
        rpr.raise_for_status()
        pr = rpr.json()
        log.info("%s — opened bundle PR #%s: %s", site.domain, pr.get("number"), pr.get("html_url"))
        return {"status": "draft", "live_url": None, "intended_url": url,
                "record_id": record_id, "published_at": None, "scheduled_for": None,
                "pr_url": pr.get("html_url"), "pr_number": pr.get("number"),
                "note": "bundle pull request opened — review and merge to add the files"}
    except requests.RequestException as exc:
        log.error("%s — bundle PR failed (%s); staging to disk instead", site.domain, exc)
        return _write_static_bundle(site, brief, draft, url)


def _url_exists(url: str) -> bool:
    try:
        resp = requests.head(
            url, timeout=10, allow_redirects=True, headers={"User-Agent": config.USER_AGENT}
        )
        return resp.status_code < 400
    except requests.RequestException:
        return False   # unreachable ≠ existing


# ══════════════════════════════════════════════════════════════════════════════
# 6. The job
# ══════════════════════════════════════════════════════════════════════════════


def run_writing_job(brief: ContentBrief, raw_payload: dict[str, Any]) -> None:
    """
    Runs in FastAPI's background worker thread. Every exit path updates the job
    registry — a job that vanishes silently is worse than one that fails loudly.
    """
    idem = brief.envelope.idempotency_key
    JOBS.update(idem, status="drafting")

    try:
        # Resolved once and reused: the same snapshot must feed the prompt and
        # the compliance context, or the gate would judge against different data
        # than the model saw.
        data = _resolve_data_dependencies(brief)
        draft, gen_meta = _generate_draft(brief, data)

        # The compliance gate on the OUTPUT. The prompt already carried these
        # rules; this is the half that is enforcement rather than instruction.
        surface = "\n".join(
            filter(
                None,
                [
                    draft.get("title", ""),
                    draft.get("meta_description", ""),
                    draft.get("body_markdown", ""),
                    " ".join(draft.get("key_points", [])),
                    " ".join(draft.get("quotable_lines", [])),
                    " ".join(f"{f.get('q','')} {f.get('a','')}" for f in draft.get("faq", [])),
                ],
            )
        )
        ctx = {
            "priced_facts": data["has_priced_facts"],
            "price_asof": data["fetched_at"] if data["has_priced_facts"] else None,
            "itinerary_ports": brief.brief.must_include,
        }
        warnings = compliance.enforce(surface, brief.compliance.profile, context=ctx)
        if warnings:
            log.warning(
                "%s — %d non-blocking compliance flag(s)", brief.site.domain, len(warnings)
            )

        JOBS.update(idem, status="publishing")
        result = push_to_cms(brief, draft)
        JOBS.update(idem, status="published", live_url=result["live_url"])

        event = build_publishing_event(brief, raw_payload, draft, result, gen_meta, warnings, data)

        if brief.routing.dry_run:
            log.info("[dry-run] would POST publishing.event for %s", result["live_url"])
            return

        callback = brief.routing.callback_url or config.optional_env("AGENT3_WEBHOOK_URL")
        if not callback:
            log.warning("no callback_url and no AGENT3_WEBHOOK_URL — event not forwarded")
            return

        # Decided HERE, beside the callback check, rather than by raising inside
        # the delivery call. A missing signing secret is a configuration state,
        # not an exception: reaching _deliver and exploding on a credential is
        # how you get a stack trace where a one-line reason belongs.
        #
        # Never deliver unsigned as a fallback. The signature is the only thing
        # telling the receiver this envelope came from us.
        secret = config.optional_env("WEBHOOK_SIGNING_SECRET")
        if not secret:
            log.error(
                "callback is configured but WEBHOOK_SIGNING_SECRET is not — refusing "
                "to forward unsigned. Check the SPELLING of the stored secret: the "
                "repository holds one named WEBHOOK_SINGING_SECRET, which no code "
                "reads."
            )
            return

        ok, reason = _deliver(callback, event, secret)
        if ok:
            log.info("forwarded publishing.event → agent3 for %s", result["live_url"])
        else:
            JOBS.update(idem, error=f"forward failed: {reason}")
            log.error("forward to agent3 failed: %s", reason)

    except compliance.ComplianceError as exc:
        blocked = [v.as_dict() for v in exc.violations if v.severity == compliance.BLOCK]
        JOBS.update(idem, status="blocked", error=str(exc))
        log.error(
            "%s — draft BLOCKED by the compliance gate: %s",
            brief.site.domain, json.dumps(blocked, ensure_ascii=False)[:500],
        )
        JOBS.release(idem)   # a corrected brief must be able to come back through
    except Exception as exc:
        JOBS.update(idem, status="failed", error=str(exc))
        log.exception("%s — writing job failed: %s", brief.site.domain, exc)
        JOBS.release(idem)


def _event_hero(draft: dict[str, Any], language: str) -> dict[str, Any] | None:
    """The article photo for the publishing event: public URL + its real credit."""
    img = draft.get("_image") or {}
    if not img.get("public_url"):
        return None
    import images as _images
    return {"url": img["public_url"], "alt": img.get("alt") or _images.clean(img.get("title", ""), 160),
            "credit": _images.credit_line(img, language, linked=True),
            "license": img.get("licence"), "source_page": img.get("source_page")}


def build_publishing_event(
    brief: ContentBrief,
    raw_payload: dict[str, Any],
    draft: dict[str, Any],
    result: dict[str, Any],
    gen_meta: dict[str, Any],
    warnings: list[compliance.Violation],
    data: dict[str, Any],
) -> dict[str, Any]:
    """publishing.event.v1 — ARCHITECTURE.md §4.2."""
    known = {"schema_version", "envelope", "site", "opportunity", "brief", "compliance", "routing"}
    passthrough = {k: v for k, v in raw_payload.items() if k not in known}

    body = draft.get("body_markdown", "")
    word_count = len(body.split())
    audience = "b2b" if brief.site.market in {"DACH", "INT"} else "d2c"

    price_field = data["fields"].get("price_from", {})
    has_offer = price_field.get("status") == "available"

    return {
        "schema_version": config.SCHEMA_VERSION,
        "envelope": build_envelope(
            message_type="publishing.event",
            emitted_by=AGENT_ID,
            target=TARGET_ID,
            correlation_id=brief.envelope.correlation_id,
            idem_key=brief.envelope.idempotency_key,
            causation_id=brief.envelope.message_id,
        ),
        "source_brief": {
            "message_id": brief.envelope.message_id,
            "correlation_id": brief.envelope.correlation_id,
            "primary_keyword": brief.opportunity.primary_keyword,
            "gap_type": brief.opportunity.gap_type,
            "passthrough": passthrough,
        },
        "publication": {
            "status": result["status"],
            "live_url": result["live_url"],
            "canonical_url": result["live_url"],
            "cms": {
                "type": brief.site.cms.type,
                "adapter": brief.site.cms.adapter,
                "record_id": result.get("record_id"),
            },
            "published_at": result.get("published_at"),
            "scheduled_for": result.get("scheduled_for"),
            "language": brief.brief.language,
            "word_count": word_count,
            "reading_time_min": max(1, round(word_count / 220)),
            # The article's photo, where the adapter placed it at a known public
            # address, with its real credit (images.py). None when there is no photo
            # or no confirmed address (cruise24.ir's built path is not asserted).
            "hero_image": _event_hero(draft, brief.brief.language),
            "indexation": {
                "sitemap_updated": False,
                "robots": "index,follow",
                "submitted_to_gsc": False,
            },
        },
        "content_summary": {
            "title": draft.get("title", brief.brief.working_title),
            "meta_description": draft.get("meta_description", ""),
            "key_points": draft.get("key_points", []),
            "primary_keyword": brief.opportunity.primary_keyword,
            "audience": audience,
            "offer": {
                "has_offer": has_offer,
                "price_source": price_field.get("source"),
                "price_asof": price_field.get("asof"),
            },
            "quotable_lines": draft.get("quotable_lines", []),
            # Carried through to the Broadcaster's past-event guard. "" for the
            # evergreen majority; a YYYY-MM-DD for a dated event.
            "valid_until": (draft.get("valid_until") or "").strip() or None,
        },
        "distribution_hints": {
            "channels": [],   # Agent 3 resolves these from sites.yml
            "b2b_angle": None,
            "d2c_angle": None,
            "cta_url": result["live_url"],
            "utm": {
                "source": "{channel}",
                "medium": "social",
                "campaign": brief.brief.target_url_path.strip("/").replace("/", "-"),
            },
            "hashtags_allowed": True,
            "embargo_until": None,
            # Instagram cannot post without media (scheduler.media_ok): 3 posts sat
            # "blocked, no image" while their articles had photos (7 Oct).
            "assets": ([{"type": "image", **_event_hero(draft, brief.brief.language)}]
                       if _event_hero(draft, brief.brief.language) else []),
        },
        "compliance": {
            "profile": brief.compliance.profile,
            **compliance.summarise(warnings, brief.compliance.profile),
            "reviewed_by": AGENT_ID,
            "human_review_required": result["status"] == "draft",
        },
        "generation": gen_meta,
    }


def _deliver(url: str, payload: dict[str, Any], secret: str) -> tuple[bool, str]:
    """Same retry contract as Agent 1's deliver(); kept local so Agent 2 has no
    dependency on the Google client libraries."""
    message_id = payload["envelope"]["message_id"]
    reason = "not attempted"

    for attempt in range(1, config.WEBHOOK_MAX_ATTEMPTS + 1):
        # Re-serialise per attempt — envelope.attempt is inside the signed body.
        payload["envelope"]["attempt"] = attempt
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            resp = requests.post(
                url,
                data=body,
                headers=config.signed_headers(secret, body, message_id),
                timeout=config.WEBHOOK_TIMEOUT_S,
            )
        except requests.RequestException as exc:
            reason = f"transport error: {exc}"
        else:
            if 200 <= resp.status_code < 300:
                return True, str(resp.status_code)
            reason = f"HTTP {resp.status_code}: {resp.text[:300]}"
            if resp.status_code not in (408, 429) and resp.status_code < 500:
                return False, reason

        if attempt == config.WEBHOOK_MAX_ATTEMPTS:
            return False, reason
        time.sleep((2 ** (attempt - 1)) + random.uniform(0, 0.5))

    return False, "exhausted"


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "agent2_writer_listener:app",
        host=config.optional_env("AGENT2_HOST", "0.0.0.0"),
        port=int(config.optional_env("AGENT2_PORT", "8080")),
        reload=False,
        workers=1,   # see JobRegistry — >1 worker requires a shared store
    )
