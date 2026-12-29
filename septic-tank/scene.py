import bpy, math, os, json, sys, random, time, wave, struct
from mathutils import Vector, Matrix
HERE=os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
ASSETS=os.environ.get('ASSET_DIR',os.path.join(HERE,'assets'))
if not os.path.isdir(ASSETS): ASSETS=os.path.expanduser('~/workspace/veloz-parkir-sendiri/github-render/assets')
OUT=os.environ.get('OUT_DIR',os.path.join(HERE,'out'))
BASE=ASSETS
T0=time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.samples=1; sc.cycles.use_denoising=False
sc.cycles.max_bounces=0; sc.cycles.transparent_max_bounces=2
try:
 sc.cycles.tile_size=1024
except Exception: pass
sc.cycles.device='CPU'; sc.render.use_freestyle=False
sc.render.use_persistent_data=True
sc.render.resolution_x=540; sc.render.resolution_y=960; sc.render.resolution_percentage=100
sc.render.fps=12
if os.environ.get('THREADS'):
 sc.render.threads_mode='FIXED'; sc.render.threads=int(os.environ['THREADS'])
sc.view_settings.view_transform='Standard'
sc.render.image_settings.file_format='PNG'
world=bpy.data.worlds.new('W'); sc.world=world; world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(0.35,0.62,0.95,1)
world.node_tree.nodes['Background'].inputs[1].default_value=1.0

def srgb2lin(c): return tuple(((v+0.055)/1.055)**2.4 if v>0.04045 else v/12.92 for v in c)
def hexc(h):
    h=h.lstrip('#'); return srgb2lin(tuple(int(h[i:i+2],16)/255 for i in (0,2,4)))
# ---- toon emission material: warna * (ambient + diffuse dot(N,L)) , tanpa sampling lampu ----
MATS={}
def mat(name,color,bright=1.0,flat=False):
    key=(name,bright,flat)
    if key in MATS: return MATS[key]
    if isinstance(color,str): color=hexc(color)
    else: color=srgb2lin(color)
    m=bpy.data.materials.new(name); m.use_nodes=True
    nt=m.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial'); em=nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value=bright
    if flat:
        em.inputs['Color'].default_value=(*color,1)
    else:
        # --- checklist paten 5 istilah (pendekatan emission toon, Cycles samples=1) ---
        # 1 Procedural Noise, 2 Bump Mapping (normal diganggu noise), 3 Roughness Map
        # (specular Blinn: logam kinclong, kain kusam, divariasi noise),
        # 4 Ambient Occlusion (pointiness: celah gelap), 5 Directional Shadow
        # (arah cahaya tetap di bawah + bayangan geometri searah di scene).
        nm=name.lower()
        # noise_amt, noise_scale, ruang, bump, spec_strength, spec_exponent
        if 'wall' in nm or 'towerw' in nm: cfg=(0.58,1.4,'world',0.85,0.04,8)
        elif nm=='road': cfg=(0.85,2.2,'world',0.6,0.09,14)
        elif nm in ('conc','dconc'): cfg=(0.6,1.8,'world',0.7,0.03,8)
        elif nm=='deadgrass': cfg=(0.7,0.9,'world',0.5,0.0,8)
        elif 'roof' in nm: cfg=(0.38,1.6,'world',0.45,0.1,20)
        elif 'door' in nm: cfg=(0.32,2.0,'world',0.42,0.08,16)
        elif nm in ('vine','bush','bark'): cfg=(0.52,2.4,'world',0.62,0.0,8)
        elif nm=='pole': cfg=(0.18,3.0,'world',0.15,1.05,55)
        elif nm=='carred': cfg=(0.12,2.0,'object',0.1,1.0,60)
        elif nm=='carglass': cfg=(0.06,2.0,'object',0.05,0.92,120)
        elif nm=='solar': cfg=(0.16,3.0,'object',0.1,1.25,55)
        elif nm=='senter': cfg=(0.12,3.0,'object',0.12,0.72,70)
        elif nm=='timer': cfg=(0.16,3.0,'object',0.2,0.38,40)
        elif any(k in nm for k in ('top','shirt','pants','peci','topi','sandal')): cfg=(0.3,9.0,'object',0.55,0.02,6)
        elif 'skin' in nm: cfg=(0.08,7.0,'object',0.12,0.15,24)
        elif 'hair' in nm or 'brow' in nm: cfg=(0.2,10.0,'object',0.42,0.22,30)
        elif nm=='cat': cfg=(0.16,8.0,'object',0.32,0.05,10)
        elif nm=='dash': cfg=(0.28,3.0,'world',0.3,0.02,8)
        else: cfg=(0.14,3.0,'world',0.22,0.07,16)
        noise_amt,noise_scale,noise_space,bump_amt,spec_str,spec_exp=cfg
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        # 1) Procedural Noise
        noise=nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=noise_scale
        noise.inputs['Detail'].default_value=3.0
        noise.inputs['Roughness'].default_value=0.72
        if noise_space=='world':
            nt.links.new(geo.outputs['Position'],noise.inputs['Vector'])
        else:
            tc=nt.nodes.new('ShaderNodeTexCoord')
            nt.links.new(tc.outputs['Object'],noise.inputs['Vector'])
        nfac=nt.nodes.new('ShaderNodeMath'); nfac.operation='MULTIPLY_ADD'
        nfac.inputs[1].default_value=noise_amt; nfac.inputs[2].default_value=1.0-noise_amt/2
        nt.links.new(noise.outputs['Fac'],nfac.inputs[0])
        # 2) Bump Mapping semu: normal diganggu turunan noise (ukiran/serat)
        sub=nt.nodes.new('ShaderNodeVectorMath'); sub.operation='SUBTRACT'
        sub.inputs[1].default_value=(0.5,0.5,0.5)
        nt.links.new(noise.outputs['Color'],sub.inputs[0])
        scl=nt.nodes.new('ShaderNodeVectorMath'); scl.operation='SCALE'
        scl.inputs['Scale'].default_value=bump_amt
        nt.links.new(sub.outputs['Vector'],scl.inputs[0])
        addn=nt.nodes.new('ShaderNodeVectorMath'); addn.operation='ADD'
        nt.links.new(geo.outputs['Normal'],addn.inputs[0])
        nt.links.new(scl.outputs['Vector'],addn.inputs[1])
        nrm=nt.nodes.new('ShaderNodeVectorMath'); nrm.operation='NORMALIZE'
        nt.links.new(addn.outputs['Vector'],nrm.inputs[0])
        # arah cahaya tetap (dasar Directional Shadow)
        comb=nt.nodes.new('ShaderNodeCombineXYZ')
        comb.inputs['X'].default_value=-0.35; comb.inputs['Y'].default_value=-0.55; comb.inputs['Z'].default_value=0.76
        dot=nt.nodes.new('ShaderNodeVectorMath'); dot.operation='DOT_PRODUCT'
        nt.links.new(nrm.outputs['Vector'],dot.inputs[0]); nt.links.new(comb.outputs['Vector'],dot.inputs[1])
        ma=nt.nodes.new('ShaderNodeMath'); ma.operation='MULTIPLY_ADD'
        ma.inputs[1].default_value=0.55; ma.inputs[2].default_value=0.62
        nt.links.new(dot.outputs['Value'],ma.inputs[0])
        clamp=nt.nodes.new('ShaderNodeMath'); clamp.operation='MINIMUM'; clamp.inputs[1].default_value=1.18
        nt.links.new(ma.outputs['Value'],clamp.inputs[0])
        # gabung diffuse * noise
        shade=nt.nodes.new('ShaderNodeMath'); shade.operation='MULTIPLY'
        nt.links.new(clamp.outputs['Value'],shade.inputs[0])
        nt.links.new(nfac.outputs['Value'],shade.inputs[1])
        # 4) Ambient Occlusion dari pointiness (celah/sudut dalam gelap)
        ao=nt.nodes.new('ShaderNodeMath'); ao.operation='MULTIPLY_ADD'
        ao.inputs[1].default_value=0.34; ao.inputs[2].default_value=0.83
        nt.links.new(geo.outputs['Pointiness'],ao.inputs[0])
        aoclamp=nt.nodes.new('ShaderNodeMath'); aoclamp.operation='MINIMUM'; aoclamp.inputs[1].default_value=1.05
        nt.links.new(ao.outputs['Value'],aoclamp.inputs[0])
        shade2=nt.nodes.new('ShaderNodeMath'); shade2.operation='MULTIPLY'
        nt.links.new(shade.outputs['Value'],shade2.inputs[0])
        nt.links.new(aoclamp.outputs['Value'],shade2.inputs[1])
        mix=nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY'; mix.inputs['Fac'].default_value=1.0
        mix.inputs['Color1'].default_value=(*color,1)
        nt.links.new(shade2.outputs['Value'],mix.inputs['Color2'])
        # 3) Roughness Map semu: specular Blinn, kekuatan/ketajaman per material,
        #    divariasi noise (peta roughness) -> logam kinclong, kain kusam
        negv=nt.nodes.new('ShaderNodeVectorMath'); negv.operation='SCALE'
        negv.inputs['Scale'].default_value=-1.0
        nt.links.new(geo.outputs['Incoming'],negv.inputs[0])
        half=nt.nodes.new('ShaderNodeVectorMath'); half.operation='ADD'
        nt.links.new(comb.outputs['Vector'],half.inputs[0])
        nt.links.new(negv.outputs['Vector'],half.inputs[1])
        halfn=nt.nodes.new('ShaderNodeVectorMath'); halfn.operation='NORMALIZE'
        nt.links.new(half.outputs['Vector'],halfn.inputs[0])
        sdot=nt.nodes.new('ShaderNodeVectorMath'); sdot.operation='DOT_PRODUCT'
        nt.links.new(nrm.outputs['Vector'],sdot.inputs[0])
        nt.links.new(halfn.outputs['Vector'],sdot.inputs[1])
        smax=nt.nodes.new('ShaderNodeMath'); smax.operation='MAXIMUM'; smax.inputs[1].default_value=0.0
        nt.links.new(sdot.outputs['Value'],smax.inputs[0])
        spow=nt.nodes.new('ShaderNodeMath'); spow.operation='POWER'
        spow.inputs[1].default_value=float(spec_exp)
        nt.links.new(smax.outputs['Value'],spow.inputs[0])
        rvar=nt.nodes.new('ShaderNodeMath'); rvar.operation='MULTIPLY_ADD'
        rvar.inputs[1].default_value=-0.85; rvar.inputs[2].default_value=1.28
        nt.links.new(noise.outputs['Fac'],rvar.inputs[0])
        smul=nt.nodes.new('ShaderNodeMath'); smul.operation='MULTIPLY'
        smul.inputs[1].default_value=spec_str
        nt.links.new(spow.outputs['Value'],smul.inputs[0])
        smul2=nt.nodes.new('ShaderNodeMath'); smul2.operation='MULTIPLY'
        nt.links.new(smul.outputs['Value'],smul2.inputs[0])
        nt.links.new(rvar.outputs['Value'],smul2.inputs[1])
        addspec=nt.nodes.new('ShaderNodeMixRGB'); addspec.blend_type='ADD'
        addspec.inputs['Color2'].default_value=(0.9,0.86,0.76,1)
        nt.links.new(mix.outputs['Color'],addspec.inputs['Color1'])
        nt.links.new(smul2.outputs['Value'],addspec.inputs['Fac'])
        nt.links.new(addspec.outputs['Color'],em.inputs['Color'])
    nt.links.new(em.outputs['Emission'],out.inputs['Surface'])
    MATS[key]=m; return m
