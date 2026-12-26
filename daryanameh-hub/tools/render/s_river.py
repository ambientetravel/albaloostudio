import sys; sys.path.insert(0,sys.path[0])
from sea import *
import numpy as np
W,H_,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
from mathutils import noise
reset(); s=setup(W,H_,SPP,exposure=.7)
# a braided meander seen from high up: terrain height = distance to river curve + dunes
N=620; S=100.0
def cy(x): return 13*math.sin(x*.105)+6*math.sin(x*.047+1.2)+2.2*math.sin(x*.29+.6)
xs=np.linspace(-S,S,1400); cur=np.array([[x,cy(x)] for x in xs])
def cy2(x): return cy(x)+ (15*math.exp(-((x-22)/17)**2))*math.sin((x-2)*.10)
cur2=np.array([[x,cy2(x)] for x in xs])
gx=np.linspace(-S,S,N); X_,Y_=np.meshgrid(gx,gx); P=np.stack([X_.ravel(),Y_.ravel()],1)
d=np.full(len(P),1e9)
for c,wd in((cur,1.0),(cur2,1.5)):
    for i in range(0,len(c),4): d=np.minimum(d,np.hypot(P[:,0]-c[i,0],P[:,1]-c[i,1])*wd)
v=[]
for (x,y),dd in zip(P,d):
    n=noise.fractal(Vector((x*.045,y*.045,3)),1.0,2.0,5); rid=1-abs(noise.noise(Vector((x*.09,y*.09,9))))
    w=2.4+.9*noise.noise(Vector((x*.08,y*.08,1)))
    h=-.55+min(1,max(0,(dd-w)/2.6))*1.0+max(0,min(1,(dd-w-1)/16))*(2.2*rid*rid+2.6*n+1.6)
    v.append((x,y,h))
f=[(j*N+i,j*N+i+1,(j+1)*N+i+1,(j+1)*N+i) for j in range(N-1) for i in range(N-1)]
land=mat('land',(.05,.045,.032),.95,bump=(1.6,.7,.4)); nn=land.node_tree.nodes; l=land.node_tree.links
geo=nn.new('ShaderNodeNewGeometry'); sp=nn.new('ShaderNodeSeparateXYZ'); mr=nn.new('ShaderNodeMapRange'); mr.inputs[1].default_value=-.2; mr.inputs[2].default_value=6; cr=nn.new('ShaderNodeValToRGB'); e=cr.color_ramp.elements
e.new(.12); e.new(.4)
for i,(p,c) in enumerate([(0,(.30,.22,.13)),(.12,(.035,.055,.028)),(.4,(.050,.050,.026)),(1,(.17,.12,.07))]): e[i].position=p; e[i].color=(*c,1)
l.new(geo.outputs['Position'],sp.inputs[0]); l.new(sp.outputs['Z'],mr.inputs[0]); l.new(mr.outputs[0],cr.inputs[0]); l.new(cr.outputs[0],nn['Principled BSDF'].inputs['Base Color'])
mesh('land',v,f,land,True)
w=mat('rw',(.010,.035,.040),.10,coat=.2,bump=(.9,.05,.08)); mesh('rw',[(-S*4,-S*4,0),(S*4,-S*4,0),(S*4,S*4,0),(-S*4,S*4,0)],[(0,1,2,3)],w)
world_grad([(-1,(.02,.02,.02)),(0,(.98,.50,.24)),(.08,(.80,.46,.30)),(.3,(.38,.32,.36)),(1,(.10,.15,.24))],.8)
light('SUN',(-60,110,26),(0,0,0),5.2,(1,.60,.34),.012)
cam((-6,-58,34),(2,4,0),lens=36)
render(OUT)
