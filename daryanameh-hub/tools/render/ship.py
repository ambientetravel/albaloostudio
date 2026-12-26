from lib import *
import random
def hb(u,flare=0):
    """half-beam factor along length u 0(stern)..1(bow)"""
    if u<.10: a=.84+.16*math.sin(u/.10*math.pi/2)
    elif u<.66: a=1
    else:
        t=(u-.66)/.34; a=(1-t**(2.05+flare))**(.80-.12*flare)
    return max(a,0.0)
def build(L=236,B=33,lit=.0,seed=4):
    rnd=random.Random(seed); H=B/2
    navy=mat('hull',(.008,.018,.032),.28,coat=.5); ivory=mat('ivory',(.80,.76,.68),.42); gold=mat('gold',(.72,.50,.25),.3,1)
    glassD=mat('winglass',(.012,.018,.022),.06,coat=1); teak=wood('teak',(.215,.135,.080),(.345,.235,.150),scale=(.25,3,1),rough=.7,coat=0,ring=1.2)
    rail=mat('railglass',(.55,.68,.72),.04,trans=.85,ior=1.1); water=mat('pool',(.008,.16,.21),.03,coat=1,emit=(.01,.30,.38),estr=.12+lit*.8)
    warm=mat('warm',(.9,.6,.3),.6,emit=(1,.55,.22),estr=lit*1.9); warm2=mat('warm2',(.9,.6,.3),.6,emit=(1,.62,.32),estr=lit*.8)
    ora=mat('boat',(.62,.28,.09),.4,coat=.4); grey=mat('grey',(.30,.30,.29),.6); steel=mat('steel',(.55,.55,.53),.35,.6); cush=mat('cush',(.86,.82,.74),.9); court=mat('court',(.05,.13,.17),.8)
    X=lambda u:-L/2+u*L
    # hull loft with bow flare and sheer
    N=140; zs=[-3,0,2.5,5,8,11,13.2]; v=[];f=[]
    def sec(i,k):
        u=i/(N-1); z=zs[k]; t=(z+3)/(16.2); rake=(1-t)*9*(max(0,(u-.8)/.2)**2); b=H*hb(u,(1-t)*-.9)*(.93+.07*min(1,t*1.6))
        zz=z+(max(0,(u-.72)/.28)**2)*3.2*t+ (max(0,(.05-u)/.05)*0)
        return X(u)-rake,b,zz
    for i in range(N):
        for k in range(len(zs)):
            x,b,z=sec(i,k); v.append((x,b,z))
        for k in range(len(zs)):
            x,b,z=sec(i,k); v.append((x,-b,z))
    K=len(zs)
    for i in range(N-1):
        for k in range(K-1):
            a=i*2*K+k; c=(i+1)*2*K+k; f+= [(a,c,c+1,a+1),(a+K,a+K+1,c+K+1,c+K)]
    f.append(tuple([k for k in range(K)]+[2*K-1-k for k in range(K)]))
    mesh('hull',v,f,navy,True)
    # gold sheer line
    for s in(1,-1):
        vv=[];ff=[]
        for i in range(N):
            x,b,z=sec(i,5); vv+=[(x,s*(b+.12),z+.5),(x,s*(b+.12),z+.95)]
        for i in range(N-1): ff.append((2*i,2*i+2,2*i+3,2*i+1))
        mesh('line',vv,ff,gold)
        for row,z0 in((2,1),(3,1)):
            for i in range(int(L*.16),int(L*.86),4):
                u=i/L; x=X(u); b=H*hb(u,-.3)*.985; o=lathe('ph',[(0,.02),(.55,.0),(.7,-.05)],warm2 if (lit and rnd.random()<.7) else glassD,14,'Y'); o.location=(x,s*(b+.16),zs[row]+1.1); 
                if s>0: o.rotation_euler=(0,0,math.pi)
    # main deck plate (teak) following sheer
    def plate(name,u0,u1,inset,z,m,th=.4,taper=None,n=120,sheer=False,front=None,aft=None,pow_=2.4):
        """rounded plan plate between u0..u1; ends are super-ellipses"""
        x0,x1=X(u0),X(u1); pts=[]
        fr=front if front is not None else 14; af=aft if aft is not None else 6
        for i in range(n):
            # cosine spacing for round ends
            t=(1-math.cos(math.pi*i/(n-1)))/2; x=x0+(x1-x0)*t; u=(x+L/2)/L
            b=H*hb(u)-inset
            if x1-x<fr: q=1-(x1-x)/fr; b=min(b,max(0,(H-inset)*(max(0,1-q**pow_))**(1/pow_)))
            if x-x0<af: q=1-(x-x0)/af; b=min(b,max(0,(H*hb(u0+.001+0)-inset)*(max(0,1-q**4))**.25))
            pts.append((x,max(b,.01)))
        z_=lambda x:z+((max(0,((x+L/2)/L-.72)/.28)**2)*3.2 if sheer else 0)
        v=[];f=[]
        for x,b in pts:
            v+=[(x,b,z_(x)),(x,-b,z_(x)),(x,b,z_(x)-th),(x,-b,z_(x)-th)]
        for i in range(n-1):
            a=4*i;c=a+4; f+=[(a,a+1,c+1,c),(a+2,c+2,c+3,a+3),(a,c,c+2,a+2),(a+1,a+3,c+3,c+1)]
        f+=[(0,2,3,1),(4*n-4,4*n-3,4*n-1,4*n-2)]
        mesh(name,v,f,m); return pts
    plate('main',0.003,.997,.35,13.25,teak,.3,sheer=True,front=2,aft=.4)
    # superstructure decks
    nd=7; dz=3.05; z=13.3
    ends=[(.055,.800),(.065,.795),(.080,.787),(.100,.777),(.120,.765),(.150,.750),(.185,.732)]
    for d in range(nd):
        u0,u1=ends[d]; z0=z+d*dz
        inset=.15 if d else 1.6
        core=plate(f'core{d}',u0+.006,u1-.006,inset+1.7,z0+dz-.35,glassD,dz-.35,front=17,aft=7)
        plate(f'slab{d}',u0,u1,inset,z0+dz,ivory,.38,front=19,aft=8)
        if d==0: continue
        # white cabin piers + dividers + rails each side
        xa,xb=X(u0)+10,X(u1)-19; n=int((xb-xa)/4.1)
        for s in(1,-1):
            for i in range(n+1):
                x=xa+i*(xb-xa)/n; u=(x+L/2)/L; b=H*hb(u)-inset
                box('div',(x,s*(b-.95),z0+1.35),(.14,1.75,2.7),ivory)
                if i<n and lit:
                    if rnd.random()<.62: box('win',(x+2.05,s*(b-1.66),z0+1.25),(3.0,.05,2.1),warm if rnd.random()<.6 else warm2)
            m=int(n); vv=[];ff=[]
            for i in range(m*2+1):
                x=xa+i*(xb-xa)/(2*m); u=(x+L/2)/L; b=H*hb(u)-inset; vv+=[(x,s*(b-.05),z0+.02),(x,s*(b-.05),z0+1.08)]
            for i in range(m*2): ff.append((2*i,2*i+2,2*i+3,2*i+1))
            mesh('rail',vv,ff,rail)
            vv2=[(x,y+(.03*s),zz) for x,y,zz in vv[1::2]]; vv3=[a for p in vv2 for a in((p[0],p[1],p[2]),(p[0],p[1],p[2]+.09))]
            mesh('cap',vv3,ff,gold if d==nd-1 else ivory)
    zt=z+nd*dz
    # top (lido) deck
    u0,u1=ends[-1]; plate('lido',u0+.004,u1-.004,.75,zt+.06,teak,.1,front=18.5,aft=7.5)
    # bulwark rail on lido
    # observation lounge forward
    plate('obs1',.560,.722,2.6,zt+3.4,ivory,.4,front=17,aft=5); plate('obs1g',.563,.719,3.1,zt+3.0,glassD,3.0,front=16.5,aft=4.5)
    plate('obs2',.590,.700,5.2,zt+6.2,ivory,.4,front=13,aft=4); plate('obs2g',.592,.698,5.7,zt+5.8,glassD,2.6,front=12.5,aft=4)
    plate('obs2d',.594,.697,5.9,zt+6.25,teak,.05,front=12.3,aft=4)
    # raised aft house and funnel
    plate('aft1',.205,.345,4.0,zt+3.2,ivory,.4,front=6,aft=6); plate('aft1g',.207,.343,4.6,zt+2.8,glassD,2.8,front=5.5,aft=5.5)
    plate('aft1d',.208,.342,4.4,zt+3.25,teak,.05,front=5.6,aft=5.6)
    fx=X(.285); 
    v=[];f=[];n=48;lv=[(0,8.4,4.0,0),(3,8.0,3.8,-.6),(7,7.0,3.3,-1.8),(10,6.4,3.0,-2.9),(10.4,6.0,2.7,-3.0)]
    for (h,a,b,dx) in lv:
        for i in range(n):
            t=2*math.pi*i/n; c,s_=math.cos(t),math.sin(t); v.append((fx+dx+a*math.copysign(abs(c)**.8,c),b*math.copysign(abs(s_)**.8,s_),zt+3.2+h))
    for k in range(len(lv)-1):
        for i in range(n): j=(i+1)%n; f.append((k*n+i,k*n+j,(k+1)*n+j,(k+1)*n+i))
    f.append(tuple((len(lv)-1)*n+i for i in range(n))); mesh('funnel',v,f,ivory,True)
    v=[];f=[]
    for (h,a,b,dx) in((7.2,7.06,3.36,-1.85),(8.6,6.8,3.2,-2.3)):
        for i in range(n):
            t=2*math.pi*i/n; c,s_=math.cos(t),math.sin(t); v.append((fx+dx+a*math.copysign(abs(c)**.8,c),b*math.copysign(abs(s_)**.8,s_),zt+3.2+h))
    for i in range(n): j=(i+1)%n; f.append((i,j,n+j,n+i))
    mesh('fband',v,f,gold,True)
    for dx,dy in((-5.6,.9),(-5.6,-.9),(-3.4,.9),(-3.4,-.9),(-1.2,0),(.6,.8),(.6,-.8)):
        o=lathe('ex',[(0,1.0),(.52,1.0),(.62,1.05),(.62,0)],grey,20); o.location=(fx+dx,dy,zt+13.4)
    # pools: main midships, aft infinity
    def pool(cx,cy,a,b,zz,rim=.7):
        for (aa,bb,m,h,p) in((a+rim+.5,b+rim+.5,cush,.22,5),(a,b,water,.27,5)):
            v=[(cx,cy,zz+h)];n=72
            for i in range(n):
                t=2*math.pi*i/n;c,s_=math.cos(t),math.sin(t); v.append((cx+aa*math.copysign(abs(c)**(2/p),c),cy+bb*math.copysign(abs(s_)**(2/p),s_),zz+h))
            for i in range(n): x,y,_=v[1+i]; v.append((x,y,zz))
            f=[(0,1+i,1+(i+1)%n) for i in range(n)]+[(1+i,1+n+i,1+n+(i+1)%n,1+(i+1)%n) for i in range(n)]
            mesh('pool',v,f,m)
    def tub(cx,cy,r,zz):
        o=lathe('tub',[(r+.6,0),(r+.6,.6),(r,.6),(r,.48)],cush,40); o.location=(cx,cy,zz); w=lathe('tubw',[(0,.5),(r,.5)],water,40); w.location=(cx,cy,zz)
    pc=X(.478); pool(pc,0,12.5,4.4,zt+.06)
    for sx in(1,):
        for sy in(-1,1): tub(pc+sx*17.6,sy*3.3,1.7,zt+.06)
    pool(X(.128),0,4.6,3.6,z+5*dz+.03+.0); 
    # sun loungers
    def lounger(x,y,zz,rot):
        o=box('lg',(0,0,.30),(1.9,.62,.12),cush,.04,2); o.location=(x,y,zz); o.rotation_euler=(0,0,rot)
        o=box('lgb',(.62,0,.48),(.7,.62,.10),cush,.04,2); o.location=(x,y,zz); o.rotation_euler=(0,0,rot)
    for s in(1,-1):
        for r,yy in enumerate((7.6,10.1,12.6)):
            for i in range(24):
                x=pc-23+i*2.0
                if r<2 and (i%8==7): continue
                b=H*hb((x+L/2)/L)-1.6
                if yy+1<b: lounger(x,s*yy,zt+.06,s*math.pi/2)
        for i in range(12): lounger(X(.215)+i*2.2,s*8.2,zt+3.25,s*math.pi/2)
        for i in range(7): lounger(X(.62)+i*2.4,s*6.0,zt+6.25,s*math.pi/2)
    # parasols
    umb=mat('umb',(.80,.74,.62),.85); umb2=mat('umb2',(.55,.40,.22),.85)
    for s in(1,-1):
        for i in range(6):
            o=lathe('um',[(0,2.9),(1.55,2.35),(1.56,2.3)],umb if i%2 else umb2,8); o.location=(pc-21+i*8.2,s*8.85,zt+.06); o.rotation_euler=(0,0,.39)
    # sport court + track aft of obs
    box('court',(X(.372),0,zt+.12),(8,14,.08),court); 
    for s in(-1,1): box('cl',(X(.372),s*3.6,zt+.17),(7.6,.10,.02),cush)
    lathe('cc',[(1.7,.17),(1.8,.17)],cush,40).location=(X(.372),0,zt)
    # domes, mast
    for x,y,r in((.652,-3.6,1.5),(.652,3.6,1.5),(.632,0,1.9),(.245,0,1.3)):
        prof=[(r*math.sin(a),r*math.cos(a)+r) for a in [i*math.pi*.92/16 for i in range(17)]]; o=lathe('dome',prof,ivory,36); o.location=(X(x),y,zt+(6.2 if x>.5 else 3.2))
    mx=X(.672); box('mast',(mx,0,zt+10),(1.2,1.0,8),ivory,.2); box('yard',(mx,0,zt+12),(.5,9,.4),ivory,.1); box('radar',(mx+.6,0,zt+14.2),(.5,5,.5),steel,.1)
    # bow: helipad, winches
    hx=X(.875); zz=13.3+(max(0,(.875-.72)/.28)**2)*3.2+.45
    o=lathe('heli',[(0,.0),(7.2,0),(7.2,-.4)],court,72); o.location=(hx,0,zz)
    lathe('hr',[(5.9,.03),(6.3,.03)],cush,72).location=(hx,0,zz)
    box('h1',(hx,1.3,zz+.03),(4.2,.6,.02),cush); box('h2',(hx,-1.3,zz+.03),(4.2,.6,.02),cush); box('h3',(hx,0,zz+.03),(.6,2.4,.02),cush)
    for s in(1,-1):
        o=lathe('winch',[(0,1.2),(.9,1.2),(.9,.2),(1.3,.2),(1.3,0)],steel,24); o.location=(X(.945),s*1.9,zz+1.0)
        box('bol',(X(.925),s*3.9,zz+1.0),(1.4,.4,.9),grey,.1)
    # bridge wings
    for s in(1,-1):
        o=box('bridge',(0,0,0),(3.0,8.4,2.5),ivory,.8,5); o.location=(X(.7505),s*(H-1.6),z+4*dz+1.6); o.rotation_euler=(0,0,-s*.16)
        o=box('bridgeg',(0,0,0),(3.1,7.6,.9),glassD,.2); o.location=(X(.7505),s*(H-1.6),z+4*dz+1.9); o.rotation_euler=(0,0,-s*.16)
    for d in range(1,nd):
        plate(f'terr{d}',ends[d][0]-.0+.0012,ends[d][0]+.05,.55,z+d*dz+.05,teak,.06,front=1,aft=7.6)
        for s in(1,-1):
            for i in range(3): lounger(X(ends[d][0])+2.6,s*(3.0+i*3.2),z+d*dz+.05,math.pi)
    # lifeboats
    for s in(1,-1):
        for i in range(9):
            x=X(.20)+i*13.2; y=s*(H+.25)
            o=lathe('lb',[(0,-4.6),(.6,-4.4),(1.15,-3.6),(1.45,-2),(1.5,0),(1.45,2),(1.15,3.6),(.6,4.4),(0,4.6)],ora,24); o.rotation_euler=(0,math.pi/2,0); o.location=(x,y-.2*s,z+1.6); o.scale=(1.1,1,1)
            box('lbk',(x,y-.2*s,z+2.75),(5.5,1.7,.5),ivory,.2)
    return dict(L=L,B=B,zt=zt)