def outline_mat():
    if 'OUTLINE' in MATS: return MATS['OUTLINE']
    m=bpy.data.materials.new('outline'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial')
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    mix=nt.nodes.new('ShaderNodeMixShader')
    transp=nt.nodes.new('ShaderNodeBsdfTransparent')
    em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value=(0,0,0,1); em.inputs['Strength'].default_value=1.0
    # shell terbalik: sisi menghadap kamera = backfacing -> transparan; rim siluet -> hitam
    nt.links.new(geo.outputs['Backfacing'],mix.inputs['Fac'])
    nt.links.new(em.outputs['Emission'],mix.inputs[1])
    nt.links.new(transp.outputs['BSDF'],mix.inputs[2])
    nt.links.new(mix.outputs['Shader'],out.inputs['Surface'])
    MATS['OUTLINE']=m; return m
OUTLINE=outline_mat()

# ---- shared unit meshes (data API, cepat) ----
def sphere_mesh(seg=20,rings=14):
    verts=[]; faces=[]
    for r in range(rings+1):
        phi=math.pi*r/rings
        for s in range(seg):
            th=2*math.pi*s/seg
            verts.append((math.sin(phi)*math.cos(th),math.sin(phi)*math.sin(th),math.cos(phi)))
    for r in range(rings):
        for s in range(seg):
            a=r*seg+s; b=r*seg+(s+1)%seg; c=(r+1)*seg+s; d=(r+1)*seg+(s+1)%seg
            faces.append((a,c,d,b))
    me=bpy.data.meshes.new('sph'); me.from_pydata(verts,[],faces); me.update()
    for p in me.polygons: p.use_smooth=True
    return me
def box_mesh():
    v=[(-.5,-.5,-.5),(.5,-.5,-.5),(.5,.5,-.5),(-.5,.5,-.5),(-.5,-.5,.5),(.5,-.5,.5),(.5,.5,.5),(-.5,.5,.5)]
    f=[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
    me=bpy.data.meshes.new('box'); me.from_pydata(v,[],f); me.update(); return me
def cyl_mesh(seg=14):
    verts=[]; faces=[]
    for z in (-.5,.5):
        for s in range(seg):
            th=2*math.pi*s/seg; verts.append((math.cos(th),math.sin(th),z))
    verts.append((0,0,-.5)); verts.append((0,0,.5))
    for s in range(seg):
        n=(s+1)%seg; faces.append((s,n,seg+n,seg+s))
        faces.append((2*seg,n,s)); faces.append((2*seg+1,seg+s,seg+n))
    me=bpy.data.meshes.new('cyl'); me.from_pydata(verts,[],faces); me.update()
    for p in me.polygons: p.use_smooth=True
    return me
def cone_mesh(seg=14):
    verts=[(math.cos(2*math.pi*s/seg),math.sin(2*math.pi*s/seg),-.5) for s in range(seg)]
    verts.append((0,0,.5)); verts.append((0,0,-.5)); faces=[]
    for s in range(seg):
        n=(s+1)%seg; faces.append((s,n,seg)); faces.append((seg+1,n,s))
    me=bpy.data.meshes.new('cone'); me.from_pydata(verts,[],faces); me.update()
    for p in me.polygons: p.use_smooth=True
    return me
SPH=sphere_mesh(); BOX=box_mesh(); CYL=cyl_mesh(); CONE=cone_mesh()
def obj(mesh,name,loc,scale,material,parent=None,rot=(0,0,0),outline=0):
    outline=0  # perintah bos 30 Des: HAPUS outline dunia kota hantu (tanpa inverted-hull/Freestyle)
    o=bpy.data.objects.new(name,mesh); o.location=loc; o.scale=scale; o.rotation_euler=rot
    bpy.context.collection.objects.link(o)
    if material:
        if len(mesh.materials)==0 or o.data is not mesh: pass
        # material per-object agar mesh bersama bisa beda warna
        if len(o.material_slots)==0:
            o.data=o.data.copy() if False else o.data
        # pakai slot material object-link
        ms=o.material_slots
        # trik: tambahkan slot lewat data bersama tidak aman; gunakan material override via slot link OBJECT
        # Blender: slot baru hanya bisa dari data; jadi copy mesh bila material beda dari slot pertama
        if len(mesh.materials)>0 and mesh.materials[0] is material:
            pass
        else:
            o.data=mesh.copy(); o.data.materials.clear(); o.data.materials.append(material)
            if outline: o.data.materials.append(OUTLINE)
    if outline:
        mod=o.modifiers.new('ink','SOLIDIFY'); mod.thickness=outline; mod.offset=1.0
        mod.use_flip_normals=True; mod.material_offset=1; mod.use_rim=False
    if parent: o.parent=parent
    return o
def empty(name,loc,parent=None):
    o=bpy.data.objects.new(name,None); o.location=loc
    bpy.context.collection.objects.link(o)
    if parent: o.parent=parent
    return o
def sph(name,loc,scale,m,parent=None,outline=0.07,rot=(0,0,0)): return obj(SPH,name,loc,scale,m,parent,rot,outline)
def box(name,loc,size,m,parent=None,rot=(0,0,0),outline=0): return obj(BOX,name,loc,size,m,parent,rot,outline)
def cyl(name,loc,r,h,m,parent=None,rot=(0,0,0),outline=0): return obj(CYL,name,loc,(r,r,h),m,parent,rot,outline)
def cone(name,loc,r,h,m,parent=None,rot=(0,0,0),outline=0): return obj(CONE,name,loc,(r,r,h),m,parent,rot,outline)

# ===== PALET KOTA HIDUP SIANG =====
ROAD=mat('road',(0.055,0.055,0.06)); BLACK=mat('black',(0.02,0.02,0.02),flat=True)
WHITE=mat('white',(0.96,0.96,0.94)); CONC=mat('conc',(0.62,0.63,0.65)); DCONC=mat('dconc',(0.42,0.43,0.45))
GRASS=mat('deadgrass',(0.16,0.48,0.16)); LEAF=mat('bush',(0.13,0.5,0.18)); LEAF2=mat('vine',(0.2,0.62,0.22))
BARK=mat('bark',(0.38,0.26,0.16)); GLASS=mat('carglass',(0.35,0.62,0.82),1.05)
SHADOW=mat('dirshadow',(0.03,0.05,0.05),flat=True)
def dir_shadow(x,y,sx,sy,z=0.035,parent=None):
    return sph('dirshadow',(x,y,z),(sx,sy,0.02),SHADOW,parent,outline=0,rot=(0,0,-0.57))
# tanah rumput, area parkir aspal hitam, trotoar, jalan depan
box('ground',(0,6,-0.08),(60,60,0.12),GRASS)
box('parking',(0,8.5,0.01),(17,11,0.05),ROAD)
box('sidewalk',(0,1.6,0.05),(17,2.6,0.1),CONC)
box('roadfront',(0,-2.6,0.01),(30,5,0.05),ROAD)
for x in range(-14,16,4): box('dash',(x,-2.6,0.05),(1.7,0.16,0.02),mat('dash',(0.9,0.9,0.8)))
# garis petak parkir putih
for i in range(6):
    x=-7.5+i*3.0
    box('bayline',(x,8.5,0.05),(0.14,9.6,0.02),WHITE)
box('bayback',(0,13.3,0.05),(15.2,0.14,0.02),WHITE)
# sensor/garis target menyala (objek sorotan)
glowline=box('glowline',(1.5,8.5,0.07),(0.22,9.6,0.03),mat('glowline',(0.2,0.95,0.5),1.6,flat=True))
glowline.hide_render=True
# bangunan belakang menghadap kamera/jalan (-Y), terawat siang
def building(x,w,h,wallc,sign,roofc):
    g=empty('bld',(x,17.5,0))
    box('bldshadow',(0.9,0.6,0.02),(w+1.6,5.5,0.03),SHADOW,g)
    box('walls',(0,0,h/2),(w,4.5,h),mat('wall'+sign,wallc),g)
    box('roofslab',(0,0,h+0.22),(w+0.6,5.1,0.45),mat('roof'+sign,roofc),g)
    box('door',(0,-2.3,1.05),(1.1,0.1,2.1),mat('door'+sign,(0.32,0.2,0.12)),g)
    box('step',(0,-2.75,0.09),(1.6,0.8,0.18),CONC,g)
    rows=max(1,int(h//2.7)); cols=max(2,int(w//2.0))
    for r in range(rows):
        for c in range(cols):
            wx=-w/2+(c+0.5)*(w/cols); wz=2.3+r*2.7
            if wz>h-0.7: continue
            if r==0 and abs(wx)<1.2: continue
            box('win',(wx,-2.3,wz),(1.0,0.09,1.3),GLASS,g)
            box('winbar',(wx,-2.36,wz),(0.07,0.05,1.3),WHITE,g)
    box('signboard',(0,-2.45,h-0.6),(w*0.82,0.14,0.9),mat('signb'+sign,(0.08,0.35,0.65)),g)
    cu=bpy.data.curves.new('sign','FONT'); cu.body=sign; cu.size=0.52; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.extrude=0.01
    o=bpy.data.objects.new('sign',cu); o.location=(0,-2.56,h-0.6)
    o.rotation_euler=(math.radians(90),0,0)
    cu.materials.append(WHITE); bpy.context.collection.objects.link(o); o.parent=g
    return g
building(-8.5,7,7.5,(0.92,0.82,0.62),'TOKO',(0.75,0.3,0.2))
building(-2.8,5.5,9.5,(0.75,0.85,0.95),'KANTOR',(0.25,0.35,0.6))
building(2.8,5.5,8,(0.95,0.78,0.68),'WARUNG',(0.8,0.45,0.15))
building(8.5,7,6.5,(0.82,0.92,0.75),'SEKOLAH',(0.3,0.55,0.3))
# pohon Desa Sei Rotan: batang lurus berakar, cabang, tajuk bulat rimbun
def desa_tree(x,y,s=1.0):
    g=empty('desatree',(x,y,0)); dir_shadow(0.6,0.8,1.1*s,1.5*s,parent=g)
    cyl('trunk',(0,0,1.6*s),0.2*s,3.2*s,BARK,g)
    for ang in (0.7,2.4,4.0,5.5):
        cyl('branch',(math.sin(ang)*0.7*s,math.cos(ang)*0.7*s,3.5*s),0.08*s,1.8*s,BARK,g,rot=(math.cos(ang)*0.75,math.sin(ang)*0.75,0))
    for dx,dy,dz,r in [(0,0,4.6,1.55),(-1.0,0.3,4.1,1.05),(1.0,-0.2,4.2,1.1),(0.2,0.9,4.3,1.0),(-0.3,-0.9,4.25,0.95)]:
        sph('canopy',(dx*s,dy*s,dz*s),(r*s,r*s,r*0.85*s),LEAF if dx==0 else LEAF2,g)
    return g
# kelapa gaya TreeGen (GLB TreeGen tidak tersimpan; bentuk kode: batang melengkung, pelepah, buah)
def coconut(x,y,s=1.0,lean=0.35):
    g=empty('kelapa',(x,y,0)); dir_shadow(0.7,0.9,0.9*s,1.4*s,parent=g)
    px=0.0
    for i in range(6):
        z=(0.55+i*0.95)*s; px+=lean*0.16*s*i*0.35
        cyl('coco_trunk',(px,0,z),0.17*s,1.05*s,BARK,g,rot=(0,-lean*0.22,0))
    top=(px+lean*0.5*s,0,6.1*s)
    for i in range(9):
        ang=i*2*math.pi/9
        fx=top[0]+math.sin(ang)*1.55*s; fy=math.cos(ang)*1.55*s
        sph('frond',(fx,fy,top[2]-0.35*s),(0.28*s,1.55*s,0.1*s),LEAF2,g,rot=(math.radians(38)*math.cos(ang),-math.radians(38)*math.sin(ang),-ang))
    for dx,dy in [(-0.3,0.15),(0.3,0.1),(0,-0.32)]:
        sph('coco_fruit',(top[0]+dx*s,dy*s,top[2]-0.45*s),(0.24*s,0.24*s,0.28*s),mat('coco',(0.45,0.62,0.2)),g)
    return g
coconut(-7.6,4.2,0.95,0.5); coconut(7.8,12.5,1.05,-0.45); coconut(-8.2,13.0,0.85,0.4)
desa_tree(7.6,3.6,0.95); desa_tree(-6.2,14.2,0.8); desa_tree(6.4,14.4,0.85)
for x,y in [(-4.6,14.6),(4.8,14.6),(-6.8,14.6),(6.9,14.6)]:
    sph('bush',(x,y,0.42),(0.75,0.6,0.45),LEAF)
# lampu taman siang (mati), tiang logam kinclong
for sx in (-6.5,6.5):
    dir_shadow(sx+0.3,5.6,0.3,0.6,z=0.09)
    cyl('lampole',(sx,5.0,2.0),0.07,4.0,mat('pole',(0.55,0.58,0.62)))
    sph('lampglobe',(sx,5.0,4.15),(0.26,0.26,0.26),mat('lampglobe',(0.95,0.97,1.0),1.05,flat=True))
# awan + matahari siang
sph('sun',(13,34,17),(1.8,0.5,1.8),mat('sun',(1.0,0.9,0.45),1.5,flat=True))
for cx,cz,s in [(-11,15,1.4),(-3,17,1.0),(7,16,1.25),(14,14,0.9)]:
    for dx in (-1.2,0,1.2):
        sph('cloud',(cx+dx*s,36,cz+ (0.3 if dx==0 else 0)),(1.35*s,0.5,0.62*s),mat('cloud',(1,1,1),1.08,flat=True))
cam_data=bpy.data.cameras.new('cam'); cam=bpy.data.objects.new('cam',cam_data)
bpy.context.collection.objects.link(cam); sc.camera=cam; cam_data.lens=30
# ===== KARAKTER BUATAN BOS (karakter-bos.json) =====
BOS=json.load(open(BASE+'/karakter-bos.json'))['karakter']
PARAM={p['nama']:p for p in BOS}
def character(name):
    p=PARAM[name]
    skin=mat(name+'skin',p['skin'],1.12); hair=mat(name+'hair',p['hairColor'],1.05)
    top=mat(name+'top',p['topColor'],1.12); pants=mat(name+'pants',p['pants'],1.05)
    sandal=mat(name+'sandal',p['sandal']); accent=mat(name+'accent',p.get('accent','#FFFFFF'),1.15)
    root=empty(name,(0,-60,0))
    # bayangan directional+AO kontak: tidak ikut rotasi badan, arah tetap dunia
    shadow=dir_shadow(0,-60,0.46,0.78,z=0.065)
    body=empty(name+'body',(0,0,0),root)  # goyang/bob
    bw=p['bodyWidth']; bh=p['bodyHeight']
    # kaki: pivot pinggul -> paha -> pivot lutut -> betis + sandal
    legs={}
    for side,sx in (('L',-0.17),('R',0.17)):
        hip=empty(name+'hip'+side,(sx,0,0.66*bh),body)
        cyl('thigh',(0,0,-0.19),0.085,0.40,pants,hip,outline=0.16)
        knee=empty(name+'knee'+side,(0,0,-0.40),hip)
        cyl('shin',(0,0,-0.17),0.07,0.36,pants,knee,outline=0.18)
        box('sandal',(0,0.07,-0.365),(0.17,0.34,0.07),sandal,knee,outline=0.12)
        sph('toes',(0,0.2,-0.335),(0.075,0.07,0.065),skin,knee,outline=0.15)
        legs[side]=(hip,knee)
    # badan kapsul
    sph('torso',(0,0,0.98*bh),(0.37*bw,0.29,0.42*bh),top,body,outline=0.05)
    cyl('torsocore',(0,0,0.98*bh),0.33*bw,0.55*bh,top,body,outline=0.055)
    if p['topStyle']=='kemeja':
        shirt=mat(name+'shirt',p['shirtColor'],1.1)
        box('kemejapanel',(0,0.30,1.0*bh),(0.34,0.07,0.62*bh),shirt,body,outline=0.1)
        for i in range(3):
            sph('button',(0,0.35,(1.22-i*0.2)*bh),(0.065,0.03,0.065),accent,body,outline=0)
        box('pocket',(0.2,0.31,1.12*bh),(0.16,0.05,0.16),accent,body,outline=0.1)
        box('collar',(0,0.16,1.38*bh),(0.4,0.3,0.1),shirt,body,outline=0.1)
    else:
        obj(CYL,'kaosstripe',(0,0,0.86*bh),(0.375*bw,0.3,0.13),accent,body,(0,0,0),0.05)
        sph('kaosdot',(0,0.33,1.12*bh),(0.09,0.04,0.09),accent,body,outline=0)
    # lengan: pivot bahu -> lengan atas (sleeve) -> pivot siku -> lengan bawah + tangan
    arms={}
    al=p['armLength']
    for side,sx in (('L',-0.47*bw),('R',0.47*bw)):
        sh=empty(name+'sh'+side,(sx,0,1.24*bh),body)
        cyl('upperarm',(0,0,-0.15*al),0.075,0.32*al,top,sh,outline=0.17)
        el=empty(name+'el'+side,(0,0,-0.31*al),sh)
        fore_mat=top if p['topStyle']=='kemeja' else skin
        cyl('forearm',(0,0,-0.13*al),0.06,0.28*al,fore_mat,el,outline=0.2)
        sph('hand',(0,0.01,-0.3*al),(0.09,0.09,0.1),skin,el,outline=0.13)
        arms[side]=(sh,el)
    # kepala pivot leher
    hs=p['headSize']
    head=empty(name+'headpiv',(0,0,1.42*bh),body)
    sph('head',(0,0,0.34*hs),(0.56*hs,0.52*hs,0.56*hs),skin,head,outline=0.035)
    for sx in (-0.56*hs,0.56*hs): sph('ear',(sx,0,0.3*hs),(0.1,0.08,0.13),skin,head,outline=0.1)
    # rambut sesuai gaya bos
    if p['hairStyle']=='panjang':  # Nara
        sph('hairtop',(0,-0.1,0.52*hs),(0.6*hs,0.55*hs,0.52*hs),hair,head,outline=0.035)
        sph('fringe',(0,0.34*hs,0.72*hs),(0.46*hs,0.22,0.2),hair,head,outline=0.05)
        sph('hairback',(0,-0.48*hs,-0.18),(0.52*hs,0.16,0.68),hair,head,outline=0.065)
        for sx in (-0.55*hs,0.55*hs):
            sph('hairside',(sx*0.92,-0.18,-0.12),(0.14,0.2,0.55),hair,head,outline=0.07)
        sph('hairtie',(0.42*hs,0.3*hs,0.72*hs),(0.09,0.09,0.09),mat(name+'tie','#F2A7C3',1.15),head,outline=0.1)
    elif p['hairStyle']=='mohawk':  # Dimas
        sph('hairbase',(0,-0.12,0.5*hs),(0.58*hs,0.53*hs,0.5*hs),hair,head,outline=0.035)
        for i in range(5):
            yy=-0.34+i*0.17
            sph('mohawk',(0,yy,1.08*hs-abs(i-2)*0.06),(0.1,0.13,0.26),hair,head,outline=0.09)
    else:  # pendek putih Pak RT
        sph('hairtop',(0,-0.14,0.5*hs),(0.59*hs,0.54*hs,0.52*hs),hair,head,outline=0.035)
        for sx in (-0.52*hs,0.52*hs):
            sph('hairside',(sx,-0.05,0.42*hs),(0.14,0.3,0.3),hair,head,outline=0.07)
    # headwear
    if p['headwear']=='peci':
        pm=mat(name+'peci',p['headwearColor'],1.05)
        cyl('peci',(0,0,0.86*hs),0.42*hs,0.3,pm,head,outline=0.04)
        sph('pecitop',(0,0,0.99*hs),(0.42*hs,0.42*hs,0.1),pm,head,outline=0.05)
    elif p['headwear']=='topi':
        tm=mat(name+'topi',p['headwearColor'],1.12)
        sph('cap',(0,0.04,0.7*hs),(0.54*hs,0.52*hs,0.27),tm,head,outline=0.04)
        box('brim',(0,0.56*hs,0.66*hs),(0.58,0.36,0.06),tm,head,outline=0.1)
        sph('capbtn',(0,0,1.02*hs),(0.08,0.08,0.06),accent,head,outline=0.1)
    # wajah: mata besar, blush 0.55, mulut lubang tertawa (bisa buka-tutup)
    eyes=[]; pupils=[]; brows=[]; dots=[]
    for sx in (-0.21,0.21):
        eyes.append(sph('eyewhite',(sx,0.47*hs,0.4*hs),(0.135,0.07,0.175),mat('eyewhite',(1,1,1),1.15,flat=True),head,outline=0.06))
        pupils.append(sph('pupil',(sx,0.53*hs,0.4*hs),(0.068,0.04,0.095),BLACK,head,outline=0))
        dots.append(sph('eyedot',(sx+0.028,0.56*hs,0.47*hs),(0.024,0.015,0.03),mat('dot',(1,1,1),1.4,flat=True),head,outline=0))
        brows.append(box('brow',(sx,0.48*hs,0.64*hs),(0.19,0.065,0.055),mat(name+'brow',p['hairColor']),head,rot=(0,0,0.12 if sx<0 else -0.12),outline=0))
        sph('blush',(sx*1.9,0.44*hs,0.18*hs),(0.1,0.04,0.065),mat(name+'blush',(0.98,0.5,0.48),1.1),head,outline=0)
    sph('nose',(0,0.53*hs,0.27*hs),(0.065,0.04,0.06),skin,head,outline=0.15)
    mouth=sph('mouthhole',(0,0.5*hs,0.1*hs),(0.13,0.05,0.07),mat(name+'mouth',(0.35,0.05,0.08),flat=True),head,outline=0.12)
    tongue=sph('tongue',(0,0.52*hs,0.05*hs),(0.08,0.03,0.035),mat(name+'tongue',(0.95,0.4,0.45),1.1),head,outline=0)
    return dict(root=root,body=body,head=head,arms=arms,legs=legs,mouth=mouth,tongue=tongue,name=name,eyes=eyes,pupils=pupils,brows=brows,dots=dots,hs=hs,shadow=shadow)
CH={'nara':character('Nara'),'dimas':character('Dimas'),'pakrt':character('Pak RT')}
# ===== LABEL OBJEK =====
LABELS={}
def label(key,text,pos,scale=1.0):
    g=empty('label_'+key,pos)
    box('labelboard',(0,0,0),(0.34*len(text)*scale,0.06,0.52*scale),mat('labelb',(0.05,0.25,0.55),1.15,flat=True),g)
    cu=bpy.data.curves.new('label','FONT'); cu.body=text; cu.size=0.34*scale; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.extrude=0.008
    o=bpy.data.objects.new('labeltext',cu); o.location=(0,-0.05,0); o.rotation_euler=(math.radians(90),0,0)
    cu.materials.append(mat('labelt',(1,1,1),1.3,flat=True)); bpy.context.collection.objects.link(o); o.parent=g
    g.hide_render=True
    for ch in g.children: ch.hide_render=True
    LABELS[key]=g; return g
label('veloz','VELOZ',(3.6,6.2,2.7),0.62)
label('sensor','SENSOR',(2.45,5.5,1.7),0.55)
label('kamera','KAMERA PARKIR',(2.55,5.7,2.5),0.52)
label('garis','GARIS PARKIR',(4.0,5.4,0.9),0.55)
label('beat','MOTOR BEAT',(-3.3,3.6,2.05),0.6)
label('standar','STANDAR',(-4.9,3.7,1.0),0.58)
def show_label(key):
    for k,g in LABELS.items():
        g.hide_render=(k!=key)
        for ch in g.children: ch.hide_render=(k!=key)

# ===== POSE-TO-POSE =====
def elbow_deg(d): return math.radians(max(25.0,min(100.0,d)))
def pose(key,pos,yaw,armL=(0,8,35),armR=(0,-8,35),mouth=(0.13,0.07),brow=0.0,eye=1.0,hyaw=0.0,hpitch=0.0,lean=0.0,legs=None):
    c=CH[key]
    c['root'].location=pos; c['root'].rotation_euler=(0,0,math.radians(yaw))
    c['shadow'].location=(pos[0]+0.32,pos[1]+0.45,0.065)
    c['body'].rotation_euler=(math.radians(lean),0,0); c['body'].location=(0,0,0)
    for side,arm in (('L',armL),('R',armR)):
        sh,el=c['arms'][side]
        sh.rotation_euler=(math.radians(arm[0]),0,math.radians(arm[1]))
        el.rotation_euler=(elbow_deg(arm[2]),0,0)
    for side in ('L','R'):
        hip,knee=c['legs'][side]
        if legs: hip.rotation_euler=(math.radians(legs[0]),0,0); knee.rotation_euler=(math.radians(legs[1]),0,0)
        else: hip.rotation_euler=(0,0,0); knee.rotation_euler=(0,0,0)
    c['head'].rotation_euler=(math.radians(hpitch),0,math.radians(hyaw))
    c['mouth'].scale=(mouth[0],0.055,mouth[1])
    c['tongue'].scale=(mouth[0]*0.62,0.03,max(0.02,mouth[1]*0.5))
    for i,b in enumerate(c['brows']):
        b.rotation_euler=(0,0,(0.12+brow) if i==0 else (-0.12-brow))
        b.location.z=0.64*c['hs']+(0.07 if brow>0.25 else 0)
    for e in c['eyes']: e.scale=(0.135,0.07,0.175*eye)
    for p in c['pupils']: p.scale=(0.068,0.04,0.095*eye)
def hide_char(key,hide=True):
    c=CH[key]; c['root'].location=(0,-60,0); c['shadow'].location=(0,-60,0.065)
def look(pos,target):
    cam.location=pos
    d=Vector(target)-Vector(pos)
    cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
WIDE=((0,-8.0,3.4),(0,6.0,1.8)); MED=((0,-4.6,2.1),(0,1.9,1.45))
# posisi trio di trotoar
PN=(-1.55,1.7,0); PD=(0.0,1.55,0); PP=(1.55,1.7,0)
CALM_L=(2,10,35); CALM_R=(2,-10,35)
def trio(nara=None,dimas=None,pakrt=None):
    # default: ketiganya menatap Veloz (+Y), pose tenang jelas
    pose('nara',PN,18,CALM_L,CALM_R,mouth=(0.12,0.05),hyaw=-14)
    pose('dimas',PD,4,CALM_L,CALM_R,mouth=(0.12,0.05),hyaw=-4)
    pose('pakrt',PP,-18,CALM_L,CALM_R,mouth=(0.12,0.05),hyaw=14)
    if nara: pose('nara',*nara)
    if dimas: pose('dimas',*dimas)
    if pakrt: pose('pakrt',*pakrt)
def set_veloz(x,y,yaw): veloz.location=(x,y,0); veloz.rotation_euler=(0,0,math.radians(yaw))
def set_beat(x,y,yaw,roll=0.0,z=0.0):
    beat.location=(x,y,z); beat.rotation_euler=(math.radians(roll),0,math.radians(yaw))
SHOTS=[]
# ===== HALAMAN RUMAH DI KOTA HIDUP =====
# sembunyikan petak parkir Veloz lama, ganti halaman rumput berlubang galian
for o in list(bpy.data.objects):
    if o.name.startswith(('bayline','bayback','glowline','parking')):
        o.hide_render=True
    if o.name=='ground': o.location.z=-1.85
SOIL=mat('soilwall',(0.42,0.29,0.17)); DSOIL=mat('soilwall2',(0.3,0.2,0.12))
MUD=mat('mudwall',(0.36,0.25,0.15)); WATER=mat('water',(0.15,0.55,0.95),1.15)
BRICK=mat('brickwall',(0.72,0.3,0.18)); BRICK2=mat('brickwall2',(0.62,0.24,0.15))
MORTAR=mat('mortarconc',(0.82,0.8,0.74)); GRAVEL=mat('gravelconc',(0.55,0.55,0.58))
SAND=mat('sandconc',(0.88,0.76,0.5)); PIPE=mat('pipepole',(0.92,0.92,0.9))
PIPEB=mat('pipeblue',(0.15,0.45,0.9)); LID=mat('lidconc',(0.68,0.69,0.71))
G={}
def grp(name,o):
    G.setdefault(name,[]).append(o); return o
def show(*names):
    for n,objs in G.items():
        h=n not in names
        for o in objs:
            o.hide_render=h
            for ch in o.children_recursive: ch.hide_render=h
# halaman rumput dengan lubang galian di tengah (0,4.2) ukuran 3.6x2.8
box('yardL',(-4.9,3.4,0.04),(6.2,9.6,0.1),GRASS)
box('yardR',(4.9,3.4,0.04),(6.2,9.6,0.1),GRASS)
box('yardF',(0,0.85,0.04),(3.6,3.9,0.1),GRASS)
box('yardB',(0,7.15,0.04),(3.6,3.1,0.1),GRASS)
# jalan setapak semen dari pagar ke teras, di samping galian
box('path',(-2.9,3.6,0.1),(1.1,9.2,0.06),CONC)
for i in range(6): box('pathline',(-2.9,0.2+i*1.45,0.14),(1.1,0.08,0.02),DCONC)
# rumah menghadap jalan (-Y): dinding, atap pelana, teras, pintu, jendela, nomor
house=empty('rumah',(0,10.6,0))
box('houseshadow',(0.8,0.6,0.03),(9.5,5.5,0.03),SHADOW,house)
box('housewall',(0,0,2.0),(8.4,3.6,4.0),mat('wallrumah',(0.95,0.88,0.72)),house)
box('houseband',(0,-1.82,0.55),(8.4,0.08,1.1),mat('wallband',(0.25,0.55,0.75)),house)
# atap pelana: dua bidang miring, bubungan tertinggi di tengah
box('roofL',(-2.15,0,4.85),(4.9,4.6,0.22),mat('roofrumah',(0.72,0.28,0.16)),house,rot=(0,math.radians(-24),0))
box('roofR',(2.15,0,4.85),(4.9,4.6,0.22),mat('roofrumah',(0.72,0.28,0.16)),house,rot=(0,math.radians(24),0))
box('ridge',(0,0,5.82),(0.35,4.7,0.22),mat('roofridge',(0.55,0.2,0.12)),house)
box('door',(-1.6,-1.85,1.15),(1.15,0.1,2.3),mat('doorrumah',(0.4,0.24,0.13)),house)
sph('doorknob',(-1.18,-1.93,1.15),(0.06,0.04,0.06),mat('pole',(0.8,0.65,0.2)),house)
for wx in (0.6,2.7,-3.4):
    box('hwin',(wx,-1.85,2.3),(1.25,0.09,1.35),GLASS,house)
    box('hwinbar',(wx,-1.91,2.3),(0.07,0.05,1.35),WHITE,house)
    box('hwinsill',(wx,-1.9,1.58),(1.4,0.14,0.1),WHITE,house)
# teras + tiang + lantai keramik
box('terrace',(0,-2.9,0.14),(8.4,2.2,0.28),mat('conc',(0.85,0.82,0.75)),house)
for tx in (-3.9,-1.3,1.3,3.9):
    cyl('terracepost',(tx,-3.85,1.55),0.09,2.85,WHITE,house)
box('terraceroof',(0,-3.0,3.05),(8.8,2.5,0.16),mat('roofteras',(0.6,0.32,0.2)),house,rot=(math.radians(8),0,0))
box('housenum',( -2.7,-1.92,2.9),(0.62,0.06,0.5),mat('signbrumah',(0.08,0.35,0.65)),house)
cu=bpy.data.curves.new('num','FONT'); cu.body='12'; cu.size=0.36; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.extrude=0.008
no=bpy.data.objects.new('num',cu); no.location=(-2.7,-1.97,2.9); no.rotation_euler=(math.radians(90),0,0)
cu.materials.append(WHITE); bpy.context.collection.objects.link(no); no.parent=house
# pagar halaman + gerbang terbuka, di tepi trotoar
FENCE=mat('fencepole',(0.2,0.45,0.35))
for fx in [x*0.62 for x in range(-13,14)]:
    if -1.1<fx<1.1: continue
    box('fencepost',(fx,-1.15,0.55),(0.09,0.09,1.1),FENCE)
for zz in (0.35,0.85):
    box('fencerailL',(-4.6,-1.15,zz),(7.0,0.07,0.09),FENCE)
    box('fencerailR',(4.6,-1.15,zz),(7.0,0.07,0.09),FENCE)
gate=empty('gate',(1.05,-1.15,0)); gate.rotation_euler=(0,0,math.radians(-52))
for i in range(4): box('gatebar',(0.28+i*0.5,0,0.55),(0.08,0.08,1.05),FENCE,gate)
box('gaterail',(0.95,0,0.88),(2.0,0.07,0.09),FENCE,gate)
box('gaterail2',(0.95,0,0.3),(2.0,0.07,0.09),FENCE,gate)
# pohon + semak di halaman, di luar badan jalan
desa_tree(-6.6,7.6,0.85); coconut(6.7,7.4,0.8,-0.4)
for x,y in [(-5.6,1.2),(5.7,1.0),(-4.4,8.0),(4.6,8.1)]:
    sph('yardbush',(x,y,0.4),(0.7,0.55,0.42),LEAF)
# tumpukan tanah galian + cangkul + sekop + ember + gerobak sorong
for i,(x,y,s) in enumerate([(2.7,3.2,0.85),(3.3,4.3,0.65),(2.5,5.3,0.7)]):
    grp('tanah',cone('soilpile',(x,y,0.32*s),s,0.72*s,SOIL))
grp('alat',cyl('cangkul',(-2.35,2.6,0.75),0.045,1.5,BARK,rot=(math.radians(32),0,math.radians(12))))
grp('alat',box('cangkulhead',(-2.55,2.15,0.16),(0.34,0.07,0.3),mat('pole',(0.5,0.52,0.55)),rot=(math.radians(20),0,0)))
grp('alat',cyl('ember',(-2.6,5.6,0.3),0.34,0.6,mat('ember',(0.15,0.5,0.9))))
grp('alat',box('gerobak',(3.9,6.3,0.55),(1.25,0.8,0.42),mat('gerobak',(0.2,0.6,0.3)),rot=(0,0,math.radians(-18))))
grp('alat',cyl('rodagerobak',(3.55,5.85,0.28),0.28,0.1,BLACK,rot=(0,math.radians(90),0)))
# ===== GALIAN / SEPTIC TANK =====
PX,PY=0.0,4.2; PW,PD=3.6,2.8
# dinding tanah lubang + dasar
grp('lubang',box('pitback',(PX,PY+PD/2-0.09,-0.75),(PW,0.18,1.7),SOIL))
grp('lubang',box('pitleft',(PX-PW/2+0.09,PY,-0.75),(0.18,PD,1.7),DSOIL))
grp('lubang',box('pitright',(PX+PW/2-0.09,PY,-0.75),(0.18,PD,1.7),DSOIL))
grp('pitfront',box('pitfront',(PX,PY-PD/2+0.09,-0.95),(PW,0.18,1.3),SOIL))
grp('lubang',box('pitfloor',(PX,PY,-1.62),(PW,PD,0.14),DSOIL))
grp('pitfront',box('pitrimF',(PX,PY-PD/2-0.16,0.1),(PW+0.5,0.34,0.14),SOIL))
grp('lubang',box('pitrimB',(PX,PY+PD/2+0.16,0.1),(PW+0.5,0.34,0.14),SOIL))
# air kolam biru jernih
grp('air',box('pitwater',(PX,PY,-0.42),(PW-0.3,PD-0.3,0.1),WATER))
grp('air',sph('ripple',(0.5,4.0,-0.35),(0.5,0.34,0.03),mat('ripple',(0.75,0.92,1.0),1.25,flat=True)))
grp('air',sph('ripple2',(-0.7,4.6,-0.35),(0.36,0.25,0.03),mat('ripple',(0.75,0.92,1.0),1.25,flat=True)))
# hujan: garis miring + genangan
rainm=mat('rain',(0.75,0.9,1.0),1.3,flat=True)
random.seed(7)
for i in range(70):
    grp('hujan',cyl('rain',(random.uniform(-6,6),random.uniform(-1,9),random.uniform(1.2,6.5)),0.016,0.62,rainm,rot=(math.radians(16),0,0)))
grp('hujan',sph('puddle',(2.9,1.6,0.12),(0.9,0.55,0.03),WATER))
grp('hujan',sph('puddle2',(-3.6,6.8,0.12),(0.7,0.45,0.03),WATER))
# dinding runtuh: gumpalan lumpur masuk lubang + retak
for x,y,z,s in [(-1.2,3.3,-0.5,0.55),(0.2,3.15,-0.62,0.7),(1.25,3.35,-0.5,0.5),(-0.5,5.1,-0.55,0.6),(0.9,5.15,-0.6,0.45)]:
    grp('runtuh',sph('mudclump',(x,y,z),(s,s*0.8,s*0.62),MUD))
grp('runtuh',box('mudwater',(PX,PY,-0.34),(PW-0.3,PD-0.3,0.1),mat('mudwater',(0.45,0.36,0.2),1.05)))
grp('runtuh',box('crack',(PX-1.5,PY-PD/2-0.34,0.13),(0.09,0.5,0.05),BLACK,rot=(0,0,math.radians(24))))
# dinding bata per baris (6 baris) + semen antar baris
for row in range(6):
    z=-1.32+row*0.3
    # depan & belakang
    for side_y in (PY-PD/2+0.22,PY+PD/2-0.22):
        for i in range(7):
            x=PX-1.5+i*0.5+(0.25 if row%2 else 0)
            if x>PX+1.55: continue
            grp('batafront' if side_y<PY else f'bata{row}',box('brick',(x,side_y,z),(0.46,0.24,0.26),BRICK if (i+row)%2 else BRICK2))
    for side_x in (PX-PW/2+0.22,PX+PW/2-0.22):
        for i in range(5):
            y=PY-1.0+i*0.5+(0.25 if row%2 else 0)
            if y>PY+1.1: continue
            grp(f'bata{row}',box('brick',(side_x,y,z),(0.24,0.46,0.26),BRICK2 if (i+row)%2 else BRICK))
    grp('batafront',box('mortarline',(PX,PY-PD/2+0.22,z+0.15),(PW-0.2,0.26,0.045),MORTAR))
    grp(f'bata{row}',box('mortarlineB',(PX,PY+PD/2-0.22,z+0.15),(PW-0.2,0.26,0.045),MORTAR))
# tumpukan bata + adukan semen di halaman
for r in range(3):
    for i in range(4):
        grp('tumpukbata',box('stackbrick',(-3.9+i*0.5,4.9,0.18+r*0.28),(0.46,0.24,0.25),BRICK if (i+r)%2 else BRICK2,rot=(0,0,math.radians(6 if r%2 else -4))))
grp('semen',cone('cementpile',(-3.4,3.7,0.3),0.62,0.6,MORTAR))
grp('semen',cyl('cementbag',(-4.5,3.6,0.32),0.34,0.64,mat('cementbag',(0.9,0.85,0.7))))
grp('semen',box('trowel',(-3.05,3.45,0.14),(0.3,0.2,0.04),mat('pole',(0.7,0.72,0.75)),rot=(0,0,math.radians(30))))
# dasar kerikil + pasir resapan
grp('kerikil',box('gravelbed',(PX,PY,-1.42),(PW-0.45,PD-0.45,0.24),GRAVEL))
random.seed(3)
for i in range(46):
    grp('kerikil',sph('pebble',(random.uniform(-1.45,1.45),PY+random.uniform(-1.05,1.05),-1.27),(0.09,0.08,0.06),GRAVEL if i%2 else DCONC))
grp('pasir',box('sandbed',(PX,PY,-1.18),(PW-0.5,PD-0.5,0.16),SAND))
# pipa masuk miring dari rumah/kloset ke tangki + kloset mini di teras samping
grp('pipa',cyl('inletpipe',(-1.35,6.9,0.55),0.16,3.3,PIPE,rot=(math.radians(70),0,0)))
grp('pipa',cyl('pipejoint',(-1.35,5.5,0.05),0.2,0.34,PIPEB,rot=(math.radians(70),0,0)))
grp('kloset',box('klosetbase',(-2.05,8.35,0.42),(0.62,0.85,0.55),WHITE))
grp('kloset',sph('klosetbowl',(-2.05,8.05,0.72),(0.34,0.42,0.2),WHITE))
grp('kloset',box('klosettank',(-2.05,8.72,1.0),(0.66,0.3,0.62),WHITE))
# leher angsa / sekat anti-bau di ujung pipa dalam tangki
grp('leher',cyl('trapdown',(-0.62,5.25,-0.35),0.15,0.85,PIPEB))
grp('leher',sph('trapbend',(-0.62,5.25,-0.78),(0.19,0.19,0.19),PIPEB))
grp('leher',cyl('trapup',(-0.62,4.92,-0.55),0.15,0.55,PIPEB,rot=(math.radians(38),0,0)))
grp('leher',box('baffle',(-0.62,5.02,-0.62),(0.7,0.09,0.95),CONC))
# sekat pembagi dua ruang + endapan + air jernih
grp('sekat',box('divider',(0.15,PY,-0.72),(0.16,PD-0.5,1.55),CONC))
grp('sekat',box('dividerhole',(0.15,PY+0.55,-0.28),(0.2,0.55,0.4),WATER))
grp('endapan',box('sediment',(-0.78,PY,-1.02),(1.55,PD-0.6,0.2),mat('sediment',(0.32,0.24,0.14))))
grp('endapan',box('tankwater1',(-0.78,PY,-0.55),(1.55,PD-0.6,0.75),mat('tankwater',(0.35,0.6,0.75),1.08)))
grp('jernih',box('tankwater2',(1.0,PY,-0.62),(1.45,PD-0.6,0.62),WATER))
# bakteri pengurai: bola hijau kecil bermata di ruang pertama
for i,(x,y,z) in enumerate([(-1.25,3.7,-0.75),(-0.55,4.5,-0.6),(-1.05,4.95,-0.85),(-0.35,3.85,-0.95),(-1.35,4.35,-0.55)]):
    b=grp('bakteri',sph('bacteria',(x,y,z),(0.17,0.15,0.17),mat('bacteria',(0.35,0.9,0.4),1.2)))
    grp('bakteri',sph('bacteye',(x-0.06,y-0.14,z+0.05),(0.035,0.02,0.045),BLACK))
    grp('bakteri',sph('bacteye2',(x+0.06,y-0.14,z+0.05),(0.035,0.02,0.045),BLACK))
# tutup beton + lubang sedot berpintu + rumput di atasnya
grp('tutup',box('lid',(PX,PY,0.24),(PW+0.35,PD+0.35,0.24),LID))
grp('tutup',box('lidline',(PX,PY,0.37),(PW+0.35,0.07,0.02),DCONC))
grp('sedot',cyl('hatch',(1.05,4.75,0.42),0.42,0.14,DCONC))
grp('sedot',box('hatchhandle',(1.05,4.75,0.53),(0.42,0.09,0.07),BLACK))
grp('sedot',cyl('ventpipe',(-1.45,5.15,0.75),0.09,0.85,PIPE))
grp('sedot',cone('ventcap',(-1.45,5.15,1.28),0.2,0.22,PIPEB))
# bahan berurutan di tepi halaman (shot bahan)
grp('bahan',box('bahanbata',(-5.3,0.6,0.2),(0.9,0.5,0.4),BRICK))
grp('bahan',cone('bahankerikil',(-4.1,0.6,0.28),0.5,0.56,GRAVEL))
grp('bahan',cone('bahanpasir',(-3.0,0.6,0.28),0.5,0.56,SAND))
grp('bahan',cyl('bahanpipa',(-1.7,0.6,0.22),0.16,1.3,PIPE,rot=(0,math.radians(90),0)))
grp('bahan',box('bahansemen',(-0.5,0.6,0.3),(0.7,0.45,0.6),mat('cementbag',(0.9,0.85,0.7))))
# bintang pusing tabrakan
for i in range(3):
    ang=i*2.1
    grp('bintang',sph('star',(math.sin(ang)*0.45,1.9+math.cos(ang)*0.2,1.95),(0.11,0.05,0.11),mat('star',(1.0,0.85,0.2),1.5,flat=True)))

# ===== VELOZ + BEAT parkir tepi jalan hitam =====
try:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS,'toyota-veloz-putih.glb'))
    veloz=empty('VelozParkir',(6.3,-3.9,0)); veloz.rotation_euler=(0,0,math.radians(90))
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.parent is None and o is not veloz: o.parent=veloz
        if o.type=='MESH':
            o.scale=(2.2,2.2,2.2); o.location=(0,0,0.84)
            for slot in o.material_slots:
                m=slot.material
                if m and m.use_nodes:
                    nt=m.node_tree; tex=[n for n in nt.nodes if n.type=='TEX_IMAGE']
                    out=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL']
                    if tex and out:
                        em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value=1.15
                        nt.links.new(tex[0].outputs['Color'],em.inputs['Color'])
                        nt.links.new(em.outputs['Emission'],out[0].inputs['Surface'])
    dir_shadow(0.55,0.75,1.35,2.6,z=0.06,parent=veloz)
except Exception as e:
    print('VELOZ SKIP',e)
try:
    beat=empty('BeatParkir',(-6.1,-2.6,0))
    _b=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS,'motor-beat-image3d.glb'))
    for o in [o for o in bpy.data.objects if o not in _b]:
        if o.parent is None and o is not beat:
            o.parent=beat; o.scale=(0.95,0.95,0.95); o.rotation_euler=(0,0,math.radians(90)); o.location=(0,0,0)
        if o.type=='MESH':
            for slot in o.material_slots:
                m=slot.material
                if m and m.use_nodes:
                    nt=m.node_tree; bsdf=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED']
                    out=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL']
                    if bsdf and out:
                        em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value=1.12
                        bc=bsdf[0].inputs['Base Color']
                        if bc.links: nt.links.new(bc.links[0].from_socket,em.inputs['Color'])
                        else: em.inputs['Color'].default_value=bc.default_value
                        nt.links.new(em.outputs['Emission'],out[0].inputs['Surface'])
    dir_shadow(0.4,0.55,0.55,1.15,z=0.06,parent=beat)
