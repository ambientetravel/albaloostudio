#!/usr/bin/env python3
"""Draw the ALBAloo Studio wordmark + social avatars (Fraunces, OFL).
Usage: make-wordmark.py <fraunces.ttf> <out-dir>   (also writes assets/img/albaloo-wordmark.webp)"""
import sys, os
from PIL import Image, ImageDraw, ImageFont
F, OUT = sys.argv[1], os.path.expanduser(sys.argv[2]); os.makedirs(OUT, exist_ok=True)
INK=(31,27,22); RED=(168,20,46); STEM=(91,74,46)
def font(sz,w=520):
    f=ImageFont.truetype(F,sz); names=[a['name'] if isinstance(a['name'],str) else a['name'].decode() for a in f.get_variation_axes()]
    v={'Optical Size':144,'Weight':w,'Softness':100,'Wonky':1}; f.set_variation_by_axes([v.get(n,0) for n in names]); return f
def cherry(d,cx,cy,r):
    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=RED); d.ellipse((cx-r*.6,cy-r*.65,cx-r*.12,cy-r*.3),fill=(226,98,118))
def pair(d,x,base,xh,w):
    r=xh*.52; cy=base-r; c1=(x+r,cy+r*.1); c2=(x+w-r,cy-r*.06); top=((c1[0]+c2[0])/2+r*.15,base-xh*2.05)
    for c in (c1,c2): d.line([(c[0],c[1]-r*.8),((c[0]*.5+top[0]*.5)+(c[0]-top[0])*.12,(c[1]+top[1])/2),top],fill=STEM,width=max(3,int(xh*.075)),joint="curve")
    cherry(d,*c1,r); cherry(d,*c2,r); d.ellipse((top[0]-xh*.08,top[1]-xh*.06,top[0]+xh*.1,top[1]+xh*.08),fill=STEM)
def wordmark(path,ink,S=4,write_webp=False):
    fs=200*S; big=font(fs); small=font(int(fs*.66)); sm=font(int(fs*.44),380)
    glyphs=[("A",big,0),("L",small,0),("B",big,0),("A",big,0),("l",big,0)]
    ov={"A":.075,"L":.06,"B":.07}            # how far the next letter tucks into this one
    asc,desc=big.getmetrics(); H=int((asc+desc)*1.3); base=int(asc*1.2)
    W=int(fs*6.4); im=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(im); x=fs*.1
    for ch,f,_ in glyphs:
        d.text((x,base),ch,font=f,fill=ink,anchor="ls"); x+=f.getlength(ch)-fs*ov.get(ch,.02)
    xh=-big.getbbox("x",anchor="ls")[1]; pw=big.getlength("o")*2.1
    pair(d,x,base,xh,pw); x+=pw
    d.text((x,base),"  Studio",font=sm,fill=RED,anchor="ls")
    bb=im.getbbox(); m=int(fs*.06); im=im.crop((bb[0]-m,bb[1]-m,bb[2]+m,bb[3]+m)); im=im.resize((im.width//S,im.height//S),Image.LANCZOS); im.save(path)
    if write_webp:
        w=im.resize((640,int(640*im.height/im.width)),Image.LANCZOS); w.save(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","assets","img","albaloo-wordmark.webp"),"WEBP",quality=92,method=6)
    return im
a=wordmark(OUT+"/albaloo-wordmark-ink.png",INK,write_webp=True); wordmark(OUT+"/albaloo-wordmark-light.png",(247,244,238))
pv=Image.new("RGB",(a.width+120,a.height+120),(247,244,238)); pv.paste(a,(60,60),a); pv.save(os.path.join(OUT,"_preview.png"))
small=a.resize((int(a.width*42/a.height),42),Image.LANCZOS); pv2=Image.new("RGB",(small.width+40,82),(247,244,238)); pv2.paste(small,(20,20),small); pv2=pv2.resize((pv2.width*3,246),Image.NEAREST); pv2.save("/private/tmp/claude-501/s/972900387281/scratchpad/wm42.png")
print(a.size)
