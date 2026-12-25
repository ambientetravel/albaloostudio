#!/usr/bin/env python3
"""Assert the page set is consistent: unique titles/descriptions/canonicals, one h1, valid JSON-LD,
every root-absolute link or asset resolves to a PUBLISH file, no banned words."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import importlib.util
spec = importlib.util.spec_from_file_location("stage", ROOT / "scripts" / "stage-site.py"); stage = importlib.util.module_from_spec(spec); spec.loader.exec_module(stage)
PUB = set(stage.PUBLISH)
pages = [p for p in stage.SOURCES if p.endswith(".html") and p != "404.html"]
BAN = [r"boutimar", r"cruise24\.ir", r"Kaveh|Roya|Bijan|Hooman|Darius|Nasrin|Oracle", r"Arabian Gulf", r"formsubmit", r"(?i)jahan\s?go"]
bad = []; seen = {"title": {}, "desc": {}, "canon": {}}
for pg in pages:
    h = (ROOT / pg).read_text(encoding="utf-8")
    t = re.search(r"<title>(.*?)</title>", h, re.S).group(1)
    d = re.search(r'<meta name="description" content="(.*?)">', h, re.S).group(1)
    c = re.search(r'<link rel="canonical" href="(.*?)">', h).group(1)
    for k, v in (("title", t), ("desc", d), ("canon", c)):
        if v in seen[k]: bad.append(f"{pg}: duplicate {k} with {seen[k][v]}")
        seen[k][v] = pg
    exp = "https://albaloostudio.com/" + ("" if pg == "index.html" else pg[:-len("index.html")])
    if c != exp: bad.append(f"{pg}: canonical {c} != {exp}")
    lv = [int(x) for x in re.findall(r"<h([1-6])[ >]", h)]
    for a, b in zip(lv, lv[1:]):
        if b > a + 1: bad.append(f"{pg}: heading jumps h{a} to h{b}")
    og = re.search(r'og:image" content="https://albaloostudio.com/(.*?)"', h).group(1)
    if og not in PUB: bad.append(f"{pg}: share image {og} not in PUBLISH")
    n = len(re.findall(r"<h1[ >]", h))
    if n != 1: bad.append(f"{pg}: {n} h1")
    if not 25 <= len(t) <= 75: bad.append(f"{pg}: title length {len(t)}")
    if not 80 <= len(d) <= 200: bad.append(f"{pg}: description length {len(d)}")
    for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try: json.loads(blk)
        except Exception as e: bad.append(f"{pg}: bad JSON-LD {e}")
    for ref in re.findall(r'(?:href|src|poster|data-lazy|data-src|action)="(/[^"]*)"', h):
        r = ref.split("?")[0].split("#")[0].lstrip("/")
        if r == "" or r.endswith("/"): r += "index.html"
        if r not in PUB: bad.append(f"{pg}: {ref} not in PUBLISH")
    for ref in re.findall(r'(?:href|src|poster|data-lazy)="((?!https?:|mailto:|tel:|#|/)[^"]+)"', h):
        bad.append(f"{pg}: relative reference {ref}")
    for b in BAN:
        if re.search(b, h): bad.append(f"{pg}: banned pattern {b}")
    if pg != "index.html" and 'name="robots"' in h and "noindex" in h: bad.append(f"{pg}: noindex")
home=(ROOT/"index.html").read_text(encoding="utf-8")
for slug in ["about","products","services","travel","orchestration","sound","motion","games","education"]:
    if f'href="/{slug}/"' not in home: bad.append(f"home does not link to /{slug}/")
for pg in pages:
    if re.search(r"Six live|VideoGame|SoftwareApplication", (ROOT/pg).read_text(encoding="utf-8")): bad.append(f"{pg}: stale claim or risky schema type")
print(f"{len(pages)} pages checked")
for b in bad: print("  -", b)
sys.exit(1 if bad else 0)