except Exception as e:
    print('BEAT SKIP',e)

# ===== LABEL SOROTAN OBJEK =====
LABELS={}
def label(key,text,pos,scale=1.0):
    g=empty('label_'+key,pos)
    box('labelboard',(0,0,0),(0.25*len(text)*scale,0.06,0.4*scale),mat('labelb',(0.05,0.25,0.55),1.15,flat=True),g)
    cu=bpy.data.curves.new('label','FONT'); cu.body=text; cu.size=0.25*scale; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.extrude=0.008
    o=bpy.data.objects.new('labeltext',cu); o.location=(0,-0.05,0); o.rotation_euler=(math.radians(90),0,0)
    cu.materials.append(mat('labelt',(1,1,1),1.3,flat=True)); bpy.context.collection.objects.link(o); o.parent=g
    g.hide_render=True
    for ch in g.children: ch.hide_render=True
    LABELS[key]=g; return g
label('galian','GALIAN',(0,2.35,1.15),0.62)
label('air','AIR KOLAM',(0,2.5,0.95),0.58)
label('runtuh','DINDING RUNTUH',(0,2.4,1.25),0.55)
label('bata','BATA',(2.55,2.9,0.9),0.62)
label('semen','SEMEN',(-3.4,2.75,1.15),0.62)
label('kerikil','KERIKIL',(0,2.45,0.75),0.6)
label('pasir','PASIR',(0,2.45,0.95),0.62)
label('pipa','PIPA MASUK',(-2.15,5.6,1.75),0.55)
label('leher','LEHER ANGSA',(-1.9,4.35,0.95),0.55)
label('sekat','SEKAT 2 RUANG',(0.15,2.5,1.15),0.55)
label('bakteri','BAKTERI',(-2.2,3.6,0.9),0.6)
label('tutup','TUTUP BETON',(0,2.55,1.25),0.58)
label('sedot','LUBANG SEDOT',(2.35,3.9,1.35),0.55)
label('duuggg','DUUGGG!',(-2.6,1.55,2.5),0.7)
def show_label(key):
    for k,g in LABELS.items():
        g.hide_render=(k!=key)
        for ch in g.children: ch.hide_render=(k!=key)

