import sys; sys.path.insert(0,sys.path[0])
from sea import *
from mathutils import noise
W,H_,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
reset(); s=setup(W,H_,SPP,exposure=.25)
import bmesh
import random
def berg(loc,scale,seed,sub=7,flat=.0,top=.8):
    """ice breaks on planes: a block cut by random faces, then weathered a little"""
    R=random.Random(seed*97+5); P=[]
    for i in range(15):
        a=i/15*2*math.pi+R.uniform(-.2,.2); t=R.uniform(-.05,.34); n=Vector((math.cos(a),math.sin(a),t)).normalized(); P.append((n,R.uniform(.70,1.02)))
    for i in range(7):
        a=R.uniform(0,2*math.pi); t=R.uniform(1.1,3.4); n=Vector((math.cos(a),math.sin(a),t)).normalized(); P.append((n,R.uniform(top*.84,top*1.16)))
    P.append((Vector((0,0,-1)),1.0))
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=1); off=Vector((seed*7.1,seed*3.3,seed*1.7))
    for v in bm.verts:
        d=v.co.normalized(); r=min(h/max(d.dot(n),1e-3) for n,h in P); p=d*r
        w=.020*noise.fractal(p*4+off,1,2,5)+.011*noise.fractal(p*17+off,1,2,4)
        g=noise.noise(Vector((p.x*7,p.y*7,p.z*.9))+off); w-=.050*max(0,.16-abs(g))/.16*(1-min(1,abs(d.z)*1.1))      # crevasses, upright
        w+=.010*math.sin(p.z*46+3*noise.noise(p*2+off))*(1-min(1,abs(d.z)*1.2))                                       # yearly layers
        q=noise.voronoi(p*3.1+off)[0]; w-=.045*max(0,.10-(q[1]-q[0]))/.10
        v.co=p+d*w
    me=bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free(); o=col(bpy.data.objects.new('b',me)); o.location=loc; o.scale=scale
    for p in me.polygons: p.use_smooth=True
    me.materials.append(ice); return o
ice=mat('ice',(.74,.84,.90),.5,bump=(.9,.5,.3)); b=ice.node_tree.nodes['Principled BSDF']; b.inputs['Subsurface Weight'].default_value=.4; b.inputs['Subsurface Radius'].default_value=(.35,1.1,1.8); b.inputs['Subsurface Scale'].default_value=2.0
berg((-6,4,-3),(30,24,27),3,7,top=.86); berg((23,-3,-3),(23,19,17),11,7,top=.8); berg((-31,-3,-3),(17,15,12),6,7,top=.74); berg((5,14,-2),(12,11,43),14,6,top=.92)
berg((84,70,-3),(34,22,17),8,6); berg((-110,130,-4),(80,40,20),9,6,top=.7)
import random; r=random.Random(2)
for i in range(46):
    x=r.uniform(-90,90); y=r.uniform(-75,60); k=r.uniform(.35,2.2)
    if abs(x)<36 and y>-24: continue
    berg((x,y,-k*.35),(k*1.5,k,k*.7),i+20,3)
ocean(size=2400,rep=8,wave=.35,small=.3,res=11,loc=(-1200,-300,0),wind=5,col_=(.004,.022,.030),rough=.04)
world_grad([(-1,(.01,.015,.02)),(0,(.60,.42,.36)),(.05,(.50,.42,.44)),(.18,(.26,.32,.42)),(.5,(.09,.16,.27)),(1,(.04,.08,.17))],.75)
light('SUN',(-300,-90,75),(0,0,0),4.2,(1,.62,.40),.02)
cam((14,-128,7),(4,0,14),lens=52)
render(OUT)
