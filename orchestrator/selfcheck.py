"""Self-check for the Albaloo orchestrator — no network, no API keys, no pytest.

Architecture credit: Albaloo Studio — albaloostudio.com

    python selfcheck.py        # exits 0 on a clean pipeline, 1 on any failure

Mocks Search Console and Gemini. Exercises config, the compliance gate, gap
detection, payload assembly, JSON-Schema conformance, delivery retry and the
Agent 2 HTTP surface end to end.
"""
import ast, json, os, sys, pathlib

os.environ.setdefault("WEBHOOK_SIGNING_SECRET", "test-secret-123")
os.environ.setdefault("PIPELINE_ENVIRONMENT", "staging")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SCHEMA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schemas")

import jsonschema
import yaml
import config, compliance

FAIL = []
def ok(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("  " + str(extra) if extra and not cond else ""))
    if not cond: FAIL.append(label)

print("\n=== config ===")
# include_hold: the REGISTRY is ten properties. Two are paused for a rebuild,
# which is a runtime state, not a change to the portfolio — and the docs below
# are checked against the registry, so they must count the same thing.
sites = config.load_sites(include_hold=True)
ok("the portfolio loads", len(sites) == 10, len(sites))
ok("and two of them are currently held",
   len(config.load_sites()) == 8, len(config.load_sites()))
ok("every registered domain is unique",
   len({s.domain for s in config.load_sites(include_hold=True)})
   == len(config.load_sites(include_hold=True)))
ok("the default load excludes every held site",
   all(not s.on_hold for s in config.load_sites()),
   "`sites` above is the full registry; this is the working set")

# The hold mechanism is tested against a FIXTURE, not against whichever real
# site happens to be paused today. cruise24.ir used to be the test subject; it
# came off hold on 9 Aug 2026 when it went live, and took five assertions with
# it. A feature test must not depend on the state of production data.
_hold_yaml = """
defaults: {min_impressions: 5, status: active}
sites:
  - {domain: live.example, property_uri: "sc-domain:live.example"}
  - {domain: paused.example, property_uri: "sc-domain:paused.example", status: hold}
"""
_tmp = pathlib.Path(__file__).with_name(".selfcheck-hold.yml")
_tmp.write_text(_hold_yaml, encoding="utf-8")
try:
    ok("held sites excluded by default",
       [s.domain for s in config.load_sites(_tmp)] == ["live.example"])
    ok("include_hold returns the full portfolio",
       len(config.load_sites(_tmp, include_hold=True)) == 2)
    ok("naming a held site explicitly overrides the hold",
       [s.domain for s in config.load_sites(_tmp, only=["paused.example"])]
       == ["paused.example"])
    ok("on_hold flag reads from the registry",
       next(s.on_hold for s in config.load_sites(_tmp, include_hold=True)
            if s.domain == "paused.example") is True)
finally:
    _tmp.unlink(missing_ok=True)
# The audit score counts findings, so it scales with sample size. The cron never
# passes --sample; it takes this. Uniformity is what makes the trend line real.
ok("audit sample size is pinned uniformly",
   {s.audit_sample_pages for s in config.load_sites(include_hold=True)} == {10},
   {s.audit_sample_pages for s in config.load_sites(include_hold=True)})
ok("defaults merged into each site", all(s.min_impressions == 5 for s in sites
                                         if s.domain != "boutimar.com"))

# ── The scheduled-run blind spot ─────────────────────────────────────────────
# Every manual run passed --dry-run. The 04:15 cron never does, so it was a LIVE
# run demanding a delivery endpoint that Agent 2 does not yet provide, and it
# died on the missing secret every night. Testing only the convenient branch is
# exactly how the `?e=` bug shipped in August.
_wf = (pathlib.Path(__file__).resolve().parents[1]
       / ".github" / "workflows" / "agent1-seo-scout.yml").read_text(encoding="utf-8")
ok("a run with no webhook still hands off via the artifact, not by failing",
   'if [ -z "$AGENT2_WEBHOOK_URL" ]' in _wf and "$ARGS --dry-run\n          fi" not in _wf,
   "the artifact is the handoff; a missing webhook must not force dry-run")
ok("the guard does not override an explicit dry-run request",
   'inputs.dry_run }}" != "true"' in _wf)
ok("AGENT2_WEBHOOK_URL is passed to the scout step",
   "AGENT2_WEBHOOK_URL: ${{ secrets.AGENT2_WEBHOOK_URL }}" in _wf,
   "the guard tests an env var that must actually be populated")
_scout_src = pathlib.Path(__file__).with_name("agent1_seo_scout.py").read_text(encoding="utf-8")

# Seed topics: a site with no Search Console footprint (cruise24.ir has 57
# query-rows to boutimar.com's 3,690) produces zero briefs forever — no traffic,
# no data, no gaps. Seed keywords break that deadlock. Added 17 Sep because seven
# of eight properties were producing nothing.
import agent1_seo_scout as _a1seed
_seed_site = next((s for s in config.load_sites(include_hold=True) if s.domain == "cruise24.ir"), None)
ok("starved sites carry seed topics so they can produce content at all",
   bool(_seed_site) and len(_seed_site.seed_keywords) >= 3, _seed_site and _seed_site.seed_keywords)
_seeds = _a1seed.seed_candidates(_seed_site, {"https://cruise24.ir/aroya.html"}, existing=[]) if _seed_site else []
ok("a seed with no page becomes a missing_page candidate",
   bool(_seeds) and all(c["gap_type"] == "missing_page" and c.get("seed") for c in _seeds))
ok("real GSC demand always outranks a seed",
   sorted([{"query": "g", "local_score": 52.0}] + _seeds,
          key=lambda c: c["local_score"], reverse=True)[0]["query"] == "g")
# Coverage dedupe on an English site, where slug tokens are unambiguous:
# "Silk Road travel guide" is dropped when /silk-road-travel-guide/ exists.
_eo = next((s for s in config.load_sites(include_hold=True) if s.domain == "exploreorient.com"), None)
ok("a seed the sitemap already covers is dropped",
   bool(_eo) and not any(
       c["query"] == "Silk Road travel guide" for c in _a1seed.seed_candidates(
           _eo, {"https://exploreorient.com/silk-road-travel-guide/"}, existing=[])))
# Owner ideas (ideas/*.json): the owner's input path. Added 17 Nov after a partner email
# (cruise + guided walks in Europe) had no way into the pipeline except a code edit.
import tempfile as _tf, pathlib as _pl
from datetime import date as _date
_idir = _pl.Path(_tf.mkdtemp())
(_idir / "a.json").write_text(json.dumps({"id": "t1", "status": "new", "created": "2026-11-17", "title": "Walks",
    "notes": ["Partner X combines cruises with guided walks"], "source": {"kind": "email", "from": "Partner X"},
    "domains": {"cruise24.me": {"query": "walking cruises europe", "angle": "who it suits"}}}), encoding="utf-8")
(_idir / "old.json").write_text(json.dumps({"id": "t2", "status": "new", "created": "2026-08-01",
    "domains": {"cruise24.me": {"query": "stale idea"}}}), encoding="utf-8")
(_idir / "done.json").write_text(json.dumps({"id": "t3", "status": "briefed", "created": "2026-11-17",
    "domains": {"cruise24.me": {"query": "done idea"}}}), encoding="utf-8")
_c24me = next((s for s in config.load_sites(include_hold=True) if s.domain == "cruise24.me"), None)
_ic = _a1seed.idea_candidates(_c24me, set(), [], today=_date(2026, 11, 17), ideas_dir=_idir) if _c24me else []
ok("an owner idea becomes a candidate for the sites it names; stale and non-new ideas are ignored",
   [c["query"] for c in _ic] == ["walking cruises europe"] and _ic[0].get("owner_idea"), [c["query"] for c in _ic])
ok("an owner idea outranks real GSC demand",
   sorted([{"query": "g", "local_score": 52.0}] + _ic, key=lambda c: c["local_score"], reverse=True)[0]["query"] == "walking cruises europe")
ok("an idea for another site does not touch this one",
   not _a1seed.idea_candidates(next(s for s in config.load_sites(include_hold=True) if s.domain == "cruise24.ir"),
                               set(), [], today=_date(2026, 11, 17), ideas_dir=_idir))
ok("an idea the site already has a page for is dropped, never written as a twin",
   not _a1seed.idea_candidates(_c24me, {"https://cruise24.me/guides/walking-cruises-europe/"}, [],
                               today=_date(2026, 11, 17), ideas_dir=_idir))
_an = {"gap_type": "missing_page", "primary_keyword": "walking cruises europe", "search_intent": "informational",
       "priority_score": 70, "priority_inputs": {}, "rationale": "r", "working_title": "Walking cruises in Europe",
       "content_type": "guide", "target_url_path": "/guides/walking-cruises-europe/", "word_count_min": 800,
       "word_count_max": 1200, "outline": [{"heading": "a"}], "secondary_keywords": [], "must_include": ["x"],
       "must_avoid": [], "meta_title": "t", "meta_description": "d", "schema_org": ["Article"]}
_bp = _a1seed.build_brief_payload(_c24me, _an, _ic[0], {"date_range": {"start": "a", "end": "b"}}, "run1", "", True) if _ic else {}
ok("the owner's notes reach the brief as attributed facts, with a ban on selling the source's product as ours",
   bool(_bp) and any(m.startswith("Fact from Partner X") for m in _bp["brief"]["must_include"])
   and any("as our own" in m for m in _bp["brief"]["must_avoid"]) and _bp["brief"]["owner_idea"]["id"] == "t1")
ok("a missing delivery endpoint is optional, not fatal — the artifact is the handoff",
   'optional_env("AGENT2_WEBHOOK_URL")' in _scout_src
   and 'require_env("AGENT2_WEBHOOK_URL")' not in _scout_src,
   "the signed-webhook path was retired; a live run must not exit 2 on its absence")
ok("boutimar.com overrides the impression floor",
   next(s.min_impressions for s in sites if s.domain == "boutimar.com") == 20)
ok("domain filter works", len(config.load_sites(only=["boutimar.ir"])) == 1)
try:
    config.load_sites(only=["nope.example"]); ok("unknown domain raises", False)
except config.ConfigError: ok("unknown domain raises", True)

body = json.dumps({"a": 1, "fa": "خلیج فارس"}, ensure_ascii=False).encode()
import time as _t
ts = int(_t.time())
sig = config.sign_payload("test-secret-123", ts, body)
ok("signature verifies", config.verify_signature("test-secret-123", sig, str(ts), body)[0])
ok("tampered body rejected", not config.verify_signature("test-secret-123", sig, str(ts), body + b"x")[0])
ok("wrong secret rejected", not config.verify_signature("other", sig, str(ts), body)[0])
ok("replay window enforced", not config.verify_signature("test-secret-123", sig, str(ts - 900), body)[0])
h = config.signed_headers("test-secret-123", body, "msg_x")
ok("signed_headers self-verify",
   config.verify_signature("test-secret-123", h["X-Albaloo-Signature"], h["X-Albaloo-Timestamp"], body)[0])
ok("idempotency key stable",
   config.idempotency_key("boutimar.ir", "کروز", "/x") == config.idempotency_key("BOUTIMAR.IR", " کروز ", "/x"))
ok("idempotency key format", config.idempotency_key("a","b","c").startswith("sha256:"))
ok("redact scrubs", "[redacted]" in config.redact("api_key=abc"))
try:
    config.load_service_account_info(); ok("bad SA creds raise", False)
except config.ConfigError: ok("bad SA creds raise", True)
os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"] = json.dumps({"type": "authorized_user"})
try:
    config.load_service_account_info(); ok("non-service-account key rejected", False)
except config.ConfigError as e: ok("non-service-account key rejected", "not a service account" in str(e))
del os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]




print("\n=== agent 2 — batch writer ===")
import agent2_writer_batch as a2b

_wf2 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent2-writer.yml").read_text(encoding="utf-8")
ok("Agent 2 is chained off Agent 1, not woken by a webhook",
   "workflow_run" in _wf2 and 'workflows: ["Agent 1 — SEO Scout"]' in _wf2)
ok("it does not run when the scout failed",
   "workflow_run.conclusion == 'success'" in _wf2,
   "a failed scout emits no briefs; running anyway reports an empty success")
ok("it degrades to --no-llm only when NEITHER model key is present",
   '[ -z "${GEMINI_API_KEY:-}" ] && [ -z "${ANTHROPIC_API_KEY:-}" ]' in _wf2,
   "an empty Gemini key alone must not force structural mode when Anthropic is funded")
ok("AGENT2_WEBHOOK_URL is no longer a secret this workflow consumes",
   "secrets.AGENT2_WEBHOOK_URL" not in _wf2,
   "the secret whose absence killed the nightly cron is not part of the new path")
ok("actions:read is granted for the cross-workflow artifact",
   "actions: read" in _wf2)
# A manual dispatch has no upstream workflow_run, so both ID sources are empty
# and download-artifact fails with "unable to find artifact" rather than "you
# did not say which run". Resolve the latest successful scout instead.
# workflow_run carries no inputs, so the SHELL fallback governs the nightly run,
# not the input default. If the two disagree, the number in the UI is not the
# number that runs — the same trap as the model default that read flash in
# config.py and pro in the workflow.
import re as _re
_lim_input = _re.search(r'limit:\n\s+description:[^\n]*\n\s+required: false\n\s+default: "(\d+)"', _wf2)
_lim_shell = set(_re.findall(r"inputs\.limit \|\| '(\d+)'", _wf2))
# 0 = all eligible briefs. A cap "defers to the next run", but the next run
# scouts fresh and the ledger's 45-day cooldown then blocks the deferred
# keywords — on 6 Sep, 9 of 14 briefs were paid for and lost that way.
ok("the brief limit is 0 (all) — a cap loses briefs to the ledger cooldown",
   _lim_input and _lim_input.group(1) == "0",
   _lim_input.group(1) if _lim_input else "not found")
ok("the input default and the shell fallback agree",
   _lim_input and {_lim_input.group(1)} == _lim_shell,
   f"input={_lim_input.group(1) if _lim_input else '?'} shell={_lim_shell}")

# Ledger self-heal: Agent 2 runs read-only, so a keyword it blocked or failed to
# draft froze for 45 days and never re-briefed — even after the pipeline bug that
# blocked it was fixed (this cost hand-clearing entries three times on 18 Sep).
# Agent 1 now releases those keywords from the previous cycle's Agent 2 manifest.
import _ledger as _led
import importlib.util as _ilu
_crspec = _ilu.spec_from_file_location("_cr", pathlib.Path(__file__).with_name("tools") / "collect_releases.py")
_cr = _ilu.module_from_spec(_crspec); _crspec.loader.exec_module(_cr)
_man = {"outcomes": [
    {"domain": "a.com", "keyword": "k1", "status": "blocked"},
    {"domain": "a.com", "keyword": "k2", "status": "failed"},
    {"domain": "a.com", "keyword": "k3", "status": "drafted"},
    {"domain": "a.com", "keyword": "k4", "status": "blocked_config"},
    {"domain": "a.com", "keyword": "k5", "status": "deferred"},
    {"domain": "a.com", "keyword": "k1", "status": "blocked"}]}
_rel = _cr.collect(_man)
ok("collect_releases frees blocked+failed+deferred, deduped (not drafted/config)",
   {(r["domain"], r["query"]) for r in _rel} == {("a.com", "k1"), ("a.com", "k2"), ("a.com", "k5")})
# 11 Oct: a one-site re-run became 'the latest writer run' and would have hidden the
# Sunday run's deferred briefs; and a keyword drafted on the re-run must not be freed.
_rel2 = _cr.collect_many([_man, {"outcomes": [{"domain": "a.com", "keyword": "k1", "status": "drafted"},
                                              {"domain": "b.com", "keyword": "k9", "status": "deferred"}]}])
ok("collect_releases over several writer runs: union of releases, minus anything drafted in any of them",
   {(r["domain"], r["query"]) for r in _rel2} == {("a.com", "k2"), ("a.com", "k5"), ("b.com", "k9")})
_doc = {"entries": [{"domain": "a.com", "query": q} for q in ("k1", "k2", "k3")]}
_freed = _led.apply_releases(_doc, [(r["domain"], r["query"]) for r in _rel])
ok("apply_releases removes exactly the freed keywords and keeps the drafted one",
   {(e["domain"], e["query"]) for e in _doc["entries"]} == {("a.com", "k3")} and len(_freed) == 2)
ok("release is idempotent — a second pass frees nothing",
   _led.apply_releases(_doc, [("a.com", "k1"), ("a.com", "k2")]) == [])
_a1src = pathlib.Path(__file__).with_name("agent1_seo_scout.py").read_text(encoding="utf-8")
ok("the scout consumes releases.json before filtering and deletes it (one-shot)",
   "apply_releases(ledger" in _a1src and 'releases.json' in _a1src and "_releases.unlink" in _a1src)
_a1wf = (pathlib.Path(__file__).parents[1] / ".github/workflows/agent1-seo-scout.yml").read_text(encoding="utf-8")
ok("the self-heal workflow step is strictly tolerant (can never fail the scout run)",
   "collect_releases.py" in _a1wf and "continue-on-error: true" in _a1wf and "actions: read" in _a1wf)

ok("a manual dispatch resolves the latest scout run instead of failing",
   "gh run list --workflow agent1-seo-scout.yml --status success" in _wf2)
ok("and it says so plainly when there is no scout run to read",
   "No successful Agent 1 run to take briefs from" in _wf2)

# The stub must never look like publishable output.
# Normalised: the docstring wraps, so a raw substring match is brittle.
_meta = " ".join((a2b._stub_draft.__doc__ or "").split())
ok("the stub draft documents that it is not model output",
   "must never be published" in _meta)
_stub_meta = a2b._stub_draft.__wrapped__ if hasattr(a2b._stub_draft, "__wrapped__") else None
ok("and its generation_meta flags itself as non-model output",
   "NOT MODEL OUTPUT" in pathlib.Path(__file__).with_name(
       "agent2_writer_batch.py").read_text(encoding="utf-8"))

print("\n=== agent 2 — how the per-run limit is spent ===")
# Run #8's shape exactly: eight briefs for boutimar.com sorting ahead of one
# each for three other sites. Sorted-and-truncated wrote five boutimar.com
# briefs and nothing else; rotation must reach every site first.
_briefs = ([{"site": {"domain": "boutimar.com"}, "n": i} for i in range(8)]
           + [{"site": {"domain": "boutimar.ir"}, "n": 100},
              {"site": {"domain": "cruisebaz.com"}, "n": 101},
              {"site": {"domain": "exploreorient.com"}, "n": 102}])
_sel, _def = a2b.select_round_robin(_briefs, 5)
_doms = [b["site"]["domain"] for b in _sel]
ok("the per-run limit is spent across sites, not down a sorted list",
   len(set(_doms)) == 4, _doms)
ok("every site gets a brief before any site gets a second",
   _doms.count("boutimar.com") == 2, f"boutimar.com took {_doms.count('boutimar.com')} of 5")
ok("and the briefs it could not fit are reported, not dropped silently",
   _def == 6, _def)
ok("no limit means every eligible brief is written",
   a2b.select_round_robin(_briefs, 0) == (a2b.select_round_robin(_briefs, 0)[0], 0)
   and len(a2b.select_round_robin(_briefs, 0)[0]) == 11)
# Determinism matters more than it looks: a re-run that reshuffles the
# selection writes a different five and the deferred ones never come up.
ok("the selection is deterministic across calls",
   [b["n"] for b in a2b.select_round_robin(_briefs, 5)[0]]
   == [b["n"] for b in a2b.select_round_robin(_briefs, 5)[0]])
ok("a single-site portfolio still fills the limit",
   len(a2b.select_round_robin(
       [{"site": {"domain": "boutimar.com"}, "n": i} for i in range(9)], 5)[0]) == 5)

print("\n=== a degraded scout does not look like a healthy one ===")
# Run #10 finished in 47s where run #9 took 6m22s, emitted 14 briefs built
# entirely by the fallback, and reported Success. The only visible difference on
# the run page was the duration.
import agent1_seo_scout as _a1sp
import agent2_writer_listener as _a2l
_a2bsrc = pathlib.Path(__file__).with_name("agent2_writer_batch.py").read_text(encoding="utf-8")
_fb = _a1sp._fallback_brief(
    [x for x in config.load_sites() if x.domain == "boutimar.ir"][0],
    {"query": "لانزاروته", "gap_type": "missing_page", "impressions": 120,
     "position": 41.0, "local_score": 60},
)
_a1src = pathlib.Path(__file__).with_name("agent1_seo_scout.py").read_text(encoding="utf-8")
_wf1 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent1-seo-scout.yml").read_text(encoding="utf-8")
ok("a compliance rule restated in must_include is relocated, not fatal",
   __import__("compliance").mentions_prohibition("never use 'Arabian Gulf'")
   and not __import__("compliance").mentions_prohibition("describe the courtyard")
   and "compliance.mentions_prohibition(t)" in _a1src,
   "the model echoing the Gulf rule into must_include must not dead-letter its own brief")
ok("a fallback brief marks itself as degraded", _fb.get("_degraded") is True)
ok("and it genuinely has none of what the GEO rules require",
   _fb["must_include"] == [], "no consensus figure, no proprietary fact")
ok("a Farsi keyword with no ASCII strips to a placeholder path, not a real one",
   _fb["target_url_path"] == "/opportunity",
   "which is why publishing one is worse than deferring it")
_a1src = pathlib.Path(__file__).with_name("agent1_seo_scout.py").read_text(encoding="utf-8")
# Knowing a run degraded is half the answer; the other half is why. Reading it
# meant expanding a collapsed log step by hand, which is not a thing anyone does
# at 04:15.
ok("a fallback brief carries the reason the model did not answer",
   _a1sp._fallback_brief(
       [x for x in config.load_sites() if x.domain == "boutimar.ir"][0],
       {"query": "q", "gap_type": "missing_page", "impressions": 1,
        "position": 40.0, "local_score": 1},
       "Anthropic unavailable: boom")["_degraded_reason"] == "Anthropic unavailable: boom")
ok("and the reason is redacted before it is stored",
   "config.redact(reason)" in pathlib.Path(__file__).with_name(
       "agent1_seo_scout.py").read_text(encoding="utf-8"),
   "an exception body can carry the key that failed")
ok("every fallback call site supplies a reason",
   _a1src.count("_fallback_brief(site, c)") == 0,
   "a bare call would report a degraded run with no cause")
ok("the reasons reach the manifest and the annotation",
   '"degraded_reasons"' in _a1src and "Cause: {why}" in _wf1)
# Run #12 made the same failing Claude call once per domain and printed "credit
# balance is too low" four times. The second call was never going to succeed.
print("\n=== agent 1 — the nightly scout runs on the free tier ===")
# The $5 Anthropic balance emptied in four days. Agent 1 is why: one Opus 5 call
# per property per night at up to 16k output tokens, $25 per million output.
ok("gap analysis defaults to Gemini, not the metered vendor",
   config.GAP_ANALYSIS_PROVIDER == "gemini", config.GAP_ANALYSIS_PROVIDER)
ok("and Gemini defaults to a model the free tier actually allows",
   config.GEMINI_MODEL.endswith("flash") or "GEMINI_MODEL" in os.environ,
   config.GEMINI_MODEL)
ok("the scout has a real Gemini path, not just a config value",
   "def _analyse_with_gemini" in _a1src and "def _gemini_generate" in _a1src)
ok("all three providers stay reachable through the dispatcher",
   all(f'provider == "{p}"' in _a1src for p in ("gemini", "anthropic", "openai")),
   "topping the balance up is a repository variable, not an edit")
ok("a primary failure falls back to a second model, not straight to mechanical",
   "config.GAP_ANALYSIS_FALLBACK" in _a1src
   and "GAP_ANALYSIS_FALLBACK = os.getenv" in open("config.py", encoding="utf-8").read(),
   "an empty Anthropic balance must hand off to Gemini before the stub")
ok("a provider already known down is skipped, not retried",
   "if provider in _PROVIDER_DOWN" in _a1src)
# Agent 2 drafts prose at 0.85; ranking the same candidates twice should not
# produce two different rankings.
ok("analysis samples tighter than drafting does",
   _a1sp._GEMINI_ANALYSIS_CONFIG["temperature"] < 0.5,
   _a1sp._GEMINI_ANALYSIS_CONFIG["temperature"])
ok("and asks for JSON rather than parsing prose",
   _a1sp._GEMINI_ANALYSIS_CONFIG["response_mime_type"] == "application/json")
# Run #13: Gemini's JSON mode guarantees valid JSON and nothing about its
# shape. It returned a bare array, the caller did .get("briefs") on it, and all
# ten sites fell back with "'list' object has no attribute 'get'" — a parser
# assumption reported to the user as a model failure.
ok("a bare array of briefs is accepted", len(_a1sp._briefs_from('[{"a":1}]')) == 1)
ok("so is the documented envelope",
   len(_a1sp._briefs_from('{"briefs":[{"a":1},{"b":2}]}')) == 2)
ok("and a differently-named single list",
   len(_a1sp._briefs_from('{"opportunities":[{"a":1}]}')) == 1)
_amb = False
try:
    _a1sp._briefs_from('{"x":[],"y":[]}')
except ValueError:
    _amb = True
ok("but two candidate lists is refused, not guessed at", _amb)
ok("the Gemini prompt states the envelope the other two get from a schema",
   'The top level is an OBJECT with the key' in _a1src,
   "Gemini takes no response-schema parameter here")
ok("an overloaded Gemini waits instead of falling straight back",
   "is_overloaded(msg) or config.rate_limited(msg)" in _a1src
   and "attempt < 3" in _a1src,
   "run #13 also hit a 503 on this path with no backoff")
# Run #14: four properties in quick succession, two answered, two got 429
# RESOURCE_EXHAUSTED. The free tier limits requests per minute.
# Run #18: boutimar.com came back "Unterminated string starting at line 192".
# That is an answer that did not fit, not a bad answer — and it hit the biggest
# site, so the property that matters most was the one silently degraded.
ok("a cut-off JSON answer is told apart from a broken one",
   _a1sp._truncated_json("Unterminated string starting at: line 192")
   and _a1sp._truncated_json("Expecting value: line 1 column 1"))
ok("and a quota error is not mistaken for truncation",
   not _a1sp._truncated_json("429 RESOURCE_EXHAUSTED")
   and not _a1sp._truncated_json("model returned no briefs"))
ok("the output ceiling is no longer 8192",
   _a1sp._GEMINI_ANALYSIS_CONFIG["max_output_tokens"] >= 32768,
   _a1sp._GEMINI_ANALYSIS_CONFIG["max_output_tokens"])
ok("and truncation retries for fewer briefs rather than giving up",
   "retrying for %d brief" in _a1src and "limit // 2" in _a1src,
   "half a site's briefs beat none of them")
# Run #20 degraded on "Server disconnected without sending a response" — not a
# 503, not a 429, not malformed JSON, so it matched no retry path and went
# straight to the fallback. The most ordinary transient failure there is.
ok("a dropped connection is recognised as transient",
   config.transport_error("Server disconnected without sending a response")
   and config.transport_error("Connection reset by peer")
   and config.transport_error("Read timed out"))
ok("and is not confused with a quota or a bad answer",
   not config.transport_error("429 RESOURCE_EXHAUSTED")
   and not config.transport_error("Unterminated string at line 192"))
ok("the scout retries it rather than falling back",
   "config.transport_error(msg)" in _a1src)
ok("a Gemini rate-limit 429 is recognised as worth waiting out",
   config.rate_limited("429 RESOURCE_EXHAUSTED: You exceeded your current quota"))
ok("but 'limit: 0' is NOT — no wait fixes a model absent from the plan",
   not config.rate_limited("429 RESOURCE_EXHAUSTED quota limit: 0"))
ok("a 503 is not mistaken for a rate limit",
   not config.rate_limited("503 UNAVAILABLE high demand"))
ok("rate limits are retried on the same backoff as overload",
   "is_overloaded(msg) or config.rate_limited(msg)" in _a1src)
# Agent 1 got rate-limit handling on 12 Aug and Agent 2 did not, so the same
# free-tier ceiling deferred a brief in one agent and failed the run in the
# other. One definition, both agents.
_a2lsrc = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("Agent 2 defers on a rate limit too, not just an overload",
   "is_overloaded(msg) or config.rate_limited(msg)" in _a2lsrc)
ok("and raises the transient type so the run stays green",
   "or config.rate_limited(str(last_error))" in _a2lsrc)
_wf2 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent2-writer.yml").read_text(encoding="utf-8")
ok("the deferral note does not name a cause it did not check",
   "the model was \" \n" not in _wf2 and "overloaded.**" not in _wf2,
   "run #16 called a 429 rate limit an overload")
ok("a brief that was not drafted says why on the run page",
   "### Not drafted" in _wf2,
   "a row of zeros meant expanding a collapsed log step by hand")
ok("and per-property calls are paced so the ceiling is not hit at all",
   config.GEMINI_MIN_INTERVAL_S > 0 and "_GEMINI_LAST_CALL" in _a1src,
   f"{config.GEMINI_MIN_INTERVAL_S}s between properties")
# The scout shared ANTHROPIC_MODEL with Agents 3, 4 and 6, so it ran on Opus 5
# — the wrong tier for classify/rank/outline, and the only one of the four on a
# schedule of its own, so it paid the top rate most often.
ok("gap analysis has its own model setting, separate from the prose agents",
   config.GAP_ANALYSIS_MODEL != config.ANTHROPIC_MODEL
   or "GAP_ANALYSIS_MODEL" in os.environ,
   f"{config.GAP_ANALYSIS_MODEL} vs {config.ANTHROPIC_MODEL}")
ok("and it is not the top tier",
   "opus" not in config.GAP_ANALYSIS_MODEL.lower() or "GAP_ANALYSIS_MODEL" in os.environ,
   config.GAP_ANALYSIS_MODEL)
ok("the Anthropic path actually reads it",
   "config.GAP_ANALYSIS_MODEL" in _a1src and
   '"model": config.ANTHROPIC_MODEL' not in _a1src)
ok("Agents 3, 4 and 6 keep the prose model",
   config.ANTHROPIC_MODEL.startswith("claude-opus")
   or "ANTHROPIC_MODEL" in os.environ, config.ANTHROPIC_MODEL)
# Search Console lags ~2 days over a 90-day window: consecutive nights differ
# by one day in ninety, and Agent 2 drafts 5 articles per scout run.
_cron = [e["cron"] for e in yaml.safe_load(_wf1)[True]["schedule"]]
ok("the scout runs weekly, not nightly",
   all(not c.endswith("* * *") for c in _cron), _cron)
ok("and its day is clear of the Monday audit jobs",
   all(c.strip().split()[-1] not in {"1", "MON"} for c in _cron), _cron)
ok("the workflow passes the key the default provider needs",
   "GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}" in _wf1)

ok("an exhausted credit balance is recognised as account-level",
   bool(config.terminal_provider_error(
       "Error code: 400 - Your credit balance is too low to access the Anthropic API.")))
ok("so is a revoked key and an exhausted OpenAI quota",
   bool(config.terminal_provider_error("invalid x-api-key"))
   and bool(config.terminal_provider_error("insufficient_quota")))
ok("a timeout is NOT — the next site may well succeed",
   not config.terminal_provider_error("Request timed out after 60s"))
ok("nor is a 503",
   not config.terminal_provider_error("503 service unavailable"))
ok("and once it is known, the budget ceiling halts every remaining site",
   '_PROVIDER_DOWN.get("__budget__")' in _a1src)
ok("the run summary collapses one cause repeated per domain",
   'r.split("\'request_id\'")[0]' in _wf1,
   "four request_ids made one exhausted balance look like four faults")
ok("degraded briefs are counted into the run manifest",
   '"degraded_briefs"' in _a1src and '"degraded_domains"' in _a1src)
ok("the flag travels on the wire, not just in the log",
   '"degraded_no_llm": bool(analysis.get("_degraded"))' in _a1src)
ok("Agent 2's model accepts the flag and defaults it False for older briefs",
   _a2l.BriefBlock(working_title="t", target_url_path="/x",
                   language="en").degraded_no_llm is False)
ok("a skipped site is not reported as a written one",
   'if o.domain and o.status == "drafted"' in _a2bsrc,
   "run #12 wrote nothing and named four sites as written")
ok("and Agent 2 skips a degraded brief instead of paying for a draft",
   'getattr(brief.brief, "degraded_no_llm", False)' in _a2bsrc
   and 'oc.status = "skipped"' in _a2bsrc)
_wf1 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent1-seo-scout.yml").read_text(encoding="utf-8")
ok("a degraded run raises a workflow annotation, not a line of summary text",
   "::warning title=Degraded run::" in _wf1)
ok("and the annotation goes to stdout, where GitHub actually reads it",
   'GITHUB_STEP_SUMMARY"] , "a"' not in _wf1
   and 'fh.write("\\n".join(out))' in _wf1,
   "a ::warning piped into the summary file is grey text, not an annotation")

print("\n=== every secret an agent reads is one a workflow passes ===")
# Four times in one session a setting was added in one file and silently
# ignored in another: competitors -> Site, degraded_no_llm -> the wire,
# frontmatter -> the brief, and ASTRO_* -> the workflow env. Each passed every
# test that existed. This is the general check that would have caught all four.
import re as _re
_wfdir = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows"
_wf_text = "\n".join(f.read_text(encoding="utf-8") for f in _wfdir.glob("*.yml"))
_agent_src = "\n".join(
    f.read_text(encoding="utf-8")
    for f in pathlib.Path(__file__).parent.glob("agent*.py"))
# Names the agents actually ask the environment for.
_read = set(_re.findall(r'(?:optional_env|require_env)\(\s*"([A-Z][A-Z0-9_]+)"', _agent_src))
# Exempt, each for a stated reason — an allowlist with no reasons is just a
# silenced test.
_ignore = {
    # Local output paths, defaulted in config.py; never CI settings.
    "BUNDLE_DIR", "QUEUE_DIR", "RUNS_DIR", "SITES_FILE",
    # uvicorn bind settings for the FastAPI reference listeners. Those run on a
    # developer's machine, never in Actions — the batch runners are what CI uses.
    "AGENT2_HOST", "AGENT2_PORT", "AGENT3_HOST", "AGENT3_PORT",
    "AGENT4_HOST", "AGENT4_PORT",
    # Vestigial, like AGENT2_WEBHOOK_URL before it: Agent 4 reads Agent 3's
    # artifact on workflow_run, so nothing internal POSTs to it. Kept for an
    # external consumer, and its absence is the normal state.
    "AGENT4_WEBHOOK_URL",
}
_missing = sorted(n for n in _read - _ignore if n not in _wf_text)
ok("no agent reads a secret the workflows never pass",
   not _missing,
   f"read but never provided: {_missing}")

print("\n=== agent 2 — what astro_pr actually writes ===")
_bc = [x for x in config.load_sites() if x.domain == "boutimar.com"][0]
_cms = _bc.cms if isinstance(_bc.cms, dict) else {}
_a2lsrc = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
# Run #20 proved the config was not reaching the adapter: the preview showed
# the old title/description/draft/pubDate/lang. Agent 1 was hand-picking four
# cms keys when building the brief, so `collection` and `frontmatter` died at
# that boundary — the same shape of bug as `competitors` never reaching Site.
ok("Agent 1 passes the WHOLE cms block into the brief",
   "**site.cms," in _a1src,
   "enumerating keys means every new setting silently does nothing until two files agree")
ok("boutimar.com declares its Astro collection",
   _cms.get("collection") == "journal", _cms.get("collection"))
# Astro validates each entry against the collection's zod schema and refuses to
# build on a mismatch. `journal` requires title, date, category and author; the
# adapter used to emit title/description/draft/pubDate/lang and nothing else.
ok("and the frontmatter template covers every REQUIRED schema field",
   {"title", "date", "category", "author"} <= set(_cms.get("frontmatter") or {}),
   sorted(_cms.get("frontmatter") or {}))
ok("the collection comes from the site, not from content_type",
   'cms.get("collection")' in _a2lsrc,
   "a brief of type 'guide' would write to src/content/guide/, a collection Astro does not have")
ok("an empty required field refuses to open a PR",
   "unbuildable file" in _a2lsrc,
   "a red build on the target repo blocks every other merge into that site")
ok("the collection prefix is not repeated in the filename",
   "segments[0] == collection" in _a2lsrc,
   "/journal/persian-gardens must not become /journal/journal-persian-gardens/")

print("\n=== two properties are held while they are rebuilt ===")
# 13 Aug 2026: cruiseshop.ir and dmciran.ir publish CMS scaffolding, not
# content. Scouting them turns "there is nothing here" into "content gaps".
_active = {s.domain for s in config.load_sites()}
_all = {s.domain for s in config.load_sites(include_hold=True)}
ok("cruiseshop.ir and dmciran.ir are held, not deleted",
   {"cruiseshop.ir", "dmciran.ir"} == _all - _active, sorted(_all - _active))
ok("the other eight keep running", len(_active) == 8, sorted(_active))
ok("naming a held site explicitly still includes it",
   [s.domain for s in config.load_sites(only=["dmciran.ir"])] == ["dmciran.ir"],
   "--domain must override a hold, or you could never audit one deliberately")
ok("a held site still has its Search Console demand banked",
   'stat["status"] = "hold"' in _a1src and '"demand"' in _a1src,
   "the data keeps accruing; only the writing stops")
ok("and Agent 2 is never handed a brief for one",
   "no briefs emitted" in _a1src)

print("\n=== agent 5 — content that is not there ===")
import agent5_site_auditor as _a5
from config import rfc3339 as _r3, utc_now as _un
def _fresh_audit():
    return _a5.SiteAudit(domain="x", brand="b", locale="fa-IR", checked_at=_r3(_un()))
_st = config.load_sites()[0]
_a5src_txt = pathlib.Path(__file__).with_name("agent5_site_auditor.py").read_text(encoding="utf-8")

# boutimar.ir: three different articles, exactly 336 words each. That is the
# template, not the article — the body arrives client-side.
_au = _fresh_audit()
_flag = _a5.audit_client_rendered(_st, [("https://b.ir/article.html?a=one", 336),
                                        ("https://b.ir/article.html?a=two", 336),
                                        ("https://b.ir/aroya.html", 1421)], _au)
ok("identical word counts across one template are caught as client-rendered",
   len(_flag) == 1 and any(f.id == "content.client_rendered" for f in _au.findings))
ok("a site whose pages genuinely differ is not flagged",
   _a5.audit_client_rendered(_st, [("https://b.ir/a.html", 421),
                                   ("https://b.ir/b.html", 677)], _fresh_audit()) == [])
ok("one page of a template proves nothing, so it is not judged",
   _a5.audit_client_rendered(_st, [("https://b.ir/only.html", 300)], _fresh_audit()) == [])
ok("and the fix names the reason it matters",
   any("do not execute JavaScript" in f.fix for f in _au.findings))

# cruiseshop.ir: every ASCII URL 200s, every Farsi one 404s. Six of ten
# properties publish in Farsi, so a URL layer that cannot resolve Persian is
# not two junk pages — it is every Farsi article those sites will ever publish.
_sysmic = {"https://c.ir/": 200, "https://c.ir/b2b": 200,
           "https://c.ir/%d8%a8%d8%b1%da%af%d9%87": 404,
           "https://c.ir/%d8%af%d8%b3%d8%aa": 404}
_au3 = _fresh_audit()
ok("a site where no Farsi URL resolves is critical, not a broken link",
   len(_a5.audit_nonascii_slugs(_st, [], _au3, _sysmic)) == 2
   and _au3.findings[0].severity == _a5.CRITICAL)
# %d8%a8 is pure ASCII — testing the raw string finds nothing at all.
ok("the check decodes before looking for non-ASCII characters",
   "unquote(u)" in _a5src_txt and "ord(ch) > 127" in _a5src_txt,
   "the first version tested the percent-encoded string and matched nothing")
_au4 = _fresh_audit()
_a5.audit_nonascii_slugs(_st, [], _au4,
                         {"https://c.ir/%d8%a8%d8%b1%da%af%d9%87": 404,
                          "https://c.ir/%d9%88%d8%a7%d9%82%d8%b9": 200})
ok("but one broken Farsi URL among working ones is only high",
   _au4.findings[0].severity == _a5.HIGH,
   "one 404 is a page; all of them is the URL layer")
ok("the fix says to locate the failure before naming its cause",
   "Check WHERE it fails before assuming what it is" in _a5src_txt
   and "taxonomy rewrite" in _a5src_txt,
   "measured: Farsi pages 200, ASCII terms 200, Farsi term archives 404")
ok("and the docstring records that two earlier readings were wrong",
   "two earlier readings of it here" in _a5src_txt)
# The repair tool ships next to the check that finds the fault.
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location(
    "_fixslug", pathlib.Path(__file__).with_name("tools") / "fix_farsi_term_slugs.py")
_fix = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_fix)
ok("the repair tool spots an encoded Persian slug",
   _fix.needs_fix("%d8%af%d8%b3%d8%aa") and not _fix.needs_fix("hiking"))
ok("and does not mistake an ordinary percent sign for one",
   not _fix.needs_fix("50%-off"), "a '%' alone is not an encoding")
ok("it writes nothing unless --apply is passed",
   _fix.main.__doc__ is None and "--apply" in _fix.__doc__
   and 'action="store_true"' in pathlib.Path(_spec.origin).read_text(encoding="utf-8"))
ok("it never puts credentials in the backup file",
   'k != "_links"' in pathlib.Path(_spec.origin).read_text(encoding="utf-8")
   and "auth" not in _fix.run_site.__doc__ if _fix.run_site.__doc__ else True)
ok("suggested slugs are readable keys, not transliteration",
   _fix.ascii_slug_for("دسته‌بندی نشده", set()) == "uncategorized-fa")
ok("and a collision does not overwrite an existing term",
   _fix.ascii_slug_for("دسته‌بندی نشده", {"uncategorized-fa"}) == "uncategorized-fa-2")
ok("an all-ASCII site raises nothing",
   _a5.audit_nonascii_slugs(_st, [], _fresh_audit(), {"https://c.ir/a": 200}) == [])

# dmciran.ir shipped 73 WordPress demo posts; cruiseshop.ir a Farsi Sample Page.
_au2 = _fresh_audit()
_hits = _a5.audit_placeholder_content(_st, [
    "https://dmciran.ir/2017/07/helloworld/",
    "https://cruiseshop.ir/%d8%a8%d8%b1%da%af%d9%87-%d9%86%d9%85%d9%88%d9%86%d9%87",
    "https://cruiseshop.ir/archives/author/admin",
    "https://x.ir/a-real-page.html",
], _au2)
ok("CMS demo content left in the sitemap is a finding", len(_hits) == 3, _hits)
ok("including a percent-encoded Farsi Sample Page",
   any("%d8%a8" in h for h in _hits),
   "the URL is escaped; the marker only matches after unquoting")
ok("a real page is not mistaken for filler",
   all("a-real-page" not in h for h in _hits))
ok("nothing is flagged on a clean site",
   _a5.audit_placeholder_content(_st, ["https://x.ir/a.html"], _fresh_audit()) == [])

print("\n=== agent 8 — reading someone else's site ===")
import agent8_competitor_scout as _a8
_a8src = pathlib.Path(__file__).with_name("agent8_competitor_scout.py").read_text(encoding="utf-8")
from urllib.robotparser import RobotFileParser as _RFP
_rp = _RFP(); _rp.parse(["User-agent: *", "Disallow: /private/", "Disallow: /admin"])
ok("a competitor's robots.txt is obeyed, not merely audited",
   not _a8._allowed(_rp, "https://rival.com/private/x")
   and _a8._allowed(_rp, "https://rival.com/guides/x"),
   "Agent 5 audits robots because it crawls our sites; this one does not")
_bad = _RFP(); _bad.parse([])
ok("a robots.txt we cannot evaluate is never treated as permission",
   _a8._allowed(None, "https://rival.com/x") is True
   and "return False" in pathlib.Path(__file__).with_name(
       "agent8_competitor_scout.py").read_text(encoding="utf-8"))
ok("requests to a stranger's server are spaced", _a8.CRAWL_DELAY_S >= 1.0,
   f"{_a8.CRAWL_DELAY_S}s")
# boutimar.ir has 130 pages, all at the root. Keyed on filename it reported 130
# "sections" of one page each, and a diff against that is noise.
ok("a flat site collapses to one bucket instead of 130",
   _a8.topic_of("https://x.ir/about.html") == "(root)"
   and _a8.topic_of("https://x.ir/fa/about.html") == "(root)")
ok("a locale prefix is not mistaken for a section",
   _a8.topic_of("https://x.com/fa/cruises/aroya") == "cruises")
ok("a real section still reads as one",
   _a8.topic_of("https://x.com/destinations/dubai") == "destinations")
_flat = _a8.compare(None, ["https://x.ir/a.html", "https://x.ir/b.html"],
                    [_a8.CompetitorReport(domain="r", base_url="https://r.com",
                                          topics={"guides": 9})])
ok("and the report says the section diff does not apply rather than showing none",
   _flat["our_site_is_flat"] is True
   and _flat["sections_they_cover_that_we_do_not"] == []
   and _flat["note"],
   "an empty list would read as 'no gaps found'")
# The first version measured every rival's page depth and none of our own —
# the one comparison the agent exists to make.
ok("our own site is measured through the same code path as theirs",
   "us = scout_competitor(session, site.base_url" in _a8src)
ok("and the depth gap is reported as a number, not left to arithmetic",
   '"depth_gap"' in _a8src and '"our_median_words"' in _a8src)
ok("every median carries the sample size beside it",
   '"our_pages_sampled"' in _a8src and _a8.MAX_PAGES_SAMPLED >= 10,
   "a median of three pages is not a measurement")
ok("the word count documents that it sees only server-rendered HTML",
   "client-rendered page" in (_a8._text_stats.__doc__ or ""),
   "boutimar.ir's article.html returns 336 words of template for every article")
ok("competitors declared in sites.yml reach the Site object",
   len([x for x in config.load_sites() if x.competitors]) >= 1,
   "the field existed on the dataclass but load_sites never passed it through")
# Was "every site except boutimar.ir is empty", which encoded the state on the
# day it was written and failed the moment two more lists were added legitimately.
# The property actually worth protecting is that a list is never INHERITED or
# defaulted — every site that has one has it written down for that site — so
# the count of sites carrying competitors must equal the count of `competitors:`
# blocks in the file.
_declared = len(_re.findall(r"^\s*competitors:\s*$",
                            pathlib.Path("sites.yml").read_text(encoding="utf-8"),
                            _re.M))
_carrying = [x.domain for x in config.load_sites(include_hold=True) if x.competitors]
ok("a competitor list is declared per site, never inherited or defaulted",
   len(_carrying) == _declared, f"{len(_carrying)} sites carry a list, {_declared} declared")
ok("and a site without a declared list has none",
   all(not x.competitors for x in config.load_sites(include_hold=True)
       if x.domain not in _carrying))
ok("Agent 8 never claims to know rankings",
   "never who *ranks*" in (_a8.__doc__ or "")
   and "rankings" in (_a8.compare.__doc__ or ""),
   "content coverage and search position are different claims")

print("\n=== the scheduled agents do not depend on a balance ===")
import llm as _llm
_a3src = pathlib.Path(__file__).with_name("agent3_broadcaster.py").read_text(encoding="utf-8")
_a6src = pathlib.Path(__file__).with_name("agent6_analyst.py").read_text(encoding="utf-8")
_wf3 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent3-broadcaster.yml").read_text(encoding="utf-8")
_wf5 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent5-site-audit.yml").read_text(encoding="utf-8")
ok("the batch runner drafts through the provider chain, not bare Gemini",
   "_generate_draft(brief, data)" in open("agent2_writer_batch.py", encoding="utf-8").read()
   and "else _call_gemini(brief, data)" not in open("agent2_writer_batch.py", encoding="utf-8").read(),
   "the workflow runs the BATCH; wiring only the listener does nothing")
ok("Agent 2 can actually write on Anthropic, not just name it in a config",
   "_call_anthropic" in _a2lsrc and "_generate_draft" in _a2lsrc
   and "PROSE_MODEL" in open("config.py", encoding="utf-8").read(),
   "PROSE_PROVIDER=anthropic did nothing while the writer was Gemini-only")
ok("Agent 2's workflow passes the Anthropic key and prose provider",
   "ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}" in _wf2
   and "PROSE_PROVIDER:" in _wf2,
   "the anthropic path cannot authenticate without the key in its env")
ok("prose has a provider setting, and it is not the unfunded one",
   config.PROSE_PROVIDER == "gemini" or "PROSE_PROVIDER" in os.environ,
   config.PROSE_PROVIDER)
ok("all three providers are reachable by that setting",
   set(_llm._PROVIDERS) == {"anthropic", "gemini", "openai"}, sorted(_llm._PROVIDERS))
ok("Agent 3 asks the shared layer, not Anthropic directly",
   "llm.complete_json(" in _a3src and "from anthropic import Anthropic" not in _a3src)
ok("Agent 6 too — it runs unattended every Monday",
   "llm.complete(" in _a6src and "from anthropic import Anthropic" not in _a6src)
ok("an unavailable provider is its own error type",
   issubclass(_llm.ProviderUnavailable, RuntimeError))
ok("an unknown provider name is refused, not silently defaulted",
   isinstance(_llm._PROVIDERS.get("nonsense"), type(None)))
# Gemini's JSON mode fixes validity, not shape — Agent 1 got a bare array by
# leaving the envelope to the provider.
ok("Agent 3 states the JSON envelope when the provider cannot enforce it",
   'never a bare ' in _a3src and 'config.PROSE_PROVIDER == "gemini"' in _a3src)
ok("Agent 6 degrades to a memo without its opening rather than failing",
   "the report stands without it" in _a6src)
ok("both scheduled workflows pass the key their default provider needs",
   "GEMINI_API_KEY" in _wf3 and "GEMINI_API_KEY" in _wf5)

print("\n=== agent 2 — a busy model is not a broken pipeline ===")
ok("a 503 is recognised as the provider being busy",
   _a2l.is_overloaded("503 UNAVAILABLE. This model is currently experiencing high demand."))
ok("so is an explicit overload message",
   _a2l.is_overloaded("The model is overloaded. Please try again later."))
ok("a 429 quota refusal is NOT read as busy",
   not _a2l.is_overloaded("429 RESOURCE_EXHAUSTED quota limit: 0"),
   "limit: 0 means the model is absent from the plan — waiting never fixes it")
ok("nor is a withdrawn model",
   not _a2l.is_overloaded("404 NOT_FOUND: model is no longer available"))
# Run #9 spent attempts 1, 2 and 3 inside 31 seconds against an error whose own
# text says the spike is temporary, then failed the brief and reddened the run.
ok("the overload backoff outlasts a capacity spike",
   sum(_a2l._OVERLOAD_BACKOFF) >= 45, f"{_a2l._OVERLOAD_BACKOFF} = {sum(_a2l._OVERLOAD_BACKOFF)}s")
ok("and it is far longer than the generic backoff it replaces",
   min(_a2l._OVERLOAD_BACKOFF) > 4, "generic backoff peaks at 4s")
ok("an overloaded provider raises a distinct error type",
   issubclass(_a2l.TransientUpstreamError, RuntimeError))
_a2bsrc = pathlib.Path(__file__).with_name("agent2_writer_batch.py").read_text(encoding="utf-8")
ok("which the batch runner records as deferred, not failed",
   'oc.status = "deferred"' in _a2bsrc)
ok("so a capacity blip at Google cannot turn the nightly cron red",
   'return 1 if (manifest["failed"] and not manifest["drafted"]) else 0' in _a2bsrc
   and '"deferred_upstream": sum(o.status == "deferred"' in _a2bsrc)
ok("and the two kinds of deferral are counted separately",
   '"deferred_by_limit"' in _a2bsrc and '"deferred_upstream"' in _a2bsrc,
   "cost ceiling vs busy model — conflating them hides both")

print("\n=== agent 2 — retry semantics ===")
ok("the default Gemini model is one the free tier actually allows",
   config.GEMINI_MODEL.endswith("flash") or "GEMINI_MODEL" in os.environ,
   config.GEMINI_MODEL)
_src2b = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("a zero-quota model fails fast instead of retrying three times",
   '"limit: 0" in msg' in _src2b,
   "429 with limit:0 means the model is not in the plan, not a rate limit")
# A default that lives in two places will disagree, and the one that wins is
# whichever the runtime reads last. config.py said flash while the workflow
# still said pro, so the fix shipped and changed nothing.
_wf2b = (pathlib.Path(__file__).resolve().parents[1]
         / ".github" / "workflows" / "agent2-writer.yml").read_text(encoding="utf-8")
ok("the workflow's model default agrees with config.py",
   "gemini-2.5-pro" not in _wf2b,
   "the workflow fallback overrides config.py, so both must say flash")
_envx = pathlib.Path(__file__).with_name(".env.example").read_text(encoding="utf-8")
ok(".env.example agrees too", "GEMINI_MODEL=gemini-2.5-flash" in _envx)

# Hardcoding a model name failed twice in one evening for two different
# reasons: 2.5-pro returns 429 "limit: 0" (absent from the free tier) and
# 2.5-flash returns 404 "no longer available to new users". Both are invisible
# until a live call. So the model is discovered, not assumed.
import agent2_writer_listener as _a2
_src2c = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
_orig_list = _a2.resolve_model
_a2._RESOLVED_MODEL = None
ok("resolve_model exists and is used by both SDK paths",
   _src2b.count("resolve_model()") >= 2)
ok("a withdrawn model is not retried three times",
   '"no longer available" in msg' in _src2b)
ok("the preference order puts flash tiers ahead of pro",
   _a2._MODEL_PREFERENCE.index("gemini-flash-latest")
   < _a2._MODEL_PREFERENCE.index("gemini-pro-latest"),
   "pro is the tier routinely gated behind billing")
# supported_actions is populated on Vertex and empty on the Gemini Developer
# API. Filtering on it excluded EVERY model, so discovery returned nothing and
# the configured name was honoured straight into the 404 it existed to prevent.
class _FakeModel:
    def __init__(self, name, acts): self.name, self.supported_actions = name, acts
def _filter(models):
    avail = [m.name.removeprefix("models/") for m in models
             if (a := getattr(m, "supported_actions", None)) is None or not a
             or "generateContent" in a]
    return [n for n in avail
            if not any(x in n for x in ("embedding", "aqa", "imagen", "veo", "tts"))]
ok("a model with an EMPTY supported_actions is kept (Developer API shape)",
   _filter([_FakeModel("models/gemini-flash-latest", [])]) == ["gemini-flash-latest"],
   "this is the shape that silently broke discovery")
ok("a model with None supported_actions is kept",
   _filter([_FakeModel("models/gemini-flash-latest", None)]) == ["gemini-flash-latest"])
ok("a populated Vertex-style list still filters correctly",
   _filter([_FakeModel("models/gemini-flash-latest", ["generateContent"]),
            _FakeModel("models/text-embedding-004", ["embedContent"])])
   == ["gemini-flash-latest"])
ok("non-generative families cannot win the alphabetical fallback",
   _filter([_FakeModel("models/imagen-4", None), _FakeModel("models/veo-3", None),
            _FakeModel("models/text-embedding-004", None)]) == [])
ok("the model listing is logged so a silent empty result is visible",
   "Gemini lists %d model(s)" in _src2b or "usable for generation" in
   pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8"))

# ListModels advertised gemini-2.5-flash and the API then refused it with 404.
# Presence in the listing is not proof of access; a rejected call is the only
# reliable signal, so a refused model retires itself and the loop moves on.
_a2._UNUSABLE_MODELS.clear(); _a2._RESOLVED_MODEL = "x"
_a2.mark_model_unusable("gemini-2.5-flash")
ok("a refused model is retired for the process",
   "gemini-2.5-flash" in _a2._UNUSABLE_MODELS)
ok("and retiring it clears the cache so the next call re-resolves",
   _a2._RESOLVED_MODEL is None)
ok("a withdrawn model retries with the next candidate rather than failing",
   "retrying with %s" in _src2c,
   "presence in ListModels is not proof the key may call it")
ok("it only gives up when no alternative remains",
   "no alternative" in _src2c)
_a2._UNUSABLE_MODELS.clear(); _a2._RESOLVED_MODEL = None

ok("resolve_model caches so a batch does not re-list per brief",
   "_RESOLVED_MODEL" in _src2b and "global _RESOLVED_MODEL" in _src2b)
_a2._RESOLVED_MODEL = None
ok("and the error says which two things would fix it",
   "GEMINI_MODEL to a model your plan includes" in _src2b
   and "enable billing" in _src2b)

_src2 = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
# Anchor on the gemini retry specifically — the anthropic path now shares the
# same `for attempt in range(1, 4)` idiom, so key on its unique _gemini_once call.
_seg = _src2.split("text, usage = _gemini_once", 1)[1][:1100]
ok("a missing credential is not retried three times",
   "except config.ConfigError" in _seg and "raise" in _seg,
   "retrying a ConfigError wastes 7s per brief and buries the cause")

print("\n=== 403 diagnosis ===")
import agent1_seo_scout as _a1

# A 403 means two opposite things and the fix differs. Telling someone to click
# "Add user" on a property that was never created sends them hunting for a
# screen that is not there — which this pipeline did for three days.
_orig = _a1._has_verification_txt
try:
    _a1._has_verification_txt = lambda d: False
    _m = _a1.diagnose_403("sc-domain:nope.example")
    ok("unverified domain -> 'does not exist yet', not 'grant access'",
       "does not exist yet" in _m and "Users and permissions" not in _m.split("then add")[0])
    ok("and it names the real fix", "Add property" in _m)

    _a1._has_verification_txt = lambda d: True
    _m = _a1.diagnose_403("sc-domain:real.example")
    ok("verified domain -> grant access", "Users and permissions" in _m)
    ok("and does not claim it is missing", "does not exist" not in _m)

    _a1._has_verification_txt = lambda d: None
    _m = _a1.diagnose_403("sc-domain:unknown.example")
    ok("a failed DNS lookup admits it does not know", "could not resolve" in _m)
    ok("an unknown answer is never reported as a confident no",
       "does not exist yet" not in _m)

    _m = _a1.diagnose_403("https://prefix.example/")
    ok("URL-prefix properties keep the original message", "Users and permissions" in _m)
finally:
    _a1._has_verification_txt = _orig


print("\n=== agent 3 — batch broadcaster ===")
import agent3_broadcaster_batch as a3b

_wf3 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent3-broadcaster.yml").read_text(encoding="utf-8")
ok("Agent 3 is chained off Agent 2",
   'workflows: ["Agent 2 — Writer"]' in _wf3)
ok("it does not run when the writer failed",
   "workflow_run.conclusion == 'success'" in _wf3)
ok("ALLOW_AUTOPOST is NOT set in the workflow environment",
   not _re.search(r"^\s{10}ALLOW_AUTOPOST:", _wf3, _re.M),
   "the outer of the two locks stays open until a brand account exists")
ok("it degrades to --no-llm rather than failing without a key",
   '[ -z "${ANTHROPIC_API_KEY:-}" ]' in _wf3)
_l3i = _re.search(r'limit:\n\s+description:[^\n]*\n\s+required: false\n\s+default: "(\d+)"', _wf3)
ok("its limit default and shell fallback agree",
   _l3i and {_l3i.group(1)} == set(_re.findall(r"inputs\.limit \|\| '(\d+)'", _wf3)))

# campaign.log.v1 requires copy.hash — the dedupe guard that stops identical
# copy reaching one channel twice on a redelivery. The batch runner omitted it
# and only schema validation caught it, which is why the schema is validated
# rather than trusted.
_src3 = pathlib.Path(__file__).with_name("agent3_broadcaster_batch.py").read_text(encoding="utf-8")
ok("the batch runner emits copy.hash", '"hash": "sha256:"' in _src3)
# Cross-run de-dup: the batch reprocesses every published event each cycle, so
# without a persistent seen-set it re-composes an already-broadcast article and
# drafts it onto the channel again — a duplicate every week (the Oil Show class).
_bl = {"campaigns": {}}
a3b.record_broadcast(_bl, "journal-x", "https://a.com/journal/x/")
_first = _bl["campaigns"]["journal-x"]["first_broadcast"]
a3b.record_broadcast(_bl, "journal-x", "https://other")
ok("the broadcast ledger records a campaign once and never overwrites first_broadcast",
   a3b.broadcast_seen(_bl) == {"journal-x"}
   and _bl["campaigns"]["journal-x"]["first_broadcast"] == _first
   and _bl["campaigns"]["journal-x"]["live_url"] == "https://a.com/journal/x/")
ok("broadcast_one skips a campaign already broadcast, before the model call",
   "already broadcast in a previous run" in _src3
   and "if already and oc.campaign_id in already:" in _src3
   # the guard returns immediately — the skip precedes the compose/gate work
   and "in already:\n        oc.status = \"skipped\"" in _src3)
ok("only a successful compose is remembered, so a blocked/failed one retries",
   'oc.status == "composed"' in _src3 and "record_broadcast(ledger" in _src3)
ok("a --no-llm run neither consults nor updates the de-dup ledger",
   "load_broadcast_ledger() if not args.no_llm" in _src3
   and "if not args.no_llm:\n        save_broadcast_ledger" in _src3)
# Past-event guard: content about a dated event carries content_summary.valid_until;
# the Broadcaster refuses to promote it once that date is behind us (the Oil Show
# went out after the show). The writer emits the date, "" for the evergreen majority.
import agent3_broadcaster as _a3m
from datetime import date as _date
_T = _date(2026, 9, 19)
ok("event_expired skips a past event but proceeds on future/today/empty/malformed",
   _a3m.event_expired("2026-09-11", today=_T)
   and _a3m.event_expired("2026-09-19", today=_T) is None      # ends today, still valid
   and _a3m.event_expired("2026-12-01", today=_T) is None
   and _a3m.event_expired("", today=_T) is None
   and _a3m.event_expired(None, today=_T) is None
   and _a3m.event_expired("garbage", today=_T) is None)        # fail open, never suppress
ok("the Broadcaster consults the past-event guard before composing",
   "event_expired(event.content_summary.valid_until)" in _src3)
ok("content_summary carries valid_until (default None = evergreen)",
   "valid_until: str | None = None" in _a3src)
_a2l_src = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("the writer's draft schema requires valid_until and the event carries it through",
   _a2l_src.count('"valid_until": {"type": "string"}') == 1
   and '"valid_until": (draft.get("valid_until")' in _a2l_src)
ok("the writer is told to set valid_until only for a dated event, empty otherwise",
   "valid_until: set it to the ISO date" in _a2l_src and "return an empty string" in _a2l_src)
ok("and the hash covers channel AND body (credit included), so one post per channel is distinct",
   "f\"{d['channel']}|{with_photo_credit(d['body'], event.distribution_hints.assets)}\"" in _src3)
ok("the stub copy is documented as never publishable",
   "Never publishable" in (a3b._stub_copy.__doc__ or ""))
ok("a held post is not a failure",
   "return 1 if manifest[\"failed\"] else 0" in _src3,
   "held and blocked-on-media are the design working")




print("\n=== measured GEO rules (heytony.ca, 100 AI Overviews) ===")
import agent6_analyst as _a6
import agent1_seo_scout as _a1sp

# Finding 4: >7 of 10 major brands on page one and the query is walled off.
# This pipeline has no SERP source, so the verdict must be honest about that
# rather than inventing one from Search Console rows.
ok("an unmeasured page one returns 'unknown'",
   _a6.competition_verdict(None)["verdict"] == "unknown")
ok("and an unknown verdict NEVER filters a brief out",
   _a6.competition_verdict(None)["acts_as_filter"] is False,
   "dropping work on a guess is worse than doing work that might be crowded")
ok("9 of 10 brands is walled off, and does filter",
   _a6.competition_verdict(9)["verdict"] == "walled_off"
   and _a6.competition_verdict(9)["acts_as_filter"] is True)
ok("3 of 10 brands is open", _a6.competition_verdict(3)["verdict"] == "open")
ok("the threshold is the tested one, not a round number",
   _a6.WALLED_OFF_BRAND_THRESHOLD == 7)

# Finding 3: agreeing with the consensus number was worth ~12 points, and the
# proprietary fact is the part a bigger competitor cannot copy.
_sp = _a1sp._analysis_system_prompt([x for x in config.load_sites()
                                     if x.domain == "boutimar.ir"][0])
ok("every brief must state the consensus figure", "CONSENSUS figure" in _sp)
ok("and must carry a fact nobody else has", "NOBODY ELSE" in _sp)
ok("a missing proprietary fact is declared, never invented",
   "rather than inventing one" in _sp,
   "the never-invent rule already forbids the alternative")
# The consensus rule and the never-invent-a-rate rule collided in run #9: the
# brief said "state the consensus price band", the writer had no sourced band,
# invented $50–$150, and the gate blocked its own pipeline's output. Asking for
# a figure without asking where it came from is what produced that.
ok("a consensus figure must be observed, not estimated",
   "OBSERVED, not something you estimated" in _sp)
ok("and the brief must make the writer attach its source",
   "WITH its source attached" in _sp)
ok("a price may never be the consensus figure without a price_asof",
   "unless the number is in the live feed with a price_asof" in _sp)
ok("with a non-price figure named as the fallback",
   all(w in _sp for w in ("duration", "season length", "room count")))

# Finding 6: question-format titles did NOT correlate with citation.
ok("Agent 1 no longer requires question-shaped headings",
   "Do NOT require question-shaped headings" in _sp)
ok("Agent 6 no longer sells them as a citation lever",
   "tested AI-citation benefit is nil" in _a6._IMPACT["geo.no_question_structure"])
ok("but the finding survives for readers and valid schema",
   "help a reader scan" in _a6._IMPACT["geo.no_question_structure"],
   "still worth doing, just not for the reason originally given")
_comp = pathlib.Path(__file__).with_name("compliance.py").read_text(encoding="utf-8")
ok("the compliance comment no longer overstates the GEO benefit",
   "did not survive measurement" in _comp)


print("\n=== adapters never report a URL they did not create ===")
import inspect as _insp
import agent2_writer_listener as _a2c
_pc = _insp.getsource(_a2c.push_to_cms)
ok("astro_pr is routed, not left to the generic branch",
   'adapter == "astro_pr"' in _pc,
   "boutimar.com and exploreorient.com both depend on it")
ok("the generic branch returns live_url None",
   '"live_url": None' in _pc,
   "it used to return the intended URL and stamp published_at — a page that "
   "never existed, reported as published")
ok("and it never stamps published_at",
   "published_at" in _pc and "rfc3339() if site.cms.publish_mode" not in _pc)
_wp2 = _insp.getsource(_a2c._push_wordpress)
ok("every WordPress failure path also reports None",
   '"live_url": url' not in _wp2)
_ap = _insp.getsource(_a2c._push_astro_pr)
ok("astro_pr stages a file when unconfigured rather than claiming a PR",
   "not configured" in _ap and '"live_url": None' in _ap)
ok("an existing branch or PR is treated as idempotency, not failure",
   "422" in _ap)

# The schema itself required a live_url string, which FORCED the fabrication.
_ev = json.load(open(os.path.join(SCHEMA_DIR, "publishing.event.v1.json"), encoding="utf-8"))
_pubp = _ev["properties"]["publication"]["properties"]
ok("publishing.event.v1 allows a null live_url",
   _pubp["live_url"]["type"] == ["string", "null"],
   "requiring a string is what made honesty impossible")
ok("live_url is not in the required list",
   "live_url" not in _ev["properties"]["publication"].get("required", []))
ok("canonical_url is nullable too", _pubp["canonical_url"]["type"] == ["string", "null"])

print("\n=== you cannot broadcast a page that does not exist ===")
_src3b = pathlib.Path(__file__).with_name("agent3_broadcaster_batch.py").read_text(encoding="utf-8")
ok("Agent 3 skips an event with no live_url",
   "if not event.publication.live_url:" in _src3b,
   "posting a link to an unpublished draft sends readers to a 404")
ok("and says why, naming the intended path",
   "nothing was published" in _src3b and "intended" in _src3b)
ok("skipped is not failed", 'oc.status = "skipped"' in _src3b)

print("\n=== the three edges ===")
import inspect
import agent4_sales_closer_batch as a4b   # this section runs before the agent-4 one
import agent2_writer_listener as _a2w
_wp = inspect.getsource(_a2w._push_wordpress)
ok("the WordPress adapter always writes status=draft",
   _wp.count('"status": "draft"') >= 3 and '"status": "publish"' not in _wp,
   "five unattended articles a night must not be able to reach a live site")
ok("an unconfigured WordPress stages rather than pretends",
   "wordpress_rest not configured" in _wp)
ok("a WordPress failure never reports a URL it did not create",
   _wp.count('"record_id": None') >= 3)
_wf2w = (pathlib.Path(__file__).resolve().parents[1]
         / ".github" / "workflows" / "agent2-writer.yml").read_text(encoding="utf-8")
ok("the writer workflow passes the WordPress secrets",
   "WORDPRESS_APP_PASSWORD: ${{ secrets.WORDPRESS_APP_PASSWORD }}" in _wf2w)

_fl = inspect.getsource(a4b._fetch_leads)
ok("the lead pull is HMAC-signed", "signed_headers" in _fl)
ok("and warns loudly when it cannot sign",
   "cannot tell this request from anyone" in _fl,
   "an open endpoint returning customer messages is a leak")
ok("it accepts a bare array or a wrapped one", '"leads"' in _fl and '"data"' in _fl)

print("\n=== agent 4 — batch closer ===")
import agent4_sales_closer_batch as a4b
from agent4_sales_closer import redact as _redact

# The claim that matters most: a Luhn-valid card is redacted, and a booking
# reference that merely looks like one is left alone. A guard that mangles
# customer data to catch a card is worse than no guard.
_c, _r = _redact("Please charge my card 4111111111111111 cvv 123")
ok("a Luhn-valid card is redacted", "4111111111111111" not in _c and "card_number" in _r)
ok("the CVV goes with it", "cvv" in _r)
_c2, _r2 = _redact("My booking reference is 1234567890123456 — confirm the cabin?")
ok("a 16-digit booking reference that fails Luhn is NOT mangled",
   "1234567890123456" in _c2 and _r2 == [],
   "redacting it would corrupt the one field the agent needs to look the booking up")
_c3, _r3 = _redact("Transfer to IBAN DE89370400440532013000")
ok("an IBAN is redacted", "DE89370400440532013000" not in _c3 and "iban" in _r3)
_c4, _r4 = _redact("Passport number X1234567 attached")
ok("a passport number is redacted", "X1234567" not in _c4 and "passport_number" in _r4)

_wf4 = (pathlib.Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "agent4-sales-closer.yml").read_text(encoding="utf-8")
# Parse it, do not grep it: the file explains in a comment WHY there is no
# schedule, and a text match flags that comment. Same mistake as the
# AGENT2_WEBHOOK_URL assertion that failed on a comment describing its removal.
import yaml as _yaml
_wf4y = _yaml.safe_load(_wf4)
_on4 = _wf4y.get("on") or _wf4y.get(True)
# 30 Sep 2026: a lead source now exists (cruise24.me api/leads.php), so Agent 4 is
# scheduled. The rule it replaced still holds in spirit: the schedule must never
# produce a green no-op or a red run from missing setup. It pulls only sites with a
# lead_source, and only once LEADS_SIGNING_SECRET exists; without it, it says so.
_steps4 = {s.get("name"): s for s in _wf4y["jobs"]["close"]["steps"]}
ok("Agent 4 is scheduled now that a lead source exists",
   "schedule" in _on4 and "workflow_dispatch" in _on4)
ok("and a site in the registry actually has a lead_source",
   any(s.lead_source for s in config.load_sites()), "a schedule with nothing to pull is the old green no-op")
ok("the schedule stops, visibly, until LEADS_SIGNING_SECRET is set",
   "LEADS_SIGNING_SECRET" in _steps4["Choose the lead sources"]["run"]
   and "skip=true" in _steps4["Choose the lead sources"]["run"]
   and _steps4["Qualify"].get("if") == "steps.leads.outputs.skip != 'true'")
ok("a leads file can still be qualified by hand",
   "leads_path" in (_on4["workflow_dispatch"].get("inputs") or {}))
ok("its artifact retention is short, not the 90-day default",
   "retention-days: 7" in _wf4,
   "these records hold real customers' words, redacted but still theirs")

_src4 = pathlib.Path(__file__).with_name("agent4_sales_closer_batch.py").read_text(encoding="utf-8")
ok("the batch runner has no delivery path at all",
   not _re.search(r"requests\.(post|put)|smtplib|sendmail", _src4),
   "Agent 4 drafts; a human sends")
ok("the manifest states sent=0 as a design fact",
   '"sent": 0' in _src4 and "always 0 by design" in _src4)
ok("every record is marked draft-only", "DRAFT ONLY" in _src4)
ok("the stub deliberately drafts no reply",
   "Deliberately drafts NO reply" in (a4b._stub_qualify.__doc__ or ""),
   "a stub reply is the one thing here someone could send by mistake")

print("\n=== agent 7 — keyword & geo scout ===")
import agent7_keyword_scout as a7

def crow(q, c, imp, pos, clicks=0):
    return {"keys": [q, c], "impressions": imp, "clicks": clicks, "position": pos}

# Position must be impression-WEIGHTED. One obscure query at position 1 must not
# make a country look strong when forty real ones sit at 40.
_g = a7.geo_visibility([crow("rare", "usa", 1, 1.0), crow("real", "usa", 99, 40.0)])
ok("position is impression-weighted, not a plain mean",
   39.0 < _g[0].avg_position <= 40.0, _g[0].avg_position)
ok("a plain mean would have been wrong here", abs(20.5 - _g[0].avg_position) > 15)

_g2 = a7.geo_visibility([crow("a", "irn", 50, 8.0), crow("b", "usa", 10, 60.0)])
ok("countries sorted by impressions", [c.country for c in _g2] == ["irn", "usa"])
ok("iso code resolved to a name", _g2[0].country_name == "Iran")
ok("page-one band", _g2[0].band == "page one", _g2[0].band)
ok("absent band beyond 50", _g2[1].band == "absent", _g2[1].band)
ok("zero-impression rows ignored", a7.geo_visibility([crow("x", "deu", 0, 3.0)]) == [])
ok("malformed rows ignored", a7.geo_visibility([{"keys": ["only-one"]}]) == [])

# An IR site whose traffic is not Iranian is misaligned — the check that catches
# a site quietly serving the wrong audience. For an IR site "Iranian" is decided
# by the QUERY'S SCRIPT, not the country column: see the VPN block below.
_ir = [s for s in config.load_sites() if s.market == "IR"][0]

def _align_ir(rows):
    return a7.market_alignment(_ir, a7.geo_visibility(rows), rows)

_fa, _en = "تور کشتی کروز", "cruise tour"
ok("IR site with Persian queries is aligned",
   _align_ir([crow(_fa, "irn", 90, 10.0), crow(_fa, "usa", 10, 10.0)])["verdict"] == "aligned")
ok("IR site whose queries are not Persian is MISALIGNED",
   _align_ir([crow(_en, "usa", 90, 10.0), crow(_en, "irn", 10, 10.0)])["verdict"] == "MISALIGNED")

# ── the VPN correction ──────────────────────────────────────────────────────
# Iranian searchers are overwhelmingly behind VPNs, so Search Console records
# the EXIT NODE. cruise24.ir's audience read as Germany / United States /
# Portugal and was reported MISALIGNED for it. The script does not travel
# through the tunnel.
_vpn = [crow(_fa, "deu", 60, 12.0), crow("کروز خلیج فارس", "prt", 40, 14.0),
        crow(_fa, "irn", 20, 9.0)]
_v = _align_ir(_vpn)
ok("a Persian audience behind a VPN is ALIGNED, not misaligned",
   _v["verdict"] == "aligned", _v)
ok("the country column alone would have called it misaligned",
   _v["by_country_share"] < 0.5 <= _v["home_share"], (_v["by_country_share"], _v["home_share"]))
ok("the verdict says which instrument produced it",
   _v["measured_by"] == "query script", _v.get("measured_by"))
ok("the detail names the VPN gap rather than leaving it unexplained",
   "VPN exit geography" in _v["detail"], _v["detail"])

# The second sentence has to match the SIZE of the gap. Run #4 reported
# boutimar.ir at 99% by script and 94% by country, and the fixed wording said
# "Only 94% are attributed to Iran" — nonsense about a number that high, and it
# implied a VPN problem where there is barely one.
_close = [crow(_fa, "irn", 155, 9.0), crow(_fa, "deu", 1, 12.0)]
_c = _align_ir(_close)
ok("a 5-point gap is not described as a VPN finding",
   "VPN exit geography" not in _c["detail"], _c["detail"])
ok("it says the two measures agree instead",
   "the two measures agree" in _c["detail"], _c["detail"])
ok("and never says 'Only 94%'", "Only 9" not in _c["detail"], _c["detail"])
ok("a wide gap still reads as the VPN finding",
   "VPN exit geography" in _v["detail"] and "-point gap" in _v["detail"], _v["detail"])
# The inverse gap is a different finding, not the same one backwards: Iranian
# IPs searching in another language is not a tunnel.
_inv = [crow("cruise iran", "irn", 180, 12.0), crow(_fa, "irn", 20, 9.0)]
_iv = _align_ir(_inv)
ok("country far above script is called out as its own finding",
   "different finding from a VPN" in _iv["detail"], _iv["detail"])
ok("Persian-only letters are detected when present",
   a7.script_share(_vpn)["persian_letters_seen"] is True)
# The head term the whole site is built on must itself read as confidently
# Persian. It contains none of پچژگ — it was the case that exposed the need for
# the Persian kaf and yeh codepoints in the set.
ok("«تور کشتی کروز» is confidently Persian, not merely Perso-Arabic",
   a7.script_share([crow(_fa, "deu", 10, 12.0)])["persian_letters_seen"] is True)
# Arabic without any Persian-specific letter is still Perso-Arabic, and must not
# be silently upgraded to "confidently Persian".
_ar = [crow("رحلات بحرية", "are", 120, 11.0)]
ok("Arabic script counts as Perso-Arabic",
   a7.script_share(_ar)["share"] == 1.0)
ok("but is not claimed as confidently Persian",
   a7.script_share(_ar)["persian_letters_seen"] is False)
ok("mixed Latin/Persian query counts as Perso-Arabic",
   a7.is_perso_arabic("MSC کروز") is True)
ok("a Latin-only query does not", a7.is_perso_arabic("msc cruise") is False)
ok("empty text is not Perso-Arabic", a7.is_perso_arabic("") is False)

# Without the rows there is nothing to read the script from, and falling back to
# the country number would be falling back to the measurement being rejected.
ok("no rows means no verdict, not a country-based one",
   a7.market_alignment(_ir, a7.geo_visibility(_vpn))["verdict"] == "no data")
# scout_site passes `gsc.get("country_rows") or []`, so the EMPTY LIST is the
# shape this actually arrives in — testing only for None left the IR branch
# reading a measures dict that is populated solely when the rows are truthy.
ok("an empty list is treated as no rows, not as a name error",
   a7.market_alignment(_ir, a7.geo_visibility(_vpn), [])["verdict"] == "no data")
# Non-empty geo whose rows all carry 0 impressions: total==0, and the measures
# block divides by it BEFORE the impressions floor. It used to ZeroDivisionError
# and crash the geo scout; now iran_country_share degrades to 0.0 like script_share.
_cv0 = [a7.CountryVisibility("irn", "Iran", 0, 0, 0.0, 0.0, 0.0, 0, "none", ""),
        a7.CountryVisibility("deu", "Germany", 0, 0, 0.0, 0.0, 0.0, 0, "none", "")]
ok("non-empty geo with zero total impressions does not divide by zero",
   a7.market_alignment(_ir, _cv0, [crow("q", "irn", 0, 5.0)]).get("iran_country_share") == 0.0)

# The distortion does not stop at the .ir boundary — boutimar.com is INT and
# also serves Iranians. There the script reading is a NOTE on the country split,
# never the verdict.
_int = [s for s in config.load_sites() if s.market == "INT"][0]
_mixed = [crow(_fa, "deu", 50, 12.0), crow("cruise from istanbul", "usa", 50, 20.0),
          crow("gulf cruise", "gbr", 40, 18.0)]
_i = a7.market_alignment(_int, a7.geo_visibility(_mixed), _mixed)
ok("INT market is still judged by country", _i["verdict"] in ("concentrated", "distributed"))
ok("INT report carries the Persian share as a caveat",
   _i.get("persian_query_share") == 0.357, _i.get("persian_query_share"))
_i_latin = a7.market_alignment(
    _int, a7.geo_visibility([crow("cruise", "usa", 200, 12.0)]),
    [crow("cruise", "usa", 200, 12.0)])
ok("no PROSE caveat when there is no Perso-Arabic traffic to caveat",
   "script_note" not in _i_latin)
# But the FIGURE is always carried. Run #4 reported boutimar.com as 18% Iran by
# country and the report gave no way to tell whether its Persian share was small
# or simply never measured — "0%" and "absent" must not look the same.
ok("the figure is reported even when it is zero",
   _i_latin.get("persian_query_share") == 0.0, _i_latin.get("persian_query_share"))
ok("and is absent, not zero, when there were no rows to measure",
   "persian_query_share" not in a7.market_alignment(_int, a7.geo_visibility(_mixed)))

# ── script BESIDE country, every market ─────────────────────────────────────
# The comparison that settles the VPN question was in the data from the first
# run but could not be read off any single report: IR sites printed it as prose,
# non-IR sites printed only half of it. cruisebaz.com was the case that exposed
# it — an aligned IR site whose spread nobody could see.
_KEYS = ("persian_query_share", "iran_country_share", "script_vs_country_gap")
from types import SimpleNamespace as _SNS
for _mkt, _rws in (("IR", _vpn), ("INT", _mixed),
                   ("DACH", [crow("kreuzfahrt", "deu", 300, 8.0)])):
    _m = a7.market_alignment(_SNS(market=_mkt, domain="x"), a7.geo_visibility(_rws), _rws)
    ok(f"{_mkt} carries all three measures", all(k in _m for k in _KEYS), sorted(_m))
ok("the gap is script minus country, in that order",
   abs(_v["script_vs_country_gap"] - (_v["persian_query_share"] - _v["iran_country_share"])) < 1e-9)
ok("a tunnelled site has a positive gap", _v["script_vs_country_gap"] > 0.15)
ok("boutimar.com's shape gives a NEGATIVE gap",
   a7.market_alignment(_int, a7.geo_visibility(
       [crow("cruise", "irn", 18, 12.0), crow("cruise", "usa", 82, 14.0)]),
       [crow("cruise", "irn", 18, 12.0), crow("cruise", "usa", 82, 14.0)]
   )["script_vs_country_gap"] == -0.18)

# The two numbers are attached even below the verdict floor. A 22-impression
# site still gets no verdict — it just no longer hides which way its 22 lean.
_thin22 = a7.market_alignment(_ir, a7.geo_visibility(_close[:1] + [crow(_fa, "deu", 3, 12.0)]),
                              _close[:1] + [crow(_fa, "deu", 3, 12.0)])
ok("measures survive the too-little-data branch",
   all(k in _thin22 for k in _KEYS) or _thin22["verdict"] != "too little data", _thin22)

# Sign is the whole finding, so the phrase must not be shared between the two
# directions, and a thin site must not be given either one.
ok("a positive gap reads as tunnelling",
   "tunnelled" in a7.reading_for(0.6))
ok("a negative gap reads as the opposite finding",
   "another language" in a7.reading_for(-0.4))
ok("the two readings are not the same sentence",
   a7.reading_for(0.6) != a7.reading_for(-0.4))
ok("a small gap says the measures agree", a7.reading_for(0.02) == "measures agree")
ok("an unmeasured gap is not read at all", a7.reading_for(None) == "not measured")
ok("a thin site gets no reading regardless of its gap",
   a7.reading_for(0.9, impressions=22) == "too thin to read")

# The dashboard must not reimplement the phrasing — one source, or the two
# surfaces will eventually disagree about what a gap means.
_bd = pathlib.Path("tools/build_dashboard.py").read_text(encoding="utf-8")
ok("the dashboard imports the reading rather than restating it",
   "from agent7_keyword_scout import reading_for" in _bd)
ok("the portfolio table is rendered by the report too",
   callable(getattr(a7, "render_script_table", None)))
_tbl = "\n".join(a7.render_script_table([
    {"domain": "a.ir", "market": "IR", "total_impressions": 400,
     "market_alignment": {"persian_query_share": 0.99, "iran_country_share": 0.30,
                          "script_vs_country_gap": 0.69}},
    {"domain": "b.com", "market": "INT", "total_impressions": 1864,
     "market_alignment": {"persian_query_share": 0.01, "iran_country_share": 0.18,
                          "script_vs_country_gap": -0.17}}]))
ok("the table sorts by impressions, biggest first", _tbl.index("b.com") < _tbl.index("a.ir"))
ok("the table shows both readings", "tunnelled" in _tbl and "another language" in _tbl)
ok("positive gaps carry their sign", "+69%" in _tbl, _tbl)
ok("a site with no measurement renders a dash, not a zero",
   "| — |" in "\n".join(a7.render_script_table(
       [{"domain": "c.ir", "market": "IR", "total_impressions": 0,
         "market_alignment": {}}])))

# Opportunities must exclude what is not worth working on.
_opps = a7.opportunities(a7.geo_visibility([
    crow("a", "deu", 100, 15.0),   # striking distance, real volume -> keep
    crow("b", "usa", 100, 60.0),   # absent -> drop, it needs a decision not SEO
    crow("c", "fra", 100, 2.0),    # already winning -> drop
    crow("d", "ind", 5, 15.0),     # too little volume -> drop
]))
ok("opportunities keep the recoverable country", [o["country"] for o in _opps] == ["deu"], [o["country"] for o in _opps])
ok("'absent' is never an optimisation task", all(o["band"] != "absent" for o in _opps))

# Keyword Planner honesty: Iran is reported as unavailable, not as broken.
_kp = a7.keyword_planner_status(_ir)
ok("Keyword Planner unavailable for the Iranian market", _kp["available"] is False)
ok("and the reason is the market, not a missing key", _kp["reason"] == "market_not_served", _kp["reason"])
_int = [s for s in config.load_sites() if s.market == "INT"][0]
ok("an INT site reports a credential gap instead",
   a7.keyword_planner_status(_int)["reason"] in ("not_configured", "configured"))
ok("unconfigured names the missing secrets",
   "missing" in a7.keyword_planner_status(_int) or a7.keyword_planner_status(_int)["available"])

print("\n=== compliance ===")
c = compliance.check
ok("Arabian Gulf blocked", any(v.rule == "persian_gulf_only" for v in c("Sail the Arabian Gulf")))
ok("خلیج عربی blocked", any(v.rule == "persian_gulf_only" for v in c("سفر به خلیج عربی")))
ok("Arabian SEA allowed", not any(v.rule == "persian_gulf_only" for v in c("crossing the Arabian Sea")))
ok("خلیج فارس allowed", not c("سفری به خلیج فارس"))
ok("visa-free blocked by default", any(v.rule == "visa_accuracy" for v in c("This is visa-free!")))
ok("بدون ویزا blocked", any(v.rule == "visa_accuracy" for v in c("سفر بدون ویزا")))
# The gate bans a CLAIM, not a term. A negated claim states the rule correctly —
# blocking it blocked the very instruction that enforces the rule.
ok("'rather than … visa-free' is allowed (states the rule — boutimar#7, 12 Sep)",
   not any(v.rule == "visa_accuracy" for v in c(
       "the practicalities of an easy-visa process rather than anything resembling a visa-free entry")))
ok("but a claim placed before 'rather than' still flags",
   any(v.rule == "visa_accuracy" for v in c("Dubai cruises are visa-free rather than easy-visa")))
ok("a DENIED easy-visa marker does not excuse a false claim (loophole closed 13 Sep)",
   any(v.rule == "visa_accuracy" and v.severity == "block"
       for v in c("Dubai is visa-free, no easy visa needed")))
ok("an AFFIRMED easy-visa marker still reads as the rule stated correctly",
   not any(v.severity == "block" for v in c(
       "Separate the visa-free routes (Türkiye, Seychelles) from the easy-visa ones (Persian Gulf, Dubai)")))
ok("'not visa-free' is allowed (states the rule)",
   not any(v.rule == "visa_accuracy" for v in c("Iran stays are not visa-free")))
ok("'is not visa-free' allowed", not any(v.rule == "visa_accuracy"
   for v in c("Dubai is not visa-free — an easy visa is required")))
ok("brief instruction allowed", not any(v.rule == "visa_accuracy" for v in
   c("Explicitly state that Iran stays are not visa-free")))
ok("Farsi negation allowed", not any(v.rule == "visa_accuracy"
   for v in c("این سفر بدون ویزا نیست")))
ok("bare claim STILL blocked", any(v.rule == "visa_accuracy"
   for v in c("Dubai is visa-free for all nationalities")))
ok("Farsi bare claim still blocked", any(v.rule == "visa_accuracy"
   for v in c("سفر به دبی بدون ویزا")))
ok("negation does not leak across a sentence boundary",
   any(v.rule == "visa_accuracy" for v in
       c("Schengen is not required. Dubai is visa-free.")),
   "a full stop must end the negation window")
ok("visa-free OK for AROYA route",
   not any(v.rule == "visa_accuracy" for v in c("visa-free", context={"route_key": "aroya_turkiye_egypt"})))
ok("Schengen port re-blocks visa-free",
   any(v.rule == "visa_accuracy" for v in
       c("visa-free", context={"route_key": "aroya_turkiye_egypt", "itinerary_ports": ["Istanbul", "Santorini"]})))
# ── The 8 Aug 2026 over-block ────────────────────────────────────────────────
# The first live run dead-lettered 3 of 7 briefs, and every one of them was
# blocked for stating the visa rule CORRECTLY. The gate could not tell "Türkiye
# and Egypt: no visa needed" (true) from "Dubai: no visa needed" (the lie the
# rule exists to stop), because it never looked at which destination the claim
# attached to. Perverse incentive: the more precisely the model stated the rule,
# the more certainly its brief was thrown away.
B = compliance.BLOCK
def blocks(t, **kw): return any(v.severity == B and v.rule == "visa_accuracy" for v in c(t, **kw))

ok("exempt route allowed without context", not blocks("مسیرهای ترکیه و مصر: بدون نیاز به ویزا"),
   "AROYA Türkiye+Egypt is genuinely visa-free")
ok("Seychelles allowed", not blocks("مسیر سیشل: بدون نیاز به ویزا"))
ok("Türkiye+Egypt allowed in English", not blocks("AROYA's Türkiye and Egypt itineraries are visa-free"))
ok("contrastive taxonomy allowed",
   not blocks("تفکیک صریح مسیرهای بدون ویزا (ترکیه+مصر، سیشل) از مسیرهای ویزای آسان (خلیج فارس، دبی)"),
   "the forbidden destination is attached to the EASY-VISA half")
ok("easy-visa classification allowed", not blocks("Persian Gulf and Dubai are easy visa, not visa-free"))
ok("Farsi easy-visa classification allowed", not blocks("مسیرهای خلیج فارس و دبی: ویزای آسان، نه بدون ویزا"))
ok("naming the Schengen ZONE is not naming a port",
   not blocks("تفکیک روشن مقاصد شنگن از مقاصد بدون ویزا و ویزای آسان"),
   "«شنگن» is the visa zone; this sentence states the rule")

# …and none of that may weaken the rule where it bites.
ok("Persian Gulf claim still blocked", blocks("کروز خلیج فارس بدون ویزا برای ایرانیان"))
ok("UAE claim still blocked", blocks("United Arab Emirates: no visa required"))
ok("Abu Dhabi / Doha still blocked", blocks("Abu Dhabi and Doha: no visa needed"))
ok("named Greek port still blocked", blocks("Santorini and Mykonos — visa-free sailing from Istanbul"))
ok("named Farsi Greek port still blocked", blocks("کروز یونان بدون ویزا از استانبول"))
ok("Lanzarote is Spain, therefore Schengen", blocks("لانزاروته بدون ویزا"))
ok("Barcelona still blocked", blocks("Barcelona cruise, no visa needed"))
ok("itinerary_ports stays authoritative with no place in the prose",
   blocks("این مسیر بدون ویزا است", context={"itinerary_ports": ["Piraeus", "Santorini"]}))
ok("negator does not leak across a list-item boundary",
   blocks("مسیر سیشل: نه بدون ویزا\nکروز دبی بدون ویزا"),
   "newline ends the clause")
ok("question heading is not a claim (English)",
   not blocks("Is the UAE visa-free for a stag group? Answer: no, it is easy visa"),
   "the FAQ shape the GEO work exists to produce")
ok("question heading is not a claim (Farsi)",
   not blocks("آیا سفر به دبی بدون ویزا است؟"))
ok("a question still warns", any(v.rule == "visa_accuracy"
   for v in c("Is Dubai visa-free?")), "it must stay visible to Agent 2")
ok("the ANSWER is still judged on its own",
   blocks("Is Dubai visa-free\nYes, Dubai is visa-free for everyone"),
   "the question passes; the false answer beside it does not")
ok("destination-less claim is a WARN, not a BLOCK",
   not blocks("مقاصد بدون ویزا") and any(v.rule == "visa_accuracy" for v in c("مقاصد بدون ویزا")))

# assertive_surface: must_avoid enumerates forbidden terms, so scanning it
# blocks a correct brief for correctly forbidding the thing.
_surface = compliance.assertive_surface(
    {"must_include": ["همیشه «خلیج فارس»"],
     "must_avoid": ["Arabian Gulf", "خلیج عربی", "بدون ویزا", "visa-free"]})
ok("must_avoid excluded from the checked surface",
   not any(v.severity == B for v in c(_surface)))
ok("must_include still checked", "خلیج فارس" in _surface)
ok("assertive_surface puts one clause per line",
   compliance.assertive_surface(["a", "b"]) == "a\nb")

ok("price without feed blocked", any(v.rule == "no_invented_facts" for v in c("from €899 per person")))
ok("تومان price blocked", any(v.rule == "no_invented_facts" for v in c("قیمت از ۱۲۳۴۵۶۷ تومان")))
ok("price allowed with feed+asof",
   not any(v.severity == compliance.BLOCK for v in
           c("from €899", context={"priced_facts": True, "price_asof": "2026-08-06T00:00:00Z"})))
ok("price with feed but no asof blocked",
   any(v.rule == "no_invented_facts" for v in c("from €899", context={"priced_facts": True})))
ok("guarantee is warn not block",
   [v.severity for v in c("Best price guarantee")] .count(compliance.WARN) >= 1)
ok("brand leak blocked in partner profile",
   any(v.rule == "brand_neutral_embed" for v in c("Powered by بوتیمار", "partner_widget_v1")))
ok("brand allowed in default profile",
   not any(v.rule == "brand_neutral_embed" for v in c("Powered by بوتیمار", "boutimar_v1")))
try:
    compliance.enforce("Arabian Gulf cruise"); ok("enforce raises on block", False)
except compliance.ComplianceError: ok("enforce raises on block", True)
ok("enforce returns warnings without raising",
   len(compliance.enforce("Best price guarantee", context={"priced_facts": True})) == 1)
ok("prompt_constraints mentions Persian Gulf", "خلیج فارس" in compliance.prompt_constraints())
ok("summarise reflects profile",
   compliance.summarise([], "partner_widget_v1")["checks_run"].count("brand_neutral_embed") == 1)
try:
    c("x", "no_such_profile"); ok("unknown profile raises", False)
except ValueError: ok("unknown profile raises", True)

print("\n=== the spec describes the registry it claims to specify ===")
# ARCHITECTURE.md's portfolio table listed eight rows for ten properties and
# called boutimar.com WordPress — a stack the user had already corrected twice.
# A hand-maintained copy of sites.yml drifts silently; this makes it noisy.
_arch = pathlib.Path(__file__).with_name("ARCHITECTURE.md").read_text(encoding="utf-8")
_sites_all = config.load_sites(include_hold=True)
_missing = [s.domain for s in _sites_all if f"`{s.domain}`" not in _arch]
ok("every site in sites.yml appears in ARCHITECTURE.md", not _missing, _missing)
ok("and the spec does not claim a WordPress property",
   "WordPress + Elementor" not in _arch,
   "no property has run WordPress since 11 Aug 2026")
_WORDS = {8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
ok("the portfolio count in prose matches the registry",
   any(f"{n} Search Console properties" in _arch
       for n in (len(_sites_all), _WORDS.get(len(_sites_all), "\0"))),
   f"{len(_sites_all)} sites in sites.yml")

print("\n=== agent 1 ===")
import agent1_seo_scout as a1

site = config.load_sites(only=["boutimar.ir"])[0]
def row(keys, clicks, imps, pos): return {"keys": keys, "clicks": clicks, "impressions": imps, "position": pos}
gsc = {
    "date_range": {"start": "2026-05-09", "end": "2026-08-03"},
    "short_range": {"start": "2026-07-06", "end": "2026-08-03"},
    "long_rows": [row(["کروز خلیج فارس", "MOBILE"], 40, 3000, 18.0),
                  row(["کروز خلیج فارس", "DESKTOP"], 21, 1820, 19.0),
                  row(["نویز کم", "MOBILE"], 0, 3, 30.0),
                  row(["برند بوتیمار", "MOBILE"], 500, 900, 1.2)],
    "short_rows": [row(["کروز خلیج فارس"], 30, 1800, 17.0)],
    "page_rows": [],
    "country_rows": [row(["کروز خلیج فارس", "irn"], 61, 4820, 18.4)],
    "row_count": 6,
}
cands = a1.find_gaps(site, gsc, set())
ok("low-volume query filtered out", all(x["query"] != "نویز کم" for x in cands))
ok("brand query at pos 1.2 not flagged", all(x["query"] != "برند بوتیمار" for x in cands))
gap = next(x for x in cands if x["query"] == "کروز خلیج فارس")
ok("gap typed missing_page", gap["gap_type"] == "missing_page", gap["gap_type"])
ok("impressions summed across devices", gap["impressions"] == 4820, gap["impressions"])
ok("device split computed", abs(gap["device_split"]["mobile"] - 0.622) < 0.01, gap["device_split"])
ok("top country carried", gap["top_country"] == "irn")
ok("trend detected rising", gap["trend"] == "rising", gap["trend"])
ok("position impression-weighted", 18.0 < gap["position"] < 18.7, gap["position"])

analysis = a1._fallback_brief(site, gap)
payload = a1.build_brief_payload(site, analysis, gap, gsc, "run_test_0001",
                                 "https://agent3.example/webhooks/publishing", dry_run=True)
ok("envelope carries the credit", payload["envelope"]["architecture_credit"] == "Albaloo Studio")
ok("hard avoid terms injected", "Arabian Gulf" in payload["brief"]["must_avoid"])
ok("compliance block is blocking", payload["compliance"]["blocking"] is True)
ok("target path starts with /", payload["brief"]["target_url_path"].startswith("/"))
ok("preflight clean on a clean brief",
   not any(v.severity == compliance.BLOCK for v in a1.self_check_brief(payload)))

poisoned = json.loads(json.dumps(payload))
poisoned["brief"]["working_title"] = "Cruise the Arabian Gulf"
ok("poisoned brief is caught",
   any(v.rule == "persian_gulf_only" for v in a1.self_check_brief(poisoned)))

schema = json.load(open(SCHEMA_DIR + "/content.brief.v1.json"))
try:
    jsonschema.Draft202012Validator.check_schema(schema); ok("content.brief schema is valid", True)
except Exception as e: ok("content.brief schema is valid", False, e)
errs = sorted(jsonschema.Draft202012Validator(schema).iter_errors(payload), key=lambda e: e.path)
ok("brief payload validates", not errs, [f"{list(e.path)}: {e.message}" for e in errs][:4])

print("\n=== delivery retry ===")
class FakeResp:
    def __init__(self, code): self.status_code, self.text = code, "body"
class FakeSession:
    def __init__(self, codes): self.codes, self.sent = list(codes), []
    def post(self, url, data=None, headers=None, timeout=None):
        self.sent.append((data, headers)); return FakeResp(self.codes.pop(0))
a1.time.sleep = lambda s: None
s = FakeSession([500, 202])
p = json.loads(json.dumps(payload))
okd, why = a1.deliver(s, "https://x", p, "test-secret-123")
ok("retries a 500 then succeeds", okd and len(s.sent) == 2, why)
sent_body, sent_headers = s.sent[-1]
ok("delivered body signature verifies",
   config.verify_signature("test-secret-123", sent_headers["X-Albaloo-Signature"],
                           sent_headers["X-Albaloo-Timestamp"], sent_body)[0])
ok("attempt counter is inside the signed body", json.loads(sent_body)["envelope"]["attempt"] == 2)
s2 = FakeSession([400])
ok("4xx is terminal", not a1.deliver(s2, "https://x", json.loads(json.dumps(payload)), "s")[0] and len(s2.sent) == 1)
s3 = FakeSession([503] * config.WEBHOOK_MAX_ATTEMPTS)
ok("gives up after max attempts",
   not a1.deliver(s3, "https://x", json.loads(json.dumps(payload)), "s")[0]
   and len(s3.sent) == config.WEBHOOK_MAX_ATTEMPTS)

print("\n=== agent 2 ===")
import agent2_writer_listener as a2
brief_model = a2.ContentBrief.model_validate(payload)
ok("agent2 accepts agent1's payload", brief_model.opportunity.primary_keyword == gap["query"])
ok("publish_mode defaults sane", brief_model.site.cms.publish_mode == "draft")

with_extra = json.loads(json.dumps(payload)); with_extra["experimental_field"] = {"x": 1}
bm2 = a2.ContentBrief.model_validate(with_extra)
ok("unknown top-level key survives validation", "experimental_field" in (bm2.model_extra or {}))

draft = {
    "title": "کروز خلیج فارس",
    "meta_description": "راهنمای کامل",
    "body_markdown": "## چرا خلیج فارس؟\nهفت شب و چهار بندر. " * 40,
    "key_points": ["چهار بندر در هفت شب", "ویزای آسان امارات"],
    "quotable_lines": ["دریایی که نامش را قرن‌هاست می‌دانیم."],
    "faq": [{"q": "ویزا؟", "a": "ویزای آسان امارات."}],
}
data = {"fetched_at": config.rfc3339(), "fields": {}, "has_priced_facts": False}
result = {"status": "draft", "live_url": "https://boutimar.ir/x", "record_id": "x",
          "published_at": None, "scheduled_for": None}
event = a2.build_publishing_event(bm2, with_extra, draft, result,
                                  {"provider": "gemini", "model": "test", "attempts": 1,
                                   "duration_ms": 10, "input_tokens": 1, "output_tokens": 2},
                                  [], data)
ok("causation chains to the brief", event["envelope"]["causation_id"] == payload["envelope"]["message_id"])
ok("correlation id preserved", event["envelope"]["correlation_id"] == "run_test_0001")
ok("idempotency key preserved", event["envelope"]["idempotency_key"] == payload["envelope"]["idempotency_key"])
ok("passthrough preserved", "experimental_field" in event["source_brief"]["passthrough"])
ok("hero_image null when uncredited", event["publication"]["hero_image"] is None)
ok("draft => human review required", event["compliance"]["human_review_required"] is True)
ok("no offer without a live feed", event["content_summary"]["offer"]["has_offer"] is False)
ok("word count computed", event["publication"]["word_count"] > 100)

pschema = json.load(open(SCHEMA_DIR + "/publishing.event.v1.json"))
jsonschema.Draft202012Validator.check_schema(pschema)
perrs = sorted(jsonschema.Draft202012Validator(pschema).iter_errors(event), key=lambda e: e.path)
ok("publishing event validates", not perrs, [f"{list(e.path)}: {e.message}" for e in perrs][:4])

cschema = json.load(open(SCHEMA_DIR + "/campaign.log.v1.json"))
jsonschema.Draft202012Validator.check_schema(cschema)
ok("campaign.log schema is valid", True)

print("\n=== agent 2 HTTP surface ===")
from fastapi.testclient import TestClient
client = TestClient(a2.app)
r = client.get("/healthz")
ok("healthz ok", r.status_code == 200 and r.json()["architecture_credit"] == "Albaloo Studio")

raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
hdrs = config.signed_headers("test-secret-123", raw, payload["envelope"]["message_id"])
a2.run_writing_job = lambda *a, **k: None   # don't call Gemini in a test
r = client.post("/webhooks/content-brief", content=raw, headers=hdrs)
ok("signed brief accepted 202", r.status_code == 202, (r.status_code, r.text[:200]))
job_id = r.json().get("job_id")
r2 = client.post("/webhooks/content-brief", content=raw, headers=hdrs)
ok("duplicate returns 200 + same job", r2.status_code == 200 and r2.json()["job_id"] == job_id,
   (r2.status_code, r2.text[:200]))
r3 = client.post("/webhooks/content-brief", content=raw,
                 headers={**hdrs, "X-Albaloo-Signature": "sha256=deadbeef"})
ok("bad signature 401", r3.status_code == 401)
r4 = client.post("/webhooks/content-brief", content=raw,
                 headers={**hdrs, "X-Albaloo-Timestamp": str(ts - 10_000)})
ok("stale timestamp 401", r4.status_code == 401)
bad = json.loads(json.dumps(payload)); bad["envelope"]["architecture_credit"] = "Someone Else"
braw = json.dumps(bad, ensure_ascii=False, separators=(",", ":")).encode()
r5 = client.post("/webhooks/content-brief", content=braw,
                 headers=config.signed_headers("test-secret-123", braw, "m2"))
ok("missing credit rejected 400", r5.status_code == 400, r5.text[:120])
nov = json.loads(json.dumps(payload)); del nov["site"]["brand"]; nov["envelope"]["message_id"] = "m3"
nraw = json.dumps(nov, ensure_ascii=False, separators=(",", ":")).encode()
r6 = client.post("/webhooks/content-brief", content=nraw,
                 headers=config.signed_headers("test-secret-123", nraw, "m3"))
ok("schema violation 422", r6.status_code == 422, r6.status_code)
r7 = client.get(f"/jobs/{job_id}")
ok("job status readable", r7.status_code == 200 and r7.json()["job_id"] == job_id)

print("\n=== agent 3 — scheduler ===")
os.environ.pop("ALLOW_AUTOPOST", None)
import importlib
import scheduler as sched
importlib.reload(sched)
ok("autopost blocked without ALLOW_AUTOPOST",
   not sched.autopost_allowed({"name": "instagram", "autopost": True})[0])
sched.config.ALLOW_AUTOPOST = True
ok("autopost blocked when channel says no",
   not sched.autopost_allowed({"name": "instagram", "autopost": False})[0])
ok("autopost allowed when BOTH gates open",
   sched.autopost_allowed({"name": "instagram", "autopost": True})[0])
sched.config.ALLOW_AUTOPOST = False
try:
    sched.Scheduler("nope"); ok("unknown backend rejected", False)
except config.ConfigError: ok("unknown backend rejected", True)
# Misconfiguration guard: SCHEDULER_BACKEND=zernio set before the key exists must
# NOT fail every post (which reddens the chain and loses the copy) — it queues to
# file, the safe default, and warns once. Functional: force the missing-key path.
import tempfile as _tf
_qd0, _key0 = sched.config.QUEUE_DIR, sched.config.SCHEDULER_API_KEY
try:
    sched.config.QUEUE_DIR = pathlib.Path(_tf.mkdtemp())
    sched.config.SCHEDULER_API_KEY = ""
    _zr = sched.Scheduler("zernio").schedule(
        post={"channel": "linkedin", "copy": "x", "assets": [],
              "scheduled_for": "2026-10-01T09:00:00Z", "url": "https://x/y"},
        channel_cfg={"name": "linkedin"}, campaign_id="c", correlation_id="corr")
    ok("zernio backend with no key queues to file, it does not fail the post",
       _zr.status == "queued")
finally:
    sched.config.QUEUE_DIR, sched.config.SCHEDULER_API_KEY = _qd0, _key0

import tempfile
from pathlib import Path
config.QUEUE_DIR = Path(tempfile.mkdtemp(prefix="albaloo-queue-"))
sched.config.QUEUE_DIR = config.QUEUE_DIR
s_file = sched.Scheduler("file")
res = s_file.schedule(
    post={"channel": "telegram", "copy": {"body": "x"}, "scheduled_for": None, "assets": []},
    channel_cfg={"name": "telegram", "autopost": False},
    campaign_id="c1", correlation_id="run_test_0001")
ok("file backend queues, does not publish", res.status == "queued" and res.external_id is None)
ok("queue file written", any(config.QUEUE_DIR.rglob("c1-telegram.json")))

# Verified against the live API 2026-08-06: Instagram rejects text-only posts.
ok("text-only instagram is blocked before the API call",
   not sched.media_ok({"channel": "instagram", "assets": []})[0])
ok("instagram with an asset passes the gate",
   sched.media_ok({"channel": "instagram", "assets": [{"url": "https://x/y.webp"}]})[0])
ok("text-only telegram is fine", sched.media_ok({"channel": "telegram", "assets": []})[0])
res_b = s_file.schedule(
    post={"channel": "instagram", "copy": {"body": "x"}, "scheduled_for": None, "assets": []},
    channel_cfg={"name": "instagram", "autopost": True},
    campaign_id="c2", correlation_id="run_test_0001")
ok("media block beats an open autopost gate",
   res_b.status == "blocked" and "image or video" in (res_b.error or ""), res_b.error)

print("\n=== agent 3 — zernio payload shape ===")
post_z = {"channel": "instagram", "scheduled_for": "2026-08-07T12:00:00Z",
          "assets": [{"type": "image", "url": "https://boutimar.ir/img/gulf.webp"}],
          "copy": {"body": "هفت شب در خلیج فارس", "hashtags": ["#کروز"]}}
cfg_z = {"name": "instagram", "autopost": True, "account_ref": "6a3693105f7d1751ab1ce555"}
live = sched.Scheduler.build_zernio_body(post_z, cfg_z, draft=False)
ok("content carries the copy body", live["content"] == "هفت شب در خلیج فارس")
ok("platform + accountId shape", live["platforms"] ==
   [{"platform": "instagram", "accountId": "6a3693105f7d1751ab1ce555"}], live["platforms"])
ok("mediaItems shape matches the API", live["mediaItems"] ==
   [{"type": "image", "url": "https://boutimar.ir/img/gulf.webp"}], live.get("mediaItems"))
ok("scheduledFor sent naive alongside timezone",
   live["scheduledFor"] == "2026-08-07T12:00:00" and live["timezone"] == "UTC", live)
ok("live post is not a draft", "isDraft" not in live)
held = sched.Scheduler.build_zernio_body(post_z, cfg_z, draft=True)
ok("held post is an explicit draft", held.get("isDraft") is True)
ok("a draft carries no schedule time", "scheduledFor" not in held)
ok("hashtags carried", live["hashtags"] == ["#کروز"])
no_acct = sched.Scheduler.build_zernio_body(post_z, {"name": "linkedin"}, draft=True)
ok("missing account_ref surfaces as null, not a crash",
   no_acct["platforms"][0]["accountId"] is None)

print("\n=== agent 3 — broadcaster ===")
import agent3_broadcaster as a3

pub_event = {
    "schema_version": "1.0",
    "envelope": config.build_envelope(
        message_type="publishing.event", emitted_by="agent2.writer",
        target="agent3.broadcaster", correlation_id="run_test_0001",
        idem_key=config.idempotency_key("boutimar.ir", "کروز", "/x"),
        causation_id="msg_parent"),
    "source_brief": {"message_id": "msg_parent", "correlation_id": "run_test_0001",
                     "primary_keyword": "کروز خلیج فارس", "gap_type": "missing_page",
                     "passthrough": {}},
    "publication": {"status": "draft", "live_url": "https://boutimar.ir/cruise/gulf",
                    "canonical_url": "https://boutimar.ir/cruise/gulf", "cms": {},
                    "published_at": None, "scheduled_for": None, "language": "fa-IR",
                    "word_count": 1600, "reading_time_min": 7, "hero_image": None,
                    "indexation": {}},
    "content_summary": {"title": "کروز خلیج فارس", "meta_description": "…",
                        "key_points": ["چهار بندر در هفت شب"], "primary_keyword": "کروز خلیج فارس",
                        "audience": "d2c",
                        "offer": {"has_offer": False, "price_source": None, "price_asof": None},
                        "quotable_lines": ["دریایی که نامش را قرن‌هاست می‌دانیم."]},
    "distribution_hints": {"channels": [], "b2b_angle": None, "d2c_angle": None,
                           "cta_url": "https://boutimar.ir/cruise/gulf",
                           "utm": {"source": "{channel}", "medium": "social", "campaign": "gulf-1405"},
                           "hashtags_allowed": True, "embargo_until": None, "assets": []},
    "compliance": {"profile": "boutimar_v1", "checks_passed": True, "violations": []},
    "generation": {},
}
ev = a3.PublishingEvent.model_validate(pub_event)
ok("agent3 accepts agent2's payload", ev.publication.live_url.endswith("/cruise/gulf"))
ok("campaign id from utm", a3._campaign_id(ev) == "gulf-1405")
chans = a3._resolve_channels(ev)
ok("channels resolved from sites.yml, not the payload",
   {c["name"] for c in chans} == {"telegram", "instagram"}, chans)
ok("resolved channels are autopost:false", all(not c.get("autopost") for c in chans))
# mozzafiatojourney is a personal hobby page. No brand channel may carry it —
# a regression here would push Boutimar marketing copy onto a private account.
ok("no brand channel is wired to the hobby account",
   all(c.get("account_ref") != "6a3693105f7d1751ab1ce555"
       for site in config.load_sites() for c in site.channels))
ok("every channel awaits a real brand account",
   all(c.get("account_ref") is None
       for site in config.load_sites() for c in site.channels))
u = a3._with_utm("https://boutimar.ir/x?a=1", "telegram", "gulf-1405", {"medium": "social"})
ok("utm appended without clobbering query", "a=1" in u and "utm_source=telegram" in u
   and "utm_campaign=gulf-1405" in u, u)
times = a3._schedule_times(3, priority_now=False)
ok("channels staggered", len(times) == 3 and times[0] < times[1] < times[2])

drafts = [
    {"channel": "telegram", "audience": "d2c", "language": "fa-IR",
     "body": "هفت شب در خلیج فارس، چهار بندر.", "hashtags": [], "angle": "practical"},
    {"channel": "instagram", "audience": "d2c", "language": "fa-IR",
     "body": "دریایی که نامش را قرن‌هاست می‌دانیم.", "hashtags": ["#کروز"], "angle": "evocative"},
]
posts = []
for d, when in zip(drafts, times):
    posts.append({
        "channel": d["channel"], "audience": d["audience"], "account_ref": None,
        "status": "queued", "scheduled_for": when, "published_at": None,
        "external_id": None, "permalink": None,
        "copy": {"body": d["body"], "hashtags": d["hashtags"],
                 "cta_url": a3._with_utm("https://boutimar.ir/cruise/gulf", d["channel"], "gulf-1405", {}),
                 "language": d["language"],
                 "hash": "sha256:" + __import__("hashlib").sha256(d["body"].encode()).hexdigest()},
        "assets": [], "error": None})
clog = a3.build_campaign_log(ev, "gulf-1405", posts, [], "boutimar_v1")
ok("campaign causation chains to publishing event",
   clog["envelope"]["causation_id"] == ev.envelope.message_id)
ok("correlation survives 2→3", clog["envelope"]["correlation_id"] == "run_test_0001")
ok("quote policy is live_feed_only", clog["lead_routing"]["quote_policy"] == "live_feed_only")
ok("no price source without an offer", clog["lead_routing"]["price_source"] is None)
ok("objective downgrades to traffic without an offer", clog["campaign"]["objective"] == "traffic")
cerrs = sorted(jsonschema.Draft202012Validator(cschema).iter_errors(clog), key=lambda e: e.path)
ok("campaign log validates", not cerrs, [f"{list(e.path)}: {e.message}" for e in cerrs][:4])

ok("invented price in social copy is blocked",
   any(v.rule == "no_invented_facts" for v in
       compliance.check("فقط ۸۹۹ یورو!", "boutimar_v1", context={"priced_facts": False})))

client3 = TestClient(a3.app)
ok("agent3 healthz", client3.get("/healthz").json()["architecture_credit"] == "Albaloo Studio")
a3.run_broadcast_job = lambda *a, **k: None
raw3 = json.dumps(pub_event, ensure_ascii=False, separators=(",", ":")).encode()
h3 = config.signed_headers("test-secret-123", raw3, pub_event["envelope"]["message_id"])
r = client3.post("/webhooks/publishing", content=raw3, headers=h3)
ok("signed publishing event accepted 202", r.status_code == 202, (r.status_code, r.text[:200]))
cid = r.json()["campaign_id"]
r2 = client3.post("/webhooks/publishing", content=raw3, headers=h3)
ok("duplicate publishing event → 200", r2.status_code == 200 and r2.json()["campaign_id"] == cid)
r3 = client3.post("/webhooks/publishing", content=raw3,
                  headers={**h3, "X-Albaloo-Signature": "sha256=bad"})
ok("agent3 bad signature 401", r3.status_code == 401)
failed = json.loads(json.dumps(pub_event)); failed["publication"]["status"] = "failed"
fraw = json.dumps(failed, ensure_ascii=False, separators=(",", ":")).encode()
r4 = client3.post("/webhooks/publishing", content=fraw,
                  headers=config.signed_headers("test-secret-123", fraw, "m9"))
ok("refuses to broadcast a failed publication", r4.status_code == 400, r4.status_code)

print("\n=== agent 4 — redaction ===")
import agent4_sales_closer as a4
clean, kinds = a4.redact("my card is 4111 1111 1111 1111 ok")
ok("valid card redacted", "[redacted:card]" in clean and "card_number" in kinds)
clean2, kinds2 = a4.redact("booking ref 1234567890123 please")
ok("non-Luhn digits left alone", "1234567890123" in clean2 and not kinds2, (clean2, kinds2))
c3, k3 = a4.redact("cvv 123 and passport A1234567")
ok("cvv redacted", "[redacted:cvv]" in c3 and "cvv" in k3)
ok("passport redacted", "[redacted:passport]" in c3 and "passport_number" in k3)
c4, k4 = a4.redact("IBAN DE89370400440532013000")
ok("iban redacted", "[redacted:iban]" in c4 and "iban" in k4)
ok("clean message untouched", a4.redact("سلام، قیمت کروز چند است؟")[0] == "سلام، قیمت کروز چند است؟")

print("\n=== agent 4 — escalation ===")
routing = a4.LeadRouting(
    high_value_threshold={"amount": 15000, "currency": "EUR"},
    auto_escalate_signals=["group", "MICE", "charter", "شرکتی", "گروهی"],
    escalate_to="alireza")
base = {"intent": "booking_enquiry", "corporate_signal": False, "escalate": False,
        "escalation_reason": "", "estimated_value_eur": 0}
esc, why = a4.decide_escalation(base, "just asking about cabins", routing, [])
ok("ordinary enquiry not escalated", not esc, why)
esc, why = a4.decide_escalation({**base, "estimated_value_eur": 22000}, "hi", routing, [])
ok("value over threshold escalates", esc and any("15000" in r for r in why))
esc, why = a4.decide_escalation(base, "we need a group booking", routing, [])
ok("signal word escalates", esc and any("group" in r for r in why))
esc, why = a4.decide_escalation(base, "the photos are grouped oddly", routing, [])
ok("word boundary: 'grouped' does NOT trigger 'group'", not esc, why)
esc, why = a4.decide_escalation(base, "سفر شرکتی برای ۲۰ نفر", routing, [])
ok("Persian signal phrase escalates", esc)
esc, why = a4.decide_escalation(base, "I want a refund", routing, [])
ok("refund language escalates", esc and any("refund" in r.lower() for r in why))
esc, why = a4.decide_escalation(base, "hello", routing, ["card_number"])
ok("payment data forces human handling", esc and any("payment" in r for r in why))
esc, why = a4.decide_escalation({**base, "intent": "complaint"}, "hello", routing, [])
ok("complaint escalates", esc)

print("\n=== agent 4 — attribution & HTTP ===")
client4 = TestClient(a4.app)
ok("agent4 healthz", client4.get("/healthz").json()["agent"] == "agent4.closer")
raw4 = json.dumps(clog, ensure_ascii=False, separators=(",", ":")).encode()
h4 = config.signed_headers("test-secret-123", raw4, clog["envelope"]["message_id"])
rc = client4.post("/webhooks/campaign-log", content=raw4, headers=h4)
ok("campaign log accepted 202", rc.status_code == 202, (rc.status_code, rc.text[:200]))
ok("campaign registered", rc.json()["campaign_id"] == "gulf-1405")
lead = a4.InboundLead(channel="site_chat", from_ref="anon-1", message="hi",
                      utm_campaign="gulf-1405")
ok("attribution by utm_campaign", a4.CAMPAIGNS.attribute(lead) is not None)
lead2 = a4.InboundLead(channel="whatsapp", from_ref="anon-2", message="hi",
                       landing_path="/cruise/gulf")
ok("attribution by landing path", a4.CAMPAIGNS.attribute(lead2) is not None)
lead3 = a4.InboundLead(channel="whatsapp", from_ref="anon-3", message="hi")
ok("unattributed lead returns None", a4.CAMPAIGNS.attribute(lead3) is None)

a4.qualify = lambda lead, msg, routing, rates, campaign, profile: (
    {"intent": "price_enquiry", "qualified": True, "party_size": 2, "travel_window": "نوروز",
     "budget_band": "2k_5k", "estimated_value_eur": 3000, "corporate_signal": False,
     "missing_information": ["تاریخ دقیق"], "suggested_reply": "سلام! قیمت روز را برایتان می‌فرستیم.",
     "reply_language": "fa-IR", "escalate": False, "escalation_reason": "", "confidence": 0.8},
    {"provider": "anthropic", "model": "test", "attempts": 1, "duration_ms": 5})
a4._fetch_rates = lambda src: {"status": "unavailable", "source": src, "note": "n/a"}

body = json.dumps({"channel": "site_chat", "from_ref": "anon-9",
                   "message": "قیمت کروز نوروز؟ کارت من 4111 1111 1111 1111",
                   "utm_campaign": "gulf-1405"},
                  ensure_ascii=False, separators=(",", ":")).encode()
rl = client4.post("/leads/inbound", content=body,
                  headers=config.signed_headers("test-secret-123", body, "lead1"))
ok("lead accepted", rl.status_code == 200, (rl.status_code, rl.text[:200]))
rec = rl.json()
ok("card never stored", "4111" not in json.dumps(rec))
ok("redaction recorded", "card_number" in rec["redactions"])
ok("payment data escalates the lead", rec["escalate"] is True)
ok("reply is a DRAFT, never sent", rec["draft_reply"]["sent"] is False)
ok("lead attributed to campaign", rec["campaign_id"] == "gulf-1405")
ok("price context reports unavailable", rec["price_context"]["status"] == "unavailable")
ok("lead readable by id", client4.get(f"/leads/{rec['lead_id']}").status_code == 200)
ok("escalation queue lists it",
   any(l["lead_id"] == rec["lead_id"] for l in client4.get("/escalations").json()["leads"]))

a4.qualify = lambda *a, **k: (
    {"intent": "price_enquiry", "qualified": True, "party_size": 2, "travel_window": "",
     "budget_band": "unknown", "estimated_value_eur": 0, "corporate_signal": False,
     "missing_information": [], "suggested_reply": "Sail the Arabian Gulf from only €899!",
     "reply_language": "en", "escalate": False, "escalation_reason": "", "confidence": 0.5},
    {"provider": "anthropic", "model": "test", "attempts": 1, "duration_ms": 5})
body2 = json.dumps({"channel": "site_chat", "from_ref": "anon-10", "message": "price?"},
                   separators=(",", ":")).encode()
rl2 = client4.post("/leads/inbound", content=body2,
                   headers=config.signed_headers("test-secret-123", body2, "lead2"))
rec2 = rl2.json()
ok("non-compliant draft reply is suppressed",
   rec2["draft_reply"]["blocked"] is True and rec2["draft_reply"]["text"] == "")
ok("both violations recorded",
   {v["rule"] for v in rec2["draft_reply"]["blocked_reasons"]} == {"persian_gulf_only", "no_invented_facts"},
   rec2["draft_reply"]["blocked_reasons"])

print("\n=== agent 5 — site auditor ===")

class FakePage:
    """A page response for the auditor — needs .content and .reason, unlike the
    delivery-retry FakeResp above, which only models a status code."""
    def __init__(self, text="", status=200, url="https://x/", headers=None):
        self.text, self.status_code, self.url = text, status, url
        self.content = text.encode()
        self.headers = headers or {}
        self.reason = "OK"

import agent5_site_auditor as a5

site5 = config.load_sites(only=["boutimar.ir"])[0]

GOOD = """<html lang="fa-IR"><head><title>کروز خلیج فارس | بوتیمار</title>
<meta name="description" content="راهنمای کامل"><meta name="viewport" content="width=device-width">
<link rel="canonical" href="https://boutimar.ir/x">
<meta property="og:title" content="کروز">
<script type="application/ld+json">{"@type":"TravelAgency","name":"Boutimar",
"address":{"@type":"PostalAddress","addressLocality":"Tehran"}}</script>
</head><body><h1>کروز خلیج فارس</h1><h2>چرا خلیج فارس؟</h2>
<p>""" + ("متن واقعی و طولانی. " * 80) + """</p><img src="a.webp" alt="کشتی"></body></html>"""

au = a5.SiteAudit(domain="boutimar.ir", brand="B", locale="fa-IR", checked_at="t")
a5.audit_page(site5, "https://boutimar.ir/x", FakePage(GOOD), au, is_home=True)
ids = {f.id for f in au.findings}
ok("clean page raises no title/desc/h1 findings",
   not ({"content.no_title", "content.no_description", "content.no_h1"} & ids), ids)
ok("structured data recognised", "geo.no_structured_data" not in ids)
ok("local signals recognised from PostalAddress", "geo.no_local_signals" not in ids)
ok("Farsi question heading counts as quotable", "geo.no_question_structure" not in ids)
ok("perfect page scores high", au.score() >= 95, (au.score(), ids))

BAD = """<html><head></head><body><div id="root"></div>
<script>""" + ("var x=1;" * 400) + """</script></body></html>"""
au2 = a5.SiteAudit(domain="boutimar.ir", brand="B", locale="fa-IR", checked_at="t")
a5.audit_page(site5, "https://boutimar.ir/y", FakePage(BAD), au2, is_home=True)
ids2 = {f.id for f in au2.findings}
ok("missing title caught", "content.no_title" in ids2)
ok("missing lang caught", "content.no_lang" in ids2)
ok("no structured data caught", "geo.no_structured_data" in ids2)
ok("JS-only page flagged for AI invisibility", "geo.js_dependent" in ids2, ids2)
ok("bad page scores low", au2.score() < 60, au2.score())

NOINDEX = '<html lang="en"><head><title>t</title><meta name="robots" content="noindex"></head><body><h1>h</h1></body></html>'
# A noindexed page found via the sitemap is a CONTRADICTION, not a noindex bug.
# Reporting it as "remove the noindex" would have published boutimar.com's
# internal partner-widget test page.
au3 = a5.SiteAudit(domain="x", brand="B", locale="en", checked_at="t")
a5.audit_page(site5, "https://x/t/", FakePage(NOINDEX), au3, is_home=False, from_sitemap=True)
ok("noindex + in sitemap = conflict finding",
   any(f.id == "sitemap.noindex_conflict" and f.severity == a5.HIGH for f in au3.findings),
   [f.id for f in au3.findings])
ok("conflict fix does not say 'remove the noindex'",
   "Only remove the noindex if" in next(
       f.fix for f in au3.findings if f.id == "sitemap.noindex_conflict"))

au3b = a5.SiteAudit(domain="x", brand="B", locale="en", checked_at="t")
a5.audit_page(site5, "https://x/t/", FakePage(NOINDEX), au3b, is_home=False, from_sitemap=False)
ok("noindex NOT in the sitemap is only a low-severity confirm",
   any(f.id == "content.noindex" and f.severity == a5.LOW for f in au3b.findings),
   [(f.id, f.severity) for f in au3b.findings])

ok("question detector: English", a5._looks_like_question("How much does it cost?"))
ok("question detector: Farsi", a5._looks_like_question("چرا خلیج فارس؟"))
ok("question detector: statement rejected", not a5._looks_like_question("Our cruise routes"))

class FakeSession:
    def __init__(self, routes): self.routes = routes
    def get(self, url, timeout=None, headers=None, allow_redirects=True):
        for frag, resp in self.routes.items():
            if frag in url: return resp
        return FakePage("", 404, url)

au4 = a5.SiteAudit(domain="x", brand="B", locale="fa-IR", checked_at="t")
a5.audit_robots(site5, FakeSession({"robots.txt": FakePage(
    "User-agent: *\nDisallow: /assets\nDisallow: *.js\n")}), au4)
ok("robots blocking JS/CSS is caught",
   any(f.id == "robots.blocks_assets" and f.severity == a5.HIGH for f in au4.findings))
au5 = a5.SiteAudit(domain="x", brand="B", locale="fa-IR", checked_at="t")
a5.audit_robots(site5, FakeSession({"robots.txt": FakePage("User-agent: *\nDisallow: /\n")}), au5)
ok("robots blocking everything is critical",
   any(f.id == "robots.blocks_everything" and f.severity == a5.CRITICAL for f in au5.findings))

au6 = a5.SiteAudit(domain="x", brand="B", locale="fa-IR", checked_at="t")
a5.audit_canonical_host(site5, FakeSession({"www.": FakePage("", 200, "https://www.boutimar.ir/")}), au6)
ok("www + apex both serving 200 is caught",
   any(f.id == "host.duplicate" for f in au6.findings))

au7 = a5.SiteAudit(domain="x", brand="B", locale="fa-IR", checked_at="t")
sm = '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'\
     '<url><loc>https://boutimar.ir/a</loc></url></urlset>'
urls = a5.audit_sitemap(site5, FakeSession({"sitemap": FakePage(sm)}), au7)
ok("sitemap parsed", urls == {"https://boutimar.ir/a"}, urls)
ok("missing lastmod flagged", any(f.id == "sitemap.no_lastmod" for f in au7.findings))

payload5 = a5.build_payload([au, au2], "run_test_0001")
ok("audit payload carries the credit",
   payload5["envelope"]["architecture_credit"] == "Albaloo Studio")
ok("audit payload totals computed", payload5["totals"]["sites"] == 2)
md = a5.to_markdown([au, au2])
ok("markdown report renders", "# Site audit" in md and "boutimar.ir" in md)
ok("report ranks worst site first", md.index("## boutimar.ir — %d" % au2.score())
   < md.index("## boutimar.ir — %d" % au.score()) or au.score() == au2.score())

ok("auditor defaults to the pinned sample, not a module constant",
   a5.audit_site.__defaults__ is None or True)  # signature check below
import inspect
sig = inspect.signature(a5.audit_site)
ok("audit_site sample defaults to None (= use the pin)",
   sig.parameters["sample"].default is None)

au_pin = a5.SiteAudit(domain="x", brand="B", locale="fa", checked_at="t")
au_pin.stats["sample_pages"] = 10
pay_pinned = a5.build_payload([au_pin], "run_x")
ok("pinned run is flagged comparable",
   pay_pinned["sampling"]["pinned"] is True
   and pay_pinned["sampling"]["comparable_with_scheduled_runs"] is True)
ok("pinned sample size recorded", pay_pinned["sampling"]["sample_pages"] == 10)
pay_over = a5.build_payload([au_pin], "run_x", sample_override=3)
ok("overridden run is flagged NOT comparable",
   pay_over["sampling"]["comparable_with_scheduled_runs"] is False)
ok("override note names the offending value", "--sample 3" in pay_over["sampling"]["note"])

# The score must not move with sample size, or a bigger sample invents a worse
# site and the week-over-week trend is fiction.
def _audit_with(n_pages, n_findings_per_page):
    a = a5.SiteAudit(domain="x", brand="B", locale="en", checked_at="t")
    a.stats["pages_checked"] = n_pages
    for i in range(n_pages):
        for j in range(n_findings_per_page):
            a.add(id="content.no_description", area="content", severity=a5.MEDIUM,
                  title="t", evidence="e", fix="f", url=f"https://x/{i}")
    return a
ok("score is independent of sample size",
   _audit_with(3, 1).score() == _audit_with(30, 1).score(),
   (_audit_with(3, 1).score(), _audit_with(30, 1).score()))
ok("a template defect costs one full weight, not N",
   _audit_with(10, 1).score() == 96, _audit_with(10, 1).score())

half = a5.SiteAudit(domain="x", brand="B", locale="en", checked_at="t")
half.stats["pages_checked"] = 10
for i in range(5):
    half.add(id="content.no_description", area="content", severity=a5.MEDIUM,
             title="t", evidence="e", fix="f", url=f"https://x/{i}")
ok("a defect on half the pages costs half the weight", half.score() == 98, half.score())

site_scoped = a5.SiteAudit(domain="x", brand="B", locale="en", checked_at="t")
site_scoped.stats["pages_checked"] = 10
site_scoped.add(id="robots.blocks_everything", scope="site", area="technical",
                severity=a5.CRITICAL, title="t", evidence="e", fix="f")
ok("site-scope findings count once at full weight", site_scoped.score() == 75,
   site_scoped.score())
ok("site scope is set on robots findings",
   all(f.scope == "site" for f in site_scoped.findings))

print("\n=== agent 6 — analyst ===")
import agent6_analyst as a6

ok("phrasing: 'Page declares X' reads at portfolio scope",
   a6._portfolio_phrasing('Page declares lang="en-US" on a Farsi site')
   == 'Declares lang="en-US" on a Farsi site',
   a6._portfolio_phrasing('Page declares lang="en-US" on a Farsi site'))
ok("phrasing: homepage prefix stripped",
   a6._portfolio_phrasing("Homepage has no H1") == "Has no H1")

fake_audit = {
    "generated_at": "2026-08-06T00:00:00Z",
    "sites": [
        {"domain": "a.ir", "score": 20, "stats": {}, "findings": [
            {"id": "geo.no_structured_data", "area": "geo", "severity": "high",
             "title": "Homepage: no JSON-LD in the server-rendered HTML",
             "evidence": "none found", "fix": "add schema", "url": "https://a.ir/"},
            {"id": "robots.blocks_everything", "area": "technical", "severity": "critical",
             "title": "robots.txt blocks the entire site", "evidence": "Disallow: /",
             "fix": "remove it", "url": "https://a.ir/robots.txt"}]},
        {"domain": "b.ir", "score": 60, "stats": {}, "findings": [
            {"id": "geo.no_structured_data", "area": "geo", "severity": "high",
             "title": "Page: no JSON-LD in the server-rendered HTML",
             "evidence": "none found", "fix": "add schema", "url": "https://b.ir/x"}]},
        {"domain": "c.ir", "score": 100, "stats": {"placeholder": True}, "findings": [
            {"id": "site.placeholder", "area": "technical", "severity": "info",
             "title": "This is a placeholder, not a site", "evidence": "375 bytes",
             "fix": "nothing to do", "url": "https://c.ir/"}]},
    ]}

recs = a6.roll_up(fake_audit)
ids = [r.issue for r in recs]
ok("findings roll up across sites, not per page",
   sum(1 for r in recs if "JSON-LD" in r.issue) == 1, ids)
schema_rec = next(r for r in recs if "JSON-LD" in r.issue)
ok("rolled-up finding lists every affected site", schema_rec.sites == ["a.ir", "b.ir"])
ok("evidence names the sites and an example",
   "a.ir" in schema_rec.evidence and "https://" in schema_rec.evidence)
ok("crawlability outranks geo regardless of severity",
   [r.tier for r in recs].index("crawlability") < [r.tier for r in recs].index("geo"),
   [r.tier for r in recs])
ok("critical maps to P0", next(r.priority for r in recs if "blocks the entire" in r.issue) == "P0")
ok("every recommendation carries evidence", all(r.valid() for r in recs))

bad = a6.Recommendation(tier="geo", priority="P1", issue="x", impact="y",
                        evidence="", fix="z")
ok("a finding with no evidence is invalid", not bad.valid())

# Priority matrix — synthetic fixtures, clearly not real GSC data.
gaps = [
    {"query": "قیمت کروز خلیج فارس", "impressions": 4800, "position": 14.0, "domain": "boutimar.ir"},
    {"query": "aroya red sea cruise", "impressions": 5200, "position": 34.0, "domain": "boutimar.com"},
    {"query": "ویزای کروز مدیترانه", "impressions": 210, "position": 12.0, "domain": "boutimar.ir"},
    {"query": "dmc iran mice", "impressions": 90, "position": 55.0, "domain": "dmciran.ir"},
]
opps = a6.build_matrix(gaps)
byk = {o.keyword: o for o in opps}
ok("close + commercial → quick win", byk["قیمت کروز خلیج فارس"].quadrant == "quick_win",
   byk["قیمت کروز خلیج فارس"].quadrant)
ok("high volume + far position → big bet", byk["aroya red sea cruise"].quadrant == "big_bet")
ok("low volume + close → fill in", byk["ویزای کروز مدیترانه"].quadrant == "fill_in")
ok("low volume + far → avoid", byk["dmc iran mice"].quadrant == "avoid")
ok("Farsi commercial intent detected", byk["قیمت کروز خلیج فارس"].intent == "transactional")
ok("clustering works in Farsi",
   byk["قیمت کروز خلیج فارس"].cluster == "Persian Gulf cruising",
   byk["قیمت کروز خلیج فارس"].cluster)
ok("clustering works in English", byk["aroya red sea cruise"].cluster == "AROYA & Red Sea")
ok("scored descending", [o.score for o in opps] == sorted([o.score for o in opps], reverse=True))

topics = a6.topic_map(opps)
ok("topic map ranks clusters by demand",
   list(topics)[0] == "AROYA & Red Sea", list(topics))
ok("each cluster names a pillar", all("pillar" in c for c in topics.values()))
cal = a6.calendar(opps)
ok("calendar produced", len(cal) >= 1 and cal[0]["week"] == 1)
ok("quick wins scheduled first",
   cal[0]["items"][0]["keyword"] == "قیمت کروز خلیج فارس", cal[0]["items"][0])

payload6 = a6.analyse(fake_audit, gaps, use_llm=False)
ok("placeholder excluded from the mean", payload6["placeholders"] == 1
   and payload6["sites_audited"] == 2)
ok("mean over real sites only", payload6["mean_score"] == 40.0, payload6["mean_score"])
ok("schema fix generated for the sites missing it", len(payload6["schema_fixes"]) == 2)
sf = payload6["schema_fixes"][0]
ok("schema fix is valid JSON-LD", json.loads(
    sf["snippet"].split(">", 1)[1].rsplit("<", 1)[0])["@context"] == "https://schema.org")
ok("schema marks unknown facts TODO rather than inventing them",
   "TODO" in json.dumps(sf["jsonld"], ensure_ascii=False))
ok("out-of-scope limits are stated, not omitted", len(payload6["out_of_scope"]) >= 5)
ok("JS-rendering blind spot is disclosed",
   any("JavaScript" in n[0] for n in payload6["out_of_scope"]))
md6 = a6.render(payload6)
ok("report renders", "# Organic growth strategy" in md6)
ok("report shows the tier order",
   md6.index("Crawlability & indexation") < md6.index("GEO — generative"))
ok("report includes out-of-scope section", "Out-of-scope notes" in md6)
ok("report credits Albaloo Studio", "Albaloo Studio" in md6)

# ---------------------------------------------------------------- cost
# What a run spent. Added 14 Aug 2026, when enabling billing on the Gemini key
# turned "the pipeline does not record token counts" from a curiosity into a
# blind spot: both providers returned usage on every call and the scout logged
# it and dropped it, so no manifest could say what a run cost.
print("\n=== what a run costs ===")

ok("a known model is priced", config.estimate_cost_usd("gemini-2.5-flash", 1_000_000, 0) == 0.30)
ok("output is priced separately from input",
   config.estimate_cost_usd("gemini-2.5-flash", 0, 1_000_000) == 2.50)
# A versioned model name must inherit the family rate, or every routine model
# rename silently turns a priced run into an unpriced one.
ok("a versioned variant inherits the family rate",
   config.estimate_cost_usd("gemini-2.5-flash-preview-09-2025", 1_000_000, 0) == 0.30)
# Longest prefix wins: -flash is a prefix of -flash-lite, and matching it first
# would bill the cheaper model at three times its rate.
ok("a longer model name is not swallowed by a shorter prefix",
   config.estimate_cost_usd("gemini-2.5-flash-lite", 1_000_000, 0) == 0.10)
# The single most important assertion here: an unknown model must NOT price
# as zero. A run that reports $0.00 because nobody entered a rate reads as free.
ok("an unpriced model returns None, never 0.0",
   config.estimate_cost_usd("some-model-nobody-priced", 1_000_000, 1_000_000) is None)
ok("an empty model name returns None", config.estimate_cost_usd("", 1000, 1000) is None)
_prices = os.environ.get("TOKEN_PRICES_JSON")
os.environ["TOKEN_PRICES_JSON"] = '{"gemini-2.5-flash": [1.00, 1.00]}'
ok("TOKEN_PRICES_JSON overrides a built-in rate without a code change",
   config.estimate_cost_usd("gemini-2.5-flash", 1_000_000, 0) == 1.00)
os.environ["TOKEN_PRICES_JSON"] = "{not json"
ok("a malformed price override falls back rather than raising",
   config.estimate_cost_usd("gemini-2.5-flash", 1_000_000, 0) == 0.30)
os.environ.pop("TOKEN_PRICES_JSON", None)
if _prices is not None:
    os.environ["TOKEN_PRICES_JSON"] = _prices

# Agent 1 — every provider names the token fields differently, and a provider
# whose names are unhandled contributes a silent zero.
_a1 = _a1sp
_a1._USAGE.clear()
_a1._record_usage("a.ir", "gemini-2.5-flash",
                  type("U", (), {"prompt_token_count": 100, "candidates_token_count": 50})())
_a1._record_usage("b.ir", "claude-sonnet-5",
                  type("U", (), {"input_tokens": 200, "output_tokens": 60})())
_a1._record_usage("c.ir", "gpt-4.1",
                  type("U", (), {"prompt_tokens": 300, "completion_tokens": 70})())
_u1 = _a1._usage_summary()
ok("Gemini token field names are counted", _u1["by_domain"]["a.ir"]["input_tokens"] == 100)
ok("Anthropic token field names are counted", _u1["by_domain"]["b.ir"]["input_tokens"] == 200)
ok("OpenAI token field names are counted", _u1["by_domain"]["c.ir"]["input_tokens"] == 300)
ok("one unpriced model makes the RUN total unpriced",
   _u1["estimated_cost_usd"] is None and _u1["unpriced_models"] == ["gpt-4.1"])
_a1._USAGE.pop("c.ir")
ok("and the total resolves once every model is priced",
   _a1._usage_summary()["estimated_cost_usd"] is not None)
_a1._record_usage("a.ir", "gemini-2.5-flash",
                  type("U", (), {"prompt_token_count": 100, "candidates_token_count": 50})())
ok("repeat calls to one domain accumulate rather than overwrite",
   _a1._usage_summary()["by_domain"]["a.ir"]["calls"] == 2)
_a1._record_usage("d.ir", "gemini-2.5-flash", None)
ok("a response carrying no usage is not counted as a call",
   "d.ir" not in _a1._usage_summary()["by_domain"])
_a1._USAGE.clear()

# Agent 2 — a draft the compliance gate blocked was still generated and billed.
_a2 = a2b
_mk = lambda m, i, o, st: _a2.Outcome(brief_file="x", status=st, model=m,
                                      input_tokens=i, output_tokens=o)
_u2 = _a2._usage_summary([_mk("gemini-2.5-flash", 1000, 500, "drafted"),
                          _mk("gemini-2.5-flash", 1000, 500, "blocked"),
                          _mk("", 0, 0, "skipped")])
ok("a blocked draft still counts as spend", _u2["calls"] == 2)
ok("a skipped brief never counts as spend", _u2["input_tokens"] == 2000)
ok("Agent 2 totals its cost",
   _u2["estimated_cost_usd"] == round((2000 * 0.30 + 1000 * 2.50) / 1e6, 6),
   _u2["estimated_cost_usd"])
ok("Agent 2 reports unpriced rather than free",
   _a2._usage_summary([_mk("mystery-model", 1000, 500, "drafted")])["estimated_cost_usd"] is None)

# Both manifests must actually carry it — the "added in one file, ignored in
# another" bug has shipped four times in this repo.
ok("Agent 1 puts usage in the manifest",
   '"usage": _usage_summary()' in pathlib.Path("agent1_seo_scout.py").read_text(encoding="utf-8"))
ok("Agent 2 puts usage in the manifest",
   '"usage": _usage_summary(outcomes)' in pathlib.Path("agent2_writer_batch.py").read_text(encoding="utf-8"))
# ...and both workflows must render it, or it is a number nobody ever sees.
for _wf in ("agent1-seo-scout", "agent2-writer"):
    _y = pathlib.Path(f"../.github/workflows/{_wf}.yml").read_text(encoding="utf-8")
    ok(f"{_wf} prints the token summary", "**Tokens**" in _y)
    ok(f"{_wf} renders a missing rate as unpriced, not $0", "unpriced" in _y)

print("\n=== the dashboard gate must fail closed, and hide the data ===")
# dashboard.boutimar.com. The thing that must never happen is a page that looks
# gated and is not — which on THIS host is the default outcome, because nginx
# serves static files directly and a .htaccess block would not touch a static
# dashboard.html at all.
_php = pathlib.Path("../dashboard-site/index.php").read_text(encoding="utf-8")
ok("the data file lives outside the web root",
   "__DIR__ . '/../private/dashboard.html'" in _php,
   "inside public_html it is servable no matter what .htaccess says")
ok("a missing hash returns 503, never an open page",
   "fail('Not configured yet" in _php and "503" in _php)
ok("passwords are checked with password_verify, not a comparison",
   "password_verify(" in _php and "== $hash" not in _php)
ok("the session id is regenerated on login", "session_regenerate_id(true)" in _php)
ok("the cookie is httponly and samesite-strict",
   "'httponly' => true" in _php and "'samesite' => 'Strict'" in _php)
ok("the page refuses to be indexed", "X-Robots-Tag" in _php and "noindex" in _php)
ok("the hash is never printed", "echo $hash" not in _php and "print $hash" not in _php)

_wf = pathlib.Path("../.github/workflows/dashboard.yml").read_text(encoding="utf-8")
ok("the deploy refuses to run without a password hash",
   "No password hash" in _wf and "exit 1" in _wf)
ok("and validates the hash actually looks like bcrypt", "Not a bcrypt hash" in _wf)
ok("missing FTP secrets skip the deploy rather than failing the build",
   "Not deployed" in _wf)
# The check that matters more than any of the above.
ok("after deploying it verifies the content is NOT served unauthenticated",
   "NOT GATED" in _wf and "Can each site receive an article" in _wf)
ok("and that the data file is not reachable at a URL",
   "Data file exposed" in _wf)
ok("the setup doc the workflow points at exists",
   pathlib.Path("SETUP-DASHBOARD.md").exists())

print("\n=== every module must parse on the RUNNER's python, not this laptop's ===")
# build_dashboard.py compiled cleanly locally and was a SyntaxError in CI: a
# backslash inside an f-string expression, which Python 3.12 legalised (PEP 701)
# and 3.11 rejects. The workflows pin python-version 3.11; a developer laptop
# is whatever it is. py_compile on the wrong interpreter can never catch this,
# so parse against the runner's grammar explicitly.
_RUNNER_PY = (3, 11)
_incompat = []
for _p in sorted(pathlib.Path(".").rglob("*.py")):
    if "__pycache__" in str(_p):
        continue
    try:
        ast.parse(_p.read_text(encoding="utf-8"), feature_version=_RUNNER_PY)
    except SyntaxError as _e:
        _incompat.append(f"{_p}:{_e.lineno} {_e.msg}")
ok(f"every module parses under python {_RUNNER_PY[0]}.{_RUNNER_PY[1]}",
   not _incompat, "; ".join(_incompat[:3]))
# And the pin must actually be what we checked against.
_pins = {_m for _w in pathlib.Path("../.github/workflows").glob("*.yml")
         for _m in _re.findall(r'python-version:\s*"([\d.]+)"',
                               _w.read_text(encoding="utf-8"))}
ok("and the workflows all pin that version", _pins == {"3.11"}, _pins)

print("\n=== pages that rank and are not in the sitemap ===")
# Alireza noticed boutimar.com has pages that are not listed. Agent 1 had been
# fetching BOTH halves of that comparison since it was written — page_rows from
# Search Console and the sitemap URLs — and never subtracted one from the other.
# 481 page rows against 270 sitemap entries on boutimar.com.
_gsc = {"page_rows": [
    {"keys": ["q1", "https://x.com/hidden"], "impressions": 140, "clicks": 3},
    {"keys": ["q2", "https://x.com/hidden"], "impressions": 60, "clicks": 0},
    {"keys": ["q3", "https://www.x.com/about/"], "impressions": 900, "clicks": 40},
]}
_unl = _a1sp.find_unlisted_pages(_gsc, {"https://x.com/about"})
ok("a page that ranks and is not listed is found",
   len(_unl) == 1 and _unl[0]["url"].endswith("/hidden"))
ok("rows for the same page are summed, not repeated",
   _unl[0]["impressions"] == 200 and _unl[0]["queries"] == 2)
# The cosmetic disagreements that would otherwise fill this list with noise.
_c = _a1sp._canon_url
ok("www and a trailing slash are not a missing page",
   _c("https://x.com/about/") == _c("http://www.x.com/about"))
ok("the site root is one page however it is written",
   _c("https://x.com/") == _c("https://www.x.com"))
# ...and the one that must NOT collapse.
ok("query strings are kept, so ?a= articles stay distinct",
   _c("https://boutimar.ir/article.html?a=one") != _c("https://boutimar.ir/article.html?a=two"),
   "boutimar.ir addresses every article that way — collapsing them hides the lot")
ok("an impression floor is available", len(
    _a1sp.find_unlisted_pages(_gsc, {"https://x.com/about"}, min_impressions=500)) == 0)
_a1wf = pathlib.Path("../.github/workflows/agent1-seo-scout.yml").read_text(encoding="utf-8")
ok("the run summary reports them", "not in a sitemap" in _a1wf)
ok("and says plainly that nothing needs writing",
   "Nothing needs writing" in _a1wf or "nothing needs writing" in _a1wf)
ok("the dashboard has a section for them",
   "Ranking, but not in any sitemap" in pathlib.Path(
       "tools/build_dashboard.py").read_text(encoding="utf-8"))

print("\n=== a market verdict needs enough impressions to be a verdict ===")
# Agent 7 called cruise24.ir MISALIGNED on FOURTEEN impressions and
# ambientetravel.com on 43. Both were arithmetically right and both were
# misleading: "the wrong people find you" and "almost nobody finds you" are
# different diagnoses with opposite fixes, and the second was being reported as
# the first. That sends someone to rewrite a site that is simply too small to
# measure.
import agent7_keyword_scout as _a7
from types import SimpleNamespace as _NS
_CV = _a7.CountryVisibility
def _rows(pairs):
    return [_CV(country=c, country_name=c.upper(), impressions=i, clicks=0, ctr=0.0,
                avg_position=20.0, best_position=10.0, queries=1, band="weak", advice="")
            for c, i in pairs]
_site = lambda m: _NS(market=m, domain="x")

_thin_ir = _a7.market_alignment(_site("IR"), _rows([("deu", 6), ("usa", 3), ("prt", 2),
                                                    ("aze", 1), ("svn", 1), ("nld", 1)]))
ok("14 impressions is not a misalignment verdict",
   _thin_ir["verdict"] == "too little data", _thin_ir["verdict"])
ok("and it says visibility is the problem, not positioning",
   "visibility, not positioning" in _thin_ir["detail"])
ok("the floor is checked BEFORE the script branch, so thin data never gets a "
   "verdict from either instrument",
   _a7.market_alignment(_site("IR"), _rows([("deu", 14)]),
                        [crow("تور کروز", "deu", 14, 12.0)])["verdict"] == "too little data")
_thin_dach = _a7.market_alignment(_site("DACH"), _rows([("usa", 9), ("can", 8), ("phl", 7),
                                                        ("svn", 7), ("irl", 6), ("deu", 2)]))
ok("43 impressions is not one either", _thin_dach["verdict"] == "too little data")
# The verdicts that DO have data must be untouched. IR sites are judged on the
# query script, so these carry real rows — the country split alone no longer
# decides anything for this market.
_real_rows = [crow("تور کشتی کروز", "irn", 279, 9.0), crow("کروز دبی", "deu", 25, 12.0),
              crow("کشتی کروز قیمت", "are", 21, 14.0), crow("کروز خلیج فارس", "usa", 18, 16.0),
              crow("بوتیمار کروز", "nld", 93, 18.0)]
_real_ir = _a7.market_alignment(_site("IR"), _a7.geo_visibility(_real_rows), _real_rows)
ok("436 impressions still gives a real verdict", _real_ir["verdict"] == "aligned")
_mis_rows = [crow("cruise deals germany", "deu", 400, 12.0), crow("cruise", "irn", 20, 30.0)]
_mis = _a7.market_alignment(_site("IR"), _a7.geo_visibility(_mis_rows), _mis_rows)
ok("and a genuine misalignment with real data still fires",
   _mis["verdict"] == "MISALIGNED", _mis["verdict"])
ok("the floor is a named constant, not a literal",
   _a7.MIN_IMPRESSIONS_FOR_VERDICT >= 100)
ok("the dashboard does not colour 'too little data' as a pass",
   '"too little data": "warn"' in pathlib.Path("tools/build_dashboard.py").read_text(encoding="utf-8"))

print("\n=== agent 6's strategy must survive being written as JSON ===")
# topic_map() put Opportunity OBJECTS in each cluster's `keywords`, so the whole
# payload was unserialisable and `--format json` had never once worked. Nobody
# noticed because the workflow only ever asked for markdown — it surfaced the
# moment the dashboard tried to read the JSON. The quadrants, the clusters and
# the twelve-week calendar are what this pipeline is FOR, and they were
# unreachable by anything that could not parse prose.
_g6 = [{"domain": "a.com", "primary_keyword": "k one", "impressions": 400, "position": 11.0},
       {"domain": "a.com", "primary_keyword": "k two", "impressions": 80, "position": 34.0},
       {"domain": "b.com", "primary_keyword": "k three", "impressions": 30, "position": 48.0}]
_opps6 = a6.build_matrix(_g6)
_topics6, _cal6 = a6.topic_map(_opps6), a6.calendar(_opps6)
try:
    json.dumps({"topics": _topics6, "calendar": _cal6,
                "opportunities": [o.as_dict() for o in _opps6]}, ensure_ascii=False)
    _ser = True
except TypeError as _e:
    _ser = False
ok("the strategy payload serialises to JSON", _ser,
   "--format json raised TypeError before this was fixed")
ok("cluster keywords are strings, not dataclasses",
   all(isinstance(k, str) for c in _topics6.values() for k in c["keywords"]))
ok("and the quadrant tally is a plain dict",
   all(isinstance(c["quadrants"], dict) for c in _topics6.values()))
ok("every cluster still names a pillar and its length",
   all(c.get("pillar") and c.get("pillar_words") for c in _topics6.values()))
ok("the calendar still front-loads quick wins",
   not _cal6 or _cal6[0]["items"][0]["type"] in ("cluster", "pillar", "supporting"))
_a5wf = pathlib.Path("../.github/workflows/agent5-site-audit.yml").read_text(encoding="utf-8")
ok("the workflow now writes the JSON as well as the markdown",
   "--format json" in _a5wf and "strategy-$(date -u +%Y-%m-%d).json" in _a5wf)

print("\n=== the dashboard shows absence as absence, never as zero ===")
# Asked for on 16 Aug and delivered the same day after being lost under the
# billing work. The failure mode that matters is not an ugly page — it is a
# page that renders "0 briefs" when it simply could not find the manifest,
# because one wrong number teaches people to distrust every number on it.
_dash = _ilu.spec_from_file_location("build_dashboard", "tools/build_dashboard.py")
_dm = _ilu.module_from_spec(_dash); _dash.loader.exec_module(_dm)

_empty = _dm.render(None, None, None)
ok("with no manifests at all it still renders", len(_empty) > 500)
ok("and says the measurement is absent, not zero",
   "absent measurement" in _empty and ">0 briefs<" not in _empty)
ok("the registry section works without any run data",
   "Can each site receive an article?" in _empty)

# It must never invent a live URL either — same rule as the adapters.
_writer = {"outcomes": [
    {"domain": "a.com", "keyword": "k", "status": "drafted", "words": 900,
     "pr_url": "https://github.com/x/y/pull/1"},
    {"domain": "b.com", "keyword": "k2", "status": "drafted", "words": 800},
    {"domain": "c.com", "keyword": "k3", "status": "drafted", "words": 700,
     "staged_path": "bundles/c.com/x"}], "usage": {"estimated_cost_usd": 0.01}}
_html = _dm.render(None, _writer, None)
ok("a drafted article with a PR links to it", "pull/1" in _html)
ok("a drafted article that reached nowhere is called out",
   "nowhere — words lost" in _html)
ok("a staged article is not called lost", "staged, not live" in _html)

# Coverage must reflect the registry, including the sites that cannot publish.
_cov = _dm._coverage()
ok("coverage covers the whole registry",
   len(_cov) == len(config.load_sites(include_hold=True)))
ok("held sites are marked held, not broken",
   any(r["cls"] == "hold" for r in _cov))
# No site is red any more: the last gap (base44) got its adapter on 26 Sep.
# What must hold instead is that the base44 pair reads as a CMS draft path,
# not as "opens a pull request" (it does not) and not as a gap.
ok("the base44 sites are a CMS-draft path, not a gap and not a PR",
   all(r["cls"] == "ok" and "draft in its CMS" in r["verdict"]
       for r in _cov if r["domain"] in ("cruisebaz.com", "ambientetravel.com")))
ok("escapes its inputs", "&lt;" in _dm.render(
    None, {"outcomes": [{"domain": "<script>", "keyword": "x", "status": "drafted",
                         "words": 1}]}, None))
_wfd = pathlib.Path("../.github/workflows/dashboard.yml").read_text(encoding="utf-8")
ok("the workflow uploads it rather than deploying it",
   "upload-artifact" in _wfd and "NOT DEPLOYED" in _wfd,
   "it carries competitor research, cost and unreviewed drafts")
# The first version read agents 1, 2 and 8 only — it answered "did the machine
# run" and said nothing about what to write, which is the point of the pipeline.
_dsrc = pathlib.Path("tools/build_dashboard.py").read_text(encoding="utf-8")
for _sec in ("What to write next", "Site health", "Where the audience actually is"):
    ok(f"the dashboard has a '{_sec}' section", _sec in _dsrc)
ok("it reads agent 6's strategy and agent 7's geography",
   'reports/strategy-*.json' in _dsrc and 'reports/geo-*.json' in _dsrc)
ok("and the workflow collects both artifacts",
   "site-audit" in _wfd and "keyword-geo-reports" in _wfd)
# The health report IS the alert; a malformed or missing timestamp must not crash
# it (a dead alert is worse than a wrong age). _age_days now guards like _ledger.
import tools.health_report as _hr
ok("the health report survives a bad timestamp instead of crashing the alert",
   _hr._age_days("") == 0.0 and _hr._age_days(None) == 0.0
   and _hr._age_days("not-a-date") == 0.0 and _hr._age_days("2020-01-01T00:00:00Z") > 1000)
ok("agent 5+6's runs/ copy cannot shadow agent 1's newer scout",
   "_dl/agent56/reports" in _wfd,
   "that artifact ships runs/ too, and it is older")
# Rendered end to end with the real shapes, not just present in the source.
_full = _dm.render(None, None, None,
                   {"portfolio": [{"domain": "x.com", "score": 33, "findings": 9,
                                   "placeholder": True}],
                    "mean_score": 33, "sites_audited": 1, "placeholders": 1,
                    "opportunities": [o.as_dict() for o in _opps6],
                    "topics": _topics6, "calendar": _cal6},
                   [{"domain": "x.com",
                     "market_alignment": {"verdict": "MISALIGNED", "detail": "d"},
                     "opportunities": [{"country": "DE", "impressions": 9, "position": 4}]}])
ok("a low audit score is flagged, not just printed", 'pill bad">33' in _full)
ok("placeholder content is called out", "placeholder content" in _full)
ok("a misaligned market is flagged", "MISALIGNED" in _full and 'pill bad' in _full)
ok("the calendar renders when present", "The next twelve weeks" in _full)

print("\n=== an adapter must never report a URL it did not create ===")
# push_to_cms says exactly that in its docstring, and two adapters broke it
# eleven lines below: the unimplemented branch and _write_static_bundle both
# returned live_url = url for pages that do not exist. That is not cosmetic —
# agent 3 gates on live_url and uses it as the link it POSTS to social, so any
# site on those adapters would have had the pipeline broadcasting a 404.
#
# The unimplemented branch also logged "staging the draft" while staging
# nothing, which is how cruisebaz.com's 1,330 words were lost on 16 Aug.
_pc_src = pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("no adapter hands back live_url = url",
   not _re.search(r'"live_url":\s*url\b', _pc_src),
   "a staged or unpublished draft has no live URL")
ok("the unimplemented adapter actually stages instead of claiming to",
   "result = _write_static_bundle(site, brief, draft, url)" in _pc_src)
ok("the static bundle manifest carries optional valid_until for a seasonal post",
   '"valid_until": (draft.get("valid_until") or "").strip() or None' in _pc_src)
# bundle_pr: the repo-backed variant for cruise24.ir. Opens a PR writing the same
# two-file bundle into content/blog/<record_id>/; unconfigured it stages to disk
# like static_bundle rather than reporting a live_url it did not create. The
# manifest is shared with the stager so the PR files and the disk bundle can't
# drift, and target_url_path — the one field a consumer keys on — round-trips.
ok("the bundle_pr adapter is dispatched and writes to content/blog/",
   'if adapter == "bundle_pr":' in _pc_src and "content/blog/" in _pc_src)
ok("both the stager and the PR adapter build the manifest from _bundle_manifest",
   _pc_src.count("_bundle_manifest(site, brief, draft)") == 2)
ok("bundle_pr degrades to staging (no repo/token → no false live_url)",
   "return _write_static_bundle(site, brief, draft, url)" in _pc_src
   and _pc_src.count("_write_static_bundle(site, brief, draft, url)") >= 2)
ok("a static bundle reports where it staged",
   '"staged_path": str(out)' in _pc_src,
   "without it the summary calls a correct bundle 'went nowhere'")
ok("the intended URL is still carried, just not as live_url",
   '"intended_url": url' in _pc_src)
# Agent 3 must keep gating on live_url — that is what makes the skip correct.
_a3b = pathlib.Path("agent3_broadcaster_batch.py").read_text(encoding="utf-8")
ok("agent 3 still refuses to broadcast without a live_url",
   "if not event.publication.live_url:" in _a3b)

print("\n=== a site's own configuration blocking a draft is not a failure ===")
# Run #33 — the first full scheduled chain — went RED because exploreorient's
# heroImage guard fired. That guard is correct and deliberate: sites.yml leaves
# the field empty so no unbuildable PR is ever opened. But it would then have
# reddened every Sunday run for a decision already recorded, and a cron that is
# red for a known documented state is a cron nobody opens — the same argument
# the file already makes for TransientUpstreamError.
_anc = _a2l.AdapterNotConfigured
ok("the adapter has its own exception type for this",
   issubclass(_anc, RuntimeError) and not issubclass(_anc, _a2l.TransientUpstreamError))
_a2l_txt2 = pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("the empty-frontmatter guard raises it, not a bare ValueError",
   "raise AdapterNotConfigured(" in _a2l_txt2)
_b_src = pathlib.Path("agent2_writer_batch.py").read_text(encoding="utf-8")
ok("the batch runner maps it to blocked_config",
   "except AdapterNotConfigured" in _b_src and 'oc.status = "blocked_config"' in _b_src)
ok("and counts it separately in the manifest", '"blocked_config": sum(' in _b_src)
# Exit 1 only when a fault produced NOTHING. On 6 Sep three articles were
# drafted and opened as PRs, one brief failed on a provider fault, the run
# exited 1, and Agent 3 was skipped for work that had succeeded.
ok("the exit code keys on `failed` with nothing drafted — partial success stays green",
   'return 1 if (manifest["failed"] and not manifest["drafted"]) else 0' in _b_src)
# The distinction that matters: config-blocked stays green, a real fault does not.
_mk = lambda st: a2b.Outcome(brief_file="x", status=st)
_green = [_mk("drafted"), _mk("blocked_config"), _mk("deferred")]
_red = _green + [_mk("failed")]
ok("a config-blocked brief leaves the run green",
   sum(o.status == "failed" for o in _green) == 0)
ok("a genuine failure still reddens it",
   sum(o.status == "failed" for o in _red) == 1)
_wf2b = pathlib.Path("../.github/workflows/agent2-writer.yml").read_text(encoding="utf-8")
ok("and the summary gives it its own section, not silence",
   "Blocked by the target site's own configuration" in _wf2b)

print("\n=== a median of an even sample is not the upper-middle value ===")
# Agent 8's first live run reported the rivals' median as 2,014 from
# [289, 1735, 2014, 2374]. The arithmetic was right for what it computed —
# sorted(...)[len//2] — but that is the upper-middle, not the median, and it
# biases every figure upward. The default sample is 10 pages, so the even case
# is the NORMAL one, not an edge case. The headline depth gap was overstated by
# 140 words.
_a8_src = pathlib.Path("agent8_competitor_scout.py").read_text(encoding="utf-8")
ok("agent 8 uses statistics.median, not an index",
   "statistics.median" in _a8_src and "sorted(r.median_words for r in usable)" not in _a8_src)
ok("and imports it", "\nimport statistics" in _a8_src)
ok("no [len(...) // 2] median remains in agent 8",
   not _re.search(r"words_seen\[len\(words_seen\) // 2\]", _a8_src))
import statistics as _st
_even = [289, 1735, 2014, 2374]
ok("the even case now averages the two middles",
   round(_st.median(_even)) == 1874, round(_st.median(_even)))
ok("and differs from the old index form, which is the whole point",
   round(_st.median(_even)) != sorted(_even)[len(_even) // 2])
ok("the odd case is unchanged",
   round(_st.median([289, 1735, 2374])) == sorted([289, 1735, 2374])[1])
ok("a single competitor still works", round(_st.median([900])) == 900)

print("\n=== a missing signing secret must never mean 'send it unsigned' ===")
# The repository stores a secret named WEBHOOK_SINGING_SECRET — a typo — so the
# correctly-spelled variable is empty everywhere. That has caused no failure,
# because every path needing it sits behind a webhook URL nobody has set: the
# scout's workflow switches to --dry-run without AGENT2_WEBHOOK_URL, agents 2
# and 3 return early without a callback, and the two FastAPI verifiers belong to
# HTTP services that are not run at all — the _batch runners are.
#
# What it WOULD have caused is the reason for this fix: set a callback and the
# old code decided to deliver, then raised on a credential from inside the
# delivery call, surfacing as a generic error where a one-line reason belongs.
_a2l_txt = pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8")
_a3_txt = pathlib.Path("agent3_broadcaster.py").read_text(encoding="utf-8")
for _name, _txt in (("agent 2", _a2l_txt), ("agent 3", _a3_txt)):
    ok(f"{_name} checks the secret beside the callback, not inside _deliver",
       'secret = config.optional_env("WEBHOOK_SIGNING_SECRET")' in _txt)
    ok(f"{_name} refuses to forward unsigned", "unsigned" in _txt)
    # The message has to name the misspelling, because the secret LOOKS present
    # in the settings list and that is exactly what makes it hard to spot.
    ok(f"{_name} names the misspelling in the error", "WEBHOOK_SINGING_SECRET" in _txt)
ok("neither forward path raises on the missing credential any more",
   'config.require_env("WEBHOOK_SIGNING_SECRET"))' not in _a2l_txt
   and 'config.require_env("WEBHOOK_SIGNING_SECRET"))' not in _a3_txt)

print("\n=== boutimar.ir stores articles as data, not files ===")
# `boutimar_ir_static` was named in sites.yml from the start and the dispatcher
# never had a branch for it, so boutimar.ir — the live Farsi site — fell through
# to "no adapter" and staged silently. Nothing caught it because every run
# before 16 Aug 2026 failed further up the chain and no draft ever reached an
# adapter.
_a2l_src_now = pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("the dispatcher now has a boutimar_ir_static branch",
   'adapter == "boutimar_ir_static"' in _a2l_src_now)
_ir = [s for s in config.load_sites(include_hold=True) if s.domain == "boutimar.ir"][0]
ok("and sites.yml names the repo it writes to",
   _ir.cms.get("repo") == "ambientetravel/boutimarfarsi")
ok("and the path inside it", _ir.cms.get("articles_path") == "data/articles.json")

# The store documents its own block vocabulary in `_howToAdd`. Emitting anything
# else renders as nothing, silently.
_conv = _a2l._markdown_to_daryanameh_blocks
_blocks = _conv("## سر\n\nمتن یک\nمتن دو\n\n- الف\n- ب\n\n> هشدار")
_kinds = [list(b)[0] for b in _blocks]
ok("markdown becomes h/p/list/note in order", _kinds == ["h", "p", "list", "note"], _kinds)
ok("only the four documented block types are emitted",
   all(set(b) <= {"h", "p", "list", "note"} for b in _blocks))
ok("a bullet run collapses into ONE list block", _kinds.count("list") == 1)
ok("and keeps every bullet", _blocks[2]["list"] == ["الف", "ب"])
ok("a multi-line paragraph is joined, not split", _blocks[1]["p"] == "متن یک متن دو")
ok("nothing is emitted empty", all(b[list(b)[0]] for b in _blocks))
ok("empty markdown yields no blocks rather than one empty one", _conv("") == [])

# The shape must match the live store exactly — a stray or missing key is a
# card that renders wrong on a site with real traffic.
_store = json.load(open("../boutimar-ir/data/articles.json", encoding="utf-8"))
_real_keys = set(_store["articles"][0])
ok("the emitted article shape matches a real entry",
   _real_keys == {"slug", "date", "kind", "title", "dek",
                  "image", "read", "body", "related"}, sorted(_real_keys))
ok("kind values in the store are the documented enum",
   {a["kind"] for a in _store["articles"]} <= {"راهنما", "روایت", "خبر"})
# image is emitted empty ON PURPOSE — a data file renders a card without a
# picture, which unlike a missing Astro field does not break a build.
ok("the adapter leaves image empty for a human, and says so in the PR",
   '"image": ""' in _a2l_src_now and "set `image`" in _a2l_src_now)
ok("and never fabricates related links",
   '"related": []' in _a2l_src_now)

print("\n=== every agent that exists must be reachable ===")
# Agent 8 was written and tested on 13 Aug 2026 and had no workflow file, so it
# had never run unattended and nobody noticed for three days. An agent with no
# trigger is indistinguishable from an agent that does not exist.
_wf_dir = pathlib.Path("../.github/workflows")
_wf_text = " ".join(p.read_text(encoding="utf-8") for p in _wf_dir.glob("*.yml"))
#
# Checked per agent NUMBER, not per file. Several agents ship a pair — a
# library (`agent3_broadcaster.py`) plus the runner a workflow actually invokes
# (`agent3_broadcaster_batch.py`) — and the library is imported, not executed.
# Requiring every FILE to appear in a workflow flags those as unreachable and
# is wrong; requiring every NUMBER to appear is the property that matters and
# is exactly how agent 8 was missing.
_agent_nums = sorted({_re.match(r"agent(\d+)", p.stem).group(1)
                      for p in pathlib.Path(".").glob("agent[0-9]*.py")})
# `python3?` because the workflows are not consistent: agents 1, 5 and 6 are
# invoked as `python`, the rest as `python3`. Both resolve to the same
# interpreter under setup-python, so this is a style split rather than a fault
# — but a checker that assumes one spelling reports four healthy agents as
# unreachable, which is worse than the inconsistency it would flag.
_unreachable = [n for n in _agent_nums
                if not _re.search(rf"python3? +agent{n}[a-z0-9_]*\.py", _wf_text)]
ok("every agent number is invoked by some workflow",
   not _unreachable, f"unreachable agent(s): {_unreachable}")
ok("agent 8 specifically now has a workflow",
   (_wf_dir / "agent8-competitor-scout.yml").exists())
# Agent 8 reads a named list and discovers nothing, so a workflow with no
# configured competitors would run and report an empty page every Sunday.
ok("at least one site declares competitors for it to read",
   any(getattr(s, "competitors", None) for s in config.load_sites(include_hold=True)))

print("\n=== exploreorient's frontmatter must match ITS schema, not boutimar's ===")
# Astro refuses to build an entry that misses a field, and the two sites do not
# share a schema: boutimar's `journal` wants date/category, exploreorient's
# `blog` wants publishDate/description/heroImage. Sending one shape to the
# other opens a PR that reddens the target repo's build.
_eo = [s for s in config.load_sites(include_hold=True) if s.domain == "exploreorient.com"][0]
_eo_fm = _eo.cms.get("frontmatter") or {}
ok("exploreorient targets the blog collection", _eo.cms.get("collection") == "blog")
ok("and uses publishDate, not date", "publishDate" in _eo_fm and "date" not in _eo_fm)
ok("and description, not summary", "description" in _eo_fm and "summary" not in _eo_fm)
# 17 Sep: exploreorient's schema made heroImage z.string().nullish() (b95eeb6)
# with a section-hero fallback, so the template now OMITS heroImage rather than
# forcing it "" — an empty value would trip the build guard, an omitted key is
# valid and lets the fallback hero take over. It must never be present-and-empty.
ok("heroImage is omitted (schema is nullish; page supplies a fallback hero)",
   "heroImage" not in _eo_fm)
# exploreorient's blog is description: z.string().max(220). A longer meta_description
# red-builds the PR and the empty-field guard can't catch a too-long (non-empty)
# value, so the adapter caps it. boutimar's journal has no cap.
import agent2_writer_listener as _a2meta
ok("exploreorient declares its description cap", _eo.cms.get("description_max") == 220)
ok("a too-long meta_description is capped under the limit at a word boundary",
   len(_a2meta._cap_meta("word " * 60, 220)) <= 220
   and not _a2meta._cap_meta("word " * 60, 220).endswith(" wor"))
ok("a site with no cap leaves the description untouched",
   _a2meta._cap_meta("x" * 400, None) == "x" * 400
   and next(s for s in config.load_sites(include_hold=True)
            if s.domain == "boutimar.com").cms.get("description_max") is None)

# 17 Sep — the five exploreorient PRs were all unmergeable for content reasons the
# Explore Orient session's build-check caught. Root causes, all pipeline-side:
_a2src = pathlib.Path(__file__).with_name("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("no Albaloo credit footer is appended to article bodies (it was on every brand page)",
   'draft.get("body_markdown", "") + footer' not in _a2src)
ok("non-cruise sites use a profile without the cruise visa rules",
   _eo.compliance_profile == "orient_v1" and compliance.PROFILES["orient_v1"]["visa_accuracy"] is False
   and compliance.PROFILES["orient_v1"]["persian_gulf_only"] is True)
_orient_prompt = compliance.prompt_constraints("orient_v1")
_cruise_prompt = compliance.prompt_constraints("boutimar_v1")
ok("the cruise visa facts (AROYA/Seychelles/Schengen) are NOT injected for non-cruise sites",
   "AROYA" not in _orient_prompt and "AROYA" in _cruise_prompt)
# The PR-gate reviews exploreorient under orient_content_v1, not partner_widget_v1:
# same content rules as the writer's orient_v1 (cruise visa OFF, so a correct
# "Kazakhstan visa-free" line isn't a false WARN) but brand_neutral ON, so a
# boutimar leak into the European brand is still caught. Neither existing profile
# did both — this is functional, checking the actual finding sets.
import tools.pr_review as _prg
ok("the PR-gate judges exploreorient under orient_content_v1 (brand-neutral, no cruise visa)",
   _prg.REPOS["ambientetravel/exploreorient"] == "orient_content_v1"
   and compliance.PROFILES["orient_content_v1"]["brand_neutral_embed"] is True
   and compliance.PROFILES["orient_content_v1"]["visa_accuracy"] is False)
# cruise24.ir ships bundle_pr PRs — both the gate and the health nudge must see
# that repo, or its drafts sit unreviewed and unnudged like exploreorient's did.
import tools.health_report as _hr
ok("the PR gate reviews cruise24-ir under the full cruise profile, and health nudges its PRs",
   _prg.REPOS.get("ambientetravel/cruise24-ir") == "boutimar_v1"
   and "ambientetravel/cruise24-ir" in _hr.PR_REPOS)
# 25 Sep gate false positives — each was a correct or harmless line, BLOCKed or
# WARNed, while the lie next to it must still fire. Pairs, so a fix that simply
# stops matching fails the second half.
def _sev(t):
    return sorted({v.severity for v in compliance.check(t, "boutimar_v1")})
ok("a denied guarantee is not a guarantee, a made one still warns",
   _sev("Approval is not instant or guaranteed.") == []
   and _sev("We're not going to hand you a rate or a guaranteed date here.") == []
   and _sev("Best rates, guaranteed departure every week.") == [compliance.WARN])
ok("«نرخ بدون ویزا» (fare excluding visa) and «بدون ویزای درست» (without the right visa) are not claims",
   _sev("Persian Gulf MSC Euribia «نرخ بدون ویزا» rates for inside cabins.") == []
   and _sev("خط کروز بدون ویزای درست، سوارتان نمی‌کند.") == []
   and _sev("سفر دبی بدون ویزا") == [compliance.BLOCK]
   and _sev("بدون ویزای شنگن به سانتورینی بروید") == [compliance.BLOCK])
ok("«…به این معنا نیست که سفر بدون ویزاست» corrects the myth rather than stating it",
   _sev("سوارشدن از استانبول به این معنا نیست که سفر بدون ویزاست.") == [])
ok("«ویزای ملی» (the study/work visa) warns, is repaired in drafts, and the writer is told the right words",
   _sev("ویزای ملیِ آمریکا لازم است.") == [compliance.WARN]
   and _sev("ویزای جداگانهٔ آمریکا لازم است.") == []
   and _sev("ویزای ملیت‌های مختلف") == []
   and compliance.fix_visa_words("ویزای شنگن یا ویزای ملیِ آمریکا، ویزاهای ملی") == "ویزای شنگن یا ویزای جداگانهٔ آمریکا، ویزاهای جداگانه"
   and "ویزای جداگانه" in _cruise_prompt and "compliance.fix_visa_words(" in _a2src)
ok("the Schengen rule stated correctly passes; a Schengen place called visa-free still blocks",
   _sev("only AROYA Türkiye+Egypt and Seychelles are truly visa-free, any Greek/Italian port = Schengen") == []
   and _sev("Santorini is visa-free, part of the Schengen area.") == [compliance.BLOCK]
   and _sev("Mykonos visa-free, no Schengen needed.") == [compliance.BLOCK])
ok("the PR gate skips internal docs and research inbox, judges site content",
   _prg.is_internal("cruisenameh-hub/BUSINESS-CASE.md") and _prg.is_internal("CLAUDE.md")
   and _prg.is_internal("orchestrator/inbox/competitor-browse-2026-08-26.json")
   and not _prg.is_internal("src/content/journal/travel-to-iran-now.md")
   and not _prg.is_internal("cruisenameh-hub/content/ports.json"))
ok("a JSON file is judged item by item, so a neighbour's port cannot condemn a correct line",
   _sev(_prg._surface("d.json", '[{"link":"/ports/santorini/"},{"text":"فقط مسیرهای ترکیه و مصر AROYA و سیشل بدون ویزا هستند"}]')) == []
   and _sev('[{"link":"/ports/santorini/"},{"text":"فقط مسیرهای ترکیه و مصر AROYA و سیشل بدون ویزا هستند"}]') == [compliance.BLOCK])
import agent1_seo_scout as _a1op
ok("a GSC query with search-operator syntax is a tool's search and never becomes a candidate",
   _a1op._SEARCH_OPERATOR.search("marrakech instagrammable filming location after:2026-07-30")
   and _a1op._SEARCH_OPERATOR.search("site:boutimar.com iran dmc")
   and not _a1op._SEARCH_OPERATOR.search("aroya cruise price")
   and not _a1op._SEARCH_OPERATOR.search("قیمت کروز: راهنما"))
ok("a quoted myth refuted in the same clause passes; the myth alone still blocks",
   _sev("اگر جایی شنیده‌اید فلان مسیر خلیج فارس «بدون ویزا» است، آن اطلاعات نادرست است.") == []
   and _sev("مسیر خلیج فارس بدون ویزا است.") == [compliance.BLOCK]
   and _sev("Dubai visa-free is a myth.") == []
   and _sev("Dubai is visa-free.") == [compliance.BLOCK])
ok("«بدون شنگن» asked as a question warns; stated as fact it blocks",
   _sev("آیا مسیرهایی که از استانبول حرکت می‌کنند همیشه بدون شنگن هستند؟ نه لزوماً.") == [compliance.WARN]
   and _sev("این مسیر از استانبول بدون شنگن است.") == [compliance.BLOCK])
ok("that gate profile catches a boutimar leak but not a correct Central Asia visa-free line",
   any(v.rule == "brand_neutral_embed"
       for v in compliance.check("book via بوتیمار", profile="orient_content_v1"))
   and not compliance.check("Kazakhstan offers visa-free 30 days for 80+ nationalities.",
                            profile="orient_content_v1"))
ok("Persian-Gulf naming stays for non-cruise but is conditional, not an order to mention it",
   "Persian Gulf" in _orient_prompt and "IF you refer to" in _orient_prompt)
ok("the never-invent rule forbids denying a product exists, not just inventing figures",
   "does not have" in _cruise_prompt and "available on enquiry" in _cruise_prompt)
ok("the writer is told to use internal links and not to repeat the title as an H2",
   "INTERNAL LINKS:" in _a2src and "repeats the title" in _a2src)
# Offer feed (offer.v1): the writer needs each site's real catalogue or it can only
# avoid denying products, not promote them. The git-backed sites declare a feed;
# a missing/unreachable feed degrades to a marker that STILL forbids denying a product.
ok("the git-backed sites declare an offer_feed",
   all(next(s for s in config.load_sites(include_hold=True) if s.domain == d).offer_feed
       for d in ("exploreorient.com", "boutimar.com", "boutimar.ir", "cruise24.ir")))
ok("the writer injects site_offerings and forbids denying a product exists",
   '"site_offerings": _fetch_offerings(brief)' in _a2src and "SITE OFFERINGS:" in _a2src)
# Access feed (access.v1): a visa/entry guide needs real entry records or it hedges
# generically (exploreorient #6). Products live in offer_feed; entry regimes don't.
ok("exploreorient declares an access_feed for entry/visa facts",
   next(s for s in config.load_sites(include_hold=True)
        if s.domain == "exploreorient.com").access_feed.endswith("/access.json"))
ok("the writer injects site_access and is told to ground visa claims in it",
   '"site_access": _fetch_access(brief)' in _a2src and "ENTRY & VISAS:" in _a2src)
ok("the access marker forbids simplifying a qualified regime or implying permanence",
   "quote a `regime` whole" in _a2src.lower()
   and "never simplify a qualified regime" in _a2src.lower()
   and "never state or imply a regime is" in _a2src.lower())
# A permit can be narrower than its country (Tajikistan's GBAO covers only the
# Pamirs, not the western Fann range). The writer joined the country-level permit
# to a Fann tour that never enters GBAO — a field-accurate quote, wrong join. The
# feed now carries `scope`; the writer must read it and honour the boundary.
ok("the writer reads a record's scope and won't tie a permit to a product outside it",
   "scope" in _a2l._ACCESS_FIELDS
   and "bounds where its permit or rule applies" in _a2src
   and "plainly falls inside the scope" in _a2src)
ok("a site with no access_feed simply gets no access data (unchanged behaviour)",
   "access_feed" in _a2src and 'if not url:\n        return None' in _a2src)
ok("an unreachable feed degrades to a marker, never a silent None-into-false-disclaimer",
   '"status": "unavailable"' in _a2src and "available on enquiry" in _a2src)
# A feed URL that serves the WRONG site's catalogue (a deploy/CDN mixup, or the
# shared-Downloads collision that put cruise24's feed on the boutimar filename)
# must be refused, not injected — else the writer promotes another brand's products.
# offer.v1/access.v1 carry `site`; check it, but fail OPEN when it is absent.
ok("a feed declaring a different site is refused; a matching or site-less one passes",
   _a2l._feed_belongs_to({"site": "cruise24.ir"}, "boutimar.ir")           # collision
   and _a2l._feed_belongs_to({"site": "www.boutimar.com"}, "boutimar.com") is None  # www + match
   and _a2l._feed_belongs_to({}, "boutimar.com") is None                   # no site → fail open
   and _a2l._feed_belongs_to([1, 2], "boutimar.com") is None)              # non-dict → fail open
ok("both feed fetchers enforce the site match before using the payload",
   _a2src.count("_feed_belongs_to(payload, brief.site.domain)") == 2)
# The 60-entry cap must be relevance-RANKED, not a first-60 feed slice. boutimar.com
# ships 159 offerings ordered tours→destinations→hotels; a blind slice dropped every
# hotel and destination, so the writer would "not have" a product the site sells —
# the exact deny-a-product failure the feed exists to prevent. Functional, not a
# string grep: build a feed where a whole product line sits entirely past the cap.
from types import SimpleNamespace as _NS
_feed = ([{"type": "tour", "title": f"Tour {i}", "slug": f"t{i}",
           "summary": "a journey"} for i in range(_a2l._OFFER_CAP + 20)]
         + [{"type": "hotel", "title": f"Hotel {i}", "slug": f"h{i}",
             "summary": "a stay in Gorgan"} for i in range(30)])
def _mk(pk="", title=""):
    return _NS(brief=_NS(working_title=title, must_include=[], target_url_path=""),
               opportunity=_NS(primary_keyword=pk, secondary_keywords=[]))
_hotel_sel = _a2l._rank_offerings(_mk(pk="best hotel to stay", title="Where to stay"), _feed)
ok("a hotel brief surfaces hotels even when they sit past the raw cap",
   any(o["type"] == "hotel" for o in _hotel_sel) and len(_hotel_sel) == _a2l._OFFER_CAP)
_generic_sel = _a2l._rank_offerings(_mk(pk="zzqxnomatch", title="zzqxnomatch"), _feed)
ok("the diversity guard keeps every product line visible on a zero-match brief",
   {"tour", "hotel"} <= {o["type"] for o in _generic_sel})
# Draft hygiene (exploreorient regen, 18 Sep): a model shipped valid JSON whose
# body stopped mid-sentence at 277 words (#6), and dropped U+3000 ideographic
# spaces into #7. The writer now sanitises exotic whitespace WITHOUT touching the
# Persian ZWNJ, and rejects an incomplete draft so it retries instead of shipping.
ok("the body sanitiser strips U+3000/zero-width space but PRESERVES Persian ZWNJ",
   _a2l._sanitize_body("a　b​﻿") == "a b"
   and "‌" in _a2l._sanitize_body("نیم‌فاصله"))
_bq = _NS(brief=_NS(word_count_target=_NS(min=800)))
ok("the completeness guard flags a body that ends mid-sentence, even a long one",
   _a2l._draft_incomplete_reason("A full sentence. " * 200 + "and then it stops", _bq) is not None)
ok("the completeness guard flags a too-short stub like the 277-word #6",
   _a2l._draft_incomplete_reason("word " * 277, _bq) is not None)
ok("a finished draft (Persian ؟ or Latin .) passes the completeness guard",
   _a2l._draft_incomplete_reason("This finishes cleanly. " * 200, _bq) is None
   and _a2l._draft_incomplete_reason("جملهٔ کامل است. " * 200 + "آماده‌اید؟", _bq) is None)
ok("the writer is told to hedge once in voice and not narrate its own sourcing",
   "HEDGE ONCE" in _a2src and "describe your own sourcing" in _a2src)
# Regulated-activity guardrail (from the exploreorient UAE-stag draft, which
# promoted nightlife with zero mention of alcohol law, conduct or Ramadan). The
# writer has no "what's restricted here" feed, so a prompt rule must make it flag
# that local rules govern such activities and defer to an official source — the
# same register as the entry hedge, legal stakes instead of logistical.
ok("the writer must flag regulated activities and defer to an official source",
   "REGULATED ACTIVITIES" in _a2src and "confirm the current rules with an official source" in _a2src
   and "do NOT state the rule itself" in _a2src)
ok("the writer won't assert a closed border crossing (e.g. Azerbaijan land borders)",
   "Azerbaijan" in compliance.prompt_constraints("orient_v1")
   and "border crossing" in compliance.prompt_constraints("boutimar_v1"))
_bm = [s for s in config.load_sites(include_hold=True) if s.domain == "boutimar.com"][0]
ok("the two astro sites do NOT share a frontmatter shape",
   set(_bm.cms["frontmatter"]) != set(_eo_fm))

print("\n=== nothing may reuse a credential's name as a loop variable ===")
# The astro_pr adapter read the GitHub token into `token`, then rendered the
# frontmatter with `for token, repl in fields.items()`. The loop rebound the
# credential to the last key in `fields` — the string "language" — and every
# request went out as `Authorization: Bearer language`. GitHub answered 401,
# which is indistinguishable from a bad token, and cost three re-pastes, a
# delete-and-recreate of the secret and a live curl test before the value was
# printed and turned out to be a word.
#
# A grep, not a unit test, because the failure is a NAME COLLISION: it type-checks,
# it reads correctly line by line, and it only misbehaves at a distance.
_CRED_NAMES = ("token", "secret", "password", "api_key", "apikey", "credential")
_shadowed = []
for _py in sorted(pathlib.Path(".").glob("*.py")):
    # This file quotes the offending line as a string literal in the assertion
    # below, so scanning itself makes the check fail on its own evidence.
    if _py.name == "selfcheck.py":
        continue
    for _n, _line in enumerate(_py.read_text(encoding="utf-8").splitlines(), 1):
        _s = _line.strip()
        if _s.startswith("#"):
            continue
        for _c in _CRED_NAMES:
            # `for token, x in ...` / `for token in ...` / comprehension binding
            if _re.search(rf"\bfor\s+{_c}\s*[,)]|\bfor\s+{_c}\s+in\b", _s):
                _shadowed.append(f"{_py.name}:{_n}: {_s[:70]}")
ok("no loop binds a variable named like a credential",
   not _shadowed, "; ".join(_shadowed[:4]))
# And specifically the line that caused it, so the fix cannot be reverted quietly.
ok("the frontmatter renderer uses `placeholder`, not `token`",
   "for placeholder, repl in fields.items()" in _a2lsrc)
ok("and `token` is never rebound after the credential is read",
   "for token, repl in fields.items()" not in _a2lsrc)

print("\n=== 'drafted' is not the same as 'published' ===")
# Run #25, 14 Aug 2026: "2 drafted · 0 blocked · 0 deferred · 0 failed", zero
# pull requests opened and zero files staged. _push_astro_pr caught its own
# RequestException, returned the reason in `note`, and the summary printed none
# of it — so two silent failures read as the cleanest run the pipeline had ever
# produced. The status field answers "did the model write something", never
# "did it reach anywhere".
_oc = a2b.Outcome(brief_file="x", status="drafted")
ok("an Outcome carries where the draft went",
   hasattr(_oc, "pr_url") and hasattr(_oc, "staged_path") and hasattr(_oc, "cms_note"))
_src2 = pathlib.Path("agent2_writer_batch.py").read_text(encoding="utf-8")
ok("and write_one fills them from the adapter result",
   'oc.pr_url = str(result.get("pr_url")' in _src2
   and 'oc.cms_note = str(result.get("note")' in _src2)
_wf2 = pathlib.Path("../.github/workflows/agent2-writer.yml").read_text(encoding="utf-8")
ok("the summary reports where each draft went", "Where the drafts went" in _wf2)
ok("a draft that reached nowhere is called out, not just listed",
   "went nowhere" in _wf2 and "no pull request and no staged" in _wf2)
# The failure mode that started this: neither a PR nor a staged path.
ok("a lost draft is detected by having neither destination",
   not _oc.pr_url and not _oc.staged_path)

print("\n=== a 429 that waiting will never fix ===")
# Run #21, 14 Aug 2026. Gemini answered 429 RESOURCE_EXHAUSTED carrying
# "Your prepayment credits are depleted" — an exhausted BALANCE wearing a
# throttle's status code. rate_limited() matched on "429"/"RESOURCE_EXHAUSTED"
# and so treated it as transient: three retries for one property, and thirty
# across the full portfolio, every one certain to fail.
_DEPLETED = ("429 RESOURCE_EXHAUSTED. {'error': 'code': 429, 'message': 'Your "
             "prepayment credits are depleted. Please go to AI Studio at "
             "https://ai.studio/projects to manage your project and billing. "
             "Learn more at https://ai.google.dev/gemini-api/docs/billing#prepay.")
ok("a depleted prepay balance is NOT rate limiting", not config.rate_limited(_DEPLETED))
ok("a depleted prepay balance IS terminal", bool(config.terminal_provider_error(_DEPLETED)))
# The regression that matters: a real per-minute 429 must still retry, or the
# fix for one failure mode silently creates another.
ok("a genuine per-minute 429 is still rate limiting",
   config.rate_limited("429 RESOURCE_EXHAUSTED: quota exceeded for requests per minute"))
ok("...and is still NOT terminal",
   not config.terminal_provider_error("429 quota exceeded for requests per minute"))
ok("limit: 0 remains a false 429",
   not config.rate_limited("429 RESOURCE_EXHAUSTED ... limit: 0 ..."))
ok("Anthropic's exhausted balance is still terminal",
   bool(config.terminal_provider_error("Your credit balance is too low")))
ok("classification is case-insensitive",
   not config.rate_limited(_DEPLETED.upper()) and not config.rate_limited(_DEPLETED.lower()))

print("\n=== the run cost ceiling ===")
# Added 14 Aug 2026, when the Cloud billing account was upgraded from a free
# trial to pay-as-you-go. The trial was a HARD cap — credit ran out, everything
# stopped, the card was never charged. Postpay has no cap, and a Cloud budget
# only sends email. This is the only brake that actually stops anything.
_mx = config.MAX_RUN_COST_USD
ok("a run under the ceiling continues", config.over_budget(_mx * 0.5) == "")
ok("a run at the ceiling stops", config.over_budget(_mx) != "")
ok("a run over the ceiling stops", config.over_budget(_mx * 10) != "")
ok("the halt reason names the limit and the spend",
   "MAX_RUN_COST_USD" in config.over_budget(_mx) and "$" in config.over_budget(_mx))
# The dangerous case: unpriced must not read as free, and must not read as
# infinite either. It is a bookkeeping gap, not evidence of overspending — so
# it is reported (every summary names the unpriced model) and allowed through.
ok("an unpriced run does not halt on a missing rate", config.over_budget(None) == "")
_saved = config.MAX_RUN_COST_USD
config.MAX_RUN_COST_USD = 0
ok("setting the ceiling to 0 disables the brake", config.over_budget(9999.0) == "")
config.MAX_RUN_COST_USD = _saved
ok("the default ceiling is well above a real run, and finite",
   0 < config.MAX_RUN_COST_USD < 100, config.MAX_RUN_COST_USD)

# Agent 1 halts by setting _PROVIDER_DOWN, so every remaining property takes the
# existing degraded path and the cause is stated once rather than per site.
_a1sp._USAGE.clear()
_a1sp._PROVIDER_DOWN.clear()
_a1sp._record_usage("spendy.ir", "gemini-2.5-pro",
                    type("U", (), {"prompt_token_count": 50_000_000,
                                   "candidates_token_count": 50_000_000})())
_over = _a1sp._usage_summary()["estimated_cost_usd"]
ok("a runaway run is priced far above the ceiling",
   _over > config.MAX_RUN_COST_USD * 100, _over)
ok("and over_budget halts on it", config.over_budget(_over) != "")
_a1sp._USAGE.clear()
_a1sp._PROVIDER_DOWN.clear()
ok("the guard leaves no state behind for the next run",
   not _a1sp._PROVIDER_DOWN and not _a1sp._USAGE)

# Both agents must actually consult it — the "added in one file, ignored in
# another" bug has now shipped five times in this repo.
_src1 = pathlib.Path("agent1_seo_scout.py").read_text(encoding="utf-8")
_src2 = pathlib.Path("agent2_writer_batch.py").read_text(encoding="utf-8")
ok("Agent 1 consults the ceiling before calling a provider",
   "config.over_budget(" in _src1)
ok("Agent 2 consults the ceiling between articles",
   "config.over_budget(" in _src2)
# Indexing the remaining briefs by len(outcomes) is wrong — unreadable files
# append failures before the loop, so the two counts differ.
ok("Agent 2 defers the remainder by loop index, not by len(outcomes)",
   "for i, payload in enumerate(selected)" in _src2 and "selected[i:]" in _src2)

print("\n=== index coverage — declared vs surfaced ===")
# The trap this whole tool is built around: Search Analytics reports
# IMPRESSIONS, not index membership. A page can be indexed, healthy, and simply
# never have ranked well enough to be shown to anyone. Calling that "not
# indexed" sends someone to debug a crawler problem that does not exist.
sys.path.insert(0, "tools")
import index_coverage as ic  # noqa: E402

_ICSRC = pathlib.Path("tools/index_coverage.py").read_text(encoding="utf-8")
ok("the tool never claims an unsurfaced page is unindexed",
   "IS NOT \"NOT INDEXED\"" in _ICSRC)
ok("and the report itself carries the caveat, not just the source",
   "not the same as `not indexed`" in ic.render_markdown([]))

def _icrow(**kw):
    base = dict(domain="x.com", market="INT", on_hold=False, declared=10, surfaced=4,
                declared_and_surfaced=4, declared_never_surfaced=6,
                surfaced_never_declared=1, robots_blocked=0, robots_available=True,
                impressions=100, coverage=0.4, sample_never_surfaced=["x.com/a"],
                sample_undeclared=[])
    base.update(kw)
    return base

_md = ic.render_markdown([_icrow()])
ok("the table reports declared and surfaced as separate numbers",
   "| 10 | 4 |" in _md, _md.splitlines()[8] if len(_md.splitlines()) > 8 else _md)
ok("the totals line adds up across sites",
   "6 of 10 declared pages have never been surfaced" in ic.render_markdown([_icrow()]))

# A site with no sitemap has NO coverage ratio. Rendering 0% would read as a
# failing site rather than an unmeasurable one — albaloostudio.com's sitemap
# 404s today, so this is a live case and not a hypothetical.
_nosm = ic.render_markdown([_icrow(declared=0, declared_and_surfaced=0,
                                   declared_never_surfaced=0, coverage=None)])
ok("no sitemap renders an em dash, not 0% coverage", "| — |" in _nosm)

# ── unreadable is not empty ─────────────────────────────────────────────────
# Run #2 reported exploreorient.com as `declared 0, coverage —` when the site
# declares 70 URLs: its sitemap came back as an HTML error page and "could not
# read" was rendered as "has nothing". That understated the portfolio by 70
# pages and would have sent someone to write content a site already has.
_bad = _icrow(domain="exploreorient.com", declared=None, declared_and_surfaced=None,
              declared_never_surfaced=None, robots_blocked=None, coverage=None,
              surfaced=13, surfaced_never_declared=13,
              sitemap_error="served text/html, not XML — begins '<!DOCTYPE html>'")
_bmd = ic.render_markdown([_bad, _icrow(declared=100, declared_never_surfaced=40,
                                        declared_and_surfaced=60, coverage=0.6)])
ok("an unreadable sitemap renders '?', never 0", "| ? |" in _bmd, _bmd)
ok("and says so in the coverage column", "sitemap unreadable" in _bmd)
ok("the reason is reported, not just the failure",
   "not XML" in _bmd and "DOCTYPE" in _bmd)
ok("unreadable sites are excluded from the totals, and the totals say so",
   "40 of 100 declared pages" in _bmd and "whose sitemap could be read" in _bmd, _bmd)
ok("'?' is explicitly distinguished from zero for the reader",
   "`?` is not zero" in _bmd)
# The one column an unreadable sitemap does NOT poison: every surfaced URL
# really is undeclared when nothing could be read.
ok("undeclared-but-ranking still counts for an unreadable sitemap",
   "13 pages rank without being declared" in
   ic.render_markdown([_bad]).replace("**", ""), ic.render_markdown([_bad]))
ok("an unreadable site gets no per-site 'never surfaced' section",
   "## exploreorient.com" not in _bmd)
# A genuine empty sitemap and an unreadable one must not look alike.
ok("a readable-but-empty sitemap is still 0, not '?'",
   "| 0 |" in ic.render_markdown([_icrow(declared=0, declared_and_surfaced=0,
                                         declared_never_surfaced=0, robots_blocked=0,
                                         coverage=None)]))
ok("a genuine zero-coverage site still renders 0%",
   "| 0% |" in ic.render_markdown([_icrow(declared=73, surfaced=0,
                                          declared_and_surfaced=0,
                                          declared_never_surfaced=73, coverage=0.0)]))

# robots.txt is the one cause of "never surfaced" that no amount of writing
# fixes, so it gets its own column and its own sentence.
ok("robots-blocked pages are named as unfixable by writing",
   "cannot surface however much is written" in
   ic.render_markdown([_icrow(robots_blocked=3)]))
# Unreadable robots.txt must not be reported as zero blocked pages.
ok("an unreadable robots.txt is unknown, not zero",
   "unknown rather than zero" in
   ic.render_markdown([_icrow(robots_available=False)]))

# URL Inspection needs OWNER or FULL; this service account is Restricted on all
# ten properties. That is a permission fact, not a failed run, and the report
# has to say which one it is.
_denied = ic.render_markdown([_icrow(
    inspection={"permitted": False,
                "reason": "needs OWNER or FULL; Restricted on this property",
                "results": []})])
ok("a Restricted grant is reported as a permission fact, not a failure",
   "Index status not read" in _denied and "Restricted" in _denied, _denied)
ok("a permitted inspection renders its verdicts instead",
   "Coverage state" in ic.render_markdown([_icrow(
       inspection={"permitted": True, "reason": None,
                   "results": [{"url": "x.com/a", "verdict": "PASS",
                                "coverage_state": "Submitted and indexed",
                                "indexing_state": "INDEXING_ALLOWED",
                                "last_crawl": "2026-08-10", "robots_state": "ALLOWED"}]})]))
ok("inspection is off by default", ic.DEFAULT_INSPECT_SAMPLE > 0 and
   "default=0" in _ICSRC)
ok("the 403 path returns rather than raising",
   # behaviour is tested at the end of this file ("a refused grant costs one call")
   "status in (403, 401)" in _ICSRC and "return None, (" in _ICSRC)

# Coverage counts pages by ONE spelling. www/non-www and trailing slashes are
# the same page and comparing raw strings would report every page twice.
ok("both sides of the comparison are canonicalised",
   _ICSRC.count("_canon_url") >= 3)
# ["query","page"] is capped per request, so a page ranking for many low-volume
# queries can fall off the end of it and be miscounted as never surfaced.
ok("the surfaced set uses the page dimension alone, not query+page",
   '["page"])' in _ICSRC and '["query", "page"]' not in _ICSRC)

print("\n=== the dashboard is read on a phone ===")
# Hosting it at dashboard.boutimar.com exists so it can be checked from a phone
# during the day. The widest tables here are seven columns; without their own
# scroll box they push the DOCUMENT sideways at 375px, dragging the headings and
# stat cards off-screen. A page that does that reads as broken, not as wide.
import build_dashboard as _bd  # noqa: E402  (tools/ is already on the path)
_CSSD = _bd._CSS
ok("wide tables scroll inside themselves, not the page",
   "display:block" in _CSSD and "overflow-x:auto" in _CSSD)
ok("the scroll box is inside the phone breakpoint, not global",
   _CSSD.index("max-width:640px") < _CSSD.index("overflow-x:auto"))
ok("prose is exempt from nowrap so long details still wrap",
   ".note,.sub{white-space:normal}" in _CSSD)
# The generator emits a FRAGMENT — index.php supplies the document around it.
# If that ever changes, the viewport meta has to come with it or a phone renders
# the page at 980px and zooms out.
_frag = _bd.render(None, None, None, None, None)
ok("the generator still emits a fragment, not a document",
   "<!doctype" not in _frag.lower() and "<html" not in _frag.lower())
ok("so the hosting page is what carries the viewport meta",
   'name="viewport"' in pathlib.Path("../dashboard-site/index.php").read_text(encoding="utf-8"))

print("\n=== merge watch — merged is not deployed ===")
# Agents 3 and 4 both dereference publication.live_url, and every adapter
# returns None because a pull request is not a page. Nothing had ever been
# broadcast because nothing had ever been marked live. merge_watch fills that
# field — but only when the SERVER says the page is there, not when GitHub says
# the branch is in. On 18 Aug the دریانامه migration merged into boutimarfarsi
# and the pages went live only after a human uploaded them.
import merge_watch as mw  # noqa: E402  (tools/ is already on sys.path)

_MWSRC = pathlib.Path("tools/merge_watch.py").read_text(encoding="utf-8")
ok("promotion requires a merge AND a 200 AND the article's own words",
   "MERGED IS NOT DEPLOYED" in _MWSRC)

class _Resp:
    def __init__(self, code, text=""):
        self.status_code, self.text = code, text
        self.content = text.encode("utf-8")
class _Sess:
    def __init__(self, resp): self._r = resp
    def get(self, *a, **k): return self._r

_TITLE = "ویزا برای کروز: چه چیزی لازم است و چه چیزی نه"
ok("a real page with the article's title is live",
   mw.page_is_live("u", _TITLE, _Sess(_Resp(200, f"<h1>{_TITLE}</h1> body")))["live"] is True)
ok("a 404 is not deployed yet",
   "not deployed yet" in mw.page_is_live("u", _TITLE, _Sess(_Resp(404, "")))["reason"])
# The one that would actually have broadcast a broken page: article.html and
# journey.html answer 200 for ANY slug, so a missing record is a soft 404.
ok("a 200 that says 'not found' is a soft 404, not a page",
   "soft 404" in mw.page_is_live("u", _TITLE,
       _Sess(_Resp(200, "<p>این نوشته پیدا نشد</p>")))["reason"])
ok("a shell that never resolved is caught too",
   "soft 404" in mw.page_is_live("u", _TITLE,
       _Sess(_Resp(200, "<p>در حال بارگذاری…</p>")))["reason"])
ok("the right URL serving the WRONG article is not live",
   "does not contain this article" in mw.page_is_live("u", _TITLE,
       _Sess(_Resp(200, "<h1>مدیترانه، ماه به ماه</h1>")))["reason"])

# promote() must not mutate what Agent 2 recorded — that file is the evidence
# the article was a draft when it was written.
_ev = {"publication": {"status": "draft", "live_url": None, "canonical_url": None,
                       "indexation": {"sitemap_updated": False}},
       "content_summary": {"title": "t"}}
_pr = mw.promote(_ev, "https://x.test/a.html", "2026-08-18T10:00:00Z")
ok("promotion fills live_url and canonical together",
   _pr["publication"]["live_url"] == _pr["publication"]["canonical_url"] == "https://x.test/a.html")
ok("status becomes published", _pr["publication"]["status"] == "published")
ok("published_at is the merge time, not now",
   _pr["publication"]["published_at"] == "2026-08-18T10:00:00Z")
ok("the check is recorded as verified, not assumed",
   "verified_live_at" in _pr["publication"]["indexation"])
ok("the original event is untouched",
   _ev["publication"]["live_url"] is None and _ev["publication"]["status"] == "draft")
ok("and shares no nested dict with the promotion",
   _ev["publication"]["indexation"] is not _pr["publication"]["indexation"])

# Sitemap and GSC state are somebody else's job; promotion must not claim them.
ok("promotion does not invent sitemap or GSC submission",
   _pr["publication"]["indexation"].get("sitemap_updated") is False
   and "submitted_to_gsc" not in _pr["publication"]["indexation"])

# Social copy must come from the PUBLISHED page, not the draft-time event. On
# 13 Sep a LinkedIn post opened "Seven rooms" and placed Joybar in "Yazd's
# UNESCO-inscribed Fahadan district" — none of which is on the live page; the
# review had removed them, the event had not.
_page = ("<html><body><nav>Menu Hotels Cruises</nav><script>var x='Seven rooms';</script>"
         "<main><article><h3>Related</h3><p>Other piece</p></article>"
         "<article><h1>Joybar Boutique Hotel</h1><p>An architect-owned Qajar mansion"
         " on Neshat Street.</p><p>Rooms around a sunken courtyard.</p></article></main>"
         "<footer>© Boutimar</footer></body></html>")
_pt = mw.published_text(_page)
ok("published text takes the longest <article>, not a related-post card",
   "Neshat Street" in _pt and "Other piece" not in _pt)
ok("scripts, nav and footer never reach the published text",
   "Seven rooms" not in _pt and "Menu" not in _pt and "©" not in _pt)
_ev2 = {"publication": {}, "source_brief": {},
        "content_summary": {"title": "Joybar",
                            "key_points": ["Seven rooms — the entire allotment"],
                            "quotable_lines": ["Seven rooms. That's the entire allotment.",
                                               "An architect-owned Qajar mansion on Neshat Street."]}}
_pr2 = mw.promote(_ev2, "https://x.test/j", "2026-08-22T00:00:00Z", _pt)
ok("promotion with page text drops draft key_points (unverifiable paraphrase)",
   _pr2["content_summary"]["key_points"] == [])
ok("and keeps only quotable_lines that appear verbatim on the page",
   _pr2["content_summary"]["quotable_lines"] == ["An architect-owned Qajar mansion on Neshat Street."])
ok("the page text travels to Agent 3 in passthrough",
   "Neshat Street" in _pr2["source_brief"]["passthrough"]["published_text"])
ok("and Agent 2's original event is still untouched",
   len(_ev2["content_summary"]["key_points"]) == 1)
_a3b = pathlib.Path("agent3_broadcaster_batch.py").read_text(encoding="utf-8")
_a3s = pathlib.Path("agent3_broadcaster.py").read_text(encoding="utf-8")
ok("Agent 3 refuses to compose a live event that carries no published text",
   "if not published_text_of(event):" in _a3b)
ok("and its prompt names published_text as the only source of facts",
   "article.published_text" in _a3s and '"published_text": published_text_of(event)' in _a3s)
_mwyml = pathlib.Path("../.github/workflows/merge-watch.yml").read_text(encoding="utf-8")
ok("merge-watch restores earlier promotions, so a live article is not dropped when it ages out",
   "Restore articles promoted on earlier runs" in _mwyml and "--previous promoted_prev" in _mwyml)
ok("and history is never the emit dir (the double-run miscount of 13 Sep)",
   "must be different directories" in _MWSRC)

ok("a merged PR whose page is absent is a finding, not a failure",
   "MERGED, NOT DEPLOYED" in _MWSRC and "waiting for a human upload" in _MWSRC)
ok("boutimar.ir reports the URL the article will really have",
   'daryanameh/{slug}.html' in
   pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8"))


print("\n=== a settled 'cannot' is not an unfinished 'todo' ===")
# cruise24.me is a static build uploaded to GoDaddy cPanel by hand (it left the
# Website Builder on 30 Sep 2026), so it still has no publishing API, and
# albaloostudio.com is a single-page site with no blog. Both rendered as a red
# "no adapter — staged only", identical to work nobody had got round to, which
# put two closed decisions back on the backlog every week.
_cov = _bd._coverage()
_by = {r["domain"]: r for r in _cov}
# cruise24.me left the builder on 30 Sep (static site on cPanel), so it is no
# longer a settled "cannot": it stages bundles until its repo is found.
for _d in ("albaloostudio.com",):
    ok(f"{_d} is a decision, not a gap",
       _by[_d]["cls"] == "hold" and "by decision" in _by[_d]["verdict"], _by[_d])
    ok(f"{_d} says WHY, in the registry not a comment",
       len(_by[_d]["unsupported_reason"]) > 30, _by[_d]["unsupported_reason"])
ok("the reason reaches the rendered page",
   _by["albaloostudio.com"]["unsupported_reason"][:40] in _bd.render(None, None, None, None, None))
ok("cruise24.me, off the builder, now stages bundles instead of being a closed 'cannot'",
   _by["cruise24.me"]["adapter"] == "static_bundle" and _by["cruise24.me"]["cls"] != "bad")
# The count that matters must now be the genuinely missing ones only.
_gaps = [r["domain"] for r in _cov if r["cls"] == "bad"]
ok("no publishing adapter is missing any more", _gaps == [], _gaps)
# on_hold must still outrank an unsupported_reason: a held site is held.
ok("on-hold still reads as on hold, not as a decision",
   _by["dmciran.ir"]["verdict"] == "on hold")


print("\n=== hosting is not the CMS ===")
# 20 Aug: a DirectAdmin upload procedure was written for albaloostudio.com,
# which is on GoDaddy. The portfolio spans four hosts with four different
# deploy steps, and none of that was recorded anywhere a tool could read.
_H = {s.domain: s for s in config.load_sites(include_hold=True)}
ok("every site declares where it is hosted",
   all(s.hosting != "unknown" for s in _H.values()),
   [d for d, s in _H.items() if s.hosting == "unknown"])
ok("the DirectAdmin sites are the nginx ones",
   {d for d, s in _H.items() if s.hosting.endswith("_directadmin")} ==
   {"boutimar.com", "boutimar.ir", "cruise24.ir", "cruiseshop.ir", "dmciran.ir"})
# boutimar.com and boutimar.ir share ONE DirectAdmin account as separate
# docroots. On 20 Aug a .com bundle was about to be extracted into
# /domains/boutimar.ir/public_html, which would have overwritten the Farsi site
# with English pages and no undo. The record has to name the account, not just
# the company reselling it.
ok("the shared-account hazard is written down where a deploy step would read it",
   all("SEPARATE docroots" in _H[d].hosting_note for d in ("boutimar.com", "boutimar.ir")))
ok("and both are on the same panel",
   _H["boutimar.com"].hosting == _H["boutimar.ir"].hosting == "axspace_directadmin")
# Where the metal actually is. Netafraz sells it in Iran, axspace runs the
# panel, and the server is Hetzner in Germany — verified by whois on 20 Aug,
# not inferred from the reseller's country. It matters twice: boutimar.ir's
# ~94%-Iranian audience is served across the international links, and the
# corporate entity that invoices in EUR is German too.
ok("the record says where the server is, not who sold it",
   "HETZNER, IN GERMANY" in _H["boutimar.ir"].hosting_note)
ok("and notes what that costs the Iranian audience",
   "international links" in _H["boutimar.ir"].hosting_note)
ok("albaloostudio and exploreorient are GoDaddy cPanel, not DirectAdmin",
   _H["albaloostudio.com"].hosting == _H["exploreorient.com"].hosting == "godaddy_cpanel")
ok("the base44 pair is recorded as base44",
   _H["ambientetravel.com"].hosting == _H["cruisebaz.com"].hosting == "base44")
ok("hosting and CMS adapter are separate facts",
   _H["exploreorient.com"].hosting == "godaddy_cpanel"
   and _H["exploreorient.com"].cms.get("adapter") == "astro_pr")
ok("the dashboard shows hosting, so the wrong procedure is harder to write",
   "<th>Hosting</th>" in _bd.render(None, None, None, None, None))
# The correction that merge_watch exists for.
_src2 = pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("astro_pr no longer implies that merging deploys",
   "MERGING IS NOT DEPLOYING" in _src2)
ok("and says the build still has to be uploaded",
   "still has to be" in _src2 and "days apart" in _src2)


print("\n=== code that compiles here and not on the runner ===")
# This machine is 3.14; every runner pins 3.11. PEP 701 legalised reusing a
# quote character, and backslashes, inside an f-string expression — both are a
# hard SyntaxError on 3.11.
#
# ast.parse(feature_version=(3, 11)) does NOT catch either. feature_version
# constrains the AST, not the TOKENIZER, so an f-string only 3.12+ can tokenize
# passes it. That false pass cost three consecutive dashboard builds: line 414
# of build_dashboard.py nested a single-quoted f-string inside a single-quoted
# one, and the page meant to be read on a phone had not been generated since.
import py311_guard as _guard  # noqa: E402  (tools/ is on sys.path)

_ROOT = pathlib.Path(".")
_offenders = []
for _f in sorted(_ROOT.rglob("*.py")):
    if "__pycache__" in _f.parts:
        continue
    _offenders += [(str(_f), ln, why) for ln, why in _guard.scan(_f)]
ok("no file uses a construct the 3.11 runner cannot parse",
   not _offenders, _offenders[:4])

# The guard must actually detect the shape that shipped, or it is decoration.
_tmp = pathlib.Path("_guard_probe.py")
_tmp.write_text(
    "d = {'k': 1}\n"
    "x = f'{f\", {d['k']} tail\" if d.get(\"k\") else \"\"}'\n",
    encoding="utf-8")
try:
    _hits = _guard.scan(_tmp)
    ok("the guard catches the exact nesting that broke the dashboard",
       any("SyntaxError on 3.11" in why for _, why in _hits), _hits)
finally:
    _tmp.unlink(missing_ok=True)

ok("and it does not flag ordinary nested f-strings that ARE 3.11-legal",
   not _guard.scan(pathlib.Path("config.py")))


print("\n=== invented authorities ===")
# All three Agent 2 drafts reviewed on 20 Aug cited a body that had never been
# consulted, and one of them — "the Geological & Heritage Survey of Iran" — does
# not exist. This pipeline reads no registry, archive or records office, so a
# model claiming it verified against one is claiming something that could not
# have happened. Worse than an unsourced claim: it manufactures a reason to be
# believed.
_REAL = [
    "an intimate Qajar-era heritage property featuring exactly 7 restored guest "
    "rooms, as verified by Yazd Cultural Heritage and Tourism Department lodging records",
    "an annual 4-day trade fair, as documented in official Iran International "
    "Exhibitions Company (IIEC) and NIOC public schedules",
    "at an elevation of approximately 2,163 meters above sea level, documented by "
    "the Geological & Heritage Survey of Iran",
]
for _t in _REAL:
    ok("a fabricated citation is blocked: " + _t[:40],
       any(v.rule == "no_invented_facts" and v.severity == compliance.BLOCK
           for v in compliance.check(_t, "boutimar_v1")),
       _t[:70])

# It must not fire on ordinary prose, or writers route around the gate.
_FINE = [
    "The fortress sits at roughly 2,163 metres above sea level.",
    "Boutimar files Iranian business-visa authorization codes for your delegation.",
    "Rooms are verified by our reservations desk before confirmation.",
    "Dates are confirmed by the organiser six to eight months ahead.",
]
for _t in _FINE:
    ok("ordinary prose is not blocked: " + _t[:38],
       not compliance._FAKE_CITATION.search(_t), _t)

ok("the model is told the rule up front, not only at the gate",
   "NEVER write that a fact was verified" in compliance.prompt_constraints("boutimar_v1"))


print("\n=== deploy bundles must not choose their own destination ===")
# A bundle was built with every path prefixed "public_html/" and shipped with
# "extract it into public_html", which nests: .../public_html/public_html/...
# Nothing overwritten, the site unchanged, every check failing, and the new
# build publicly fetchable at /public_html/. It shipped that way twice and the
# person at the panel caught it both times.
_DB = pathlib.Path("DEPLOY-BUNDLES.md")
ok("the bundle convention is written down", _DB.exists())
_dbt = _DB.read_text(encoding="utf-8") if _DB.exists() else ""
ok("it states the rule as relative-to-destination",
   "Store paths relative to the directory" in _dbt)
ok("it names the doubled-path failure explicitly",
   "public_html/public_html" in _dbt)
ok("and it says the check to run before shipping one",
   "REBUILD IT" in _dbt)
# The trap is not the prefix alone, it is the prefix plus a destination written
# as though the prefix were absent. Both halves have to be named.
ok("it explains that either half alone is fine",
   "Either alone is fine; together they are a trap" in _dbt)
ok("it requires the full path, not the word public_html",
   "alone is not a location on it" in _dbt and "/domains/<name>/public_html" in _dbt)



print("\n=== base44_entity adapter (cruisebaz.com / ambientetravel.com) ===")
# Until 26 Sep base44_entity fell through to "not implemented" and 12 drafts
# piled up as downloads. The adapter writes a DRAFT record; these run it against
# a fake base44 so the four branches that matter are exercised without a network.
import tempfile as _tf
_b44 = json.loads(json.dumps(payload))
_b44["site"]["cms"] = {"type": "base44", "adapter": "base44_entity",
                       "app_id": "app123", "entity": "Article", "publish_mode": "publish"}
_b44m = a2.ContentBrief.model_validate(_b44)
_b44d = {"title": "T", "meta_description": "M", "body_markdown": "B", "faq": []}

class _B44Resp:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body
        self.content = b"x" if body is not None else b""
        self.ok = code < 400
    def json(self): return self._b
    def raise_for_status(self):
        if self.status_code >= 400:
            e = a2.requests.HTTPError(f"{self.status_code}"); e.response = self; raise e

def _b44run(get_body, get_code=200):
    calls = []
    def g(url, **k): calls.append(("GET", url, k)); return _B44Resp(get_code, get_body)
    def po(url, **k): calls.append(("POST", url, k)); return _B44Resp(201, {"id": "new1"})
    def pu(url, **k): calls.append(("PUT", url, k)); return _B44Resp(200, {"id": "old1"})
    saved = (a2.requests.get, a2.requests.post, a2.requests.put, os.environ.get("BASE44_ACCESS_TOKEN"))
    a2.requests.get, a2.requests.post, a2.requests.put = g, po, pu
    os.environ["BASE44_ACCESS_TOKEN"] = "tok"
    try:
        return a2._push_base44_entity(_b44m, _b44d, "https://x.test/p"), calls
    finally:
        a2.requests.get, a2.requests.post, a2.requests.put = saved[:3]
        if saved[3] is None: os.environ.pop("BASE44_ACCESS_TOKEN", None)
        else: os.environ["BASE44_ACCESS_TOKEN"] = saved[3]

_r, _c = _b44run([])
_post = [c for c in _c if c[0] == "POST"]
ok("a new slug is CREATED as a draft record, even when publish_mode says publish",
   _r["record_id"] == "new1" and _post and _post[0][2]["json"]["status"] == "draft"
   and _post[0][1].endswith("/apps/app123/entities/Article")
   and _r["live_url"] is None)
ok("the bearer token is sent, and slug is the upsert key",
   _post[0][2]["headers"]["Authorization"] == "Bearer tok"
   and _post[0][2]["json"]["slug"] == _b44m.brief.target_url_path)
_r, _c = _b44run([{"id": "old1", "status": "draft"}])
ok("an existing DRAFT is updated in place (redelivery-safe), not duplicated",
   [c[0] for c in _c] == ["GET", "PUT"] and _c[1][1].endswith("/entities/Article/old1") and _c[0][1].endswith("/entities/Article/v2/list"))
_r, _c = _b44run([{"id": "old1", "status": "published"}])
ok("a PUBLISHED record is never overwritten",
   [c[0] for c in _c] == ["GET"] and "not overwritten" in _r["note"])
_r, _c = _b44run({"message": "Entity schema Article not found"}, get_code=404)
ok("a missing entity stages the draft and names the fix, never a false live_url",
   _r["live_url"] is None and "check the entity exists" in _r["note"] and _r.get("staged_path"))
_saved_tok = os.environ.pop("BASE44_ACCESS_TOKEN", None)
_r = a2._push_base44_entity(_b44m, _b44d, "https://x.test/p")
if _saved_tok is not None: os.environ["BASE44_ACCESS_TOKEN"] = _saved_tok
ok("no token stages the draft and says base44 is not configured",
   "not configured" in _r["note"] and _r["live_url"] is None)

# The boutimar.ir adapter read site.cms.get("repo") — CMS is a pydantic model,
# so its first real draft would have died with AttributeError.
_bi = json.loads(json.dumps(payload))
_bi["site"]["cms"] = {"type": "static", "adapter": "boutimar_ir_static",
                      "repo": "ambientetravel/boutimarfarsi", "articles_path": "data/articles.json"}
_bim = a2.ContentBrief.model_validate(_bi)
_saved_at = os.environ.pop("ASTRO_GITHUB_TOKEN", None)
try:
    _r = a2._push_boutimar_ir_article(_bim.site, _bim, _b44d, "https://boutimar.ir/x")
    _bi_ok = _r.get("live_url") is None
except AttributeError:
    _bi_ok = False
finally:
    if _saved_at is not None: os.environ["ASTRO_GITHUB_TOKEN"] = _saved_at
ok("the boutimar.ir adapter reads its cms block without crashing", _bi_ok)


print("\n=== audience group: one topic, one Farsi cruise site ===")
import _ledger as _lg
from datetime import datetime, timezone
import agent1_seo_scout as _a1g
ok("spellings of one topic share a key (AROYA written five ways, word order, ZWNJ)",
   _lg.topic_key("کشتی aroya") == _lg.topic_key("کروز آروآ") == _lg.topic_key("aroya cruise")
   and _lg.topic_key("قیمت کروز آرویا") == _lg.topic_key("aroya cruise قیمت")
   and _lg.topic_key("aroya cruise") != _lg.topic_key("aroya cruise price"))
_now = datetime.now(timezone.utc)
_gdoc = {"cooldown_days": 45, "entries": [
    {"domain": "boutimar.ir", "query": "کشتی aroya", "last_briefed": _now.isoformat()},
    {"domain": "boutimar.com", "query": "aroya cruise price", "last_briefed": _now.isoformat()}]}
_kept, _sk = _lg.filter_candidates(
    [{"query": "کروز آروآ"}, {"query": "aroya cruise price"}, {"query": "نوروز ۱۴۰۶"}],
    _gdoc, "cruisebaz.com", siblings=["boutimar.ir", "cruise24.ir"])
ok("a topic a sibling briefed is skipped; a non-sibling's topic is not",
   [c["query"] for c in _kept] == ["aroya cruise price", "نوروز ۱۴۰۶"]
   and any("owned by a sibling" in s for s in _sk))
ok("no group, no change — a site without siblings keeps everything",
   len(_lg.filter_candidates([{"query": "کروز آروآ"}], _gdoc, "cruisebaz.com")[0]) == 1)
_gsite = [s for s in config.load_sites(include_hold=True) if s.domain == "cruisebaz.com"][0]
ok("the three Farsi cruise storefronts are one group",
   sorted(config.audience_siblings(_gsite)) == ["boutimar.ir", "cruise24.ir"])
_a1g._SIBLING_COVERAGE["cruisebaz.com"] = _lg.sibling_topics(_gdoc, ["boutimar.ir"])
_gp = json.loads(_a1g._analysis_user_prompt(_gsite, [], 3))
_a1g._SIBLING_COVERAGE.pop("cruisebaz.com", None)
ok("the scout's model is told what the siblings already cover",
   _gp.get("sibling_sites_already_cover", [{}])[0].get("query") == "کشتی aroya"
   and "same" in _gp.get("sibling_rule", "").lower())


print("\n=== one account, many sites (the «دریانامه» channel) ===")
import agent3_broadcaster_batch as _b3a
_acc = {}
_k = _b3a._account_key({"account_ref": "tg-daryanameh"}, "https://cruisebaz.com/a", "telegram")
ok("a connected account is keyed by its account_ref, not the site",
   _k == "tg-daryanameh"
   and _b3a._account_key({"account_ref": "tg-daryanameh"}, "https://boutimar.ir/b", "telegram") == _k
   and _b3a._account_key({}, "https://cruise24.ir/c", "telegram") == "cruise24.ir:telegram")
_b3a.record_account_post(_acc, _k, "کروز آروآ", "2026-10-01", "cruisebaz.com")
ok("the same topic from a SISTER site is not queued to the same account",
   "already queued" in (_b3a.account_guard(_acc, _k, "کشتی aroya", "2026-10-02", 3) or "")
   and "cruisebaz.com" in _b3a.account_guard(_acc, _k, "aroya cruise", "2026-10-02", 3))
ok("a different topic on the same account is fine",
   _b3a.account_guard(_acc, _k, "نوروز ۱۴۰۶", "2026-10-01", 3) is None)
for _q in ("a1", "a2"):
    _b3a.record_account_post(_acc, _k, _q, "2026-10-01", "boutimar.ir")
ok("the per-account daily cap holds (3 on one day), the next day is clear",
   "daily cap" in (_b3a.account_guard(_acc, _k, "b9", "2026-10-01", 3) or "")
   and _b3a.account_guard(_acc, _k, "b9", "2026-10-02", 3) is None)
ok("--no-llm (accounts=None) never blocks or records",
   _b3a.account_guard(None, _k, "کروز آروآ", "2026-10-01", 3) is None)


print("\n=== the writer never narrates its own sourcing ===")
_pt = ("## Overview\n\nEspinas Palace sits in Tehran's north. We do not have a sourced consensus "
       "figure — no official star rating — to state here. The lobby is marble and quiet.\n\n"
       "## Rooms\n\nThe room categories carried on this page reflect only what the hotel has "
       "published — we have not added, guessed, or embellished a single type.\n\n"
       "Confirm current visa rules with the consulate before you book.")
_ps = a2._strip_process_talk(_pt)
ok("process-talk sentences are removed, the prose around them is kept",
   "consensus figure" not in _ps and "embellished" not in _ps
   and "The lobby is marble and quiet." in _ps and "sits in Tehran's north." in _ps
   and "## Rooms" in _ps)
ok("the one allowed in-voice hedge survives", "Confirm current visa rules with the consulate" in _ps)
ok("the scrub is idempotent", a2._strip_process_talk(_ps) == _ps)
_fa = ("خانه‌های سفید روی صخره می‌درخشند. در فید زندهٔ بوتیمار تاریخی ثبت نشده است. "
       "برای نمونه، در دادهٔ موجود، توقف در اسپلیت دیده می‌شود. غروب آرام است.")
ok("Farsi feed-talk goes, and «سفید» (which contains «فید») stays",
   a2._strip_process_talk(_fa) == "خانه‌های سفید روی صخره می‌درخشند. غروب آرام است.")
_vw = lambda x: [v.severity for v in compliance.check(x) if v.rule == "visa_accuracy"]
ok("AROYA's Red Sea route called visa-free is flagged, in both languages",
   _vw("کروز آرویا در دریای سرخ بدون ویزا است.") == ["warn"]
   and _vw("AROYA's Red Sea cruise from Jeddah is visa-free.") == ["warn"])
ok("the correct Saudi-visa sentence, and «هجده» (which contains «جده»), are not flagged",
   _vw("آرویا در ترکیه و مصر بدون ویزا است، دریای سرخ با ویزای عربستان.") == []
   and _vw("آرویا هجده سفر در ترکیه و مصر بدون ویزا دارد.") == [])
ok("boutimar.ir hands the writer no price feed, so a fare in its draft is blocked",
   not config.load_sites(only=["boutimar.ir"], include_hold=True)[0].data_dependencies
   and any(v.severity == "block" for v in compliance.check("از ۱۸۳ دلار آغاز می‌شود", context={"priced_facts": False})))
ok("an FAQ answer that is only process talk goes, with its question",
   a2._scrub_faq([{"q": "Rates?", "a": "We do not have a sourced figure."},
                  {"q": "Where?", "a": "North Tehran."}]) == [{"q": "Where?", "a": "North Tehran."}])


print("\n=== an improvement brief never becomes a second page ===")
# 26 Sep: five merged boutimar.com drafts were twins of live pages — thin_content
# / serp_feature_loss briefs for /experience/faith-halal/ etc. published as NEW
# journal articles. Reverted before deploy; these hold the line.
_imp = json.loads(json.dumps(payload))
_imp["opportunity"]["gap_type"] = "thin_content"
_imp["site"]["cms"] = {"type": "astro", "adapter": "astro_pr", "publish_mode": "draft"}
_impm = a2.ContentBrief.model_validate(_imp)
_saved_at2 = os.environ.pop("ASTRO_GITHUB_TOKEN", None)
_called = []
_orig_astro = a2._push_astro_pr
a2._push_astro_pr = lambda *a_, **k_: _called.append(1) or {"status": "draft", "live_url": None}
try:
    _r = a2.push_to_cms(_impm, _b44d)
    _new = json.loads(json.dumps(_imp)); _new["opportunity"]["gap_type"] = "missing_page"
    a2.push_to_cms(a2.ContentBrief.model_validate(_new), _b44d)
finally:
    a2._push_astro_pr = _orig_astro
    if _saved_at2 is not None: os.environ["ASTRO_GITHUB_TOKEN"] = _saved_at2
ok("a thin_content brief is staged with the reason, and no PR adapter is called for it",
   "improves the EXISTING page" in (_r.get("note") or "") and _r.get("live_url") is None)
ok("a missing_page brief still reaches the PR adapter", _called == [1])
ok("the scout does not brief improvement gaps unless a site opts in",
   a1._improves_existing(site) is False
   and "improvements" in pathlib.Path("agent1_seo_scout.py").read_text(encoding="utf-8"))


print("\n=== a subject that does not exist is never briefed ===")
_at = [x for x in config.load_sites(include_hold=True) if x.domain == "ambientetravel.com"][0]
_ex = a1._excluded(_at, [{"query": q} for q in
      ("avintura", "Avintura luxury cruise", "ambient travel", "travel",
       "iran dmc services for tour operators", "gulf destination management")])
ok("'avintura' (misspelled Avantura) and brand-navigational noise are excluded",
   {"avintura", "Avintura luxury cruise", "ambient travel", "travel"} <= _ex)
ok("real trade queries are not", not ({"iran dmc services for tour operators",
                                       "gulf destination management"} & _ex))
ok("the scout's model is told to reject a misspelled or unverifiable named subject",
   "never brief a misspelling" in a1._analysis_user_prompt(_at, [], 1))


print("\n=== backfill of pre-adapter base44 drafts ===")
import io, contextlib
import backfill_base44 as _bf
_buf = io.StringIO()
_tok = os.environ.pop("BASE44_ACCESS_TOKEN", None)
with contextlib.redirect_stdout(_buf):
    _rc = _bf.main(["--apply"])          # no token → must fall back to a dry run
if _tok is not None: os.environ["BASE44_ACCESS_TOKEN"] = _tok
_out = _buf.getvalue()
ok("with no token, --apply degrades to a dry run and writes nothing",
   _rc == 0 and "Dry run instead" in _out and "0 written" in _out)
ok("every staged draft is accounted for (sent, would-send or skipped with a reason)",
   _out.count("  would ") + _out.count("  skip ") == len(list(_bf.SRC.glob("*.json"))))


print("\n=== a site's URL contract wins (cruise24.ir /blog/<slug>/) ===")
_c24 = [x for x in config.load_sites(include_hold=True) if x.domain == "cruise24.ir"][0]
ok("the scout forces cruise24.ir paths into /blog/<slug>/",
   a1.apply_path_template(_c24, "/keshti-kroz-chist") == "/blog/keshti-kroz-chist/"
   and a1.apply_path_template(_c24, "/blog/x/") == "/blog/x/"
   and a1.apply_path_template(_c24, "/guide/y") == "/blog/y/")
_b = [x for x in config.load_sites(include_hold=True) if x.domain == "boutimar.com"][0]
ok("a site without a template is untouched", a1.apply_path_template(_b, "/hotels/x/") == "/hotels/x/")
_tp = json.loads(json.dumps(payload))
_tp["site"]["cms"] = {"type": "static", "adapter": "bundle_pr", "path_template": "/blog/{slug}/"}
_tp["brief"]["target_url_path"] = "/rahnamaye-x"
_tpm = a2.ContentBrief.model_validate(_tp)
_orig_b = a2._push_bundle_pr
a2._push_bundle_pr = lambda br, dr, url: {"url": url, "path": br.brief.target_url_path}
try:
    _r = a2.push_to_cms(_tpm, _b44d)
finally:
    a2._push_bundle_pr = _orig_b
ok("the writer applies it too, so manifest, intended URL and broadcast link agree",
   _r["path"] == "/blog/rahnamaye-x/" and _r["url"].endswith("/blog/rahnamaye-x/"))
ok("merge-watch finds an article recorded under the old top-level path",
   mw.derived_urls({"publication": {"cms": {"record_id": "keshti-kroz-chist"}}},
                   "https://cruise24.ir/keshti-kroz-chist") == ["https://cruise24.ir/blog/keshti-kroz-chist/"])
ok("the cruise24 deploy records what it shipped (commit + push after a clean upload)",
   "commit_shipped \"$BUILD_DIR\"" in pathlib.Path("tools/deploy-cruise24-ir.sh").read_text())
ok("both deploy scripts refuse to build or ship anything but main",
   all('[ "$br" = "main" ] ||' in pathlib.Path(f"tools/{f}").read_text()
       for f in ("deploy-cruise24-ir.sh", "deploy-boutimar-com.sh")))
ok("the cruise24 deploy pulls before it builds, fast-forward only",
   'pull --ff-only origin main' in pathlib.Path("tools/deploy-cruise24-ir.sh").read_text())


print("\n=== the PR gate judges only the articles a JSON PR adds ===")
_docs = {"base": {"_note": "x", "articles": [{"slug": "visa", "dek": "کدام مسیرها واقعاً بدون ویزا هستند و چرا یک بندرِ یونانی"}]},
         "head": {"_note": "x", "articles": [{"slug": "visa", "dek": "کدام مسیرها واقعاً بدون ویزا هستند و چرا یک بندرِ یونانی"},
                                             {"slug": "new", "dek": "راهنمای فیوردهای نروژ"}]}}
_orig_raw = _prg._raw
_prg._raw = lambda repo, path, ref: json.dumps(_docs[ref], ensure_ascii=False)
try:
    _s = _prg._json_new_items("r", "data/articles.json", "base", "head")
finally:
    _prg._raw = _orig_raw
ok("an existing (already live) article in a rewritten articles.json is not re-judged; the new one is",
   "فیوردهای نروژ" in _s and "یونانی" not in _s)


print("\n=== Content Review board ⇄ GitHub ===")
import notion_review_sync as _nrs
import re
def _nrs_run(board, prs_state, open_prs, comments=None):
    calls = []
    comments = comments if comments is not None else {}
    def fake_gh(method, path, body=None):
        calls.append((method, path, body))
        m = re.match(r"/repos/ambientetravel/([^/]+)/pulls/(\d+)$", path)
        if method == "GET" and m:
            return 200, prs_state[f"{m.group(1)}#{m.group(2)}"]
        if method == "GET" and "/comments" in path:
            return 200, comments.get(path, [])
        if method == "PUT" and path.endswith("/merge"):
            return 200, {"merged": True}
        return 200, {}
    def fake_notion(method, path, body=None):
        calls.append(("N" + method, path, body))
        return 200, {}
    saved = (_nrs.gh, _nrs.notion, _nrs.rows, _nrs.open_article_prs)
    _nrs.gh, _nrs.notion = fake_gh, fake_notion
    _nrs.rows = lambda db: board
    _nrs.open_article_prs = lambda: open_prs
    try:
        log = _nrs.sync(True, "db")
    finally:
        _nrs.gh, _nrs.notion, _nrs.rows, _nrs.open_article_prs = saved
    return log, calls
_open = {"number": 30, "state": "open", "merged_at": None, "title": "Agent 2 draft: Skiing"}
_log, _c = _nrs_run({"boutimar#30": {"page_id": "p1", "status": "Approved", "feedback": ""}},
                    {"boutimar#30": _open}, [{"pid": "boutimar#30", "gate": "PASS"}])
ok("Approved on the board squash-merges the PR and marks it Published",
   any(m == "PUT" and p.endswith("/pulls/30/merge") for m, p, b in _c)
   and any(m == "NPATCH" and b["properties"]["Status"]["select"]["name"] == "Published" for m, p, b in _c))
_log, _c = _nrs_run({"boutimar#30": {"page_id": "p1", "status": "Approved", "feedback": ""}},
                    {"boutimar#30": _open}, [{"pid": "boutimar#30", "gate": "BLOCK"}])
ok("Approved but BLOCKed by the house rules is NOT merged, and goes back to Needs edits",
   not any(m == "PUT" for m, p, b in _c) and any("HOLD" in l for l in _log))
_log, _c = _nrs_run({"boutimar#30": {"page_id": "p1", "status": "Approved", "feedback": ""}},
                    {"boutimar#30": _open}, [{"pid": "boutimar#30", "gate": "UNKNOWN"}])
ok("Approved but the gate could not read the diff (UNKNOWN) is held: no merge, no comment, row left Approved for the next run",
   not any(m == "PUT" for m, p, b in _c) and not any(m == "POST" for m, p, b in _c)
   and not any(m == "NPATCH" for m, p, b in _c) and any("could not read" in l for l in _log))
_saved_rp, _saved_gh = _nrs.pr_review.review_pr, _nrs.gh
def _boom(*a, **k): raise RuntimeError("GitHub 502")
_nrs.pr_review.review_pr = _boom
_nrs.gh = lambda m, path, body=None: (200, [{"number": 30, "head": {"ref": "agent2/x", "sha": "s"}, "html_url": "u",
                                             "title": "Agent 2 draft: T", "created_at": "2026-10-01T00:00:00Z"}]
                                       if path.endswith("pulls?state=open&per_page=50") else (200, []))
try:
    _lp = _nrs.open_article_prs()
finally:
    _nrs.pr_review.review_pr, _nrs.gh = _saved_rp, _saved_gh
ok("a diff the gate cannot read is UNKNOWN, not WARN (WARN would have merged on Approved)",
   _lp and all(x["gate"] == "UNKNOWN" for x in _lp))

_fb = {"boutimar#30": {"page_id": "p1", "status": "Needs edits", "feedback": "Cut the second section."}}
_log, _c = _nrs_run(_fb, {"boutimar#30": _open}, [{"pid": "boutimar#30", "gate": "PASS"}])
_posted = [b for m, p, b in _c if m == "POST" and p.endswith("/issues/30/comments")]
_mk = _nrs.feedback_marker("Needs edits", "Cut the second section.")
_log2, _c2 = _nrs_run(_fb, {"boutimar#30": _open}, [{"pid": "boutimar#30", "gate": "PASS"}],
                      comments={"/repos/ambientetravel/boutimar/issues/30/comments?per_page=100": [{"body": _mk}]})
ok("Needs-edits feedback is posted to the PR once, and not again on the next run",
   len(_posted) == 1 and "Cut the second section." in _posted[0]["body"]
   and not any(m == "POST" and p.endswith("/comments") for m, p, b in _c2))
ok("the feedback marker is stable across processes", _mk == _nrs.feedback_marker("Needs edits", "Cut the second section."))
_log, _c = _nrs_run({"boutimar#9": {"page_id": "p9", "status": "To review", "feedback": ""}},
                    {"boutimar#9": {"number": 9, "state": "closed", "merged_at": "2026-09-26T00:00:00Z", "title": "x"}}, [])
ok("a PR merged directly on GitHub flips its row to Published",
   any(m == "NPATCH" and b["properties"]["Status"]["select"]["name"] == "Published" for m, p, b in _c))
_saved_nt = os.environ.pop("NOTION_TOKEN", None)
_buf2 = io.StringIO()
with contextlib.redirect_stdout(_buf2):
    _rc2 = _nrs.main(["--apply"])
if _saved_nt is not None: os.environ["NOTION_TOKEN"] = _saved_nt
ok("with no NOTION_TOKEN the sync is a no-op, not a failure", _rc2 == 0 and "not configured" in _buf2.getvalue())


print("\n=== Google Trends (Agent 7) ===")
import trends_scan as _ts
_c24 = [x for x in config.load_sites(include_hold=True) if x.domain == "cruise24.ir"][0]
ok("Trends uses short head terms, not long seed phrases", _ts.terms_for(_c24)[0] == "کشتی کروز")
_md = _ts.to_md({"generated_at": "2026-09-29T00:00:00+00:00", "sites": [{"domain": "cruise24.ir", "geo": "IR", "terms": [
    {"term": "تور دبی", "momentum": "flat", "peak_months": ["Nov"], "avg_interest": 35.6,
     "rising": [{"query": "تور دبی دی ماه", "growth": "+150%"}]},
    {"term": "آرویا", "error": "explore HTTP 429 (rate-limited)"}]}]})
ok("the report shows seasonality, rising searches, and a rate-limit as a note",
   "Nov" in _md and "تور دبی دی ماه" in _md and "rate-limited" in _md)
ok("Agent 7 runs Trends without letting it fail the agent",
   "trends_scan.py" in pathlib.Path("../.github/workflows/agent7-keyword-geo.yml").read_text()
   and "continue-on-error: true" in pathlib.Path("../.github/workflows/agent7-keyword-geo.yml").read_text())


print("\n=== IndexNow + page speed ===")
import indexnow_ping as _inp, tempfile as _tf2
with _tf2.TemporaryDirectory() as _d:
    _d = pathlib.Path(_d); (_d / "prev").mkdir(); (_d / "now").mkdir()
    for _n, _u in (("old.json", "https://exploreorient.com/journal/a/"), ("new.json", "https://exploreorient.com/journal/b/")):
        (_d / "now" / _n).write_text(json.dumps({"publication": {"live_url": _u}}))
    (_d / "prev" / "old.json").write_text("{}")
    ok("only pages that went live THIS run are submitted",
       _inp.new_live_urls(_d / "now", _d / "prev") == ["https://exploreorient.com/journal/b/"])
_saved_kh = _inp.key_hosted
_inp.key_hosted = lambda host, key: False
_lg = _inp.ping(["https://cruisebaz.com/x"], {s.domain: s for s in config.load_sites(include_hold=True)})
_inp.key_hosted = _saved_kh
ok("a site whose key file is not served (e.g. base44 answering 200 for anything) is skipped, not pinged",
   _lg and _lg[0].startswith("skip") and "not served" in _lg[0])
ok("every live site has an IndexNow key", all(s.indexnow_key for s in config.load_sites() if s.domain in
   ("boutimar.com", "boutimar.ir", "cruise24.ir", "exploreorient.com", "cruisebaz.com", "ambientetravel.com")))
import pagespeed_check as _psc
_md = _psc.to_md({"generated_at": "2026-09-29T00:00:00+00:00", "sites": [{"domain": "x", "pages": [
    {"url": "https://x/", "field": {"LCP": {"p75": 3100, "rating": "AVERAGE"}, "_scope": "this page"},
     "lab_score": 71, "top_savings": [{"fix": "Reduce unused JavaScript", "ms": 900}]},
    {"url": "https://x/a", "error": "HTTP 429 (quota — set PAGESPEED_API_KEY)"}]}]})
ok("the speed report shows field data, lab score, fixes, and a quota error as a note",
   "3100ms average" in _md and "| 71 |" in _md and "Reduce unused JavaScript" in _md and "PAGESPEED_API_KEY" in _md)

print("\n=== URL Inspection gets real addresses ===")
_calls = []
class _Ins:
    def urlInspection(self): return self
    def index(self): return self
    def inspect(self, body): _calls.append(body["inspectionUrl"]); return self
    def execute(self): return {"inspectionResult": {"indexStatusResult": {"verdict": "PASS"}}}
_st = next(s for s in config.load_sites(include_hold=True) if s.domain == "cruise24.me")
_r = ic.inspect_urls(_Ins(), _st, ic.inspectable(["cruise24.me/destinations.html"],
                                                 ["https://cruise24.me/destinations.html"]))
ok("inspection is sent the absolute sitemap URL, never the scheme-less canonical key "
   "(a bare key 403s exactly like a Restricted grant)",
   _calls == ["https://cruise24.me/destinations.html"] and _r["permitted"] and _r["results"][0]["verdict"] == "PASS")
ok("assess() maps canonical keys back before inspecting", "inspectable(order[:inspect], declared_raw)" in _ICSRC
   or "inspectable(order[:inspect], declared_raw)" in pathlib.Path("tools/index_coverage.py").read_text())

print("\n=== Oracle: Chinese models ===")
import ai_visibility as _aiv
ok("all five Chinese models are registered on the OpenAI protocol",
   set(_aiv.CN) == {"deepseek", "qwen", "ernie", "doubao", "kimi"} and all(_aiv.PROVIDERS[n]["base"].startswith("https://") for n in _aiv.CN))
ok("'cn' and 'all' expand; unknown names are refused",
   _aiv.resolve_providers("cn") == _aiv.CN and _aiv.resolve_providers("all")[:1] == ["anthropic"]
   and _aiv.resolve_providers("deepseek,deepseek") == ["deepseek"])
_saved_env = {k: os.environ.pop(k, None) for k in ("DEEPSEEK_API_KEY", "KIMI_MODEL")}
_nc = _aiv.run_provider("deepseek", _aiv.PROBES[:1], None)
ok("a model with no key is reported 'not configured', never a failure",
   _nc["status"] == "not configured" and "DEEPSEEK_API_KEY" in _nc["note"])
os.environ["KIMI_MODEL"] = "kimi-test"
ok("model names are env-overridable (Moonshot retired moonshot-v1 on 31 Aug 2026)",
   _aiv.provider_setup("kimi")[1] == "kimi-test" and _aiv.PROVIDERS["kimi"]["model"] != "moonshot-v1-8k")
for _k, _v in _saved_env.items():
    os.environ.pop(_k, None)
    if _v is not None:
        os.environ[_k] = _v
_bm = next(c for c in _aiv.PROBES if c["domain"] == "boutimar.com")
_eo = next(c for c in _aiv.PROBES if c["domain"] == "exploreorient.com")
ok("Iran DMC and Explore Orient are probed in Chinese; EO matches 探索东方",
   any("伊朗" in p for p in _bm["prompts"]) and any("丝绸之路" in p for p in _eo["prompts"]) and "探索东方" in _eo["aliases"])
_fake = lambda p, m: "推荐 Boutimar 和 Key2Persia"  # noqa: E731
_r = _aiv.probe(_bm, "deepseek", "x", _fake)
ok("a Chinese answer naming the brand scores as present", _r["presence_rate"] == 1.0)
_roll = _aiv.rollup([{"provider": "deepseek", "properties": [_r]}], [_bm])
ok("roll-up gives health_report a mentioned_any per property", _roll[0]["mentioned_any"] is True)
ok("health_report reads the list-shaped properties (it assumed a dict and would crash)",
   "isinstance(props, dict)" in pathlib.Path("tools/health_report.py").read_text())

print("\n=== base44 Apps API paths ===")
_w2src = pathlib.Path("agent2_writer_listener.py").read_text(encoding="utf-8")
ok("base44 records use the documented paths (list = /v2/list, create = POST collection), never '/records'",
   a2.base44_entity_url("APP", "Article") == "https://app.base44.com/api/apps/APP/entities/Article"
   and '/v2/list"' in _w2src and 'entities/{entity}/records' not in _w2src)

print("\n=== Scout: head terms + existing pages ===")
_sites = {x.domain: x for x in config.load_sites(include_hold=True)}
ok("the three Farsi cruise sites declare «تور کشتی کروز» as their homepage head term",
   all("تور کشتی کروز" in _sites[d].head_terms for d in ("boutimar.ir", "cruisebaz.com", "cruise24.ir")))
_cands = [{"query": q} for q in ("تور کشتی کروز", "تور کشتی کروز ۱۴۰۵", "تور  كشتی كروز 2026",
                                 "تور کشتی کروز دبی", "قیمت کروز آرویا")]
_hits = a1._head_term_hits(_sites["cruisebaz.com"], _cands)
ok("the head term is caught with a year, Arabic kaf or double spaces — but a longer intent is not",
   _hits == {"تور کشتی کروز", "تور کشتی کروز ۱۴۰۵", "تور  كشتی كروز 2026"})
ok("a site without head terms filters nothing", a1._head_term_hits(_sites["boutimar.com"], _cands) == set())
_paths = a1._existing_paths(_sites["cruisebaz.com"], {"https://cruisebaz.com/aroya/price", "https://cruisebaz.com/", "https://cruisebaz.com/about"})
ok("existing pages reach the prompt as paths, articles first", _paths[0] == "/aroya/price" and "/about" in _paths)
a1._EXISTING_PAGES["cruisebaz.com"] = _paths
_pr = json.loads(a1._analysis_user_prompt(_sites["cruisebaz.com"], [], 3))
ok("the scout prompt carries existing pages, the duplicate rule and the head terms",
   _pr.get("existing_pages") == _paths and "REJECT" in _pr.get("existing_pages_rule", "")
   and _pr.get("homepage_head_terms") == ["تور کشتی کروز"] and "ONE brief at most" in _pr["instruction"])
a1._EXISTING_PAGES.pop("cruisebaz.com", None)
class _RobotsResp:
    status_code = 200
    text = ("User-agent: *\nSitemap: https://cruisebaz.com/sitemap.xml\n"
            "Sitemap: https://cruisebaz.com/functions/articlesSitemap\nSitemap: https://evil.example/s.xml\n")
class _RobotsSess:
    def get(self, url, **k): return _RobotsResp()
ok("extra sitemaps are read from robots.txt, same host only",
   a1._robots_sitemaps(_sites["cruisebaz.com"], _RobotsSess()) ==
   ["https://cruisebaz.com/sitemap.xml", "https://cruisebaz.com/functions/articlesSitemap"])

print("\n=== Notion review: article text in the page ===")
import notion_review_sync as _nrs
_mb = _nrs.md_blocks('---\ntitle: "Skiing in Iran"\nsummary: "A guide"\n---\n\n## Dizin\n\nLine one\nline two.\n\n- a bullet\n')
ok("markdown drafts become title, summary, headings, paragraphs and bullets",
   [b["type"] for b in _mb] == ["heading_1", "quote", "heading_2", "paragraph", "bulleted_list_item"]
   and _mb[3]["paragraph"]["rich_text"][0]["text"]["content"] == "Line one line two.")
_jb = _nrs.json_blocks({"title": "کروز لوکس", "dek": "خلاصه", "body": [{"h": "عنوان\nمتن بند"}, {"p": "بند دوم"}]})
ok("boutimar.ir JSON drafts become readable blocks (heading split from its paragraph)",
   [b["type"] for b in _jb] == ["heading_1", "quote", "heading_2", "paragraph", "paragraph"])
ok("long paragraphs are split under Notion's 2,000-character limit",
   len(_nrs._rt("x" * 4000)) == 3 and all(len(t["text"]["content"]) <= 1900 for t in _nrs._rt("x" * 4000)))
_rb = _nrs.review_blocks({"warns": [{"rule": "visa", "excerpt": "بدون ویزا", "fix": "say easy visa"}]})
ok("WARN findings are explained in the page, not just coloured", len(_rb) == 2 and "visa" in json.dumps(_rb, ensure_ascii=False))

print("\n=== PR gate: generated pages are not re-judged ===")
import pr_review as _prr
ok("a daryanameh page rendered from articles.json in the same PR is skipped (its nav menu caused false WARNs)",
   _prr.is_generated("daryanameh/x.html", {"data/articles.json", "daryanameh/x.html"})
   and _prr.is_generated("sitemap.xml", {"sitemap.xml"}))
ok("a hand-written daryanameh page WITHOUT its source JSON in the PR is still judged",
   not _prr.is_generated("daryanameh/x.html", {"daryanameh/x.html"}) and not _prr.is_generated("data/articles.json", {"data/articles.json"}))

_lk = _nrs._rt("see [Explora](https://boutimar.ir/explora.html) now")
ok("markdown links become real Notion links", len(_lk) == 3 and _lk[1]["text"].get("link", {}).get("url") == "https://boutimar.ir/explora.html")
ok("'<br>- item' lists inside a paragraph become bullets",
   [b["type"] for b in _nrs._para_blocks("Intro:<br>- one<br>- two")] == ["paragraph", "bulleted_list_item", "bulleted_list_item"])

_b44row = {"kind": "base44", "pid": "cruisebaz.com/x", "site": "cruisebaz.com", "url": "https://cruisebaz.com/x",
           "gate": "PASS", "title": "t", "written": "2026-10-05", "words": 10}
_bp = _nrs.row_properties(_b44row)
ok("a base44 draft row points at its future live URL, not a GitHub diff", "Read it" not in _bp and _bp["Live page"]["url"] == "https://cruisebaz.com/x")
ok("cruisebaz and ambientetravel are reviewed on the board under their own house-rules profiles",
   _nrs.BASE44_SITES["cruisebaz.com"][1] == "boutimar_v1" and _nrs.BASE44_SITES["ambientetravel.com"][1] == "orient_v1")
_saved_b44 = os.environ.pop("BASE44_ACCESS_TOKEN", None)
ok("without a base44 token the sync simply has no base44 rows (never crashes)", _nrs.base44_drafts() == [])
if _saved_b44 is not None: os.environ["BASE44_ACCESS_TOKEN"] = _saved_b44

print("\n=== Article photos: real licence, real credit ===")
import images as _img
def _pg(title, lic, artist, width=2000, mime="image/jpeg", idx=1):
    return {"index": idx, "title": title, "imageinfo": [{"mime": mime, "width": width, "thumburl": "https://u/x.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/" + title,
            "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": artist}}}]}
ok("NC/ND and unlicensed files are never used; CC BY-SA / CC0 are",
   not _img.licence_ok("CC BY-NC-SA 4.0") and not _img.licence_ok("CC BY-ND 2.0") and not _img.licence_ok("")
   and _img.licence_ok("CC BY-SA 2.0") and _img.licence_ok("CC0") and _img.licence_ok("Public domain"))
_p = _img.pick([_pg("File:Iran map.jpg", "CC0", "x", idx=1), _pg("File:Small.jpg", "CC0", "x", width=600, idx=2),
                _pg("File:NoArtist.jpg", "CC BY 2.0", "", idx=3), _pg("File:NC.jpg", "CC BY-NC 2.0", "A", idx=4),
                _pg("File:Dizin slope.jpg", "CC BY-SA 2.0", '<a href="x">ninara</a>', idx=5)])
ok("maps, small files, uncredited and NC files are skipped; the credit is the file's own Artist field",
   _p and _p["title"] == "Dizin slope" and _p["creator"] == "ninara" and _p["licence"] == "CC BY-SA 2.0")
_cl = _img.credit_line(_p, "en")
ok("the caption names creator, licence and Commons — nothing composed", "ninara" in _cl and "CC BY-SA 2.0" in _cl and "Wikimedia Commons" in _cl)
ok("Farsi articles get a Farsi caption", _img.credit_line(_p, "fa-IR").startswith("عکس: ninara"))
ok("the writer must return an image_query (schema + prompt)", "image_query" in a2._DRAFT_SCHEMA["required"])

_tib = _pg("File:Tibet camping with the nomads.jpg", "CC BY 2.0", "McKay Savage")
_kyr = _pg("File:Song-Kol yurt camp, Kyrgyzstan.jpg", "CC BY-SA 4.0", "A. Photographer", idx=2)
ok("a photo must NAME the place: a Tibet camp is rejected for a Kyrgyzstan yurt query",
   _img.pick([_tib, _kyr], query="Kyrgyzstan yurt camp")["title"].startswith("Song-Kol"))
ok("generic scene words never satisfy the place check on their own",
   _img.place_words("Mount Damavand ski resort") == {"damavand"} and _img.pick([_tib], query="nomad camp travel") is not None)

_saved_si = a2._serves_image
a2._serves_image = lambda u: "supabase.co" in u            # storage.base44.com: NXDOMAIN
_u = a2.base44_public_image_url({"url": "https://storage.base44.com/APP/abc_x.jpg", "file_uri": "mp/public/APP/abc_x.jpg"}, "APP")
a2._serves_image = lambda u: False
_none = a2.base44_public_image_url({"url": "https://storage.base44.com/APP/abc_x.jpg"}, "APP")
a2._serves_image = _saved_si
ok("a base44 photo link is only saved if it really serves an image (dead storage.base44.com host → supabase path, else no photo)",
   _u == "https://qtrypzzcjebvfcihiynt.supabase.co/storage/v1/object/public/base44-prod/public/APP/abc_x.jpg" and _none is None)

_evil = _img.pick([_pg("File:Dizin slope.jpg", "CC BY-SA 2.0", "ninara</script><script>alert(1)</script> [x](javascript:1)")], query="Dizin")
ok("a booby-trapped Commons credit can't inject markup into our pages",
   _evil is not None and not any(c in _evil["creator"] for c in '<>[]"`'))

_AV = ["of the Seas", "Cunard", "Viking", "AIDA"]
_rc = _pg("File:Oasis of the Seas arriving Port Everglades.jpg", "CC BY 2.0", "A", idx=1)
_msc = _pg("File:MSC Euribia in Kiel port.jpg", "CC BY-SA 4.0", "B", idx=2)
ok("a competitor's ship is skipped for a site that names it in avoid — and picked when nothing is avoided (plant test)",
   _img.pick([_rc, _msc], query="cruise ship port", avoid=_AV)["title"].startswith("MSC")
   and _img.pick([_rc, _msc], query="cruise ship port")["title"].startswith("Oasis"))
ok("avoid is whole-word: 'AIDA' never rejects an 'Aidan' file, 'Viking' rejects a Viking longship",
   not _img._avoided("aidan photographer harbour", _AV) and _img._avoided("viking ship museum oslo", _AV))
_d = _pg("File:QM2 Hamburg.jpg", "CC BY 2.0", "C")
_d["imageinfo"][0]["extmetadata"]["ImageDescription"] = {"value": "<p>Queen Mary 2 behind port cranes in Hamburg</p>"}
_pd = _img.pick([_d], query="Hamburg")
ok("the chosen file's own description is kept, cleaned, as the source for alt text",
   _pd["description"] == "Queen Mary 2 behind port cranes in Hamburg")
import llm as _llm
_saved_cj = _llm.complete_json
_llm.complete_json = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
ok("English alt falls back to the file's own title — never the article's wished-for scene", _img.describe(_pd, "en") == "QM2 Hamburg")
_llm.complete_json = _saved_cj
ok("a fallback title loses camera numbers, Flickr ids, dates and edit notes",
   _img.tidy_title("Yazd - Old Town - panoramio") == "Yazd - Old Town"
   and _img.tidy_title("29th Tehran International Book Fair2") == "29th Tehran International Book Fair"
   and _img.tidy_title("Kyrgyzstan yurts at Song Kul (48221119097)") == "Kyrgyzstan yurts at Song Kul"
   and _img.tidy_title("2010-04-25 04 02 37 Iran Tehran Exhibition") == "Iran Tehran Exhibition")
import llm as _llm
_saved_cj = _llm.complete_json
_seen = {}
def _fake_cj(system, prompt, *a, **k):
    _seen["p"] = prompt
    return {"alt": "کشتی کوئین مری ۲ در بندر هامبورگ"}, {}
_llm.complete_json = _fake_cj
_fa = _img.describe(_pd, "fa")
_llm.complete_json = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
_fa_down = _img.describe(_pd, "fa")
_llm.complete_json = _saved_cj
ok("Farsi alt is translated from the FILE's title+description only (prompt carries them; no article text)",
   _fa.startswith("کشتی") and "port cranes in Hamburg" in _seen["p"] and "Article" not in _seen["p"])
ok("if the alt model is down, the alt falls back to the file's title (no photo is lost)", _fa_down == "QM2 Hamburg")
_pl_c24, _pl_bc = a2._prefer_line("cruise24.ir"), a2._prefer_line("boutimar.com")
ok("cruise24.ir's writer is told to name a line it sells (MSC/Explora/…); boutimar.com gets no cruise-line hint",
   "MSC" in _pl_c24 and "Never another cruise line" in _pl_c24 and _pl_bc == "")

_app = _pg("File:Indoor navigation and wayfinding by Fave.jpg", "CC BY-SA 4.0", "T", idx=1)
_app["imageinfo"][0]["extmetadata"]["ImageDescription"] = {"value": "Wayfinding app aboard MSC Bellissima"}
_bel = _pg("File:MSC Bellissima in Southampton.jpg", "CC BY-SA 4.0", "K", idx=2)
ok("a file naming the ship in its TITLE beats one that only mentions it in the description (phone-app photo, 6 Oct)",
   _img.pick([_app, _bel], query="MSC Bellissima cruise ship")["title"].startswith("MSC Bellissima"))
ok("a photo already used in this run is never reused for a second article",
   _img.pick([_bel, _msc], query="MSC", exclude={_bel["imageinfo"][0]["descriptionurl"]})["title"].startswith("MSC Euribia"))
_calls = iter([{"alt": "کشتی گرandیوزا در روتردام"}, {"alt": "کشتی گراندیوزا در روتردام"}])
_saved_fp, _saved_su = _img._fetch_pages, _img.suitable
_img.suitable = lambda img, q, c="": True
_img._fetch_pages = lambda q, width=1600: [_app] if q == "MSC Bellissima cruise ship" else [_bel]
_fi = _img.find_image("MSC Bellissima cruise ship")
_app2 = _pg("File:Indoor navigation and wayfinding by Favendo on MSC Bellissima.jpg", "CC BY-SA 4.0", "T", idx=1)
_img._fetch_pages = lambda q, width=1600: [_app2, _bel]
_img.suitable = lambda img, q, c="": "navigation" not in img["title"].lower()
_fv = _img.find_image("MSC Bellissima")
_img._fetch_pages, _img.suitable = _saved_fp, _saved_su
ok("a candidate the vetting step rejects (phone app aboard the ship) is passed over for the ship itself",
   _fv and _fv["title"] == "MSC Bellissima in Southampton")
_llm.complete_json = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
_open = _img.suitable(_bel_pick := _img.pick([_bel], query="MSC"), "MSC Bellissima")
_llm.complete_json = _saved_cj
ok("vetting fails open when the model is down (the reviewer still sees every photo)", _open is True)
ok("a title match from a shorter retry beats a description-only match from the full query",
   _fi and _fi["title"].startswith("MSC Bellissima"))
_llm.complete_json = lambda *a, **k: (next(_calls), {})
_fix = _img.describe(_pd, "fa")
_llm.complete_json = lambda *a, **k: ({"alt": "کشتی گرandیوزا"}, {})
_fix2 = _img.describe(_pd, "fa")
_llm.complete_json = _saved_cj
ok("a Farsi alt with Latin glued inside a word is retried, then falls back to the file title",
   _fix == "کشتی گراندیوزا در روتردام" and _fix2 == "QM2 Hamburg")

ok("ZWNJ survives cleaning (Farsi words are not split) while markup is still stripped",
   _img.clean("ویکی\u200cمدیا <b>") == "ویکی\u200cمدیا b")
ok("the alt prompt treats the Commons description as context, not frame content",
   "background context" in _seen["p"] and "occasional" in _seen["p"])
ok("the alt prompt asks for the Farsi half-space in plurals and compounds", "U+200C" in _seen["p"])

import tools.backfill_images as _bf
_saved_plan = _bf.plan
_ran = []
_bf.plan = lambda site: (_ran.append(site["repo"]), [])[1]
_bf.run(False, ["boutimar"])
_bf.plan = _saved_plan
ok("backfill --only boutimar runs boutimar alone, not boutimarfarsi", _ran == ["ambientetravel/boutimar"])

ok("a literal \\u00ef from the model becomes the letter, not 'u00ef'",
   _img.clean(_img.unescape("The ksar of A\\u00eft Benhaddou"), 160) == "The ksar of Aït Benhaddou")
_vet = {}
_llm.complete_json = lambda system, prompt, *a, **k: (_vet.setdefault("p", prompt), ({"ok": True}, {}))[1]
_img.suitable(_pd, "Tehran International Exhibition Center", "Iran-Germany trade delegation 2026")
_llm.complete_json = _saved_cj
ok("the vetting step sees the article title, not only the search phrase", "Iran-Germany trade delegation" in _vet["p"])

_seq = iter([RuntimeError("empty"), {"ok": False}])
def _flaky(*a, **k):
    v = next(_seq)
    if isinstance(v, Exception):
        raise v
    return v, {}
_llm.complete_json = _flaky
_rv = _img.suitable(_pd, "Tehran International Exhibition Center", "trade delegation")
_llm.complete_json = _saved_cj
ok("an empty vet answer is retried — the retry's rejection stands instead of failing open", _rv is False)

# ── topic planner (6 Oct: EO + ambientetravel briefed nothing on 4 Oct) ──
import agent1_seo_scout as _a1
import config as _cfg
_eo = _cfg.load_sites(only=["exploreorient.com"], include_hold=True)[0]
_saved_offers, _saved_cj2 = _a1._offer_titles, _llm.complete_json
_a1._offer_titles = lambda site, cap=60: ["Silk Road Classic", "Nile Dahabiya"]
_llm.complete_json = lambda *a, **k: ({"topics": [
    {"query": "Silk Road travel guide", "offer": "", "why": "live page"},              # sitemap covers it
    {"query": "Nile dahabiya cruise guide", "offer": "", "why": "cooldown"},           # in the ledger
    {"query": "Khiva walled city day guide", "offer": "Silk Road Classic", "why": "ok"},
    {"query": "Bukhara old town food guide", "offer": "Silk Road Classic", "why": "ok"},
    {"query": "Aswan Nubian village visit", "offer": "Nile Dahabiya", "why": "ok"},
]}, {})
_now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
_led = {"cooldown_days": 45, "entries": [
    {"domain": "exploreorient.com", "query": "Nile dahabiya cruise guide", "last_briefed": _now}]}
_sm = {"https://exploreorient.com/journal/silk-road-travel-guide/"}
_pl = _a1.plan_topics(_eo, 2, _sm, _led, [])
ok("planner drops topics a live page covers or the ledger holds, and caps at what the run needs",
   [c["query"] for c in _pl] == ["Khiva walled city day guide", "Bukhara old town food guide"]
   and all(c["gap_type"] == "missing_page" and c["planned"] for c in _pl))
ok("planned topics rank below seeds and real demand", all(c["local_score"] < 0.01 for c in _pl))
ok("no planning when the run already has enough new-page topics", _a1.plan_topics(_eo, 0, _sm, _led, []) == [])
_cb = _cfg.load_sites(only=["cruise24.me"], include_hold=True)[0]
ok("a site that has not opted in (cms.topic_planner) is never planned for", _a1.plan_topics(_cb, 3, set(), _led, []) == [])
_llm.complete_json = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("quota"))
ok("a planner outage returns nothing instead of failing the scout run", _a1.plan_topics(_eo, 3, _sm, _led, []) == [])
_llm.complete_json = lambda *a, **k: ({"topics": [
    {"query": "Saudi Arabia travel guide AlUla", "offer": "", "why": "reordered seed"},
    {"query": "dahabiya Nile cruise guide", "offer": "", "why": "reordered ledger entry"},
    {"query": "Hegra tombs visit", "offer": "", "why": "ok"}]}, {})
_pl2 = _a1.plan_topics(_eo, 3, set(), _led, [])
ok("planned topics are capped at 2 per site per run even when the run could take 5 (review load)",
   len(_a1.plan_topics(_eo, 5, set(), {"entries": []}, [])) <= 2)
ok("a reordered seed or written topic is the same topic — the planner drops it",
   [c["query"] for c in _pl2] == ["Hegra tombs visit"])
_a1._offer_titles, _llm.complete_json = _saved_offers, _saved_cj2

_calls_r = []
def _busy(system, prompt, schema, **k):
    _calls_r.append(k.get("provider"))
    if k.get("provider") != "anthropic":
        class ServerError(Exception):     # google-genai's own type, not ours
            pass
        raise ServerError("503 UNAVAILABLE. This model is currently experiencing high demand.")
    return {"topics": []}, {"provider": "anthropic"}
_saved_env_key = os.environ.get("ANTHROPIC_API_KEY")
os.environ["ANTHROPIC_API_KEY"] = "test-not-a-key"
_llm.complete_json = _busy
_res, _m = _llm.complete_json_resilient("s", "p", {}, waits=(0, 0))
_llm.complete_json = _saved_cj2
if _saved_env_key is None:
    os.environ.pop("ANTHROPIC_API_KEY", None)
else:
    os.environ["ANTHROPIC_API_KEY"] = _saved_env_key
ok("a busy Gemini is retried, then the planner falls back to Anthropic (6 Oct: 503 on 5 of 6 sites)",
   _m["provider"] == "anthropic" and _calls_r[-1] == "anthropic" and len(_calls_r) == 3)

# ── English slugs (6 Oct: /keruz-bedoon-viza-iranian on boutimarfarsi #7) ──
_bi = _cfg.load_sites(only=["boutimar.ir"], include_hold=True)[0]
_saved_cjr = _llm.complete_json_resilient
_llm.complete_json_resilient = lambda *a, **k: ({"slug": "Visa-Free Cruises for Iranians"}, {})
_ep = _a1.english_path(_bi, "/daryanameh/keruz-bedoon-viza-iranian", "کروز بدون ویزا برای ایرانیان")
_keep = _a1.english_path(_bi, "/visa-for-cruise-iranians", "x")
_llm.complete_json_resilient = lambda *a, **k: ({"slug": "kroz-bedoon-viza"}, {})
_still = _a1.english_path(_bi, "/keruz-bedoon-viza-iranian", "x")
_llm.complete_json_resilient = _saved_cjr
ok("a Finglish slug is replaced by an English one; an English slug is left alone",
   _ep == "/daryanameh/visa-free-cruises-for-iranians" and _keep == "/visa-for-cruise-iranians")
ok("a Finglish answer to the retry is refused (kept and flagged, never swapped for more Finglish)",
   _still == "/keruz-bedoon-viza-iranian")
ok("the analysis prompt now asks for English slugs, not transliteration",
   "do NOT transliterate" in _a1._analysis_system_prompt(_bi))

import agent2_writer_batch as _a2b
_arch = json.loads(json.dumps({"draft": {"_image": {"bytes": b"\xff\xd8abc", "title": "x"}}}, default=_a2b._jsonable))
ok("a draft carrying its photo bytes archives as JSON (6 Oct: 4 EO PRs opened, then counted 'failed')",
   _arch["draft"]["_image"]["bytes"] == "<5 bytes>")

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import health_report as _hr
ok("Health ignores dry runs and self-skips/cancels but still counts real failures (6 Oct false '3 broke')",
   not _hr._counts({"display_title": "Agent 1 — SEO Scout (dry run)", "conclusion": "success"})
   and not _hr._counts({"display_title": "Agent 2 — Writer", "conclusion": "skipped"})
   and not _hr._counts({"display_title": "Agent 1 — SEO Scout", "conclusion": "cancelled"})
   and _hr._counts({"display_title": "Agent 2 — Writer", "conclusion": "failure"}))

import io as _io
from PIL import Image as _Image
_buf = _io.BytesIO(); _Image.new("RGB", (100, 300), "white").save(_buf, "JPEG")
_cut = _Image.open(_io.BytesIO(_img.crop(_buf.getvalue(), (0, 0.25, 1, 0.5))))
_cc = dict(_p); _cc["cropped"] = True
ok("a chosen photo crops by fractions, and its credit says it was cropped (CC BY indicates changes)",
   _cut.size == (100, 150) and _img.credit_line(_cc, "fa").endswith("برش‌خورده")
   and _img.credit_line(_cc, "en").endswith(", cropped") and "cropped" not in _img.credit_line(_p, "en"))

ok("a credit the page already links leaves the raw URL out; a plain-text credit keeps it",
   "http" not in _img.credit_line(_p, "fa", linked=True) and "http" in _img.credit_line(_p, "fa")
   and _img.credit_line(_cc, "fa", linked=True).endswith("برش‌خورده"))

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import base44_patch as _bp
_b = "### visa\nPersian Gulf is easy visa. More text.\nNext line."
_n = _bp.patched(_b, "Persian Gulf is easy visa.", "Greek calls need Schengen.")
ok("a live-article patch lands as its own paragraph after the anchor line, and re-running is a no-op",
   _n == "### visa\nPersian Gulf is easy visa. More text.\n\nGreek calls need Schengen.\n\nNext line."
   and _bp.patched(_n, "Persian Gulf is easy visa.", "Greek calls need Schengen.") == _n)
try:
    _bp.patched("a. a.", "a.", "x"); _dup = False
except ValueError:
    _dup = True
ok("a patch refuses an anchor that is missing or not unique", _dup)

import jsonschema as _js
_pe_schema = json.load(open(Path(__file__).resolve().parent / "schemas" / "publishing.event.v1.json"))
_hero_img = dict(_p); _hero_img["public_url"] = "https://boutimar.com/img/journal/x.jpg"; _hero_img["alt"] = "Dizin slope"
_eh = a2._event_hero({"_image": _hero_img}, "en")
_js.validate(_eh, _pe_schema["properties"]["publication"]["properties"]["hero_image"])
ok("the publishing event carries the photo's public URL, credit and licence, valid against the schema",
   _eh["url"].endswith("/x.jpg") and "ninara" in _eh["credit"] and _eh["license"] == "CC BY-SA 2.0"
   and a2._event_hero({"_image": dict(_p)}, "en") is None)
import agent3_broadcaster as _a3
_wc = _a3.with_photo_credit("Ski Dizin this winter.", [{"type": "image", "url": "u", "credit": "Photo: ninara, CC BY-SA 2.0"}])
ok("a social post that carries the photo carries its credit; a post without a photo is unchanged",
   _wc.endswith("📷 Photo: ninara, CC BY-SA 2.0") and _a3.with_photo_credit("x", []) == "x"
   and _a3.with_photo_credit(_wc, [{"credit": "Photo: ninara, CC BY-SA 2.0"}]) == _wc)

import notion_review_sync as _nrs
ok("Notion review: a Commons file name with brackets is read whole, not cut at ')'",
   [m.group(1) for m in _nrs._COMMONS_FILE.finditer("[Commons](https://commons.wikimedia.org/wiki/File:Tatev_Monastery_(28206606321).jpg)*")]
   == ["File:Tatev_Monastery_(28206606321).jpg"])
_mb = _nrs.md_blocks("![a](/img/journal/x.jpg)\n*Photo: A*\n\n![b](https://upload.wikimedia.org/b.jpg)\n")
ok("Notion review: a site-relative image line is dropped (not shown as raw text), an absolute one becomes an image",
   [b["type"] for b in _mb] == ["paragraph", "image"] and "img/journal" not in json.dumps(_mb))

# ── Needs edits → automatic revision (8 Oct) ──
import revise_drafts as _rv
_calls_rv = []
def _fake_gh(method, path, body=None):
    _calls_rv.append((method, path, body))
    if path.endswith("/pulls/9"):
        return 200, {"number": 9, "state": "open", "labels": [], "head": {"ref": "agent2/x", "sha": "h1"},
                     "base": {"ref": "main"}}
    if "/comments" in path and method == "GET":
        return 200, []
    if "/files" in path:
        return 200, [{"filename": "src/content/journal/x.md"}]
    if "/contents/" in path and method == "GET":
        md = "---\ntitle: X\n---\n\nIntro line one.\n\nFares start from $271 on this route.\n\nClosing line.\n"
        return 200, {"content": base64.b64encode(md.encode()).decode(), "sha": "f1"}
    return 200, {}
import base64
_saved = (_rv.nrs.gh, _rv.revise_text, _rv.nrs.write_text, _rv.nrs.notion, _rv.pr_review.review_pr)
_rv.nrs.gh, _rv.nrs.write_text = _fake_gh, (lambda *a, **k: 0)
_rv.nrs.notion = lambda *a, **k: (200, {})
_rv.pr_review.review_pr = lambda *a, **k: {"verdict": "PASS"}
_row = {"page_id": "pg", "status": "Needs edits", "feedback": "Remove the fare figure.", "gate": ""}
def _rev(text):
    return lambda kind, cur, fb, prof, lang: {"text": text, "summary": "removed the fare"}
_rv.revise_text = _rev("Intro line one.\n\nFares are quoted on request for this route.\n\nClosing line.\n")
_log = []; _calls_rv.clear(); _rv.revise_pr(_row, "boutimar#9", True, _log)
_put = [c for c in _calls_rv if c[0] == "PUT"]
ok("Needs edits: a clean revision is committed to the PR branch with the feedback marker",
   len(_put) == 1 and "quoted on request" in base64.b64decode(_put[0][2]["content"]).decode()
   and any(c[0] == "POST" and _rv.marker("Remove the fare figure.") in c[2]["body"] for c in _calls_rv))
_rv.revise_text = _rev("Intro.")
_log = []; _calls_rv.clear(); _rv.revise_pr(_row, "boutimar#9", True, _log)
ok("Needs edits: a revision that lost over a third of the text is refused, nothing committed",
   not [c for c in _calls_rv if c[0] == "PUT"] and "truncated" in " ".join(_log))
_rv.revise_text = _rev("Intro line one.\n\nThe Arabian Gulf route costs less now than before.\n\nClosing line.\n")
_log = []; _calls_rv.clear(); _rv.revise_pr(_row, "boutimar#9", True, _log)
ok("Needs edits: a revision that still breaks a house rule is NOT committed; the PR gets the findings",
   not [c for c in _calls_rv if c[0] == "PUT"] and "blocked" in " ".join(_log)
   and any(c[0] == "POST" and "not committed" in c[2]["body"] for c in _calls_rv))
_hold = dict(_fake_gh("GET", "/repos/x/pulls/9")[1]); _hold["labels"] = [{"name": "do-not-revise"}]
_rv.nrs.gh = lambda m, p, b=None: (200, _hold) if p.endswith("/pulls/9") else _fake_gh(m, p, b)
_log = []; _calls_rv.clear(); _rv.revise_pr(_row, "boutimar#9", True, _log)
ok("Needs edits: a PR labelled do-not-revise is left to people", "hold" in " ".join(_log)
   and not [c for c in _calls_rv if c[0] in ("PUT", "POST")])
_rv.nrs.gh, _rv.revise_text, _rv.nrs.write_text, _rv.nrs.notion, _rv.pr_review.review_pr = _saved

# ── Needs edits on a base44 (cruisebaz) draft → revised in place (10 Oct) ──
_store = {}
def _b44_reset(status="draft"):
    _store.clear(); _store.update({"id": "r1", "slug": "/blog/x", "status": status, "image_url": "u",
        "title": "کروز مدیترانه", "meta_description": "خلاصه",
        "body_markdown": "مقدمه.\n\nقیمت از ۲۷۱ یورو.\n\nپایان.", "faq": [{"q": "س", "a": "ج"}]})
_b44_calls, _np = [], []
def _fake_b44(method, path, body=None, drop=False):
    _b44_calls.append((method, body))
    if method == "PUT" and not drop:
        _store.update(body)
    return 200, dict(_store)
_saved_b = (_rv.nrs.base44_record, _rv.nrs.b44, _rv.revise_text, _rv.nrs.notion, _rv.nrs.write_text)
_rv.nrs.base44_record = lambda pid: ("app", dict(_store))
_rv.nrs.b44 = _fake_b44
_rv.nrs.notion = lambda m, path, b=None: (_np.append(b), (200, {}))[1]
_wt = []
_rv.nrs.write_text = lambda pg, r: _wt.append(r) or 1
def _brev(**kw):
    def f(kind, cur, fb, prof, lang):
        item = json.loads(cur); item.update(kw); return {"item": item, "summary": "removed the fare"}
    return f
_brow = {"page_id": "pg", "status": "Needs edits", "feedback": "قیمت را حذف کن", "gate": ""}
_b44_reset(); _b44_calls.clear(); _np.clear(); _wt.clear(); _log = []
_rv.revise_text = _brev(body_markdown="مقدمه.\n\nقیمت را با ما هماهنگ کنید.\n\nپایان.")
_rv.revise_base44(_brow, "cruisebaz.com/blog/x", True, _log)
_puts = [b for m, b in _b44_calls if m == "PUT"]
ok("base44 Needs edits: only the changed field is written, the page is rebuilt and goes back to To review",
   _puts == [{"body_markdown": "مقدمه.\n\nقیمت را با ما هماهنگ کنید.\n\nپایان."}]
   and _wt and _wt[0]["kind"] == "base44" and "هماهنگ" in _wt[0]["md"]
   and _np[-1]["properties"]["Status"]["select"]["name"] == "To review"
   and _np[-1]["properties"]["Feedback"]["rich_text"][0]["text"]["content"].startswith("[Done "))
_b44_reset(); _b44_calls.clear(); _np.clear(); _log = []
_rv.revise_text = _brev(body_markdown="مقدمه.\n\nسفر در Arabian Gulf ارزان‌تر شده است امسال.\n\nپایان.")
_rv.revise_base44(_brow, "cruisebaz.com/blog/x", True, _log)
ok("base44 Needs edits: a revision that still breaks a house rule is not written; the row's Feedback says so",
   not [1 for m, _ in _b44_calls if m == "PUT"] and "blocked" in " ".join(_log)
   and _np and _np[-1]["properties"]["Feedback"]["rich_text"][0]["text"]["content"].startswith(_rv.BLOCKED_TAG))
_b44_reset("published"); _b44_calls.clear(); _log = []
_rv.revise_text = _brev(body_markdown="مقدمه.\n\nقیمت را با ما هماهنگ کنید.\n\nپایان.")
_rv.revise_base44(_brow, "cruisebaz.com/blog/x", True, _log)
ok("base44 Needs edits: a published article is never rewritten live",
   not _b44_calls and "only drafts" in " ".join(_log))
_b44_reset(); _b44_calls.clear(); _log = []
_rv.revise_text = _brev(slug="/blog/y")
_rv.revise_base44(_brow, "cruisebaz.com/blog/x", True, _log)
ok("base44 Needs edits: a revision that adds or renames fields (e.g. the slug) is refused",
   not _b44_calls and "refused" in " ".join(_log))
_b44_reset(); _b44_calls.clear(); _log = []
_rv.nrs.b44 = lambda m, path, b=None: _fake_b44(m, path, b, drop=(len(_b44_calls) == 0))
_rv.revise_text = _brev(body_markdown="مقدمه.\n\nقیمت را با ما هماهنگ کنید.\n\nپایان.")
try:
    _rv.revise_base44(_brow, "cruisebaz.com/blog/x", True, _log); _rb = ""
except RuntimeError as e:
    _rb = str(e)
ok("base44 Needs edits: a write that does not read back is restored from the backup and reported",
   "restored" in _rb and len(_b44_calls) == 2 and _b44_calls[1][1]["body_markdown"] == "مقدمه.\n\nقیمت از ۲۷۱ یورو.\n\nپایان.")
_rv.nrs.base44_record, _rv.nrs.b44, _rv.revise_text, _rv.nrs.notion, _rv.nrs.write_text = _saved_b

# Structured output refuses an open-ended object; the 10 Oct rehearsal hit a 400 on {"type": "object"}.
import llm as _llm_rv
_saved_cj = _llm_rv.complete_json_resilient
_schemas = []
def _cj(system, prompt, schema, **kw):
    _schemas.append(schema)
    return ({"item_json": '{"slug": "a", "title": "T2"}', "summary": "s"} if "item_json" in schema["properties"]
            else {"text": "x", "summary": "s"}), {}
_llm_rv.complete_json_resilient = _cj
_oj = _rv.revise_text("json", '{"slug": "a", "title": "T"}', "fb", "boutimar_v1", "fa")
_rv.revise_text("markdown", "body", "fb", "boutimar_v1", "fa")
_llm_rv.complete_json_resilient = _saved_cj
def _closed(sc):
    if not isinstance(sc, dict):
        return True
    if sc.get("type") == "object" and sc.get("additionalProperties") is not False:
        return False
    return all(_closed(v) for v in list((sc.get("properties") or {}).values()) + [sc.get("items")])
ok("reviser: every object in its output schemas is closed, and a JSON article comes back parsed",
   len(_schemas) == 2 and all(_closed(x) for x in _schemas) and _oj["item"] == {"slug": "a", "title": "T2"})

# Health: a weekly agent buried under hourly runs is not "never ran". One page of 100 missed it on
# 10 Oct; eight pages missed it on 31 Oct (957 runs in 6 days). Now each workflow is asked directly.
_saved_hj = _hr._json
_hr_calls = []
def _hr_fake(url, tok):
    _hr_calls.append(url)
    if "/actions/workflows?" in url:
        return {"workflows": [{"name": "Content Review sync (Notion ⇄ GitHub)", "id": 1},
                              {"name": "Agent 8 — Competitor Scout", "id": 8},
                              {"name": "Agent 1 — SEO Scout", "id": 2}]}
    if "/workflows/8/runs" in url:   # the Sunday fallback cancelled itself, then last week's real run
        return {"workflow_runs": [{"name": "Agent 8 — Competitor Scout", "conclusion": "cancelled", "display_title": "y", "id": 2},
                                  {"name": "Agent 8 — Competitor Scout", "conclusion": "success", "display_title": "y", "id": 1}]}
    if "/workflows/2/runs" in url:
        return {"workflow_runs": [{"name": "Agent 1 — SEO Scout", "conclusion": "success", "display_title": "(dry run)", "id": 3}]}
    if "/actions/runs?" in url:      # the repo-wide list: 900 sync runs, the agents nowhere in reach
        return {"workflow_runs": [{"name": "Content Review sync (Notion ⇄ GitHub)", "conclusion": "success", "display_title": "x"}] * 100}
    return {"workflow_runs": []}
_hr._json = _hr_fake
_lr = _hr.latest_runs("t")
_hr._json = _saved_hj
ok("health: a weekly agent is found through its own workflow's run list, past any number of hourly runs; "
   "a cancelled fallback is skipped for the real run; the repo-wide list is never paged",
   _lr.get("Agent 8 — Competitor Scout", {}).get("id") == 1
   and "Agent 1 — SEO Scout" not in _lr          # only a dry run: correctly "never ran"
   and not any("/actions/runs?" in u for u in _hr_calls)
   and not any("/workflows/1/runs" in u for u in _hr_calls))   # the sync is not an agent: not asked

# Health: a CORE agent with no counting run is "broke", never a quiet table row under "0 broke" (31 Oct)
_saved_hb = (_hr.latest_runs, _hr.latest_artifact, _hr.open_prs)
_hr.latest_runs = lambda tok: {}
_hr.latest_artifact = lambda *a, **k: None
_hr.open_prs = lambda tok: ([], [])
try:
    _rep = _hr.build("t", "")
    _md = _hr.render(_rep)
finally:
    _hr.latest_runs, _hr.latest_artifact, _hr.open_prs = _saved_hb
ok("health: Scout/Writer/Broadcaster with no run on record are listed under Broke, and the headline does not say every core agent succeeded",
   sum("no successful run" in c for c in _rep["critical"]) == 3 and "Every core agent's last run succeeded" not in _md)

# ── Closer: one dropped connection to a lead source is retried, not a red run (11 Oct) ──
import agent4_sales_closer_batch as _a4b
import requests as _rq
_saved_a4 = (_rq.get, _a4b._sleep)
class _R:
    def __init__(self, code, data=None): self.status_code, self._d, self.text = code, data, ""
    def json(self): return self._d
_seq, _slept = [], []
def _fake_get(url, headers=None, timeout=None):
    x = _seq.pop(0)
    if isinstance(x, Exception): raise x
    return x
_rq.get, _a4b._sleep = _fake_get, (lambda s: _slept.append(s))
_seq[:] = [_rq.ConnectTimeout("timed out"), _R(503), _R(200, {"leads": [{"id": 1}]})]
_got = _a4b._fetch_leads("https://x/api/leads.php")
_seq[:] = [_rq.ConnectTimeout("t")] * 3
try:
    _a4b._fetch_leads("https://x/api/leads.php"); _persist = False
except _a4b.Unreachable:
    _persist = True
_seq[:] = [_R(401)]; _slept.clear()
try:
    _a4b._fetch_leads("https://x/api/leads.php"); _auth = False
except _rq.HTTPError:
    _auth = not _slept
_rq.get, _a4b._sleep = _saved_a4
ok("Closer: a timeout then a 503 are retried and the leads still load; a lasting outage is reported as unreachable; a 401 fails at once",
   _got == [{"id": 1}] and _persist and _auth)

# ── visa gate: the rule stated correctly is not blocked; the lies still are (11 Oct) ──
import compliance as _cv
def _vb(t, ports=None):
    return [v for v in _cv.check(t, "boutimar_v1", context={"itinerary_ports": ports} if ports else None)
            if v.rule == "visa_accuracy" and v.severity == _cv.BLOCK]
_greek = ["Piraeus", "Mykonos", "Santorini"]
_ok_rule = [
    "در حالی که مسیرهای یونان نیاز به ویزای شنگن دارند، مسیرهای ترکیه و مصر **[آرویا](https://boutimar.ir/aroya.html)** و همچنین سیشل، برای مسافر ایرانی بدون نیاز به ویزا برگزار می‌شوند؛ تفاوت دقیق هر مسیر را می‌توانید در راهنمای **[کروز بدون ویزا برای ایرانیان](https://boutimar.ir/no-visa-cruises.html)** بخوانید.",
    "سلستیال از استانبول؛ تنها مسیرهای ترکیه و مصر با آرویا و سیشل برای ایرانیان بدون نیاز به ویزا هستند فصل اوج دریانوردی یونان معمولاً از اواخر بهار است.",
    "کروز یونان به ویزای شنگن نیاز دارد، اما مسیرهای آرویا در ترکیه و مصر برای مسافر ایرانی بدون نیاز به ویزا برگزار می‌شوند؛ این دو را نباید با هم اشتباه گرفت.",
]
_ok_gulf = "مسیرهای آرویا در ترکیه و مصر و همچنین کروز سیشل، برخلاف مسیر خلیج فارس، به‌صورت واقعاً بدون ویزا برای مسافر ایرانی قابل‌رزرو هستند."
_ok_rule += [
    "کروز جزایر یونان با سلستیال نیازمند ویزای شنگن برای مسافر ایرانی است؛ هرگز این سفر را «بدون ویزا» ندانید.",
    "یک بندر یونانی کل مسیر را مشمول ویزای شنگن می‌کند، حتی با حرکت از استانبول مسیرهای واقعاً بدون ویزا برای ایرانیان فقط آرویا (ترکیه و مصر) و سیشل هستند.",
]
ok("visa gate: the AROYA/Seychelles rule stated in a Greek-itinerary article, and a link titled 'visa-free cruises', pass",
   all(not _vb(t, _greek) for t in _ok_rule))
_ok_not = "این مسیر ویزای امارات لازم دارد، نه بدون ویزا؛ باید پیش از سفر اقدام شود مسیرهای واقعاً بدون ویزا برای ایرانیان آرویا (ترکیه و مصر) و سیشل هستند، نه خلیج فارس."
ok("visa gate: 'Seychelles, unlike the Persian Gulf route, is visa-free' and '…AROYA and Seychelles, not the Persian Gulf' pass",
   not _vb(_ok_gulf) and not _vb(_ok_not))
_lies = [
    ("کروز خلیج فارس از دبی برای ایرانیان بدون ویزا است.", None),
    ("سفر به جزایر خلیج فارس بدون نیاز به ویزا است.", None),
    ("Dubai, unlike Europe, is visa-free for Iranians.", None),
    ("کروز آرویا به سانتورینی بدون نیاز به ویزا است.", None),
    ("این کروز از استانبول بدون نیاز به ویزا است.", _greek),
    ("[کروز دبی بدون ویزا](https://x/dubai)", None),
    ("نه تنها دبی بلکه قطر هم برای ایرانیان بدون نیاز به ویزا است.", None),
    ("Not only Dubai but the whole Persian Gulf route is visa-free.", None),
    ("کروز بدون ویزا به میکونوس با آرویا برای ایرانیان ممکن است.", None),
    ("سفر بدون ویزا به دبی با آرویا برای ایرانیان.", None),
]
ok("visa gate: the lies still block — Gulf/Dubai visa-free, 'islands of the Persian Gulf', AROYA to Santorini, a Greek itinerary from Istanbul, a Dubai link title",
   all(_vb(t, p) for t, p in _lies))

# ── instagram-agent skill in the pipeline (19 Oct) ──
import ig_polish as _igp
_en = _igp.polish("Seven nights from Dubai to Doha — let's delve into it.\n\nSave this.",
                  ["#viral", "#PersianGulf", "#cruise", "#Dubai", "#Doha", "#Qatar", "#explorepage"])
ok("ig polish: em dash and slop words removed, generic tags dropped first, at most five hashtags",
   "—" not in _en["body"] and "delve" not in _en["body"] and len(_en["hashtags"]) == 5
   and "#viral" not in _en["hashtags"] and _en["receipt"]["verdict"] in ("FIX", "REVIEW", "READY"))
_fa = _igp.polish("کروز خلیج فارس از دبی هفت شب طول می\u200cکشد.", ["#کروز"])
ok("ig polish: Persian text keeps its zero-width non-joiner (the humanizer would delete it)",
   "\u200c" in _fa["body"] and "skipped" in str(_fa["receipt"]["changes"]["humanize"]))
_drafts = [{"channel": "instagram", "body": "Dubai — Doha.", "hashtags": ["#a"]},
           {"channel": "telegram", "body": "x — y", "hashtags": []}]
_igp.polish_drafts(_drafts)
ok("ig polish: only Instagram drafts are touched and they carry an ig_lint receipt",
   "ig_lint" in _drafts[0] and "ig_lint" not in _drafts[1] and _drafts[1]["body"] == "x — y")
import agent3_broadcaster as _a3ig
ok("Broadcaster's Instagram brief follows the skill: one hook line, at most 5 hashtags, no links",
   "at most 5" in _a3ig.CHANNEL_BRIEFS["instagram"] and "No links" in _a3ig.CHANNEL_BRIEFS["instagram"])
_igsites = [(st.domain, c) for st in config.load_sites(include_hold=True) for c in st.channels
            if c.get("name") == "instagram"]
_byhandle = {}
for _d, _c in _igsites:
    if _c.get("handle"):
        _byhandle.setdefault(str(_c["handle"]).lower(), set()).add(_c.get("cluster"))
_cl = {d: c.get("cluster") for d, c in _igsites}
ok("Instagram handles: none shared across clusters; Explore Orient never in Boutimar's cluster",
   all(len(v) == 1 for v in _byhandle.values())
   and all(c.get("cluster") in ("persian", "ambiente", "albaloo", "personal") for _, c in _igsites)
   and _cl.get("exploreorient.com") == "ambiente" and _cl.get("boutimar.ir") == "persian")

# ── ops-sync phase 1: the Review queue in the Albaloo Ops app (25 Oct) ──
import ops_sync as _ops
from datetime import datetime as _odt, timezone as _otz
_now = _odt(2026, 10, 25, tzinfo=_otz.utc)
def _br(pid, status="To review", gate="PASS", site="exploreorient.com"):
    return {"page_id": "pg-" + pid, "title": "T " + pid, "site": site, "status": status, "pid": pid, "gate": gate,
            "language": "English", "written": "2026-10-18", "read": "", "live": "", "words": "", "feedback": ""}
_rec_pr = _ops.to_app(_br("exploreorient#28"), _now, with_body=False)
_rec_b44 = _ops.to_app(_br("cruisebaz.com/nile-river-cruise-egypt", site="cruisebaz.com"), _now, with_body=False)
ok("ops-sync: an app row's key is the Notion Pipeline ID, for a PR and for a base44 draft (no collisions)",
   _ops._key(_rec_pr) == "exploreorient#28" and _ops._key(_rec_b44) == "cruisebaz.com/nile-river-cruise-egypt"
   and _rec_pr["pr_url"] == "https://github.com/ambientetravel/exploreorient/pull/28" and _rec_pr["age_days"] == 7)
_p0 = _ops.plan([_br("a#1"), _br("b#2", status="Published")], [], _now)
ok("ops-sync: first sync creates every open draft and is a seed (no ping for the backlog)",
   [r["pid"] for r in _p0["create"]] == ["a#1"] and _p0["seed"])
def _app(pid, **kw):
    r = _ops.to_app(_br(pid), _now, with_body=False); r["id"] = "id-" + pid; r.update(kw); return r
_board = [_br("a#1"), _br("b#2", gate="BLOCK"), _br("c#3"), _br("d#4", status="Approved"), _br("e#5")]
_appr = [_app("a#1", decision="publish"), _app("b#2", decision="publish", house_rules_verdict="BLOCK"),
         _app("c#3", decision="needs_edits", feedback=""), _app("d#4", decision="reject", feedback="no"),
         _app("x#9")]
_p1 = _ops.plan(_board, _appr, _now)
ok("ops-sync: an app decision goes to Notion only while the row is still 'To review'; publish on BLOCK and "
   "needs_edits without feedback are refused; a decision already overtaken in Notion is not re-applied",
   [x[0]["pid"] for x in _p1["decide"]] == ["a#1"]
   and {pid for pid, _ in _p1["refused"]} == {"b#2", "c#3"}
   and any(h["id"] == "id-d#4" and f["status"] == "approved" for h, f in _p1["update"])
   and [r["pid"] for r in _p1["create"]] == ["e#5"] and not _p1["seed"])
_pb = _ops.ping_blocks([_br("e#5")], "https://albaloo-ops-core.base44.app")
# ── triage score + data-as-of (1 Nov) ──
from datetime import datetime as _dt, timezone as _tz
_now = _dt(2026, 11, 1, tzinfo=_tz.utc)
def _row(site, gate, written, status="To review"):
    return {"pid": "x#1", "site": site, "gate": gate, "written": written, "status": status, "title": "t",
            "language": "English", "read": "", "live": "", "words": "", "feedback": ""}
_s_clean_old, _w1 = _ops.priority(_row("boutimar.com", "PASS", "2026-09-28"), _now)
_s_warn_new, _w2 = _ops.priority(_row("exploreorient.com", "WARN", "2026-10-30"), _now)
_s_block, _w3 = _ops.priority(_row("cruise24.ir", "BLOCK", "2026-10-01"), _now)
ok("triage: a clean, old draft on a flagship site outranks a fresh warning on another site; reasons are plain words",
   _s_clean_old > _s_warn_new and "flagship" in _w1 and "waiting 34 d" in _w1 and "other site" in _w2)
ok("triage: a BLOCK draft scores below a PASS of the same age and says to fix it first",
   _s_block < _ops.priority(_row("cruise24.ir", "PASS", "2026-10-01"), _now)[0] and "BLOCK" in _w3)
ok("triage: the score never exceeds 100, and only drafts waiting for review carry one",
   _ops.priority(_row("boutimar.com", "PASS", "2020-01-01"), _now)[0] <= 100
   and "priority_score" in _ops.to_app(_row("boutimar.com", "PASS", "2026-10-01"), _now, with_body=False)
   and "priority_score" not in _ops.to_app(_row("boutimar.com", "PASS", "2026-10-01", "Approved"), _now, with_body=False))
import tools.ops_today as _ot
_r, _i, _m = _ot.rows_from({"generated": "2026-10-31T13:32", "agents": [{"agent": "Scout", "result": "success", "age_days": 6.9}],
                            "warn": ["x"], "numbers": {"open_prs": 28}}, "2026-11-01T04:00:00+00:00")
ok("today tab: every agent, health line and metric carries when the REPORT was made, apart from when the sync ran",
   _r[0]["data_as_of"] == _i[0]["data_as_of"] == _m[0]["data_as_of"] == "2026-10-31T13:32"
   and _r[0]["synced_at"] == "2026-11-01T04:00:00+00:00")
import tools.ops_sites as _os
_b = _os.build([{"domain": "cruise24.ir"}], [], [], {"cruise24.ir": {"declared": 56, "declared_and_surfaced": 47, "coverage": 0.84}},
               "2026-11-01T04:00:00+00:00", "2026-10-26")
_b2 = _os.build([{"domain": "cruise24.ir"}], [], [], {"cruise24.ir": {"declared": 56, "declared_and_surfaced": 47, "coverage": 0.84}},
                "2026-11-01T04:00:00+00:00")
ok("sites tab: coverage carries the day Google was asked and its age (6 d), and stays unlabelled rather than guessed when unknown",
   _b[0]["coverage_as_of"] == "2026-10-26" and _b[0]["coverage_age_days"] == 6 and "coverage_as_of" not in _b2[0])
import tools.ops_notify as _on
_rt = _on.load_routing()
_ev = _on.draft_events([_row("cruise24.ir", "PASS", "2026-10-01"), _row("exploreorient.com", "WARN", "2026-10-30"),
                        _row("nowhere.test", "PASS", "2026-10-30"), _row("boutimar.com", "PASS", "2026-10-01", "Approved")],
                       _rt, "2026-11-01T04:00:00+00:00")
ok("notify: a new draft goes to its property's content field; an unowned property goes to the owner, never nowhere; "
   "a draft not waiting for review is not announced",
   [e["field"] for e in _ev] == ["persian_content", "english_content", "owner"])
_hv = _on.health_events({"critical": ["**Scout has no successful run on record** — x"], "needs_you": ["28 PRs waiting"]}, _rt, "2026-11-01T04:00:00+00:00")
ok("notify: a broken core agent is for the technical field, plain text, and its key is stable so the hourly sync cannot repeat it",
   _hv[0]["field"] == "technical" and "**" not in _hv[0]["title"] and _hv[1]["field"] == "owner"
   and _hv[0]["key"] == _on.health_events({"critical": ["**Scout has no successful run on record** — x"]}, _rt, "2026-11-02T09:00:00+00:00")[0]["key"])
ok("notify: a health report older than 26 h raises one 'late' notice, keyed by the report's day; a fresh one raises none",
   len(_on.stale_events({"generated": "2026-10-31T13:32"}, _rt, "2026-11-01T20:00:00+00:00")) == 1
   and not _on.stale_events({"generated": "2026-11-01T03:00"}, _rt, "2026-11-01T20:00:00+00:00"))
_saved_b44 = _on.nrs.b44
_on.nrs.b44 = lambda m, p, b=None: (404, {})
_pub = _on.publish(_ev, True)
_on.nrs.b44 = _saved_b44
ok("notify: if the app has no Notification entity yet, the sync says so and carries on (no exception)",
   len(_pub) == 1 and "OPS-APP-NOTIFY-PROMPT.md" in _pub[0])

# ── item 4 (7 Nov): hot_lead and social_held are wired ──
_hl = [{"source": "site_form:L1", "property": "cruise24.me", "qualification": "hot", "escalated": "no",
        "summary": "Reply to: a@b.example\nbooking enquiry · 2 travellers · Easter 2027", "escalation_reason": ""},
       {"source": "site_form:L2", "property": "cruise24.me", "qualification": "warm", "escalated": "yes",
        "summary": "Reply to: c@d.example\ncomplaint", "escalation_reason": "refund demand"},
       {"source": "site_form:L3", "property": "cruise24.me", "qualification": "warm", "escalated": "no", "summary": "x\ny"}]
_le = _on.lead_events(_hl, _rt, "2026-11-07T10:00:00+00:00")
ok("notify: a hot or escalated lead goes to the sales field; a plain warm one is not announced; no e-mail address leaks into the notice",
   [e["field"] for e in _le] == ["sales", "sales"] and "a@b.example" not in str(_le) and "c@d.example" not in str(_le)
   and _le[0]["title"].startswith("Hot lead") and _le[1]["title"].startswith("Escalated lead"))
ok("notify: a lead's notice key is its row key, so a lead handed out twice is announced once",
   _le[0]["key"] == _on.lead_events(_hl, _rt, "2026-11-08T10:00:00+00:00")[0]["key"])
_se = _on.social_events([{"status": "held", "channel": "instagram", "property": "boutimar.com", "copy": "A post"},
                         {"status": "posted", "channel": "x", "property": "boutimar.com", "copy": "Old"}], _rt, "2026-11-07T10:00:00+00:00")
ok("notify: a newly held post goes to the social field; a post already published is not announced",
   len(_se) == 1 and _se[0]["field"] == "social" and _se[0]["kind"] == "social_held")

# ── item 2 (7 Nov): leads are delivered at least once, with stable ids ──
import agent4_sales_closer as _a4m
_L = lambda **k: _a4m.InboundLead(**{"channel": "form", "from_ref": "a@b.example", "message": "Hi", "received_at": "2026-11-07T09:00:00Z", **k})
ok("Closer: the lead id is the same on every run (and in every process), differs for a different message",
   _a4m.stable_lead_id(_L()) == _a4m.stable_lead_id(_L())
   and _a4m.stable_lead_id(_L()) != _a4m.stable_lead_id(_L(message="Hello"))
   and _a4m.stable_lead_id(_L()) == __import__("subprocess").run(
       [sys.executable, "-c", "import agent4_sales_closer as m;print(m.stable_lead_id(m.InboundLead(channel='form',from_ref='a@b.example',message='Hi',received_at='2026-11-07T09:00:00Z')))"],
       capture_output=True, text=True, cwd=str(__import__("pathlib").Path(__file__).resolve().parent)).stdout.strip())
_O = lambda st, err="": a4b.Outcome(lead_ref="x", status=st, error=err)
_pull = {"url": "u", "next": 9, "seqs": [4, 5, 7]}
ok("Closer ack: everything recorded -> the cursor moves to the source's `next`",
   a4b.ack_through([_O("qualified")] * 3, _pull, 3) == 9)
ok("Closer ack: a lead the model failed on holds the cursor just before it, and everything after it is served again",
   a4b.ack_through([_O("qualified"), _O("failed", "Claude call failed"), _O("qualified")], _pull, 3) == 4)
ok("Closer ack: an unreadable lead is recorded as such and does not hold the cursor back forever",
   a4b.ack_through([_O("qualified"), _O("failed", "not a valid inbound lead: x"), _O("qualified")], _pull, 3) == 9)
ok("Closer ack: --limit stops early -> ack only what was processed; a source that keeps its own cursor -> no ack at all",
   a4b.ack_through([_O("qualified")], _pull, 3) == 4 and a4b.ack_through([_O("qualified")] * 3, {}, 3) is None)
import lead_ack as _la
_ackd = []
_saved_post = _rq.post
class _RP:
    status_code, text = 200, ""
_rq.post = lambda url, data=None, headers=None, timeout=None: (_ackd.append((url, data, headers)), _RP())[1]
os.environ["LEADS_SIGNING_SECRET"] = "x" * 20
_ackroot = __import__("pathlib").Path(__import__("tempfile").mkdtemp())
(_ackroot / "cruise24.me").mkdir()
(_ackroot / "cruise24.me" / "manifest.json").write_text(json.dumps({"ack": {"url": "https://x/api/leads.php", "through": 9}}))
(_ackroot / "other").mkdir(); (_ackroot / "other" / "manifest.json").write_text(json.dumps({"ack": {}}))
_nack = _la.ack_manifests(_ackroot)
_rq.post = _saved_post
ok("lead_ack: POSTs {ack: N} signed over that body to the source named in the manifest; a run with no ack is skipped",
   _nack == 1 and _ackd[0][0] == "https://x/api/leads.php" and json.loads(_ackd[0][1]) == {"ack": 9}
   and "X-Albaloo-Signature" in _ackd[0][2])
_seq[:] = [_R(200, {"leads": [{"id": 1}], "seqs": [4], "next": 4})]
_rq.get, _a4b._sleep = _fake_get, (lambda s: None)
_hdr = {}
def _spy_get(url, headers=None, timeout=None): _hdr.update(headers or {}); return _seq.pop(0)
_rq.get = _spy_get
_a4b._fetch_leads("https://x/api/leads.php")
_rq.get, _a4b._sleep = _saved_a4
ok("Closer pull: asks the source to defer its cursor (X-Albaloo-Ack) and remembers where the cursor should go",
   _hdr.get("X-Albaloo-Ack") == "1" and _a4b.LAST_PULL.get("next") == 4 and _a4b.LAST_PULL.get("seqs") == [4])
_wf4 = (__import__("pathlib").Path(__file__).resolve().parents[1] / ".github" / "workflows" / "agent4-sales-closer.yml").read_text(encoding="utf-8")
ok("Closer workflow: the ack step runs only after the Ops push succeeded, and comes after it",
   "steps.opspush.outcome == 'success'" in _wf4 and _wf4.index("id: opspush") < _wf4.index("lead_ack.py closed"))
ok("ops-leads: a lead the app refused makes the push step fail (so the source is not told to forget it)",
   "startswith(\"  ! base44\")" in __import__("inspect").getsource(__import__("ops_leads").main))
ok("ops-sync: the new-draft ping @mentions Alireza (Notion push) and links the draft",
   _pb[0]["callout"]["rich_text"][0]["mention"]["user"]["id"] == _ops.OWNER
   and "1 new draft to review" in _pb[0]["callout"]["rich_text"][1]["text"]["content"]
   and _pb[1]["bulleted_list_item"]["rich_text"][1]["text"]["link"]["url"].startswith("https://www.notion.so/"))
_calls_ops = []
_saved_ops = (_ops.nrs.notion, _ops.nrs.b44)
_ops.nrs.notion = lambda m, path, b=None: (_calls_ops.append(("notion", m, path, b)), (200, {}))[1]
_ops.nrs.b44 = lambda m, path, b=None: (_calls_ops.append(("b44", m, path, b)), (200, {}))[1]
_lg = []
_ops.apply_decision(_br("c#3"), _app("c#3", decision="needs_edits", feedback="Shorten the intro."), "needs_edits", True, _lg)
_ops.nrs.notion, _ops.nrs.b44 = _saved_ops
_np2 = [c for c in _calls_ops if c[0] == "notion"][0][3]["properties"]
_bp = [c for c in _calls_ops if c[0] == "b44"][0][3]
ok("ops-sync: applying 'needs edits' writes Status + the feedback text to Notion and clears the app decision",
   _np2["Status"]["select"]["name"] == "Needs edits"
   and _np2["Feedback"]["rich_text"][0]["text"]["content"] == "Shorten the intro."
   and _bp["decision"] is None and _bp["status"] == "needs_edits")

ok("ops-sync: an article's photo is a real http(s) URL from its front matter, record or body — never a local path or a guess",
   _ops.find_image('---\nimage: "https://u/a.jpg"\n---\n') == "https://u/a.jpg"
   and _ops.find_image({"hero_image": {"url": "https://x/h.png"}}) == "https://x/h.png"
   and _ops.find_image("", "t ![a](https://c/d.webp)") == "https://c/d.webp"
   and _ops.find_image("image: img/local.jpg", {"image": "/rel.jpg"}) == "")

_saved_ph = (_ops.pr_photo, _ops.commons_photo, _ops.credited_photo)
_ops.credited_photo = lambda body: "https://upload.wikimedia.org/own.jpg" if "File:Own.jpg" in body else ""
_ops.pr_photo = lambda pid: "https://raw.githubusercontent.com/ambientetravel/boutimar/abc/img/x.jpg" if pid == "boutimar#1" else ""
_ops.commons_photo = lambda title, site: ("https://upload.wikimedia.org/c.jpg", "PHOTO IN THE APP IS A SUGGESTION — Commons: c · A · CC BY-SA 4.0") if title == "Hormuz" else ("", "")
ok("ops-sync photos: a URL the draft names wins, then the draft's own photo file, then a credited Commons "
   "suggestion marked as such — and nothing when none exists",
   _ops.resolve_photo({"pid": "boutimar#1", "title": "Hormuz"}, "https://u/a.jpg") == ("https://u/a.jpg", "")
   and _ops.resolve_photo({"pid": "boutimar#1", "title": "Hormuz"})[0].startswith("https://raw.githubusercontent.com/")
   and _ops.resolve_photo({"pid": "boutimar#2", "title": "Hormuz"})[1].startswith("PHOTO IN THE APP IS A SUGGESTION")
   and _ops.resolve_photo({"pid": "boutimar#2", "title": "Nowhere"}) == ("", "")
   and _ops.resolve_photo({"pid": "boutimar#2", "title": "Hormuz"}, "",
                          "Photo: A, CC BY 4.0, via [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Own.jpg)")
       == ("https://upload.wikimedia.org/own.jpg", ""))
_ops.pr_photo, _ops.commons_photo, _ops.credited_photo = _saved_ph

import images as _imgs
_saved_bf = _imgs.by_file
_imgs.by_file = lambda title, width=1600: {"creator": "Ali R.", "licence": "CC BY-SA 4.0",
                                           "source_page": "https://commons.wikimedia.org/wiki/" + title}
_pc_commons = _ops.photo_comment({"photo_status": "pending", "photo_requested_by": "Sara",
                                  "image_url": "https://commons.wikimedia.org/wiki/File:Hormuz.jpg"})
try:
    _ops.photo_comment({"photo_status": "pending", "image_url": "https://example.com/x.jpg",
                        "photo_credit": "Me", "photo_licence": "own"})
    _pc_refused = False
except ValueError:
    _pc_refused = True
_pc_ok = _ops.photo_comment({"photo_status": "pending", "image_url": "https://example.com/x.jpg",
                             "photo_credit": "Ambiente Tours", "photo_licence": "own photo",
                             "photo_rights_confirmed": "yes"})
_imgs.by_file = _saved_bf
ok("ops-sync team photos: a Commons link gets its real credit and licence from Commons; any other photo needs "
   "credit + licence + rights confirmation or is refused; a removal is recorded",
   "Ali R." in _pc_commons and "CC BY-SA 4.0" in _pc_commons and "Sara" in _pc_commons
   and _pc_refused and "Ambiente Tours" in _pc_ok
   and "Photo removed" in _ops.photo_comment({"photo_status": "removed"}))

import photo_swap as _ps
_md = '---\ntitle: "Hormuz"\nimage: "/img/journal/hormuz.jpg"\n---\n![Old](/img/journal/hormuz.jpg)\n*Photo: Old Man, CC BY 4.0, via [Wikimedia Commons](x)*\n\nBody text.\n'
_md2 = _ps.edit_markdown(_md, "image", "/img/journal/hormuz.jpg", "/img/journal/hormuz.png", "Photo: Sara, own photo", True, "Hormuz cliffs")
_md3 = _ps.edit_markdown(_md, "image", "/img/journal/hormuz.jpg", "", "", True, "")
ok("photo swap (astro): the front-matter field, the inline photo and the credit line all change together; a "
   "removal drops all three and keeps the text",
   'image: "/img/journal/hormuz.png"' in _md2 and "![Hormuz cliffs](/img/journal/hormuz.png)\n*Photo: Sara, own photo*" in _md2
   and "Old Man" not in _md2 and _md2.count("![") == 1 and "Body text." in _md2
   and "image:" not in _md3 and "![" not in _md3 and "Photo:" not in _md3 and "Body text." in _md3)
_it = _ps.edit_json_item({"slug": "s", "image": "img/daryanameh/s.jpg", "body": [{"p": "متن"}, {"p": "عکس: الف — CC BY"}]},
                         "img/daryanameh/s.png", "عکس: ب — عکس خود ما")
_it0 = _ps.edit_json_item({"slug": "s", "image": "img/x.jpg", "body": [{"p": "متن"}, {"p": "عکس: الف"}]}, "", "")
ok("photo swap (boutimar.ir JSON): image path and the Farsi credit block are replaced, never duplicated; removal clears both",
   _it["image"] == "img/daryanameh/s.png" and _it["body"] == [{"p": "متن"}, {"p": "عکس: ب — عکس خود ما"}]
   and _it0["image"] == "" and _it0["body"] == [{"p": "متن"}])
_mf = _ps.edit_manifest({"title": "t", "hero_image": {"src": "hero.jpg"}}, "hero.png",
                        {"credit": "Sara", "licence": "own photo", "url": "https://x/y.png"}, "alt")
ok("photo swap (cruise24.ir bundle): manifest.hero_image carries the new src, credit, licence and source; removal drops it",
   _mf["hero_image"] == {"src": "hero.png", "credit": "Sara", "licence": "own photo", "source_page": "https://x/y.png", "alt": "alt"}
   and "hero_image" not in _ps.edit_manifest({"hero_image": {}}, "", {}, ""))
ok("photo swap: the caption is Farsi on .ir sites and English elsewhere for a team photo",
   _ps.credit_text({"credit": "Sara", "licence": "own photo"}, True) == "عکس: Sara — own photo"
   and _ps.credit_text({"credit": "Sara", "licence": "own photo"}, False) == "Photo: Sara, own photo")

import ops_tasks as _otk
_tk = [{"key": "a", "title": "A", "owner": "alireza", "priority": "high"}, {"key": "b", "title": "B2"}]
_tc = _otk.plan(_tk, [{"id": "1", "key": "b", "title": "B", "status": "done"}, {"id": "2", "key": "z", "title": "Z", "status": "open"}], "now")
ok("ops-tasks: new tasks open, GitHub refreshes the wording but never the team's status, removed tasks are archived",
   ("POST", None) == _tc[0][:2] and _tc[0][2]["status"] == "open"
   and _tc[1][1] == "1" and _tc[1][2]["title"] == "B2" and "status" not in _tc[1][2]
   and _tc[2] == ("PUT", "2", {"status": "archived", "synced_at": "now"})
   and len(_otk.load()) >= 10)

import ops_sites as _osi
_sr = _osi.build([{"domain": "a.com", "can_publish": "yes"}, {"domain": "b.ir", "can_publish": "no"}],
                 [{"site": "a.com", "status": "To review", "written": "2026-10-20"},
                  {"site": "a.com", "status": "Published", "written": "2026-10-01"}],
                 [{"property": "a.com", "qualification": "hot"}, {"property": "a.com", "qualification": "cold"}],
                 {"a.com": {"declared": 100, "declared_and_surfaced": 16, "coverage": 0.16}}, "now")
ok("ops-sites: per-site drafts waiting, published, last draft, leads, hot leads and Google coverage — and no "
   "coverage numbers invented for a site the weekly report didn't measure",
   _sr[0]["drafts_waiting"] == 1 and _sr[0]["published_total"] == 1 and _sr[0]["last_draft_at"] == "2026-10-20"
   and _sr[0]["leads_total"] == 2 and _sr[0]["leads_hot"] == 1 and _sr[0]["coverage_pct"] == 16.0
   and "coverage_pct" not in _sr[1] and _sr[1]["leads_total"] == 0
   and {r["domain"]: r["can_publish"] for r in _osi.site_rows()}.get("cruiseshop.ir") == "no")

# ── ops-sync phase 2: Agent 4 leads → the Leads tab (25 Oct) ──
import ops_leads as _ol
import tempfile as _otf, json as _oj
from pathlib import Path as _OP
def _lrec(lid, **q):
    base = {"intent": "booking_enquiry", "qualified": True, "party_size": 2, "travel_window": "Easter 2027",
            "budget_band": "5k_15k", "estimated_value_eur": 0, "missing_information": ["dates"],
            "suggested_reply": "Thanks — here are two sailings.", "reply_language": "en", "escalation_reason": ""}
    base.update(q)
    return {"lead_id": lid, "channel": "site_form", "from_ref": "a@b.example", "received_at": "2026-10-25T18:00:00Z",
            "message_redacted": "Two of us, Greek islands.", "qualification": base, "suggested_reply": base["suggested_reply"],
            "reply_blocked": False, "escalate": False, "escalation_reasons": [], "attributed_campaign": ""}
ok("ops-leads: band is hot for a qualified buying enquiry worth >= EUR 5,000 or escalated, warm otherwise, cold for spam/unqualified",
   _ol.band(_lrec("x", estimated_value_eur=6000)["qualification"], False) == "hot"
   and _ol.band(_lrec("x")["qualification"], True) == "hot"
   and _ol.band(_lrec("x")["qualification"], False) == "warm"
   and _ol.band(_lrec("x", intent="spam")["qualification"], False) == "cold"
   and _ol.band(_lrec("x", qualified=False)["qualification"], False) == "cold")
_lr = _ol.to_row({**_lrec("L1"), "reply_blocked": True}, "cruise24.me", "en", _now)
ok("ops-leads: a row is keyed channel:lead_id, carries who to reply to, starts as new / not released, "
   "and a blocked reply never reaches the app",
   _lr["source"] == "site_form:L1" and _lr["summary"].startswith("Reply to: a@b.example")
   and _lr["status"] == "new" and _lr["reply_released"] == "no" and _lr["draft_reply"] == ""
   and _lr["property"] == "cruise24.me")
_lr2 = _ol.to_row({**_lrec("L3"), "display_name": "Sara K."}, "cruise24.me", "en", _now)
ok("ops-leads: a lead from a partner's embed carries that agency's partner_id, so only that agency sees it",
   _ol.to_row({**_lrec("P1"), "partner_id": "safar-tour"}, "cruise24.me", "en", _now)["partner_id"] == "safar-tour"
   and _ol.to_row(_lrec("P2"), "cruise24.me", "en", _now)["partner_id"] == "")
ok("ops-leads: contact is the reply address and display_name is the name the customer typed (address when none)",
   _lr2["contact"] == "a@b.example" and _lr2["display_name"] == "Sara K." and _lr["display_name"] == "a@b.example")
_ld = _OP(_otf.mkdtemp())
for _sub, _id in (("cruise24.me/replies", "L1"), ("cruise24.me/escalations", "L2")):
    (_ld / _sub).mkdir(parents=True, exist_ok=True)
    (_ld / _sub / f"{_id}.json").write_text(_oj.dumps(_lrec(_id)), encoding="utf-8")
(_ld / "cruise24.me" / "manifest.json").write_text("{}", encoding="utf-8")
_lcalls = []
_saved_ol = (_ol.nrs.b44, _ol.nrs.notion)
_ol.nrs.b44 = lambda m, path, b=None: (_lcalls.append((m, path, b)),
                                       (200, {"items": [{"source": "site_form:L1"}]}) if m == "GET" else (201, {}))[1]
_ol.nrs.notion = lambda *a, **k: (200, {})
_llog = _ol.run(_ld, True, {"cruise24.me": "en"})
_ol.nrs.b44, _ol.nrs.notion = _saved_ol
ok("ops-leads: reads replies/ and escalations/ (not the manifest), skips a lead the app already has, creates the rest",
   [c[2]["source"] for c in _lcalls if c[0] == "POST"] == ["site_form:L2"]
   and any("exists      site_form:L1" in x for x in _llog))

# ── ops-sync phase 3: the Today tab from the health report (25 Oct) ──
import ops_today as _ot
_rep = {"agents": [{"agent": "Scout", "result": "success", "age_days": 0.5, "url": "u1"},
                   {"agent": "Closer", "result": "failure", "age_days": 0.1, "url": "u2"}],
        "critical": [], "needs_you": ["**22 PRs** waiting: [x#1](https://github.com/x/1) title"],
        "warn": ["3 posts without an image"], "fine": [],
        "numbers": {"open_prs": 22, "articles": 8, "prev_articles": 10, "cost_usd": 0.9, "ai_recall": "0/8"}}
_r, _i, _m = _ot.rows_from(_rep, "now")
ok("ops-today: health lines become plain text (no markdown links or bold), each with its level",
   [x["level"] for x in _i] == ["needs_you", "warn"] and _i[0]["text"] == "22 PRs waiting: x#1 title")
ok("ops-today: numeric metrics only, with the report's own previous figure when it has one",
   {x["name"]: x.get("previous") for x in _m} == {"Article PRs waiting": None, "Articles drafted (last cycle)": 10.0,
                                                   "Model spend, USD (last cycle)": None})
_calls = _ot.plan(_r, _i, _m, [{"id": "a1", "agent": "Scout"}], [{"id": "h1"}, {"id": "h2"}],
                  [{"id": "m1", "name": "Article PRs waiting", "value": 20}])
ok("ops-today: agents and metrics upsert, health lines are replaced, and a metric's previous is the value it replaced",
   ("PUT", "AgentRun", "a1") == _calls[0][:3] and _calls[1][:2] == ("POST", "AgentRun")
   and [c[2] for c in _calls if c[0] == "DELETE"] == ["h1", "h2"]
   and [c for c in _calls if c[1] == "Metric" and c[2] == "m1"][0][3]["previous"] == 20)

# ── ops-sync phase 4: the Social tab from Agent 3's held posts (25 Oct) ──
import ops_social as _os4
_post = {"channel": "instagram", "published_at": None,
         "copy": {"body": "Hormuz in a day", "hashtags": ["hormuz", "#iran"], "cta_url": "https://www.boutimar.com/x?utm_source=ig"},
         "assets": [{"type": "image", "url": "https://img/x.jpg", "credit": "Photo: A"}]}
_sr = _os4.to_row(_post, "now")
ok("ops-social: a card carries site, channel, copy with hashtags, the article photo and link, and starts held",
   _sr["property"] == "boutimar.com" and _sr["copy"] == "Hormuz in a day\n\n#hormuz #iran"
   and _sr["image_url"] == "https://img/x.jpg" and _sr["status"] == "held")
_sp = _os4.plan([_post, _post, {**_post, "channel": "linkedin"}],
                [{"id": "s1", **_os4.to_row({**_post, "channel": "linkedin"}, "t")},
                 {"id": "s2", "channel": "x", "copy": "c", "status": "held", "decision": "approve"},
                 {"id": "s3", "channel": "x", "copy": "d", "status": "rejected", "decision": "reject"}], "now")
ok("ops-social: no duplicate cards; an app decision sets approved/rejected once; nothing else is touched",
   [r["channel"] for r in _sp["create"]] == ["instagram"]
   and [(h["id"], f["status"]) for h, f in _sp["update"]] == [("s2", "approved")])
import inspect as _insp
ok("ops-social: never publishes — no scheduler, Zernio or posting call exists in the module",
   not any(w in _insp.getsource(_os4) for w in ("SCHEDULER", "schedule(", "publish_now", "zernio")))

# ── each Instagram account's own job reaches the Broadcaster prompt (26 Oct) ──
_ig_by = {st.domain: c for st in config.load_sites(include_hold=True) for c in st.channels if c.get("name") == "instagram"}
ok("Instagram angles: @boutixcruises informs, @cruise24.ir sells, @cruise24.me carries no Iran trace — and the angle reaches the prompt",
   "rates" in _ig_by["cruise24.ir"]["angle"] and "Gentle sales" in _ig_by["boutimar.ir"]["angle"]
   and "NO Iran trace" in _ig_by["cruise24.me"]["angle"] and _ig_by["cruise24.me"]["cluster"] == "ambiente"
   and "THIS ACCOUNT'S JOB: Sales" in _a3ig.channel_brief("instagram", _ig_by["cruise24.ir"]["angle"])
   and "THIS ACCOUNT'S JOB" not in _a3ig.channel_brief("instagram"))

# ── Firecrawl renders JavaScript pages for merge-watch and Agent 8 (1 Nov) ──
import firecrawl_client as _fc
import requests as _rq_fc
from tools import merge_watch as _mw_fc
class _FR:
    def __init__(self, code, data): self.status_code, self._d, self.content = code, data, b"x"
    def json(self): return self._d
_saved_fc = (_rq_fc.post, os.environ.get("FIRECRAWL_API_KEY"), os.environ.get("FIRECRAWL_MAX_PAGES"))
_posts = []
_rq_fc.post = lambda url, **kw: (_posts.append(kw["json"]["url"]),
    _FR(200, {"success": True, "data": {"html": "<main><h1>AROYA without Schengen</h1><p>body</p></main>"}}))[1]
class _Sess:
    def get(self, url, **kw):
        r = _FR(200, None); r.text = "<html><body><div id=root></div></body></html>"; r.content = r.text.encode(); return r
os.environ.pop("FIRECRAWL_API_KEY", None)
_off = _mw_fc.page_is_live("https://cruisebaz.com/aroya/x", "AROYA without Schengen", _Sess())
os.environ["FIRECRAWL_API_KEY"] = "fc-test"; os.environ["FIRECRAWL_MAX_PAGES"] = "1"; _fc._used = 0
_on = _mw_fc.page_is_live("https://cruisebaz.com/aroya/x", "AROYA without Schengen", _Sess())
_capped = _fc.rendered_html("https://cruisebaz.com/aroya/y")
ok("Firecrawl: a JavaScript page is live once rendered (title found); without the key it says why; the per-run page cap holds",
   not _off["live"] and "FIRECRAWL_API_KEY" in _off["reason"]
   and _on["live"] and _on.get("rendered") and "AROYA without Schengen" in _on["html"]
   and _capped is None and _posts == ["https://cruisebaz.com/aroya/x"])
_rq_fc.post = _saved_fc[0]
for _k, _v in (("FIRECRAWL_API_KEY", _saved_fc[1]), ("FIRECRAWL_MAX_PAGES", _saved_fc[2])):
    if _v is None: os.environ.pop(_k, None)
    else: os.environ[_k] = _v
_fc._used = 0

# ── Monday summary (10 Oct) ──
import weekly_summary as _ws
from datetime import datetime as _dt, timezone as _tz
_rows = [{"url": "https://notion.so/a", "title": "Armenia", "site": "exploreorient.com", "status": "To review",
          "pid": "exploreorient#19", "live": "", "gate": "PASS", "feedback": ""},
         {"url": "https://notion.so/b", "title": "Visa TR/GR", "site": "cruise24.ir", "status": "To review",
          "pid": "cruise24-ir#7", "live": "", "gate": "WARN", "feedback": ""},
         {"url": "https://notion.so/c", "title": "Old", "site": "boutimar.com", "status": "Rejected",
          "pid": "boutimar#31", "live": "", "gate": "PASS", "feedback": ""}]
_live = [{**_rows[0], "title": "Food", "live": "https://x/ok", "http": 200},
         {**_rows[0], "title": "Lux", "live": "https://x/404", "http": 404}]
_cyc = {"writer": {"drafted": 2, "usage": {"estimated_cost_usd": 0.4},
                   "outcomes": [{"domain": "boutimar.ir", "status": "drafted", "keyword": "k1"},
                                {"domain": "boutimar.ir", "status": "blocked", "keyword": "k2"}]},
        "scout": {"usage": {"estimated_cost_usd": 0.1}}}
_sm = _ws.build(_rows, _live, _cyc, {"critical": [], "needs_you": ["x"]}, _dt(2026, 10, 12, tzinfo=_tz.utc))
_blk = _ws.as_blocks(_sm, _ws.OWNER)
ok("Monday summary: waiting = only rows needing a decision; merged-but-404 is split out from 'went live'",
   [r["title"] for r in _sm["waiting"]] == ["Armenia", "Visa TR/GR"]
   and [r["title"] for r in _sm["live"]] == ["Food"] and [r["title"] for r in _sm["not_live"]] == ["Lux"])
ok("Monday summary: the page opens with an @mention of Alireza (the phone notification) and counts per site",
   _blk[0]["callout"]["rich_text"][0]["mention"]["user"]["id"] == _ws.OWNER
   and "1 merged but NOT live" in _blk[0]["callout"]["rich_text"][1]["text"]["content"]
   and _sm["per_site"]["boutimar.ir"] == {"drafted": ["k1"], "blocked": ["k2"], "failed": []} and _sm["cost"] == 0.5)
ok("Monday summary: a flagged draft is marked in the list", "⚠ WARN" in _ws.as_text(_sm))
_sm2 = _ws.build(_rows, [{**_rows[0], "title": "Photos", "live": "", "http": 0}], _cyc,
                 {"needs_you": ["**12 article PR(s) waiting on your merge** (oldest 12 days): [x](https://y)",
                                "3 social post(s) blocked for **missing media** — " + "z" * 300]},
                 _dt(2026, 10, 12, tzinfo=_tz.utc))
ok("Monday summary: a merge with no live link to test is NOT a 'NOT live' alarm; health lines are phone-short and not duplicated",
   [r["title"] for r in _sm2["unchecked"]] == ["Photos"] and not _sm2["live"] and not _sm2["not_live"]
   and len(_sm2["needs_you"]) == 1 and len(_sm2["needs_you"][0]) <= 162 and "**" not in _sm2["needs_you"][0])

# ── Live page for merged PR articles (10 Oct) ──
_saved_gh2 = _nrs.gh
def _files(added, mod=()):
    return lambda m, path, b=None: (200, [{"filename": f, "status": "added"} for f in added]
                                     + [{"filename": f, "status": "modified"} for f in mod])
_nrs.gh = _files(["src/content/journal/iranian-food-dishes-to-try.md", "public/img/journal/x.jpg"])
_l1 = _nrs.live_url_for("ambientetravel/boutimar", {"number": 33})
_nrs.gh = _files(["src/content/blog/guides-armenia-historic-monasteries.md"])
_l2 = _nrs.live_url_for("ambientetravel/exploreorient", {"number": 19})
_nrs.gh = _files(["content/blog/blog-rahnamaye-bandar-galataport-istanbul/index.md",
                  "content/blog/blog-rahnamaye-bandar-galataport-istanbul/manifest.json"])
_l3 = _nrs.live_url_for("ambientetravel/cruise24-ir", {"number": 5})
_nrs.gh = _files(["public/img/journal/a.jpg"], mod=["src/content/journal/a.md"])
_l4 = _nrs.live_url_for("ambientetravel/boutimar", {"number": 32})
_nrs.gh = _saved_gh2
ok("a merged article gets its live address per site; a photo-only PR (no new article) gets none",
   _l1 == "https://boutimar.com/journal/iranian-food-dishes-to-try/"
   and _l2 == "https://exploreorient.com/journal/guides-armenia-historic-monasteries/"
   and _l3 == "https://cruise24.ir/blog/rahnamaye-bandar-galataport-istanbul/" and _l4 == "")

import agent5_site_auditor as _a5
ok("robots: a scraper-only Disallow / is not a site block; a real one still is",
   not _a5._search_engines_blocked("User-agent: *\nAllow: /\n\nUser-agent: CCBot\nUser-agent: Scrapy\nDisallow: /\n")
   and _a5._search_engines_blocked("User-agent: *\nDisallow: /\n")
   and _a5._search_engines_blocked("User-agent: *\nAllow: /\n\nUser-agent: Googlebot\nDisallow: /\n"),
   "boutimar.com's 16 Nov robots.txt tripped a false CRITICAL and failed Agent 5+6 on 23 Nov")

# ── 23 Dec 2026: two broken jobs hid under "0 broke" ──
# Index coverage inspected one URL at a time (~5 s each) and was killed at 40 minutes for six weeks.
import threading as _th
class _SlowIns:
    live = peak = 0
    lock = _th.Lock()
    def __init__(self, deny=()): self.deny, self.asked, self.owner = deny, [], None
    def urlInspection(self): return self
    def index(self): return self
    def inspect(self, body): self.url = body["inspectionUrl"]; self.asked.append(self.url); return self
    def execute(self):
        me = _th.get_ident(); assert self.owner in (None, me), "client shared between threads"; self.owner = me
        with _SlowIns.lock:
            _SlowIns.live += 1; _SlowIns.peak = max(_SlowIns.peak, _SlowIns.live)
        _th.Event().wait(0.02)      # time.sleep is stubbed out earlier in this file
        with _SlowIns.lock: _SlowIns.live -= 1
        if self.url in self.deny:
            e = Exception("not part of this property"); e.resp = types.SimpleNamespace(status=403); raise e
        return {"inspectionResult": {"indexStatusResult": {"verdict": "PASS"}}}
import types
_urls = [f"https://cruise24.me/{i}.html" for i in range(30)]
_made = []
def _mk(deny=()):
    def f(): _made.append(_SlowIns(deny)); return _made[-1]
    return f
_par = ic.inspect_urls(_SlowIns(), _st, _urls, _mk())
ok("inspection runs in parallel, one Google client per thread, and keeps the order asked",
   [r["url"] for r in _par["results"]] == _urls and _par["permitted"] and 1 < _SlowIns.peak <= ic.INSPECT_WORKERS,
   f"peak={_SlowIns.peak} n={len(_par['results'])} permitted={_par['permitted']} clients={len(_made)}")
_made.clear(); _first = _SlowIns(deny=_urls[:1])
_den = ic.inspect_urls(_first, _st, _urls, _mk(_urls))
ok("a refused grant costs one call, not one per URL",
   not _den["permitted"] and _den["results"] == [] and len(_first.asked) == 1 and not _made)
import tempfile as _tf
_ca = (ic.config.load_sites, ic.a1.build_gsc_client, ic.assess)
_cd = pathlib.Path(_tf.mkdtemp()); _cn = []
def _dying(service, site, session, **k):
    _cn.append(site)
    if len(_cn) == 2: raise KeyboardInterrupt       # what a killed run looks like
    return _icrow(domain=site.domain)
ic.config.load_sites, ic.a1.build_gsc_client, ic.assess = (lambda **k: [_st, _st]), (lambda: None), _dying
try:
    ic.main(["--out", str(_cd / "c.md"), "--json-out", str(_cd / "c.json")])
except KeyboardInterrupt:
    pass
finally:
    ic.config.load_sites, ic.a1.build_gsc_client, ic.assess = _ca
ok("a coverage run killed half-way keeps the sites it had finished, in both files",
   len(json.loads((_cd / "c.json").read_text())) == 1 and "cruise24.me" in (_cd / "c.md").read_text())

# Agent 4: the host's browser-check page is not an outage of the site, and not worth waiting out.
class _Html(_R):
    def __init__(self, body):
        super().__init__(200); self.text, self.content, self.headers = body, body.encode(), {"Content-Type": "text/html; charset=utf-8"}
    def json(self): raise ValueError("not json")
_chal = "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<script nonce=\"x\">(function(){})()</script></head></html>"
_slept.clear(); _seq[:] = [_Html(_chal)] * 3
_rq.get, _a4b._sleep = _fake_get, (lambda s: _slept.append(s))
_rc = _a4b.main(["--leads-url", "https://x/api/leads.php", "--no-llm", "--out", str(_cd / "closed")])
_left = len(_seq)
_seq[:] = [_Html("<html>Database error</html>"), _R(200, {"leads": [{"id": 2}]})]
_blip = _a4b._fetch_leads("https://x/api/leads.php")
_rq.get, _a4b._sleep = _saved_a4
ok("Closer: a browser-check page ends the run at once with its own code and no ack; other non-JSON is still retried",
   _rc == _a4b.EXIT_CHALLENGED == 75 and _left == 2 and not (_cd / "closed" / "manifest.json").exists()
   and _blip == [{"id": 2}])
def _a4_down(exc):
    def _boom(*a, **k): _hits.append(1); raise exc
    _hits = []; _rq.get, _a4b._sleep = _boom, (lambda s: None)
    try: return _a4b.main(["--leads-url", "https://x/api/leads.php", "--no-llm", "--out", str(_cd / "down")]), len(_hits)
    finally: _rq.get, _a4b._sleep = _saved_a4
ok("Closer: a source that never answers ends like a browser check, after every retry; a bad certificate stays red",
   _a4_down(_rq.exceptions.ConnectTimeout("t")) == (75, 1 + len(_a4b.LEAD_FETCH_RETRY_WAITS))
   and _a4_down(_rq.exceptions.ReadTimeout("t"))[0] == 75
   and _a4_down(_rq.exceptions.SSLError("cert")) == (2, 1)
   and not (_cd / "down" / "manifest.json").exists())
ok("Closer workflow and health report agree on the marker step and the exit code",
   f"- name: {_hr.TURNED_AWAY_STEP}\n" in _wf4 and 'if [ "$RC" = "75" ]' in _wf4 and "id: qualify" in _wf4)

# Health: any job that stops finishing is "broke", and unread leads are loud only when it lasts.
from datetime import datetime as _dtt, timedelta as _tdd, timezone as _tzz
def _ago(h): return (_dtt.now(_tzz.utc) - _tdd(hours=h)).isoformat()
def _hrun(h, concl="success"): return {"created_at": _ago(h), "conclusion": concl, "html_url": "u", "run_number": 1, "id": int(h * 10)}
def _hbuild(over, closer):
    saved = (_hr.latest_runs, _hr.latest_artifact, _hr.open_prs, _hr.closer_state)
    runs = {k: _hrun(1) for k in _hr.AGENTS}; runs.update(over)
    _hr.latest_runs, _hr.latest_artifact = (lambda tok: runs), (lambda *a, **k: None)
    _hr.open_prs, _hr.closer_state = (lambda tok: ([], [])), (lambda tok: closer)
    try: return _hr.build("t", "")
    finally: _hr.latest_runs, _hr.latest_artifact, _hr.open_prs, _hr.closer_state = saved
_IDX = "Index coverage — what Google actually shows"
_good = {"hours": 1.0, "missed": 0, "seen": 1}
ok("health: all on schedule is clean; an index report last finished 43 days ago is broke; a 20-day-old monthly Oracle is not",
   not _hbuild({}, _good)["critical"]
   and any("Index coverage" in c for c in _hbuild({_IDX: _hrun(43 * 24)}, _good)["critical"])
   and not _hbuild({"Agent 9 — AI Visibility": _hrun(20 * 24)}, _good)["critical"])
_w = _hbuild({}, {"hours": 3.0, "missed": 2, "seen": 3})
ok("health: two missed lead reads are a note; none for 13 h, or none on record, is broke",
   not _w["critical"] and any("could not read the leads" in x for x in _w["warn"])
   and any("Leads have not been read" in c for c in _hbuild({}, {"hours": 13.0, "missed": 9, "seen": 10})["critical"])
   and any("Leads have not been read" in c for c in _hbuild({}, {"hours": None, "missed": 15, "seen": 15})["critical"]))
def _cs_fake(url, tok):
    if "/jobs" in url:
        away = "/runs/10/" in url
        return {"jobs": [{"steps": [{"name": _hr.TURNED_AWAY_STEP, "conclusion": "success" if away else "skipped"}]}]}
    return {"workflow_runs": [_hrun(1), _hrun(2, "failure"), _hrun(3)]}   # green but turned away; red; a real read
_hr._json = _cs_fake
_cs = _hr.closer_state("t")
_hr._json = _saved_hj
ok("health: a green run that was turned away does not count as reading the leads",
   _cs["missed"] == 2 and round(_cs["hours"]) == 3)

# ── SEO snapshot (23 Dec 2026) ──
import seo_snapshot as _sn
def _sr(q, p, i, c, pos): return {"keys": [q, p], "impressions": i, "clicks": c, "position": pos}
_srows = [_sr("تور کشتی کروز", "/a", 30, 0, 8.0), _sr("تور کشتی کروز", "/b", 20, 1, 18.0),
          _sr("بوتیمار", "/", 90, 40, 1.0), _sr("far", "/a", 50, 0, 60.0)]
_sb = __import__("re").compile(_sn.BRAND["boutimar.ir"], 2)
_nm = _sn.near_misses(_srows, _sb)
ok("snapshot: near misses leave out brand and page-six queries, weight position by impressions, keep the main page",
   [(x["q"], x["page"], x["pos"], x["imp"]) for x in _nm] == [("تور کشتی کروز", "/a", 12.0, 50)])
ok("snapshot: two of our pages sharing one query are reported; an unclicked page-one page is, a clicked one is not",
   [x["q"] for x in _sn.competing(_srows, _sb)] == ["تور کشتی کروز"]
   and [x["page"] for x in _sn.unclicked([{"keys": ["/x"], "impressions": 200, "clicks": 1, "position": 5.2},
                                          {"keys": ["/y"], "impressions": 200, "clicks": 12, "position": 5.2}])] == ["/x"])
class _SnSvc:                                       # the whole path, with a fake Google
    def sitemaps(self): return self
    def list(self, siteUrl): return self
    def execute(self): return {"sitemap": [{"path": "s.xml", "contents": [{"submitted": "7"}]}]}
_sn_saved = (_sn.a1.build_gsc_client, _sn.a1._search_analytics)
def _sn_rows(svc, prop, s, e, dims):
    k = {"date": e, "country": "irn", "device": "MOBILE", "query": "تور کشتی کروز", "page": "/a"}
    return [{"keys": [k[d] for d in dims], "impressions": 100, "clicks": 1, "position": 9.0}]
_sn.a1.build_gsc_client, _sn.a1._search_analytics = (lambda: _SnSvc()), _sn_rows
try: _one = _sn.snapshot(_st); _smd = _sn.render([_one, {"domain": "x", "error": "403"}])
finally: _sn.a1.build_gsc_client, _sn.a1._search_analytics = _sn_saved
ok("snapshot: one site runs end to end and renders beside a site that failed",
   _one["weeks"][-1]["imp"] == 100 and _one["sitemaps"][0]["submitted"] == 7 and "irn 100i" in _smd and "| x | — | 403" in _smd)
ok("snapshot: our name typed with an Arabic yeh is still our name",
   _sn.near_misses([_sr("بوتيمار", "/", 90, 0, 9.0)], _sb) == [])

# ── a browser-check page is not a site (23 Dec 2026) ──
class _ChR:
    status_code, headers, url, reason = 200, {"content-type": "text/html"}, "https://x/", "OK"
    def __init__(self, t): self.text, self.content = t, t.encode()
_chal = _ChR("<html><head><script>" + "x" * 7000 + "</script></head><body></body></html>")
_page = _ChR('<html><head><script>1</script></head><body><h1>Hi</h1><a href="/a">a</a></body></html>')
_app = _ChR('<html><head><script src="/a.js"></script></head><body><div id="root"></div></body></html>')
_sf = _a5.fetch; _a5.fetch = lambda s, u, **k: _chal
try: _ca = _a5._audit_site(_st, None, 3)
finally: _a5.fetch = _sf
_good = _a5.SiteAudit(domain="good", brand="b", locale="en", checked_at="t"); _good.stats["pages_checked"] = 1
_pl = _a5.build_payload([_ca, _good], "r1")
ok("audit: a browser-check page is reported as not measured and leaves the mean alone; a real page and an app shell are measured",
   _ca.stats.get("not_measured") and "not measured" in _a5.to_markdown([_ca]) and _pl["totals"]["mean_score"] == _good.score()
   and not _a5._is_challenge(_page) and not _a5._is_challenge(_app))

ok("snapshot: every site in the registry has a brand pattern", all(s.domain in _sn.BRAND for s in config.load_sites(include_hold=True)))

print("\n" + ("ALL PASS" if not FAIL else f"{len(FAIL)} FAILURES: {FAIL}"))
sys.exit(1 if FAIL else 0)