# posisi trio di halaman, menatap galian / lawan bicara
PN=(-2.75,1.55,0); PD=(-1.15,1.35,0); PP=(2.85,1.6,0)
CALM_L=(2,10,35); CALM_R=(2,-10,35)
def trio(nara=None,dimas=None,pakrt=None):
    pose('nara',PN,152,CALM_L,CALM_R,mouth=(0.12,0.05),hyaw=-16)
    pose('dimas',PD,176,CALM_L,CALM_R,mouth=(0.12,0.05),hyaw=-8)
    pose('pakrt',PP,204,CALM_L,CALM_R,mouth=(0.12,0.05),hyaw=16)
    if nara: pose('nara',*nara)
    if dimas: pose('dimas',*dimas)
    if pakrt: pose('pakrt',*pakrt)
WIDE=((0,-8.6,4.2),(0,4.6,1.2)); MED=((0,-4.4,2.3),(0,2.4,1.25))
PIT=((5.0,-1.6,5.2),(0,4.35,-0.35)); PIT2=((-5.0,-1.4,5.0),(0,4.4,-0.35))
CLOSE=((3.8,-0.6,3.9),(0,4.25,-0.3))
BATA6=tuple(f'bata{i}' for i in range(6))
BATA_ALL=BATA6+('batafront','pitfront')
SHOTS=[]
def S(cam_,fn,caption,pose_name): SHOTS.append((cam_,fn,caption,pose_name))
# 1 hook halaman rumah di kota
S(WIDE,lambda:(trio(dimas=(PD,170,(95,20,55),(95,-20,55),(0.15,0.11),-0.2,0.9,0,0,-4)),
  show('lubang','pitfront','tanah','alat'),show_label(None)),
  'Dimas: "Halaman rumahku mau kubuat kolam!"','POSE AWAL - hook halaman')
