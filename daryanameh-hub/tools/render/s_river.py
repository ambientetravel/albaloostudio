# A river going away through folded mountains, seen low against the last sun.
import sys; sys.path.insert(0,sys.path[0])
from sea import *
import numpy as np
from mathutils import noise
W,H_,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
Q=1 if W>900 else .6
reset(); s=setup(W,H_,SPP,exposure=.45)
def rx(y): return (15*math.sin(y*.040+.5)+7*math.sin(y*.017+2.1))*min(1,.35+y/90)+3
def rw(y): return 5.2+1.5*math.sin(y*.09)+y*.012
NY=int(900*Q); NX=int(620*Q)
ys=-25+ (np.linspace(0,1,NY)**1.75)*620
v=[]
for y in ys:
    span=46+max(0,y)*.95; cx=rx(max(y,-25)); w=rw(y)
    for t in np.linspace(-1,1,NX):
        off=math.copysign(abs(t)**1.5,t)*span; x=cx+off; d=abs(off)-w
        bank=-.8+min(1,max(0,(d+.6)/2.2))*1.15
        k=min(1,max(0,(d-2.0)/(30+y*.05))); k=k*k*(3-2*k)
        q=Vector((x*.013+4,y*.0085+1,2.2)); r=noise.ridged_multi_fractal(q,.92,2.1,7,1.0,1.9)
        fine=noise.fractal(Vector((x*.16,y*.16,5)),.9,2.1,5)
        h=bank+k*(3+12.5*r*(1+y*.0016)+fine*2.0)+min(1,max(0,d/7))*.35*fine
        # strata: the beds of the fold show on the slopes
        h+=k*.34*math.sin(h*2.1+2*noise.noise(Vector((x*.03,y*.03,8))))
        v.append((x,y,h))
f=[(j*NX+i,j*NX+i+1,(j+1)*NX+i+1,(j+1)*NX+i) for j in range(NY-1) for i in range(NX-1)]
HAZE=(.86,.50,.33)
def haze(m,L,k=1.0):
    """the further away, the more the air itself is what one sees"""
    n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; o=n['Material Output']
    c=n.new('ShaderNodeCameraData'); a=n.new('ShaderNodeMath'); a.operation='DIVIDE'; a.inputs[1].default_value=-L; near=n.new('ShaderNodeMath'); near.operation='SUBTRACT'; near.inputs[1].default_value=38; near.use_clamp=False; nz=n.new('ShaderNodeMath'); nz.operation='MAXIMUM'; nz.inputs[1].default_value=0
    e=n.new('ShaderNodeMath'); e.operation='EXPONENT'; i=n.new('ShaderNodeMath'); i.operation='SUBTRACT'; i.inputs[0].default_value=1
    mul=n.new('ShaderNodeMath'); mul.operation='MULTIPLY'; mul.inputs[1].default_value=k
    em=n.new('ShaderNodeEmission'); em.inputs[0].default_value=(*HAZE,1); em.inputs[1].default_value=.62; mx=n.new('ShaderNodeMixShader')
    l.new(c.outputs['View Distance'],near.inputs[0]); l.new(near.outputs[0],nz.inputs[0]); l.new(nz.outputs[0],a.inputs[0]); l.new(a.outputs[0],e.inputs[0]); l.new(e.outputs[0],i.inputs[1]); l.new(i.outputs[0],mul.inputs[0]); l.new(mul.outputs[0],mx.inputs[0])
    l.new(b.outputs[0],mx.inputs[1]); l.new(em.outputs[0],mx.inputs[2]); l.new(mx.outputs[0],o.inputs['Surface'])
land=mat('land',(.05,.045,.032),.95,bump=(2.6,.55,.30)); nn=land.node_tree.nodes; l=land.node_tree.links
geo=nn.new('ShaderNodeNewGeometry'); sp=nn.new('ShaderNodeSeparateXYZ'); mr=nn.new('ShaderNodeMapRange'); mr.inputs[1].default_value=-.2; mr.inputs[2].default_value=26; cr=nn.new('ShaderNodeValToRGB'); e=cr.color_ramp.elements
e.new(.03); e.new(.12); e.new(.45)
for i,(p,c) in enumerate([(0,(.26,.20,.13)),(.03,(.050,.062,.030)),(.12,(.060,.058,.034)),(.45,(.15,.105,.070)),(1,(.24,.18,.13))]): e[i].position=p; e[i].color=(*c,1)
l.new(geo.outputs['Position'],sp.inputs[0]); l.new(sp.outputs['Z'],mr.inputs[0]); l.new(mr.outputs[0],cr.inputs[0]); l.new(cr.outputs[0],nn['Principled BSDF'].inputs['Base Color'])
haze(land,340); mesh('land',v,f,land,True)
w=mat('rw',(.008,.028,.034),.07,ior=1.333,bump=(1.4,.10,.05)); haze(w,520,.8); mesh('rw',[(-2000,-200,0),(2000,-200,0),(2000,2000,0),(-2000,2000,0)],[(0,1,2,3)],w)
world_grad([(-1,(.02,.02,.02)),(0,(1.0,.52,.25)),(.05,(.95,.52,.32)),(.16,(.58,.40,.40)),(.4,(.20,.23,.34)),(1,(.06,.10,.19))],.85)
SUN=(-260,150,86) if len(sys.argv)<6 else (-190,230,64)
light('SUN',SUN,(0,0,0),6.2,(1,.63,.37),.012)
cam((rx(0)-4,-22,17),(rx(120)*.5+2,110,3.5),lens=30)
render(OUT)
