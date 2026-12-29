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
# senter di tangan Dimas
senter=cyl('senter',(0,0.1,-0.34),0.05,0.24,mat('senter',(0.85,0.2,0.15),1.1),CH['dimas']['arms']['R'][1],rot=(math.radians(90),0,0),outline=0.15)
senter.hide_render=True
# kucing oranye beranimasi
cat=empty('cat',(0,-60,0)); catm=mat('cat',(0.95,0.53,0.16),1.1)
catshadow=dir_shadow(0,-60,0.36,0.6,z=0.065)
catbody=empty('catbody',(0,0,0),cat)
sph('catbody',(0,0,0.34),(0.24,0.36,0.24),catm,catbody,outline=0.06)
cathead=empty('catheadpiv',(0,0.3,0.52),catbody)
sph('cathead',(0,0.06,0.05),(0.24,0.22,0.23),catm,cathead,outline=0.06)
for sx in (-0.14,0.14):
    cone('catear',(sx,-0.02,0.3),0.09,0.18,catm,cathead,outline=0.12)
    sph('cateye',(sx*0.55,0.26,0.08),(0.065,0.03,0.06),BLACK,cathead,outline=0)
sph('catnose',(0,0.28,-0.02),(0.04,0.03,0.03),mat('catnose',(0.9,0.4,0.45),1.1),cathead,outline=0)
catlegs=[]
for lx,ly in [(-0.14,0.18),(0.14,0.18),(-0.14,-0.2),(0.14,-0.2)]:
    piv=empty('catlegpiv',(lx,ly,0.26),catbody)
    cyl('catleg',(0,0,-0.12),0.055,0.26,catm,piv,outline=0.18)
    sph('catpaw',(0,0.05,-0.25),(0.07,0.09,0.05),mat('catpaw',(1,0.9,0.8),1.1),piv,outline=0.12)
    catlegs.append(piv)
cattail=empty('cattailpiv',(0,-0.34,0.42),catbody)
cyl('cattail',(0,-0.1,0.22),0.05,0.55,catm,cattail,rot=(math.radians(30),0,0),outline=0.18)
sph('cattailtip',(0,-0.24,0.46),(0.07,0.07,0.09),mat('catpaw',(1,0.9,0.8),1.1),cattail,outline=0.12)
# panel surya + timer
panel=empty('panel',(4.9,29,0))
dir_shadow(0.4,0.6,0.85,1.25,parent=panel)
cyl('panelpole',(0,0,0.8),0.07,1.6,mat('pole',(0.1,0.11,0.13)),panel,outline=0.25)
box('panelboard',(0,0,1.95),(1.7,0.1,1.1),mat('solar',(0.07,0.19,0.55),1.15),panel,rot=(math.radians(-28),0,0),outline=0.04)
for i in range(4): box('solarline',(-0.63+i*0.42,0.09,1.95),(0.05,0.06,1.0),WHITE,panel,rot=(math.radians(-28),0,0))
box('timerbox',(0.95,0,0.75),(0.55,0.35,0.8),mat('timer',(0.85,0.68,0.18),1.1),panel,outline=0.06)
timerlamp=sph('timerlamp',(0.95,0.2,1.05),(0.09,0.05,0.09),mat('timerlamp',(0.3,0.95,0.4),1.6,flat=True),panel,outline=0.1)
print('BUILD',round(time.time()-T0,1),'objects',len(bpy.data.objects),flush=True)


# ===== VELOZ GLB (Hugging Face Hunyuan3D) =====
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS,'toyota-veloz-putih.glb'))
veloz_objs=[o for o in bpy.data.objects if o not in before]
veloz=empty('Veloz',(1.5,8.5,0))
for o in veloz_objs:
    if o.parent is None:
        o.parent=veloz
    if o.type=='MESH':
        o.scale=(2.2,2.2,2.2); o.location=(0,0,0.84)
        # material PBR -> emission bertekstur agar terang di jalur toon samples=1
        for slot in o.material_slots:
            m=slot.material
            if m and m.use_nodes:
                nt=m.node_tree
                tex=[n for n in nt.nodes if n.type=='TEX_IMAGE']
                out=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL']
                if tex and out:
                    em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value=1.15
                    nt.links.new(tex[0].outputs['Color'],em.inputs['Color'])
                    nt.links.new(em.outputs['Emission'],out[0].inputs['Surface'])