# 2 Dimas menggali
S(MED,lambda:(trio(dimas=((-2.05,2.35,0),32,(78,14,48),(78,-14,48),(0.13,0.09),0.15,1.0,0,10,18),
  nara=(PN,55,CALM_L,(70,-25,80),(0.12,0.07),0.1,1.0,16,0,2)),
  show('lubang','pitfront','tanah','alat'),show_label('galian')),
  'Narator: "Dimas menggali tanah di halaman."','AKSI - menggali')
# 3 sorot GALIAN
S(PIT,lambda:(hide_char('nara'),hide_char('pakrt'),pose('dimas',(-2.5,2.2,0),35,(10,10,35),(88,-14,30),(0.14,0.1),-0.1,1.0,-14,0,4),
  show('lubang','pitfront','tanah','alat'),show_label('galian')),
  'Dimas: "Lubangnya dalam juga!"','SOROT OBJEK - galian')
# 4 air mengisi, jadi kolam
S(PIT2,lambda:(trio(dimas=(PD,165,(140,45,70),(140,-45,70),(0.16,0.13),-0.25,0.85,0,0,-5),
  nara=(PN,140,(130,40,75),(130,-40,75),(0.15,0.12),-0.2,0.88,8,0,-4)),
  show('lubang','pitfront','air','tanah','alat'),show_label('air')),
  'Dimas: "Wah, langsung punya kolam!"','REAKSI - kolam')
