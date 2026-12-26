import sys; sys.path.insert(0,sys.path[0])
from sea import *
W,H_,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
reset(); s=setup(W,H_,SPP,exposure=.55)
build(lit=1.0); ocean(size=3200,rep=8,wave=1.1,small=.6,res=11,loc=(-900,-1600,0),wind=9)
world_grad([(-1,(.004,.008,.014)),(-.01,(.02,.03,.045)),(.0,(.85,.30,.10)),(.035,(.62,.27,.16)),(.12,(.17,.14,.20)),(.35,(.035,.055,.105)),(1,(.010,.018,.045))],.9)
light('SUN',(900,-700,60),(0,0,0),1.1,(1,.45,.2),.05)
light('AREA',(80,300,140),(0,0,20),2.2e5,(.45,.6,1),120)
cam((196,232,15),(28,0,21),lens=42)
render(OUT)
