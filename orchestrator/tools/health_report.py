#!/usr/bin/env python3
"""
Orchestration health — what broke, what needs a human, and the numbers.

Every agent already writes a step summary and an artifact. Nobody reads step
summaries. On 6 Sep the writer failed, the broadcaster was skipped, a brief hit
a 1.7M-token prompt, the Gemini fallback turned out to be on the free tier, and
three article PRs sat unmerged — and none of it reached Alireza for six days
because every one of those facts lived inside a green-or-red run he had to open.

This reads the same artifacts the agents produce and turns them into one report
that LEADS with the failures, then the things only he can do, then the numbers.
It exits non-zero on anything critical so the `health` workflow goes red — which
is the one signal GitHub emails him about without any new infrastructure.

    python3 tools/health_report.py            # prints markdown, writes reports/
    python3 tools/health_report.py --json     # machine form too

Reads the GitHub API with GITHUB_TOKEN (same-repo runs + artifacts) and, when
BRIDGE_GH_TOKEN is present, the open PRs on the property repos.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = "ambientetravel/albaloostudio"
API = "https://api.github.com"
# Repos whose open PRs are the pipeline's *output waiting on a human*.
PR_REPOS = ["ambientetravel/boutimar", "ambientetravel/exploreorient",
            "ambientetravel/boutimarfarsi", "ambientetravel/cruise24-ir"]
# Workflow display names → the short label used in the report.
AGENTS = {
    "Agent 1 — SEO Scout": "Scout",
    "Agent 2 — Writer": "Writer",
    "Agent 3 — Broadcaster": "Broadcaster",
    "Agent 4 — Sales Closer": "Closer",
    "Agent 5+6 — Site audit & strategy": "Auditor+Analyst",
    "Agent 7 — Keyword & Geo Scout": "Cartographer",
    "Agent 8 — Competitor Scout": "Watcher",
    "Agent 9 — AI Visibility": "Oracle",
    "Merge watch — which drafts went live": "Merge-watch",
    "PR gate — compliance review across the bridge": "PR gate",
    "Portfolio dashboard": "Dashboard",
    "Index coverage — what Google actually shows": "Index coverage",
}
# The ones whose failure means the week produced nothing.
CORE = {"Agent 1 — SEO Scout", "Agent 2 — Writer", "Agent 3 — Broadcaster"}
STALE_DAYS = 9          # a weekly agent older than this has missed a cycle
# Days without a finished run before a job counts as broken; STALE_DAYS otherwise.
STALE_BY_LABEL = {"Oracle": 35, "Closer": 1, "Merge-watch": 2, "PR gate": 2}
CLOSER = "Agent 4 — Sales Closer"
PR_GATE = "PR gate — compliance review across the bridge"   # judged in section 6
TURNED_AWAY_STEP = "Lead source turned this run away"   # agent4-sales-closer.yml
LEADS_SILENT_HOURS = 12  # leads unread for longer than this is a broken lead desk
REVIEW_APP = "https://albaloo-ops-core.base44.app"
PR_NUDGE_DAYS = 3       # an article PR older than this is waiting on him


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _age_days(iso: str) -> float:
    # GitHub created_at is reliably ISO, but a missing or malformed value must not
    # crash the health report — it is the alert, and a dead alert is worse than a
    # wrong age. Unparseable reads as age 0 (not stale, no false nudge), matching
    # _ledger._parse's guard on the same construct.
    if not iso:
        return 0.0
    try:
        return (_now() - datetime.fromisoformat(str(iso).replace("Z", "+00:00"))).total_seconds() / 86400
    except (ValueError, TypeError):
        return 0.0


def _curl(url: str, token: str, *, binary: bool = False) -> tuple[int, bytes]:
    args = ["curl", "-sSL", "--max-time", "60",
            "-H", "Accept: application/vnd.github+json",
            "-H", f"Authorization: Bearer {token}",
            "-H", "User-Agent: albaloo-health",
            "-w", "\n%{http_code}", url]
    r = subprocess.run(args, capture_output=True, timeout=90)
    out = r.stdout
    nl = out.rfind(b"\n")
    body, code = out[:nl], out[nl + 1:].strip() or b"0"
    return int(code), body


def _json(url: str, token: str):
    code, body = _curl(url, token)
    if code >= 400:
        raise RuntimeError(f"GitHub {code} for {url.replace(API, '')}: {body[:100]!r}")
    return json.loads(body.decode("utf-8"))


def latest_runs(token: str, per_workflow: int = 10) -> dict[str, dict]:
    """Newest counting run per workflow display name, asked of each workflow's
    OWN run list. Paging the repo-wide list stopped working twice: one page of
    100 (10 Oct) and then 8 pages of 100 (31 Oct — ops-sync, review-sync, the
    Closer, the heartbeat and the PR gate had pushed the 25 Oct Sunday cycle to
    run ~957, so Scout, Writer and Broadcaster read "never ran" while the 26 Oct
    Monday agents, 100 runs younger, were found). A per-workflow request is
    exact whatever the run rate: 11 calls, 10 runs each."""
    wanted = set(AGENTS)
    ids: dict[str, int] = {}
    for page in range(1, 4):
        d = _json(f"{API}/repos/{REPO}/actions/workflows?per_page=100&page={page}", token)
        batch = d.get("workflows", [])
        ids.update({w["name"]: w["id"] for w in batch if w.get("name") in wanted})
        if len(batch) < 100 or wanted <= set(ids):
            break
    out: dict[str, dict] = {}
    for name, wid in ids.items():
        d = _json(f"{API}/repos/{REPO}/actions/workflows/{wid}/runs?per_page={per_workflow}", token)
        for r in d.get("workflow_runs", []):  # newest-first
            if _counts(r):
                out[name] = r
                break
    return out


def closer_state(token: str, limit: int = 15) -> dict:
    """How recently Agent 4 really READ the lead source, and how many of the newest
    runs did not. A run the site's host turned away ends green, so the conclusion
    alone cannot answer this; the workflow marks it with TURNED_AWAY_STEP."""
    d = _json(f"{API}/repos/{REPO}/actions/workflows/agent4-sales-closer.yml/runs"
              f"?status=completed&per_page={limit}", token)
    missed = seen = 0
    for r in d.get("workflow_runs", []):
        if r.get("conclusion") in ("skipped", "cancelled"):
            continue
        seen += 1
        ok = r.get("conclusion") == "success"
        if ok:
            jobs = _json(f"{API}/repos/{REPO}/actions/runs/{r['id']}/jobs", token).get("jobs", [])
            ok = not any(s.get("name") == TURNED_AWAY_STEP and s.get("conclusion") == "success"
                         for j in jobs for s in j.get("steps") or [])
        if ok:
            return {"hours": _age_days(r["created_at"]) * 24, "missed": missed, "seen": seen}
        missed += 1
    return {"hours": None, "missed": missed, "seen": seen}


def _counts(r: dict) -> bool:
    """Is this run a real cycle result? Not a test dry run (titled "(dry run)"),
    not the writer/broadcaster correctly skipping one, not the Sunday fallback
    cancelling itself after cron-job.org already ran. 6 Oct: a one-site dry run
    plus the writer's correct skip read as "3 broke" and emailed. A genuinely
    skipped writer still surfaces: the run upstream of it shows as failed."""
    if "dry run" in str(r.get("display_title") or "").lower():
        return False
    return r.get("conclusion") not in ("skipped", "cancelled")


def latest_artifact(token: str, name: str, index: int = 0) -> dict | None:
    d = _json(f"{API}/repos/{REPO}/actions/artifacts?name={name}&per_page=10", token)
    arts = [a for a in d.get("artifacts", []) if not a.get("expired")]
    return arts[index] if len(arts) > index else None


def artifact_file(token: str, art: dict, suffix: str) -> dict | None:
    """The first file in the artifact zip whose path ends with `suffix`, parsed."""
    code, body = _curl(art["archive_download_url"], token, binary=True)
    if code >= 400:
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(body))
    except zipfile.BadZipFile:
        return None
    for n in z.namelist():
        if n.endswith(suffix):
            try:
                return json.loads(z.read(n).decode("utf-8"))
            except ValueError:
                return None
    return None


def open_prs(token: str) -> tuple[list[dict], list[str]]:
    prs, unreadable = [], []
    for repo in PR_REPOS:
        try:
            for p in _json(f"{API}/repos/{repo}/pulls?state=open&per_page=30", token):
                prs.append({"repo": repo, "number": p["number"], "title": p["title"],
                            "age": _age_days(p["created_at"]), "url": p["html_url"]})
        except RuntimeError as exc:
            unreadable.append(f"{repo} ({str(exc)[:40]})")
    return prs, unreadable


def build(token: str, bridge_token: str) -> dict:
    critical, needs_you, warn, fine = [], [], [], []
    numbers: dict[str, object] = {}

    # ── 1. runs: what each agent last did ─────────────────────────────
    runs = latest_runs(token)
    agents = []
    for wf, label in AGENTS.items():
        r = runs.get(wf)
        if not r:
            agents.append({"agent": label, "result": "never ran", "age_days": None, "url": ""})
            if wf in CORE:
                # 31 Oct: Scout, Writer and Broadcaster all read "never ran" under a
                # headline of "0 broke — every core agent's last run succeeded".
                # A core agent with no counting run is the loudest thing on the page.
                critical.append(f"**{label} has no successful run on record** — the weekly cycle "
                                f"is not proven to have happened. Check the workflow's run list.")
            else:
                critical.append(f"**{label}** has not finished any of its newest runs — they were "
                                f"all cancelled or skipped, or it never started")
            continue
        age = _age_days(r["created_at"])
        row = {"agent": label, "result": r["conclusion"] or r["status"],
               "age_days": round(age, 1), "url": r["html_url"], "run": r["run_number"]}
        agents.append(row)
        if wf in CORE:
            if r["conclusion"] == "failure":
                critical.append(f"**{label}** last run **failed** (#{r['run_number']}, "
                                f"{age:.1f}d ago) — {r['html_url']}")
            elif r["conclusion"] == "skipped":
                critical.append(f"**{label}** was **skipped** last cycle (#{r['run_number']}) "
                                f"— its upstream failed, so nothing downstream ran")
            elif age > STALE_DAYS:
                warn.append(f"{label} has not run for {age:.0f} days (weekly cadence expected)")
        else:
            # Until 23 Dec 2026 only the three CORE agents could be "broke": the index
            # report was killed at its time limit for six weeks under "0 broke".
            limit = STALE_BY_LABEL.get(label, STALE_DAYS)
            if age > limit:
                critical.append(f"**{label}** has not finished a run for {age:.0f} days "
                                f"(limit {limit}) — newer runs were cancelled or never started")
            elif r["conclusion"] == "failure" and wf not in (CLOSER, PR_GATE):
                warn.append(f"{label}: last run failed — {r['html_url']}")

    # ── 1b. is anyone reading the leads? ──────────────────────────────
    if CLOSER in runs:
        try:
            c = closer_state(token)
        except RuntimeError as exc:
            warn.append(f"Could not check when leads were last read ({str(exc)[:80]})")
        else:
            if c["seen"] and (c["hours"] is None or c["hours"] > LEADS_SILENT_HOURS):
                when = "in any recent run" if c["hours"] is None else f"for {c['hours']:.0f} hours"
                critical.append(f"**Leads have not been read {when}** — {c['missed']} run(s) in a row "
                                f"failed, got no answer or were turned away by the site's host. The leads are still "
                                f"stored on the site.")
            elif c["missed"]:
                warn.append(f"Closer: the newest {c['missed']} run(s) could not read the leads; the last "
                            f"good read was {c['hours']:.0f} h ago. Unread leads wait on the site.")

    # ── 2. scout: briefs, dead letters, degraded ──────────────────────
    scout = None
    for i in range(10):                       # newest REAL scout, not a dry run
        art = latest_artifact(token, "seo-scout-run", i)
        if not art:
            break
        m = artifact_file(token, art, "manifest.json")
        if m and not m.get("dry_run"):
            scout = m
            break
    if scout:
        doms = scout.get("domains", [])
        briefs = sum(d.get("briefs_emitted") or 0 for d in doms)
        cands = sum(d.get("candidates") or 0 for d in doms)
        dlq = sum(d.get("dlq") or 0 for d in doms)
        degraded = sum(d.get("degraded_briefs") or 0 for d in doms)
        skipped = sum(d.get("skipped_recent") or 0 for d in doms)
        numbers.update(briefs=briefs, candidates=cands, dlq=dlq, degraded=degraded,
                       ledger_skipped=skipped, sites_scanned=len(doms),
                       scout_run=scout.get("run_id"))
        if dlq:
            warn.append(f"{dlq} brief(s) dead-lettered by the compliance gate (gate working; "
                        f"review the DLQ for anything worth a human rewrite)")
        if degraded:
            bad = [d["domain"] for d in doms if d.get("degraded_briefs")]
            reason = next((d.get("degraded_reason") for d in doms if d.get("degraded_reason")), "")
            warn.append(f"{degraded} brief(s) built **without the model** on {', '.join(bad)} "
                        f"— not worth publishing; the writer skips them. Cause: {reason[:90]}")
        if briefs == 0 and cands:
            critical.append(f"Scout found {cands} candidates but emitted **0 briefs**")

    # ── 3. writer: articles, PRs, failures, cost ───────────────────────
    writer = prev_writer = None
    art = latest_artifact(token, "agent2-written")
    if art:
        writer = artifact_file(token, art, "manifest.json")
    art2 = latest_artifact(token, "agent2-written", 1)
    if art2:
        prev_writer = artifact_file(token, art2, "manifest.json")
    if writer:
        drafted, failed = writer.get("drafted", 0), writer.get("failed", 0)
        cost = (writer.get("usage") or {}).get("estimated_cost_usd")
        prev_cost = ((prev_writer or {}).get("usage") or {}).get("estimated_cost_usd")
        numbers.update(articles=drafted, writer_failed=failed,
                       deferred=writer.get("deferred_by_limit", 0),
                       briefs_seen=writer.get("briefs_seen", 0),
                       cost_usd=cost, prev_cost_usd=prev_cost,
                       prev_articles=(prev_writer or {}).get("drafted"))
        if drafted == 0 and writer.get("briefs_seen"):
            critical.append(f"Writer saw {writer['briefs_seen']} briefs and drafted **0 articles**")
        for o in writer.get("outcomes", []):
            err = str(o.get("error") or "")
            if o.get("status") == "failed":
                what = f"**{o.get('domain')}** '{o.get('keyword')}'"
                if "prompt is too long" in err:
                    critical.append(f"{what} failed: the writer built a prompt too large for "
                                    f"the model ({err[err.find('too long'):][:60]}…) — a feed "
                                    f"was injected unbounded")
                else:
                    warn.append(f"{what} failed: {err[:120]}")
            if "free_tier" in err or "FreeTier" in err:
                needs_you.append("**Gemini is on the FREE tier** — the fallback hit "
                                 "`free_tier_input_token_count` 429. Billing is not active on "
                                 "the key the pipeline uses, so the 'funded fallback' is not funded.")
            if "credit balance" in err.lower():
                needs_you.append("**Anthropic balance exhausted** — top up or lower the cap.")
        if writer.get("deferred_by_limit"):
            warn.append(f"{writer['deferred_by_limit']} brief(s) deferred by the per-run cap "
                        f"— these are lost to the 45-day ledger cooldown, not queued")

    # ── 4. broadcaster ────────────────────────────────────────────────
    # The newest REAL broadcast: a no-model test run (no_llm, no images, nothing
    # recorded) is not a cycle. 19 Oct: one made the report say "11 of 11 posts
    # without media" for a week.
    bc = None
    for i in range(5):
        art = latest_artifact(token, "agent3-broadcast", i)
        if not art:
            break
        m = artifact_file(token, art, "manifest.json")
        if m and not m.get("no_llm"):
            bc = m
            break
    if bc:
        numbers.update(posts=bc.get("posts_total"), posts_held=bc.get("posts_held"),
                       posts_no_media=bc.get("posts_blocked_media"),
                       campaigns=bc.get("composed"))
        if bc.get("posts_blocked_media"):
            # Not a "needs you": nothing here is the owner's to do. Since 7 Oct the
            # writer attaches the article photo + credit to each event; these are
            # Instagram posts for articles drafted before that, and stay text-less.
            warn.append(f"{bc['posts_blocked_media']} Instagram post(s) without an image — from "
                        f"articles drafted before photos were attached to social posts (7 Oct); "
                        f"new articles carry their photo and credit")
        if bc.get("posts_held"):
            fine.append(f"{bc['posts_held']} social post(s) composed and held at the autopost "
                        f"gate (switched off, as designed)")

    # ── 5. output waiting on a human: open PRs ────────────────────────
    prs, unreadable = open_prs(bridge_token or token)
    stale = [p for p in prs if p["age"] >= PR_NUDGE_DAYS]
    numbers.update(open_prs=len(prs))
    if stale:
        by_repo: dict[str, int] = {}
        for p in stale:
            name = p["repo"].split("/")[1]
            by_repo[name] = by_repo.get(name, 0) + 1
        # One tap, not 58 GitHub links: the review app shows each draft in full.
        needs_you.append(f"**{len(stale)} article PR(s) waiting on your review** "
                         f"(oldest {max(p['age'] for p in stale):.0f} days) — "
                         + ", ".join(f"{k} {v}" for k, v in sorted(by_repo.items(), key=lambda x: -x[1]))
                         + f". [Read and decide in the review app]({REVIEW_APP})")
    if unreadable:
        warn.append("Open PRs unreadable on: " + ", ".join(unreadable) +
                    " — BRIDGE_GH_TOKEN lacks these repos")

    # ── 6. the gate's own honesty ─────────────────────────────────────
    # An expired or revoked token answers 401 on every call, which looks the same as
    # missing repo scope from the PR list alone. Ask GitHub who the token is, once,
    # so the report names the real fix (5 Dec 2026: the PAT expired, the report said
    # "fix repository access").
    token_dead = False
    if bridge_token:
        code, _ = _curl(f"{API}/user", bridge_token)
        token_dead = code == 401
    if token_dead:
        critical.append("**BRIDGE_GH_TOKEN expired or was revoked** (GitHub 401) — the PR gate "
                        "can't read any repo. Regenerate the fine-grained token at "
                        "github.com/settings/personal-access-tokens, then update the "
                        "BRIDGE_GH_TOKEN secret in ambientetravel/albaloostudio.")
    g = runs.get("PR gate — compliance review across the bridge")
    if g and g["conclusion"] == "failure" and not token_dead:
        critical.append("**PR gate could not read any repo** — no PR was reviewed. "
                        "Fix BRIDGE_GH_TOKEN's repository access.")

    # ── 7. AI recall (monthly) ────────────────────────────────────────
    art = latest_artifact(token, "ai-visibility")
    aiv = artifact_file(token, art, ".json") if art else None
    if isinstance(aiv, dict) and aiv.get("properties"):
        props = aiv["properties"]
        props = list(props.values()) if isinstance(props, dict) else props
        named = sum(1 for p in props if isinstance(p, dict) and p.get("mentioned_any"))
        models = sum(1 for r in aiv.get("runs", []) if r.get("status") == "ok")
        numbers.update(ai_recall=f"{named}/{len(props)} properties named"
                       + (f" by ≥1 of {models} models" if models else ""))

    return {"generated": _now().isoformat(timespec="minutes"), "critical": critical,
            "needs_you": needs_you, "warn": warn, "fine": fine, "numbers": numbers,
            "agents": agents}


def render(rep: dict) -> str:
    n = rep["numbers"]
    L = [f"# Orchestration health — {rep['generated'][:16]} UTC", ""]
    L.append(f"**{len(rep['critical'])} broke · {len(rep['needs_you'])} need you · "
             f"{len(rep['warn'])} to watch.**")
    L.append("")
    if rep["critical"]:
        L += ["## 🔴 Broke", ""] + [f"- {x}" for x in rep["critical"]] + [""]
    else:
        L += ["## 🔴 Broke", "", "- Nothing. Every agent finished on schedule and leads are being read.", ""]
    if rep["needs_you"]:
        L += ["## 🟡 Needs you — only you can do these", ""] + [f"- {x}" for x in rep["needs_you"]] + [""]
    if rep["warn"]:
        L += ["## 👀 To watch", ""] + [f"- {x}" for x in rep["warn"]] + [""]

    def d(key, fmt="{}"):
        v = n.get(key)
        return "—" if v is None else fmt.format(v)
    L += ["## Numbers — last cycle", "",
          "| Metric | This cycle | Previous |", "|---|---:|---:|",
          f"| Sites scanned | {d('sites_scanned')} | |",
          f"| Gap candidates → briefs | {d('candidates')} → **{d('briefs')}** | |",
          f"| Skipped by ledger (already briefed) | {d('ledger_skipped')} | |",
          f"| Dead-lettered / degraded | {d('dlq')} / {d('degraded')} | |",
          f"| Articles drafted (as PRs) | **{d('articles')}** | {d('prev_articles')} |",
          f"| Briefs deferred by cap | {d('deferred')} | |",
          f"| Model spend | {d('cost_usd', '${:.3f}')} | {d('prev_cost_usd', '${:.3f}')} |",
          f"| Social: campaigns / posts held / no-media | {d('campaigns')} / {d('posts_held')} / {d('posts_no_media')} | |",
          f"| Article PRs open | {d('open_prs')} | |",
          f"| AI recall (Oracle, monthly) | {d('ai_recall')} | |", ""]
    L += ["## Agents", "", "| Agent | Last result | Age | |", "|---|---|---:|---|"]
    for a in rep["agents"]:
        mark = {"success": "✓", "failure": "✗", "skipped": "⏭"}.get(a["result"], "·")
        age = "—" if a["age_days"] is None else f"{a['age_days']}d"
        link = f"[run]({a['url']})" if a.get("url") else ""
        L.append(f"| {a['agent']} | {mark} {a['result']} | {age} | {link} |")
    L.append("")
    if rep["fine"]:
        L += ["## ✓ Fine", ""] + [f"- {x}" for x in rep["fine"]] + [""]
    L.append("_Generated by `tools/health_report.py` from the agents' own artifacts. "
             "Architecture credit: Albaloo Studio._")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="reports")
    a = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN", "")
    bridge = os.environ.get("BRIDGE_GH_TOKEN", "")
    if not token:
        print("GITHUB_TOKEN is required", file=sys.stderr)
        return 4
    rep = build(token, bridge)
    md = render(rep)
    print(md)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "health-latest.md").write_text(md, encoding="utf-8")
    (out / f"health-{rep['generated'][:10]}.md").write_text(md, encoding="utf-8")
    if a.json:
        (out / "health-latest.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    # 2 = something broke (the workflow goes red → GitHub emails). 1 = needs a
    # human but nothing is broken (yellow, no alarm). 0 = clean.
    if rep["critical"]:
        return 2
    return 1 if rep["needs_you"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
