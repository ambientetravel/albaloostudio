#!/usr/bin/env python3
"""Small versions for small slots, favicons, and one share image per page. Needs Pillow + Google Chrome."""
import subprocess, html, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageChops
R = Path(__file__).resolve().parent.parent; I = R/"assets/img"; ICO = R/"assets/icon"; OG = R/"assets/og"
ICO.mkdir(exist_ok=True); OG.mkdir(exist_ok=True)
def save(im,p,**k): im.save(p,"WEBP",quality=82,method=6,**k)
for n in ["icon-travel","icon-orchestration","icon-sound","icon-motion","icon-games","icon-education","davan-portrait","roxana-portrait","face-aram","face-xirocco","face-fravar"]:
    im=Image.open(I/f"{n}.webp").convert("RGB"); w,h=im.size
    if h>w: im=im.crop((0,int((h-w)*.25),w,int((h-w)*.25)+w))
    save(im.resize((240,240),Image.LANCZOS), I/f"{n}-s.webp")
for n in ["kv-han","kv-office2026"]:
    im=Image.open(I/f"{n}.webp").convert("RGB"); save(im.resize((720,round(im.height*720/im.width)),Image.LANCZOS), I/f"{n}-m.webp")
# favicon: the finished cherry pair, no splash, on paper
c=Image.open(I/"cherries.webp").convert("RGBA")
_m=Image.new("L",c.size,255); ImageDraw.Draw(_m).polygon([(300,0),(900,0),(900,470),(560,470),(500,478),(440,520),(425,450),(330,300)],fill=0); ImageDraw.Draw(_m).rectangle([0,0,150,560],fill=0)
c.putalpha(ImageChops.multiply(c.split()[3],_m))
def icon(sz,bg=None,pad=.04):
    im=c.crop((0,205,690,949)); s=int(sz*4); cv=Image.new("RGBA",(s,s),bg or (0,0,0,0)); k=s*(1-2*pad)/max(im.size)
    im=im.resize((int(im.width*k),int(im.height*k)),Image.LANCZOS); cv.alpha_composite(im,((s-im.width)//2,(s-im.height)//2)); return cv.resize((sz,sz),Image.LANCZOS)
paper=(247,244,238,255)
icon(64).save(R/"favicon.ico",sizes=[(16,16),(32,32),(48,48)])
icon(96).save(ICO/"favicon-96.png",optimize=True)
icon(180,paper,.12).save(ICO/"apple-touch-icon.png",optimize=True)
for z in (192,512): icon(z,paper,.16).save(ICO/f"icon-{z}.png",optimize=True)
P={"home":("One cherry. <em>Six worlds,</em> built from code.","cherries.webp"),"travel":("Travel brands, <em>built as software.</em>","icon-travel.webp"),"orchestration":("Nine agents. <em>One weekly cycle.</em>","icon-orchestration.webp"),
"sound":("Where the sweet <em>meets the sour.</em>","icon-sound.webp"),"motion":("Every song <em>gets a film.</em>","icon-motion.webp"),"games":("History you can play, <em>with sources.</em>","icon-games.webp"),
"education":("Learn a language by <em>travelling its map.</em>","lingua-pair.svg"),"products":("What we <em>have built.</em>","cherries.webp"),"services":("What you can <em>order from us.</em>","cherries.webp"),"about":("One small studio. <em>One cherry, six worlds.</em>","cherries.webp")}
def og(k):
    t,img=P[k]; rnd="" if img=="cherries.webp" else "height:275px;top:178px;border-radius:20px;" if img.endswith(".svg") else "border-radius:50%;box-shadow:0 24px 60px -20px rgba(31,27,22,.6);"
    d=Path(tempfile.mkdtemp()); f=d/"o.html"
    f.write_text(f'''<meta charset=utf-8><link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400&display=block" rel=stylesheet>
<style>*{{margin:0;box-sizing:border-box}}body{{width:1200px;height:630px;background:#f7f4ee;overflow:hidden;position:relative}}h1{{position:absolute;left:72px;top:215px;width:600px;font:400 72px/1.06 Fraunces;letter-spacing:-.02em;color:#1f1b16}}em{{font-style:normal;color:#a8142e}}
.w{{position:absolute;left:66px;top:48px;height:120px}}.p{{position:absolute;right:64px;top:85px;width:440px;height:460px;object-fit:contain;{rnd}}}.p.r{{height:440px;top:95px}}p{{position:absolute;left:72px;bottom:52px;font:400 26px Fraunces;color:#5e554a}}</style>
<img class=w src="file://{I}/albaloo-wordmark-b.webp"><h1>{t}</h1><img class="p{' r' if '50%' in rnd else ''}" src="file://{I}/{img}"><p>albaloostudio.com</p>''',encoding="utf-8")
    try: subprocess.run(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome","--headless=new",f"--user-data-dir={d}/u","--hide-scrollbars","--allow-file-access-from-files","--window-size=1200,630","--virtual-time-budget=5000",f"--screenshot={d}/o.png",f"file://{f}"],capture_output=True,timeout=20)
    except subprocess.TimeoutExpired: pass
    Image.open(d/"o.png").convert("RGB").crop((0,0,1200,630)).save(OG/f"{k}.jpg",quality=86,optimize=True)
import sys
if '--og' in sys.argv:
    with ThreadPoolExecutor(4) as e: list(e.map(og,[a for a in sys.argv if a in P] or P))
for p in sorted([*I.glob("*-s.webp"),*I.glob("*-m.webp"),*ICO.iterdir(),*OG.iterdir()]): print(p.relative_to(R),p.stat().st_size)