dir_shadow(0.55,0.75,1.35,2.6,z=0.06,parent=veloz)
# sensor parkir: titik-titik di bumper depan(+Y) & belakang(-Y)
sensor_dots=[]
for sy in (2.22,-2.22):
    for sx in (-0.72,-0.25,0.25,0.72):
        d=sph('sensor',(sx,sy,0.62),(0.075,0.045,0.075),mat('sensor',(0.1,0.1,0.12),1.2,flat=True),veloz)
        sensor_dots.append(d)
# kamera parkir di belakang atas plat
campk=box('kameraparkir',(0,-2.24,1.18),(0.24,0.09,0.16),BLACK,veloz)
sph('lensakamera',(0,-2.3,1.18),(0.07,0.04,0.07),mat('lensa',(0.2,0.7,1.0),1.6,flat=True),veloz)
# gelombang sensor (muncul di shot sensor)
waves=[]
for i,r in enumerate((0.42,0.62,0.82)):
    bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=0.028,major_segments=28,minor_segments=8,location=(0,-2.55-i*0.28,0.62),rotation=(0,0,0))
    w=bpy.context.active_object; w.name='wave'; w.scale=(1.25,1,0.62)
    w.data.materials.append(mat('wave',(0.25,0.95,0.55),1.5,flat=True))
    w.parent=veloz; w.hide_render=True; waves.append(w)

# ===== MOTOR BEAT GLB final (bersih + warna putih-merah) =====
beat=empty('Beat',(-3.4,4.6,0))
_before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS,'motor-beat-image3d.glb'))
for o in [o for o in bpy.data.objects if o not in _before]:
    if o.parent is None:
        o.parent=beat; o.scale=(0.95,0.95,0.95); o.rotation_euler=(0,0,math.radians(90)); o.location=(0,0,0)
    if o.type=='MESH':
        for slot in o.material_slots:
            m=slot.material
            if m and m.use_nodes:
                nt=m.node_tree
                bsdf=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED']
                out=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL']
                if bsdf and out:
                    em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value=1.12
                    bc=bsdf[0].inputs['Base Color']
                    if bc.links: nt.links.new(bc.links[0].from_socket,em.inputs['Color'])
                    else: em.inputs['Color'].default_value=bc.default_value
                    nt.links.new(em.outputs['Emission'],out[0].inputs['Surface'])
dir_shadow(0.4,0.55,0.55,1.15,z=0.06,parent=beat)
standar=cyl('standar',(-0.34,-0.15,0.3),0.035,0.62,mat('pole',(0.55,0.58,0.62)),beat,rot=(math.radians(28),math.radians(18),0))
sph('standarkaki',(-0.46,-0.02,0.03),(0.09,0.14,0.035),BLACK,beat)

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
def S(cam_,fn,caption,pose_name):
    SHOTS.append((cam_,fn,caption,pose_name))
# 1 hook wide: Veloz masuk miring, trio menatap
S(((-4.0,-8.0,3.4),(0.8,6.0,1.8)),lambda:(trio(),set_veloz(2.6,7.8,30),set_beat(-3.4,4.6,12),show_label(None),setattr(glowline,'hide_render',True)),
  'Dimas: "Mobilnya jalan sendiri?!"','POSE AWAL - hook')
# 2 sorot VELOZ
S(((4.8,1.2,2.2),(1.5,8.5,1.0)),lambda:(hide_char('nara'),hide_char('dimas'),hide_char('pakrt'),set_veloz(1.5,8.5,10),show_label('veloz')),
  'Narator: "Veloz putih itu bergerak pelan..."','SOROT OBJEK - Veloz')
# 3 Dimas panik
S(MED,lambda:(trio(dimas=(PD,150,(150,55,60),(150,-55,60),(0.11,0.16),0.45,1.15,20,0,-6),
                    nara=(PN,95,CALM_L,(35,-25,80),(0.1,0.13),0.4,1.1,0,0,0),
                    pakrt=(PP,-55,CALM_L,CALM_R,(0.12,0.05),0.1,1.0,-25,0,0)),
              set_veloz(1.5,8.5,6),show_label(None)),
  'Dimas: "Nara! Nggak ada sopirnya!"','REAKSI - panik')