# 5 Pak RT geleng
S(MED,lambda:(trio(pakrt=(PP,195,(18,14,55),(18,-14,55),(0.12,0.06),0.2,0.85,20,0,3),
  dimas=(PD,60,CALM_L,CALM_R,(0.11,0.08),0.25,1.05,20,0,0),
  nara=(PN,55,CALM_L,CALM_R,(0.11,0.07),0.15,1.0,18,0,0)),
  show('lubang','pitfront','air','tanah'),show_label(None)),
  'Pak RT: "Itu bukan kolam, itu lubang."','POSE - Pak RT geleng')
# 6 hujan datang
S(WIDE,lambda:(trio(dimas=(PD,150,(150,50,65),(150,-50,65),(0.11,0.15),0.45,1.12,0,0,-6),
  nara=(PN,120,(125,38,95),(125,-38,95),(0.1,0.14),0.45,1.12,10,0,-4),
  pakrt=(PP,200,CALM_L,(85,-18,35),(0.13,0.09),0.1,1.0,14,0,3)),
  show('lubang','pitfront','air','hujan','tanah'),show_label(None)),
  'Nara: "Hujan deras datang!"','AKSI - hujan')
# 7 sorot DINDING RUNTUH
S(PIT,lambda:(hide_char('nara'),hide_char('pakrt'),pose('dimas',(-2.6,2.1,0),38,(145,48,65),(145,-48,65),(0.11,0.16),0.5,1.15,-10,0,-7),
  show('lubang','pitfront','runtuh','hujan','tanah'),show_label('runtuh')),
  'Narator: "Dinding tanahnya runtuh!"','SOROT OBJEK - dinding runtuh')
