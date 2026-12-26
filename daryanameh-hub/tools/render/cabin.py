import sys; sys.path.insert(0,sys.path[0])
from lib import *
W=int(sys.argv[1]); SPP=int(sys.argv[2]); OUT=sys.argv[3]
reset(); s=setup(W,W,SPP,transparent=True,exposure=.35)
# units: metres. Wall in XZ plane at y=0, room toward -y (camera), sea toward +y. Porthole radius .30 at origin.
R=.30
walnut=wood('walnut',(.020,.0095,.0052),(.075,.034,.017),scale=(9,1,.55),ring=1.6)
brass=mat('brass',(.83,.58,.28),.2,1,bump=(180,.05,.0006)); brassD=mat('brassD',(.62,.41,.19),.32,1)
dark=mat('gasket',(.012,.011,.01),.6); linen=mat('linen',(.10,.085,.068),.95,bump=(420,.35,.0008),sheen=.4)
lea=mat('leather',(.018,.014,.013),.42,bump=(150,.35,.0015),coat=.15)
# wall: square plate with round hole, panel seams
seg=192; hole=R+.055; v=[];f=[]
rings=[hole,.42,.6,1.0,2.2]
for r in rings:
    for i in range(seg):
        a=2*math.pi*i/seg; v.append((r*math.cos(a),0,r*math.sin(a)))
for k in range(len(rings)-1):
    for i in range(seg):
        j=(i+1)%seg; f.append((k*seg+i,k*seg+j,(k+1)*seg+j,(k+1)*seg+i))
mesh('wall',v,f,walnut)
# raised stiles / panel mouldings framing the porthole bay
for x in(-.62,.62): box('stile',(x,-.012,0),(.05,.03,4),walnut,.006)
for x in(-.655,.655): box('line',(x,-.02,0),(.004,.02,4),brassD,.001)
box('rail',(0,-.012,.60),(1.2,.03,.05),walnut,.006); box('railline',(0,-.02,.632),(1.2,.02,.004),brassD,.001)
# leather side panels, vertical channels
for sx in(-1,1):
    for i in range(7):
        x=sx*(.735+i*.14); o=box('ch',(x,-.02,0),(.134,.07,4),lea,.028,5)
# reveal tube through hull thickness
lathe('tube',[(R+.055,0),(R+.02,.02),(R+.012,.06),(R+.012,.16)],mat('cream',(.35,.27,.19),.45),seg,'Y')
# brass ring profile (r, y) — y negative is into room
prof=[(R-.004,.05),(R-.006,.0),(R-.002,-.026),(R+.010,-.036),(R+.024,-.038),(R+.034,-.032),(R+.040,-.026),(R+.056,-.026),(R+.070,-.022),(R+.076,-.012),(R+.076,.004)]
o=lathe('ring',prof,brass,256,'Y'); sb=o.modifiers.new('s','SUBSURF'); sb.levels=1; sb.render_levels=2
lathe('gask',[(R-.004,.046),(R-.018,.05),(R-.018,.062),(R+.01,.07)],dark,192,'Y')
lathe('inner',[(R-.018,.052),(R-.026,.056),(R-.026,.066),(R-.01,.075)],brassD,192,'Y')
# bolts
for i in range(12):
    a=math.radians(15+30*i); r=R+.056
    b=lathe('bolt',[(0,-.0045),(.006,-.004),(.0082,-.001),(.0088,.003)],brassD,24,'Y'); b.location=(r*math.cos(a),-.026,r*math.sin(a))
# two dogs (clamps) and hinge
for a in(math.radians(200),math.radians(-20)):
    r=R+.07; b=box('dog',(0,0,0),(.055,.03,.024),brass,.009,4); b.location=(r*math.cos(a),-.045,r*math.sin(a)); b.rotation_euler=(0,-a,0)
    k=lathe('knob',[(0,-.03),(.010,-.029),(.0135,-.02),(.012,-.006),(.008,0),(.008,.03)],brass,48,'Y'); k.location=((r+.012)*math.cos(a),-.06,(r+.012)*math.sin(a))