# 4 Nara tuduh hantu
S(MED,lambda:(trio(nara=(PN,168,(120,38,95),(120,-38,95),(0.1,0.15),0.5,1.15,12,0,-4),
                    dimas=(PD,215,CALM_L,CALM_R,(0.1,0.12),0.4,1.1,-15,0,0),
                    pakrt=(PP,-70,CALM_L,CALM_R,(0.13,0.06),0.0,1.0,-20,0,0)),
              set_veloz(1.5,8.5,3),show_label(None)),
  'Nara: "Jangan-jangan... hantu?!"','REAKSI - takut')
# 5 Pak RT tenang menenangkan
S(MED,lambda:(trio(pakrt=(PP,195,(55,15,45),(95,-20,35),(0.14,0.09),-0.1,0.95,18,0,3),
                    nara=(PN,55,CALM_L,CALM_R,(0.1,0.1),0.3,1.05,20,0,0),
                    dimas=(PD,35,CALM_L,CALM_R,(0.1,0.1),0.3,1.05,22,0,0)),
              set_veloz(1.5,8.5,0),show_label(None)),
  'Pak RT: "Tenang, bukan hantu."','POSE - menenangkan')
# 6 Pak RT menunjuk Veloz menjelaskan
S(MED,lambda:(trio(pakrt=(PP,160,(10,10,35),(88,-12,28),(0.13,0.12),-0.05,1.0,28,0,4),
                    nara=(PN,40,CALM_L,CALM_R,(0.11,0.07),0.15,1.0,18,0,0),
                    dimas=(PD,25,CALM_L,CALM_R,(0.11,0.07),0.15,1.0,14,0,0)),
              set_veloz(1.5,8.5,0),show_label(None)),
  'Pak RT: "Ini demo parkir otomatis."','POSE - menjelaskan')
# 6b ANTI-TEMBUS: Veloz berhenti sebelum Dimas
def shot_berhenti():
    trio(dimas=((1.5,4.15,0),8,(145,50,65),(145,-50,65),(0.11,0.15),0.45,1.12,0,0,-6),
         nara=((-1.3,1.8,0),35,CALM_L,CALM_R,(0.1,0.12),0.4,1.1,16,0,0),
         pakrt=((3.5,1.9,0),175,(15,12,40),(92,-18,30),(0.13,0.1),-0.05,1.0,-18,0,3))
    set_veloz(1.5,8.5,0); show_label(None)
    for w in waves: w.hide_render=False
S(((5.6,-2.6,2.9),(1.1,5.8,1.1)),shot_berhenti,
  'Pak RT: "Lihat, mobil berhenti sebelum menabrak."','ANTI-TEMBUS - Veloz berhenti')
# 7 sorot SENSOR + gelombang
def shot_sensor():
    hide_char('nara');hide_char('dimas');hide_char('pakrt'); set_veloz(1.5,8.5,0); show_label('sensor')
    for w in waves: w.hide_render=False
S(((4.2,2.6,1.3),(1.5,6.2,0.7)),shot_sensor,
  'Pak RT: "Sensor membaca jarak di sekeliling."','SOROT OBJEK - sensor')
# 8 sorot KAMERA PARKIR
def shot_kamera():
    hide_char('nara');hide_char('dimas');hide_char('pakrt'); set_veloz(1.5,8.5,0); show_label('kamera')
    for w in waves: w.hide_render=True
S(((4.6,2.8,2.2),(1.5,6.3,1.1)),shot_kamera,
  'Pak RT: "Kamera parkir melihat ke belakang."','SOROT OBJEK - kamera parkir')
# 9 sorot GARIS PARKIR menyala
def shot_garis():
    hide_char('nara');hide_char('dimas');hide_char('pakrt'); set_veloz(1.5,8.5,0); show_label('garis'); glowline.hide_render=False
S(((5.5,0.5,3.8),(1.8,8.0,0.3)),shot_garis,
  'Pak RT: "Mobil mengikuti garis parkirnya."','SOROT OBJEK - garis parkir')
# 10 Veloz terparkir rapi, trio senang
def shot_rapi():
    trio(nara=(PN,150,(140,45,70),(140,-45,70),(0.15,0.12),-0.2,0.9,10,0,-3),
         dimas=(PD,180,(30,15,90),(30,-15,90),(0.15,0.12),-0.2,0.9,0,0,0),
         pakrt=(PP,205,CALM_L,(60,-25,80),(0.15,0.1),-0.15,0.92,-12,0,2))
    set_veloz(1.5,8.5,0); show_label(None); glowline.hide_render=True