# 8 kolam jadi lumpur, Dimas sedih
S(MED,lambda:(trio(dimas=(PD,175,(20,16,60),(20,-16,60),(0.1,0.05),0.4,0.65,0,18,10),
  nara=(PN,120,(30,22,85),(30,-22,85),(0.11,0.06),0.3,0.8,10,10,6)),
  show('lubang','pitfront','runtuh','tanah'),show_label(None)),
  'Dimas: "Kolamku jadi lumpur..."','REAKSI - sedih')
# 9 Pak RT menjelaskan dinding harus dibuat
S(MED,lambda:(trio(pakrt=(PP,188,(12,12,40),(92,-16,30),(0.14,0.12),-0.05,1.0,18,0,4),
  dimas=(PD,55,CALM_L,CALM_R,(0.11,0.07),0.15,1.0,20,0,0),
  nara=(PN,50,CALM_L,CALM_R,(0.11,0.07),0.1,1.0,18,0,0)),
  show('lubang','pitfront','runtuh','tanah','tumpukbata','semen'),show_label(None)),
  'Pak RT: "Dinding harus dibuat, bukan dibiarkan."','POSE - menjelaskan')
# 10 sorot BATA
S(((-5.6,-0.6,2.2),(-3.4,4.4,0.5)),lambda:(trio(dimas=((-2.7,3.3,0),-32,(10,10,35),(85,-14,30),(0.14,0.1),-0.1,1.0,-16,0,4)),
  hide_char('nara'),hide_char('pakrt'),show('lubang','pitfront','tumpukbata','semen'),show_label('bata')),
  'Pak RT: "Pasang dinding bata keliling."','SOROT OBJEK - bata')
# 11 sorot SEMEN
S(((-5.4,-0.4,2.0),(-3.4,3.8,0.4)),lambda:(pose('pakrt',(-2.45,2.75,0),-38,(10,10,35),(86,-14,30),(0.14,0.11),-0.05,1.0,-16,0,4),
  hide_char('nara'),hide_char('dimas'),show('lubang','pitfront','tumpukbata','semen'),show_label('semen')),
  'Pak RT: "Bata disusun dengan semen."','SOROT OBJEK - semen')
# 12 bata baris pertama
S(PIT,lambda:(trio(dimas=((-2.45,2.5,0),40,(72,14,45),(72,-14,45),(0.13,0.09),0.1,1.0,0,8,14)),
  hide_char('nara'),show('lubang','pitfront','batafront','bata0','tumpukbata','semen','tanah'),show_label(None)),
  'Dimas: "Baris pertama naik!"','AKSI - bata baris 1')
# 13 bata naik baris demi baris
S(PIT2,lambda:(trio(nara=((-2.8,2.3,0),42,(10,10,35),(84,-14,30),(0.14,0.1),-0.1,1.0,-14,0,3)),
  hide_char('dimas'),show('lubang','pitfront','batafront','bata0','bata1','bata2','tumpukbata','semen'),show_label(None)),
  'Nara: "Dindingnya naik baris demi baris."','AKSI - bata naik')
# 14 dinding bata selesai
S(PIT,lambda:(trio(),show('lubang',*BATA_ALL,'tumpukbata','semen'),show_label(None)),
  'Pak RT: "Nah, dinding keras menahan tanah."','POSE - dinding selesai')
# 15 tabrakan tumpukan bata: jatuh kesakitan duuggg
S(MED,lambda:(trio(dimas=((-2.75,2.15,-0.5),-125,(58,16,72),(58,-16,72),(0.11,0.15),0.55,0.55,0,16,-14,(-78,72)),
  nara=(PN,85,(125,40,95),(125,-40,95),(0.1,0.14),0.45,1.12,14,0,-3),
  pakrt=(PP,190,(70,20,60),(70,-20,60),(0.12,0.1),0.35,1.05,16,0,6)),
  show('lubang',*BATA_ALL,'tumpukbata','semen','bintang'),show_label('duuggg')),
  'Dimas: "Aduh! Kesandung bata!" (duuggg)','REAKSI TABRAKAN - jatuh')
# 16 Dimas bangun
S(MED,lambda:(trio(dimas=((-2.7,2.2,0),-115,(30,18,80),(95,-30,85),(0.12,0.09),0.3,0.85,10,8,8),
  nara=(PN,90,CALM_L,(75,-28,80),(0.13,0.1),0.1,1.0,14,0,2)),
  show('lubang',*BATA_ALL,'tumpukbata','semen'),show_label(None)),
  'Dimas: "Aman, bangun lagi."','REAKSI - bangun')
# 17 sorot KERIKIL resapan
S(CLOSE,lambda:(hide_char('nara'),hide_char('pakrt'),pose('dimas',(-3.15,1.65,0),38,(10,10,35),(86,-14,30),(0.14,0.1),-0.1,1.0,-14,6,6),
  show('lubang',*BATA_ALL,'kerikil'),show_label('kerikil')),
  'Pak RT: "Dasar diberi kerikil resapan."','SOROT OBJEK - kerikil')
# 18 sorot PASIR
S(CLOSE,lambda:(hide_char('dimas'),hide_char('pakrt'),pose('nara',(-3.15,1.65,0),38,(10,10,35),(86,-14,30),(0.14,0.1),-0.1,1.0,-14,6,6),
  show('lubang',*BATA_ALL,'kerikil','pasir'),show_label('pasir')),
  'Pak RT: "Lalu pasir di atasnya."','SOROT OBJEK - pasir')
# 19 sorot PIPA MASUK + kloset
S(((-5.2,1.2,3.0),(-1.5,6.6,0.7)),lambda:(pose('pakrt',(-3.3,4.9,0),-30,(10,10,35),(88,-14,30),(0.14,0.11),-0.05,1.0,-16,0,4),
  hide_char('nara'),hide_char('dimas'),show('lubang',*BATA_ALL,'kerikil','pasir','pipa','kloset'),show_label('pipa')),
  'Pak RT: "Pipa masuk miring dari kloset."','SOROT OBJEK - pipa masuk')
# 20 sorot LEHER ANGSA
S(CLOSE,lambda:(hide_char('nara'),hide_char('dimas'),pose('pakrt',(3.15,1.65,0),-38,(10,10,35),(86,-14,30),(0.14,0.11),-0.05,1.0,14,6,6),
  show('lubang',*BATA_ALL,'kerikil','pasir','pipa','kloset','leher'),show_label('leher')),
  'Pak RT: "Leher angsa menahan bau balik."','SOROT OBJEK - leher angsa')
