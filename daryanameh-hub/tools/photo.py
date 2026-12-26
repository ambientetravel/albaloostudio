#!/usr/bin/env python3
"""Fetch the photographs named in photos.json from Wikimedia Commons, with their credit.

    COMMONS_CONTACT="you@example.com" python3 tools/photo.py     # then: python3 build.py

Wikimedia refuses automated downloads that do not say who to write to (https://w.wiki/4wJS), so
COMMONS_CONTACT is required: an e-mail address or a web page. It goes to Wikimedia and nowhere else.

To add one, write an entry in photos.json with `title` (the Commons file name), `alt`, and if
useful `caption` and `pos`. This fills in the photographer, licence, page and size from Commons and
saves two sizes in static/img/ph/. The photographer and licence always come from the file's own
page, never from memory. Commons limits fast callers, so files are fetched one at a time.
"""
import html, io, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent.parent; OUT = HERE/"static/img/ph"; SRC = HERE/"photos.json"
CONTACT = os.environ.get("COMMONS_CONTACT", "").strip()
OPEN = re.compile(r"^(CC0|CC BY(-SA)? \d|Public domain|No restrictions)", re.I)  # nothing else is used

def get(u: str) -> bytes:
    for k in range(60):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": f"commons-photo-fetch/1.0 ({CONTACT})"}), timeout=60).read()
        except Exception as e:
            if k == 59 or getattr(e, 'code', 0) == 404: raise
            ra = (getattr(e, "headers", None) or {}).get("Retry-After"); time.sleep(max(int(ra) if ra and ra.isdigit() else 0, min(60, 15 + 10*k)))

def main():
    if not CONTACT: sys.exit("Set COMMONS_CONTACT first: Wikimedia asks for an address it can write to.")
    d = json.loads(SRC.read_text(encoding="utf-8")); OUT.mkdir(parents=True, exist_ok=True)
    save = lambda: SRC.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    todo = [k for k, p in d.items() if not k.startswith("_") and not (p.get("license") and (OUT/f"{p['file']}-800.webp").exists())]
    same = [k for k in todo if d[k].get("same")]; todo = [k for k in todo if k not in same]
    for n in range(0, len(todo), 20):
        batch = todo[n:n+20]
        q = dict(action="query", format="json", titles="|".join("File:" + d[k]["title"] for k in batch), prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1920, iiextmetadatafilter="Artist|LicenseShortName|LicenseUrl")
        r = json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q)))["query"]
        by = {p["title"]: p for p in r["pages"].values()}; norm = {x["from"]: x["to"] for x in r.get("normalized", [])}
        for k in batch:
            p, t = d[k], "File:" + d[k]["title"]; page = by.get(norm.get(t, t), {})
            if "imageinfo" not in page: print("NOT FOUND", k, t); continue
            i = page["imageinfo"][0]; m = i["extmetadata"]; g = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", str(m.get(x, {}).get("value", ""))))).strip()
            if not OPEN.match(g("LicenseShortName")): print("LICENCE NOT OPEN, skipped:", k, g("LicenseShortName")); continue
            p.setdefault("artist", g("Artist")); p.update(license=g("LicenseShortName"), license_url=g("LicenseUrl"), page=i["descriptionurl"]); p.setdefault("file", k.replace("/", "-"))
            im = Image.open(io.BytesIO(get(i.get("thumburl") or i["url"]))).convert("RGB")
            if p.get("crop"): w, h = im.size; a, b, c, e = p["crop"]; im = im.crop((int(a*w), int(b*h), int(c*w), int(e*h)))
            for w, name, cap in ((1600, p["file"], 230), (800, p["file"] + "-800", 80)):
                x = im.copy(); x.thumbnail((w, w)); ql = 80
                while True:
                    b = io.BytesIO(); x.save(b, "WEBP", quality=ql, method=6)
                    if len(b.getvalue()) < cap*1024 or ql <= 44: break
                    ql -= 6
                (OUT/f"{name}.webp").write_bytes(b.getvalue())
                if w == 1600: p["w"], p["h"] = x.size
            save(); print(k, p["w"], p["h"], p["license"], "|", p["artist"], flush=True); time.sleep(6)
    for k in same:  # the same photograph on a second page: one file, one credit
        s = d[d[k]["same"]]; d[k].update({x: s[x] for x in ("file", "artist", "license", "license_url", "page", "w", "h") if x in s})
    save()
if __name__ == "__main__": main()