S(WIDE,shot_rapi,'Nara: "Wah, parkirnya rapi banget!"','REAKSI - kagum')
# 11 Dimas sok paham
S(MED,lambda:(trio(dimas=(PD,185,(18,42,95),(18,-42,95),(0.15,0.1),-0.25,0.85,0,-6,-5),
                    nara=(PN,105,(25,30,95),(25,-30,95),(0.12,0.04),0.2,0.8,0,0,0),
                    pakrt=(PP,-105,CALM_L,CALM_R,(0.13,0.06),0.1,0.95,15,0,0)),
              set_veloz(1.5,8.5,0),show_label(None)),
  'Dimas: "Gampang, Beat-ku juga bisa!"','POSE - sok paham')
# 12 sorot MOTOR BEAT
S(((-0.8,0.8,1.9),(-3.4,4.6,0.8)),lambda:(trio(dimas=((-2.2,2.7,0),-55,(10,10,35),(80,-15,30),(0.14,0.1),-0.1,1.0,-18,0,4)),
              set_beat(-3.4,4.6,12),hide_char('nara'),hide_char('pakrt'),show_label('beat')),
  'Narator: "Dimas menghampiri Motor Beat-nya."','SOROT OBJEK - Motor Beat')
# 13 Dimas mendorong Beat (antisipasi)
S(((-7.0,0.0,2.1),(-3.0,4.3,0.85)),lambda:(trio(dimas=((-3.35,3.15,0),6,(72,12,40),(72,-12,40),(0.12,0.09),0.1,1.0,0,8,14),
              nara=(PN,60,CALM_L,CALM_R,(0.1,0.09),0.25,1.05,18,0,0),
              pakrt=(PP,-80,CALM_L,CALM_R,(0.12,0.05),0.1,1.0,-18,0,0)),
              set_beat(-3.4,4.6,12),show_label(None)),
  'Dimas: "Parkir sendiri ya, Beat..."','ANTISIPASI - mendorong')
# 14 Beat mulai miring, Dimas kaget
S(((-7.0,0.0,2.1),(-3.0,4.3,0.85)),lambda:(trio(dimas=((-2.55,3.2,0),-115,(145,50,65),(145,-50,65),(0.11,0.16),0.5,1.15,10,0,-7),
              nara=(PN,70,(120,38,95),(120,-38,95),(0.1,0.14),0.45,1.12,15,0,-3),
              pakrt=(PP,-85,CALM_L,CALM_R,(0.12,0.06),0.15,1.0,-15,0,0)),
              set_beat(-3.45,4.6,12,roll=26,z=0.05),show_label(None)),
  'Dimas: "Eh, eh, eh...!"','AKSI - mulai roboh')
# 15 Beat roboh pelan, Nara tertawa
S(((-7.0,0.0,2.1),(-3.0,4.3,0.85)),lambda:(trio(dimas=((-2.55,3.2,0),-120,(35,20,60),(35,-20,60),(0.1,0.13),0.45,1.1,0,14,12),
              nara=(PN,115,(95,40,95),(95,-40,95),(0.16,0.14),-0.3,0.75,8,0,8),
              pakrt=(PP,-95,CALM_L,CALM_R,(0.14,0.09),-0.1,0.92,-12,0,2)),
              set_beat(-3.55,4.6,12,roll=72,z=0.18),show_label(None)),
  'Nara: "Hahaha! Beat-nya rebahan!"','AKSI - roboh')
# 15b REAKSI TABRAKAN: standar mengenai kaki, Dimas jatuh kesakitan
S(((-7.0,0.0,2.1),(-3.0,4.3,0.85)),lambda:(trio(dimas=((-2.5,3.15,-0.52),-125,(58,16,72),(58,-16,72),(0.11,0.15),0.55,0.55,0,16,-14,(-78,72)),
              nara=(PN,80,(125,40,95),(125,-40,95),(0.1,0.14),0.45,1.12,14,0,-3),
              pakrt=(PP,-95,(70,20,60),(70,-20,60),(0.12,0.1),0.35,1.05,-14,0,6)),
              set_beat(-3.55,4.6,12,roll=72,z=0.18),show_label(None)),
  'Dimas: "Aduh! Kakiku kena standar!"','REAKSI TABRAKAN - jatuh kesakitan')
