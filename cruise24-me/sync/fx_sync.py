#!/usr/bin/env python3
"""
fx_sync.py — the euro's rate in US dollars and the pegged currencies of the Persian Gulf states.

Architecture credit: Albaloo Studio — albaloostudio.com

One request a day to the European Central Bank's public reference-rate file. AED, SAR, QAR, BHD
and OMR are pegged to the dollar by their central banks, so they follow from it. Kuwait's dinar
floats against an unpublished basket, so it is left out rather than guessed. The site only ever
shows these as "about", next to the euro fare; assets/site.js hides them when the date is old.

A failed or odd answer keeps yesterday's file: this never stops the nightly run.
"""
from __future__ import annotations
import json
import re
import sys
import urllib.request
from pathlib import Path

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
OUT = Path(__file__).resolve().parent.parent / "data" / "fx.json"
PEG = {"AED": 3.6725, "SAR": 3.75, "QAR": 3.64, "BHD": 0.376, "OMR": 0.3845}   # per US dollar


def parse(xml: str) -> dict:
    day = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})['\"]", xml)
    usd = re.search(r"currency=['\"]USD['\"]\s+rate=['\"]([\d.]+)['\"]", xml)
    if not day or not usd:
        raise ValueError("no date or no US dollar rate in the ECB file")
    rate = float(usd.group(1))
    if not 0.7 < rate < 1.7:
        raise ValueError(f"US dollar rate {rate} is out of range")
    rates = {"USD": rate, **{k: float(f"{rate * v:.5g}") for k, v in PEG.items()}}
    return {"date": day.group(1), "source": "European Central Bank euro reference rate for the US dollar; Gulf currencies through their official dollar pegs", "rates": rates}


def main() -> int:
    if "--selftest" in sys.argv:
        got = parse("<Cube time='2026-12-24'><Cube currency='USD' rate='1.0695'/></Cube>")
        assert got["rates"]["AED"] == 3.9277 and got["rates"]["BHD"] == 0.40213, got
        print("fx selftest OK")
        return 0
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
            fx = parse(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001 — whatever went wrong, yesterday's rates stay
        print(f"::warning title=Exchange rates::Not refreshed ({e}); the last file stays.")
        return 0
    OUT.write_text(json.dumps(fx, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"rates of {fx['date']}: {fx['rates']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
