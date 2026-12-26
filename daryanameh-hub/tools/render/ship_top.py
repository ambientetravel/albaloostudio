import sys; sys.path.insert(0,sys.path[0])
from ship import *
W=int(sys.argv[1]); SPP=int(sys.argv[2]); OUT=sys.argv[3]
reset(); s=setup(int(W*.24),W,SPP,transparent=True,exposure=.15,look='AgX - Medium High Contrast')
build(); world_grad([(-1,(.4,.38,.34)),(0,(.62,.58,.50)),(1,(.52,.60,.70))],.55)
light('SUN',(-60,90,120),(0,0,0),4.2,(1,.86,.68),.02)
c=cam((0,0,300),(0,0,0),ortho=244); c.rotation_euler=(0,0,-math.pi/2)  # bow up
render(OUT)
