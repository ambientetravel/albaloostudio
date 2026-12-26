import sys; sys.path.insert(0,sys.path[0])
from sea import *
W,H_,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
reset(); s=setup(W,H_,SPP,exposure=.4)
ocean(size=1200,rep=6,wave=3.6,small=.05,res=17,chop=1.35,loc=(-600,-60,0),wind=17,rough=.05,foam=.12,col_=(.004,.030,.042))
world_grad([(-1,(.01,.015,.02)),(-.0,(.95,.42,.17)),(.05,(.66,.36,.24)),(.18,(.24,.22,.30)),(.5,(.06,.10,.19)),(1,(.02,.04,.10))],.85)
light('SUN',(60,500,50),(0,0,0),3.4,(1,.52,.25),.02)
cam((0,-52,4.6),(0,40,2.0),lens=38)
render(OUT)
