import bpy, math, sys, os
from mathutils import Vector
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def setup(w,h,spp=96,transparent=False,exposure=0.0,look='AgX - Medium High Contrast'):
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles
    c.device='CPU'; c.samples=spp; c.use_adaptive_sampling=True; c.adaptive_threshold=0.02
    c.use_denoising=True
    try: c.denoiser='OPENIMAGEDENOISE'
    except Exception as e: print(e)
    c.max_bounces=8; c.transparent_max_bounces=16; c.caustics_reflective=False; c.caustics_refractive=False
    c.sample_clamp_indirect=6
    s.render.resolution_x=w; s.render.resolution_y=h; s.render.resolution_percentage=100
    s.render.film_transparent=transparent
    s.view_settings.view_transform='AgX'
    try: s.view_settings.look=look
    except Exception as e: print('look',e)
    s.view_settings.exposure=exposure
    s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGBA' if transparent else 'RGB'
    return s
def col(o,name=None):
    bpy.context.collection.objects.link(o); return o
def mat(name,base=(.8,.8,.8),rough=.5,metal=0,bump=None,trans=0,ior=1.45,emit=None,estr=0,coat=0,sheen=0):
    m=bpy.data.materials.new(name); 
    try: m.use_nodes=True
    except Exception: pass
    n=m.node_tree.nodes; l=m.node_tree.links
    b=n.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*base,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    b.inputs['IOR'].default_value=ior; b.inputs['Transmission Weight'].default_value=trans
    b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=.15
    b.inputs['Sheen Weight'].default_value=sheen
    if emit: b.inputs['Emission Color'].default_value=(*emit,1); b.inputs['Emission Strength'].default_value=estr
    if bump:
        scale,strength,dist=bump
        t=n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=8
        bp=n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=strength; bp.inputs['Distance'].default_value=dist
        l.new(t.outputs['Fac'] if 'Fac' in t.outputs else t.outputs[0],bp.inputs['Height']); l.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m
def wood(name,a,b_,scale=(1,1,1),rough=.38,coat=.4,ring=2.2,rot=(0,0,0)):
    m=mat(name,a,rough,coat=coat); n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']
    tc=n.new('ShaderNodeTexCoord'); mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=scale; mp.inputs['Rotation'].default_value=rot
    ns=n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=ring; ns.inputs['Detail'].default_value=12; ns.inputs['Roughness'].default_value=.62; ns.inputs['Distortion'].default_value=.6
    cr=n.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position=.36; cr.color_ramp.elements[1].position=.68
    cr.color_ramp.elements[0].color=(*a,1); cr.color_ramp.elements[1].color=(*b_,1)
    out='Fac' if 'Fac' in ns.outputs else ns.outputs[0].name
    l.new(tc.outputs['Object'],mp.inputs['Vector']); l.new(mp.outputs['Vector'],ns.inputs['Vector']); l.new(ns.outputs[out],cr.inputs[0]); l.new(cr.outputs[0],b.inputs['Base Color'])
    bp=n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.08; bp.inputs['Distance'].default_value=.004
    l.new(ns.outputs[out],bp.inputs['Height']); l.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m
def mesh(name,v,f,m=None,smooth=False):
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.update(); o=bpy.data.objects.new(name,me); col(o)
    if m: me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth=True
    return o
def lathe(name,prof,m,seg=128,axis='Z',closed=False):
    """prof: [(r,z)...] revolved. axis Z or Y (Y: z becomes -y depth)."""
    v=[];f=[];n=len(prof)
    for i in range(seg):
        a=2*math.pi*i/seg
        for r,z in prof:
            v.append((r*math.cos(a),r*math.sin(a),z) if axis=='Z' else (r*math.cos(a),z,r*math.sin(a)))
    for i in range(seg):
        j=(i+1)%seg
        for k in range(n if closed else n-1):
            k2=(k+1)%n; f.append((i*n+k,j*n+k,j*n+k2,i*n+k2))
    o=mesh(name,v,f,m,True); 
    import bmesh; bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free()
    return o
def box(name,c,s,m,bev=0,seg=3):
    x,y,z=c; a,b,d=[t/2 for t in s]
    v=[(x+i*a,y+j*b,z+k*d) for i in(-1,1) for j in(-1,1) for k in(-1,1)]
    f=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    o=mesh(name,v,f,m)
    if bev: 
        b_=o.modifiers.new('b','BEVEL'); b_.width=bev; b_.segments=seg
        for p in o.data.polygons: p.use_smooth=True
    return o
def cam(loc,look,lens=50,ortho=None,dof=None,fstop=2.8):
    c=bpy.data.cameras.new('c'); o=col(bpy.data.objects.new('c',c)); o.location=loc
    d=Vector(look)-Vector(loc); o.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); c.lens=lens; c.clip_end=20000
    if ortho: c.type='ORTHO'; c.ortho_scale=ortho
    if dof: c.dof.use_dof=True; c.dof.focus_distance=dof; c.dof.aperture_fstop=fstop
    bpy.context.scene.camera=o; return o
def light(kind,loc,look,energy,color,size=1,size_y=None):
    l=bpy.data.lights.new('l',kind); o=col(bpy.data.objects.new('l',l)); o.location=loc
    o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); l.energy=energy; l.color=color
    if kind=='AREA':
        l.size=size
        if size_y: l.shape='RECTANGLE'; l.size_y=size_y
    if kind=='SUN': l.angle=size
    return o
def world_grad(stops,strength=1):
    """stops by elevation -1..1 → colour"""
    w=bpy.data.worlds.new('w'); bpy.context.scene.world=w
    try: w.use_nodes=True
    except Exception: pass
    n=w.node_tree.nodes; l=w.node_tree.links; bg=n.get('Background') or n.new('ShaderNodeBackground')
    tc=n.new('ShaderNodeTexCoord'); sp=n.new('ShaderNodeSeparateXYZ'); mr=n.new('ShaderNodeMapRange'); mr.inputs[1].default_value=-1; mr.inputs[2].default_value=1
    cr=n.new('ShaderNodeValToRGB'); e=cr.color_ramp.elements
    while len(e)<len(stops): e.new(.5)
    for i,(p,c) in enumerate(stops): e[i].position=(p+1)/2; e[i].color=(*c,1)
    l.new(tc.outputs['Generated'],sp.inputs[0]); l.new(sp.outputs['Z'],mr.inputs[0]); l.new(mr.outputs[0],cr.inputs[0]); l.new(cr.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=strength
    if not any(x.type=='OUTPUT_WORLD' for x in n): n.new('ShaderNodeOutputWorld')
    out=[x for x in n if x.type=='OUTPUT_WORLD'][0]; l.new(bg.outputs[0],out.inputs[0])
    return w
def render(path):
    bpy.context.scene.render.filepath=path; bpy.ops.render.render(write_still=True); print('OK',path)