# 21 Nara tutup hidung tertawa
S(MED,lambda:(trio(nara=(PN,150,(95,18,95),(30,-20,70),(0.15,0.12),-0.25,0.8,8,0,6),
  pakrt=(PP,195,CALM_L,(80,-22,75),(0.15,0.11),-0.2,0.88,16,0,3),
  dimas=(PD,120,(90,35,90),(90,-35,90),(0.15,0.12),-0.25,0.82,-8,0,6)),
  show('lubang',*BATA_ALL,'pipa','kloset','leher'),show_label(None)),
  'Nara: "Pantas baunya tidak balik!"','REAKSI - tertawa')
# 22 sorot SEKAT 2 RUANG + endapan + jernih
S(PIT,lambda:(hide_char('nara'),hide_char('dimas'),pose('pakrt',(3.2,1.65,0),-36,(10,10,35),(88,-14,30),(0.14,0.11),-0.05,1.0,14,4,5),
  show('lubang',*BATA_ALL,'kerikil','pasir','pipa','leher','sekat','endapan','jernih'),show_label('sekat')),
  'Pak RT: "Sekat membagi dua ruang."','SOROT OBJEK - sekat')
# 23 sorot BAKTERI
S(CLOSE,lambda:(hide_char('pakrt'),pose('nara',(-3.15,1.65,0),38,(10,10,35),(86,-14,30),(0.14,0.11),-0.1,1.05,-14,8,8),
  pose('dimas',(3.15,1.65,0),-38,CALM_L,CALM_R,(0.12,0.08),0.2,1.05,14,6,6),
  show('lubang',*BATA_ALL,'sekat','endapan','jernih','bakteri'),show_label('bakteri')),
  'Pak RT: "Bakteri mengurai kotoran pelan-pelan."','SOROT OBJEK - bakteri')
# 24 peringatan minyak/kimia
S(MED,lambda:(trio(pakrt=(PP,190,(15,12,40),(92,-18,30),(0.14,0.12),0.1,1.0,18,0,4),
  dimas=(PD,55,CALM_L,CALM_R,(0.11,0.08),0.3,1.05,20,0,0),
  nara=(PN,50,CALM_L,CALM_R,(0.11,0.07),0.2,1.0,18,0,0)),
  show('lubang',*BATA_ALL,'sekat','endapan','jernih','bakteri'),show_label(None)),
  'Pak RT: "Jangan buang minyak, bakterinya mati."','POSE - peringatan')
# 25 sorot TUTUP BETON
S(PIT2,lambda:(trio(dimas=((-3.2,1.65,0),40,(68,14,45),(68,-14,45),(0.13,0.09),0.05,1.0,0,8,12)),
  hide_char('nara'),show('lubang',*BATA_ALL,'sekat','tutup'),show_label('tutup')),
  'Dimas: "Terakhir, tutup beton!"','SOROT OBJEK - tutup beton')
# 26 sorot LUBANG SEDOT
S(((4.3,0.4,3.1),(0.6,4.5,0.3)),lambda:(hide_char('nara'),hide_char('dimas'),
  pose('pakrt',(3.2,1.75,0),-34,(10,10,35),(88,-14,30),(0.14,0.11),-0.05,1.0,14,4,5),
  show('lubang',*BATA_ALL,'tutup','sedot'),show_label('sedot')),
  'Pak RT: "Ada lubang sedot untuk perawatan."','SOROT OBJEK - lubang sedot')
# 27 bahan berurutan
S(((0,-5.2,2.6),(0,1.6,0.7)),lambda:(trio(),show('lubang',*BATA_ALL,'tutup','sedot','bahan'),show_label(None)),
  'Narator: "Bata, kerikil, pasir, pipa, semen."','POSE - bahan berurutan')
# 28 punchline
S(MED,lambda:(trio(pakrt=(PP,192,(15,12,40),(94,-18,30),(0.15,0.12),-0.15,0.9,18,0,4),
  dimas=(PD,150,(25,18,80),(25,-18,80),(0.12,0.07),0.25,0.85,16,12,8),
  nara=(PN,135,(90,40,92),(90,-40,92),(0.15,0.12),-0.25,0.8,10,0,5)),
  show('lubang',*BATA_ALL,'tutup','sedot'),show_label(None)),
  'Pak RT: "Kolamnya berubah tugas jadi septic tank."','POSE AKHIR - punchline')
# 29 trio senang di atas tutup
S(WIDE,lambda:(trio(nara=(PN,160,(145,45,75),(20,-12,40),(0.15,0.12),-0.2,0.9,8,0,-3),
  dimas=(PD,178,(145,45,75),(145,-45,75),(0.15,0.12),-0.2,0.9,0,0,-3),
  pakrt=(PP,198,(20,12,40),(145,-45,75),(0.15,0.1),-0.15,0.92,-8,0,-2)),
  show('lubang',*BATA_ALL,'tutup','sedot'),show_label(None)),
  'Semua: "Septic tank jadi, halaman aman!"','POSE AKHIR - senang')
# 30 closing wide kota
S(((0,-10.5,5.0),(0,5.5,1.6)),lambda:(trio(),show('lubang',*BATA_ALL,'tutup','sedot'),show_label(None)),
  'Narator: "Kalau cuma gali, hujan yang menentukan."','POSE AKHIR - closing')

# ===== X-RAY CUTAWAY BAWAH TANAH =====
def xray_mat(name,color,alpha=0.32):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial')
    mix=nt.nodes.new('ShaderNodeMixShader'); mix.inputs['Fac'].default_value=alpha
    transp=nt.nodes.new('ShaderNodeBsdfTransparent')
    em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value=(*srgb2lin(color),1); em.inputs['Strength'].default_value=0.9
    nt.links.new(transp.outputs['BSDF'],mix.inputs[1]); nt.links.new(em.outputs['Emission'],mix.inputs[2])
    nt.links.new(mix.outputs['Shader'],out.inputs['Surface'])
    try: m.surface_render_method='BLENDED'
    except Exception: pass
    return m
XSOIL=xray_mat('xraysoil',(0.55,0.4,0.24),0.16)
XSOIL2=xray_mat('xraysoil2',(0.42,0.3,0.18),0.38)
# lempeng tanah tembus pandang di depan tangki + lapisan strata samping
grp('xray',box('xrayfront',(0,2.62,-0.72),(7.6,0.16,1.95),XSOIL))
grp('xray',box('xraylayer1',(0,2.6,0.04),(7.6,0.18,0.1),xray_mat('xraytop',(0.25,0.55,0.2),0.5)))
grp('xray',box('xraydeep',(0,2.62,-2.75),(9.5,0.2,1.9),xray_mat('xraydeep',(0.4,0.29,0.17),0.92)))
grp('xray',box('xraylayer2',(0,2.6,-1.28),(7.6,0.18,0.14),XSOIL2))
grp('xray',box('xrayleft',(-3.15,4.2,-0.72),(2.3,2.9,1.95),XSOIL2))
grp('xray',box('xrayright',(3.15,4.2,-0.72),(2.3,2.9,1.95),XSOIL2))
grp('xray',box('xraybottom',(0,4.2,-1.86),(7.6,2.9,0.3),XSOIL2))
# garis potong X-ray menyala di tepi
for gx in (-3.8,3.8):
    grp('xray',box('xrayedge',(gx,2.55,-0.72),(0.07,0.07,1.95),mat('xrayglow',(0.3,0.95,1.0),1.6,flat=True)))
grp('xray',box('xrayedgeT',(0,2.55,0.28),(7.6,0.07,0.07),mat('xrayglow',(0.3,0.95,1.0),1.6,flat=True)))
label('xray','X-RAY BAWAH TANAH',(0,2.2,1.05),0.58)
def xray_on():
    # singkirkan penghalang depan agar cutaway terang terbaca, kamera tidak masuk tanah
    for o in bpy.data.objects:
        if o.name.startswith(('yardF','yardL','yardR','sidewalk','fence','gate','path','roadfront','dash','ground')):
            o.hide_render=True
    show('lubang',*BATA6,'kerikil','pasir','pipa','kloset','leher','sekat','endapan','jernih','bakteri','tutup','sedot','xray')
    show_label('xray')
XRAYCAM=((0,-4.4,0.85),(0,4.3,-0.5))
S(XRAYCAM,lambda:(hide_char('nara'),hide_char('dimas'),hide_char('pakrt'),xray_on()),
  'Narator: "X-ray: ini isi bawah tanahnya."','X-RAY - cutaway penuh')
S(((3.2,-4.2,0.75),(-0.4,4.3,-0.55)),lambda:(hide_char('nara'),hide_char('dimas'),hide_char('pakrt'),xray_on(),show_label('bata')),
  'Narator: "Dinding bata dan kerikil resapan."','X-RAY - bata + kerikil')
S(((-3.2,-4.2,1.1),(0.2,4.6,-0.3)),lambda:(hide_char('nara'),hide_char('dimas'),hide_char('pakrt'),xray_on(),show_label('pipa')),
  'Narator: "Pipa masuk dan sekat dua ruang."','X-RAY - pipa + sekat')
S(XRAYCAM,lambda:(pose('pakrt',(3.35,1.5,0),-32,(10,10,35),(90,-16,30),(0.15,0.12),-0.15,0.92,14,0,4),
  hide_char('nara'),hide_char('dimas'),xray_on(),show_label('tutup')),
  'Pak RT: "Endapan, air jernih, tutup beton di atas."','X-RAY - endapan + tutup')

os.makedirs(OUT+'/stills',exist_ok=True)
meta=[]
only=os.environ.get('ONLY')
for i,(cam_,fn,caption,pose_name) in enumerate(SHOTS,1):
    if only and str(i) not in only.split(','): continue
    fn(); look(cam_[0],cam_[1])
    sc.render.filepath=f'{OUT}/stills/shot{i:02d}.png'
    bpy.ops.render.render(write_still=True)
    meta.append(dict(shot=i,pose=pose_name,caption=caption))
    print('SHOT',i,pose_name,flush=True)
json.dump(meta,open(OUT+'/shots.json','w'),ensure_ascii=False,indent=1)
print('DONE',len(meta),'stills')

# render ulang: ambil hasil via commit-back

# emisi contact sheet via annotation

# chunk annotation besar

# chunk 60k tanpa begin end