# 15c Dimas bangun lagi
S(((-7.0,0.0,2.1),(-3.0,4.3,0.85)),lambda:(trio(dimas=((-2.55,3.2,0),-120,(30,18,80),(95,-30,85),(0.12,0.09),0.3,0.85,10,8,8),
              nara=(PN,90,CALM_L,(75,-28,80),(0.13,0.1),0.1,1.0,14,0,2),
              pakrt=(PP,-95,CALM_L,(80,-25,75),(0.13,0.09),-0.05,0.95,-12,0,3)),
              set_beat(-3.55,4.6,12,roll=72,z=0.18),show_label(None)),
  'Dimas: "Aman... aku bangun lagi."','REAKSI - bangun')
# 16 sorot STANDAR
S(((-6.2,1.6,1.3),(-3.8,4.4,0.4)),lambda:(trio(dimas=((-2.3,3.05,0),-140,CALM_L,CALM_R,(0.1,0.1),0.35,1.05,-12,10,8)),
              set_beat(-3.55,4.6,12,roll=72,z=0.18),show_label('standar')),
  'Pak RT: "Standarnya belum turun, Mas."','SOROT OBJEK - standar')
# 17 punchline Pak RT, Dimas malu
S(MED,lambda:(trio(pakrt=(PP,190,(15,12,40),(92,-18,30),(0.15,0.12),-0.2,0.88,16,0,4),
                    dimas=(PD,175,(12,14,55),(12,-14,55),(0.1,0.05),0.35,0.7,0,20,10),
                    nara=(PN,130,(90,42,95),(90,-42,95),(0.16,0.13),-0.3,0.75,10,0,6)),
              set_beat(-3.55,4.6,12,roll=72,z=0.18),show_label(None)),
  'Pak RT: "Teknologi membantu, standarnya tetap diturunkan dulu."','POSE AKHIR - punchline')
# 18 Dimas menegakkan Beat + standar turun
S(((-7.0,0.0,2.1),(-3.0,4.3,0.85)),lambda:(trio(dimas=((-3.3,3.2,0),8,(68,14,45),(68,-14,45),(0.13,0.08),0.05,1.0,0,8,12),
              nara=(PN,65,CALM_L,(70,-30,80),(0.14,0.1),-0.15,0.92,16,0,0),
              pakrt=(PP,-80,CALM_L,(95,-20,70),(0.14,0.09),-0.15,0.92,-14,0,2)),
              set_beat(-3.4,4.6,12,roll=7),show_label(None)),
  'Dimas: "Siap, standar turun!"','AKSI - memperbaiki')
# 19 trio senang, Veloz + Beat rapi
S(WIDE,lambda:(trio(nara=(PN,165,(145,45,75),(20,-12,40),(0.15,0.12),-0.2,0.9,8,0,-3),
                    dimas=(PD,180,(145,45,75),(145,-45,75),(0.15,0.12),-0.2,0.9,0,0,-3),
                    pakrt=(PP,195,(20,12,40),(145,-45,75),(0.15,0.1),-0.15,0.92,-8,0,-2)),
              set_veloz(1.5,8.5,0),set_beat(-3.4,4.6,12,roll=7),show_label(None)),
  'Semua: "Parkir rapi, hati tenang!"','POSE AKHIR - senang')
# 20 closing wide kota hidup
S(((0,-10.0,4.6),(0,8,2.0)),lambda:(trio(),set_veloz(1.5,8.5,0),set_beat(-3.4,4.6,12,roll=7),show_label(None)),
  'Narator: "Teknologi membantu, akal tetap dipakai."','POSE AKHIR - closing')

os.makedirs(OUT+'/stills',exist_ok=True)
import json as _json
meta=[]
only=os.environ.get('ONLY')
for i,(cam_,fn,caption,pose_name) in enumerate(SHOTS,1):
    if only and str(i) not in only.split(','): continue
    for w in waves: w.hide_render=True
    glowline.hide_render=True
    fn(); look(cam_[0],cam_[1])
    sc.render.filepath=f'{OUT}/stills/shot{i:02d}.png'
    bpy.ops.render.render(write_still=True)
    meta.append(dict(shot=i,pose=pose_name,caption=caption))
    print('SHOT',i,pose_name,flush=True)
_json.dump(meta,open(OUT+'/shots.json','w'),ensure_ascii=False,indent=1)
print('DONE',len(meta),'stills')

# rerun: contact sheet robust

# rerun2 diagnostik
