from ship import *
def ocean(size=400,rep=4,wave=1.0,small=.3,res=20,chop=1.1,col_=(.004,.018,.028),rough=.06,wind=14,seed=1,foam=False,loc=(0,0,0)):
    o=mesh('sea',[(0,0,0),(1,0,0),(1,1,0),(0,1,0)],[(0,1,2,3)])
    m=o.modifiers.new('o','OCEAN'); m.geometry_mode='GENERATE'; m.repeat_x=rep; m.repeat_y=rep; m.spatial_size=int(size/ rep); m.size=1
    m.resolution=res; m.viewport_resolution=res; m.wave_scale=wave; m.wave_scale_min=small; m.choppiness=chop; m.wind_velocity=wind; m.random_seed=seed; m.wave_alignment=.35
    if foam: m.use_foam=True; m.foam_layer_name='foam'; m.foam_coverage=foam
    wm=mat('water',col_,rough,ior=1.333,bump=(2.2,.10,.12)); 
    b=wm.node_tree.nodes['Principled BSDF']; b.inputs['Specular IOR Level'].default_value=.55
    if foam:
        n=wm.node_tree.nodes;l=wm.node_tree.links; a=n.new('ShaderNodeAttribute'); a.attribute_name='foam'; mx=n.new('ShaderNodeMix'); mx.data_type='RGBA'
        mr=n.new('ShaderNodeMapRange'); mr.inputs[1].default_value=.05; mr.inputs[2].default_value=.7
        l.new(a.outputs['Fac'],mr.inputs[0]); l.new(mr.outputs[0],mx.inputs[0]); mx.inputs[6].default_value=(*col_,1); mx.inputs[7].default_value=(.6,.62,.6,1); l.new(mx.outputs[2],b.inputs['Base Color'])
    o.data.materials.append(wm); o.location=loc; return o
