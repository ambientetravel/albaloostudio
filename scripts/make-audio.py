#!/usr/bin/env python3
"""Cut 50 s web previews from the studio's own masters in ~/Downloads (masters are never published).
Picks the loudest sustained window between 15% and 75% of each track, fades both ends, normalises, strips tags."""
import subprocess, json, re, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
D = Path.home() / "Downloads"; OUT = Path(__file__).resolve().parent.parent / "assets/audio"; L = 50
T = {
 "aram-01-exile-of-barbat": "Aram  one. The Exile of Barbat V5.mp3",
 "aram-02-hundred-strings": "Aram  two. A Hundred Strings, a Thousand Miles V5.5 (iranian influence).mp3",
 "aram-03-chang": "Aram  Three. Chang_ The Instrument That Was Killed V5.5 (iranian influence).mp3",
 "aram-04-khorasan": "Aram  four_ Khorasan to the Ganges V5 (iranian influence).mp3",
 "aram-05-bow": "Aram  five_ The Bow That Changed Europe V5 (iranian influence).mp3",
 "aram-06-wedding": "Aram  six_ _ Every Wedding from Here to Delhi V5.5 (iranian influence).mp3",
 "aram-07-caravan-returns": "Aram  seven_ _ The Caravan ReturnsV5 (iranian influence).mp3",
 "davan-war-drums": "Davan SPRINT (135–145 BPM) — CHAHARGAH DASTGAH._War Drums_ tar + naqqareh.mp3",
 "davan-the-desert": "Davan Endurance 2 The Desert.mp3",
}
def run(k):
    f = D / T[k]
    pcm = subprocess.run(["ffmpeg","-v","error","-i",str(f),"-ac","1","-ar","8000","-f","s16le","-"],capture_output=True,check=True).stdout
    x = np.frombuffer(pcm, np.int16).astype(float); s = np.sqrt((x[:len(x)//8000*8000].reshape(-1,8000)**2).mean(1)); n=len(s)
    # at least 1 s windows; score mean loudness, penalise silence gaps
    best = max(range(int(n*.15), int(n*.75)-L), key=lambda i: s[i:i+L].mean() + 2*np.percentile(s[i:i+L],10))
    w = x[best*8000:(best+L)*8000]; peaks = np.abs(w).reshape(64,-1).mean(1); peaks = (peaks/peaks.max()*100).round().astype(int).tolist()
    o = OUT / (k+".mp3")
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(best),"-t",str(L),"-i",str(f),"-map","0:a","-map_metadata","-1","-af",f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:d=1.2,afade=t=out:st={L-3}:d=3","-ar","44100","-ac","2","-b:a","112k",str(o)],check=True)
    return k, best, o.stat().st_size, peaks
with ThreadPoolExecutor(4) as p: R = list(p.map(run, T))
json.dump({k: pk for k,_,_,pk in R}, open(Path(__file__).parent/"audio-peaks.json","w"))
for k,b,z,_ in R: print(f"{k:28s} from {b:4d}s  {z:,} B")