h=box('hinge',(0,-.03,R+.075),(.10,.032,.032),brass,.008,4)
pin=lathe('pin',[(0,-.07),(.008,-.07),(.008,.07),(0,.07)],brassD,32,'Z'); pin.rotation_euler=(0,math.pi/2,0); pin.location=(0,-.05,R+.085)
# ledge under the window with leather top, tea glass, folded magazine
zl=-R*1.40
box('ledge',(0,-.13,zl-.022),(1.18,.26,.044),walnut,.008,4); box('ledgeline',(0,-.262,zl-.022),(1.18,.004,.010),brassD,.001)
glass=mat('glass',(1,1,1),.0,trans=1,ior=1.47); tea=mat('tea',(.72,.17,.02),.0,trans=1,ior=1.33); china=mat('china',(.72,.66,.56),.18,coat=.6); sug=mat('sugar',(.85,.8,.72),.75,bump=(900,.5,.0006))
tx,ty=.235,-.13
sau=lathe('saucer',[(0,.004),(.026,.004),(.030,.0025),(.034,.004),(.052,.011),(.0585,.0145),(.0595,.0155),(.0585,.016),(.050,.013),(.032,.0072),(0,.0068)],china,128); sau.location=(tx,ty,zl)
gr=lathe('sr',[(.0565,.0155),(.0596,.0160),(.0565,.0163)],brass,128); gr.location=(tx,ty,zl)
# estekan, waisted glass; outer then inner wall
out=[(0,0),(.020,0),(.0225,.002),(.0232,.010),(.0225,.022),(.0192,.038),(.0186,.045),(.0200,.056),(.0235,.070),(.0262,.082),(.0268,.088)]
inn=[(.0258,.088),(.0250,.081),(.0222,.069),(.0187,.056),(.0172,.045),(.0178,.038),(.0208,.022),(.0212,.012),(.019,.0075),(0,.007)]
g=lathe('estekan',out+inn,glass,128); g.location=(tx,ty,zl+.007)
lv=[(0,.0072),(.0188,.0077),(.0210,.012),(.0206,.022),(.0176,.038),(.0170,.045),(.0185,.056),(.0219,.069),(.0230,.074),(0,.074)]
t=lathe('tea',lv,tea,128); t.location=(tx,ty,zl+.007)
rim=lathe('rim',[(.0258,.0882),(.0263,.0887),(.0269,.0882),(.0269,.0862),(.0266,.0862)],brass,96); rim.location=(tx,ty,zl+.007)
for i,(dx,dy,rz) in enumerate([(.040,-.020,.3),(.030,-.036,1.0)]):
    b=box('sug',(0,0,0),(.013,.013,.011),sug,.0015); b.location=(tx+dx,ty+dy,zl+.019); b.rotation_euler=(.05,.1,rz)
paper=mat('paper',(.62,.55,.44),.8); cover=mat('cover',(.012,.030,.045),.4,coat=.2)
for i,(rz,m,th) in enumerate([(.10,cover,.011),(-.06,mat('cv2',(.32,.22,.11),.5),.009)]):
    z=zl+.0062+i*.0112; b=box('mag',(0,0,0),(.215,.165,th-.002),paper,.0008); b.location=(-.22,-.135,z); b.rotation_euler=(0,0,rz)
    for dz in(-1,1):
        b=box('magc',(0,0,0),(.219,.169,.0009),m,.0003); b.location=(-.22,-.135,z+dz*(th/2-.0008)); b.rotation_euler=(0,0,rz)
# linen curtains at bay edges
def curtain(x0,x1):
    n=90; v=[];f=[]
    for i in range(n):
        u=i/(n-1); x=x0+(x1-x0)*u; y=-.075+.020*math.sin(u*math.pi*9)+.006*math.sin(u*31)
        for k in range(12):
            z=-2+4*k/11; v.append((x+.004*math.sin(k*1.7+u*9),y,z))
    for i in range(n-1):
        for k in range(11): f.append((i*12+k,(i+1)*12+k,(i+1)*12+k+1,i*12+k+1))
    o=mesh('cur',v,f,linen,True); sd=o.modifiers.new('s','SOLIDIFY'); sd.thickness=.0015
curtain(-.60,-.485); curtain(.60,.485)
# light: dusk behind the porthole, faint warm lamp from the room
world_grad([(-1,(.010,.020,.030)),(-.02,(.05,.07,.09)),(.0,(1.0,.42,.14)),(.10,(.95,.50,.24)),(.30,(.30,.26,.30)),(1,(.05,.07,.12))],1.0)
light('AREA',(.30,2.2,.22),(0,0,-.05),190,(1,.55,.24),1.2)       # sun low through the glass
light('AREA',(-.9,1.4,.9),(0,0,0),40,(.55,.68,1),1.4)
light('AREA',(1.0,-1.8,1.0),(0,0,0),5.0,(1,.66,.38),.5)
light('AREA',(-1.6,-2.2,.3),(0,0,-.1),2.2,(.5,.65,1),1.2)
light('AREA',(.75,-.75,.10),(.05,-.12,zl),1.5,(1,.58,.28),.10)
cam((0,-3.6,0.0),(0,0,0),lens=36*3.6/(2*R/.32)) # porthole = 32% of frame
render(OUT)
