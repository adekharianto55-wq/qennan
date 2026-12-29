import json, os, glob
from PIL import Image, ImageDraw, ImageFont
HERE=os.path.dirname(os.path.abspath(__file__))
cands=[os.environ.get('OUT_DIR'),os.path.join(HERE,'out'),os.path.join(os.getcwd(),'out'),'out']
OUT=next((c for c in cands if c and glob.glob(os.path.join(c,'stills','*.png'))),os.path.join(HERE,'out'))
print('OUT',OUT,sorted(glob.glob(os.path.join(OUT,'stills','*.png'))))
meta_path=os.path.join(OUT,'shots.json')
if os.path.exists(meta_path):
    meta=json.load(open(meta_path))
else:
    meta=[{'shot':int(os.path.basename(p)[4:6]),'pose':'','caption':''} for p in sorted(glob.glob(os.path.join(OUT,'stills','shot*.png')))]
def font(s,bold=False):
    p='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    return ImageFont.truetype(p,s) if os.path.exists(p) else ImageFont.load_default()
def sheet(items,path,cols=6):
    tw,th,labelh=270,480,92
    rows=(len(items)+cols-1)//cols
    img=Image.new('RGB',(cols*tw,rows*(th+labelh)),(18,24,38)); d=ImageDraw.Draw(img)
    for i,m in enumerate(items):
        x=(i%cols)*tw; y=(i//cols)*(th+labelh)
        img.paste(Image.open(f"{OUT}/stills/shot{m['shot']:02d}.png").convert('RGB').resize((tw,th)),(x,y))
        d.rectangle([x,y+th,x+tw,y+th+labelh],fill=(18,24,38))
        d.text((x+8,y+th+6),f"{m['shot']:02d} {m.get('pose','')}",font=font(15,True),fill=(255,214,64))
        cap=m.get('caption',''); lines=[]; cur=''
        for w in cap.split():
            if d.textlength(cur+' '+w,font=font(14))>tw-16: lines.append(cur); cur=w
            else: cur=(cur+' '+w).strip()
        lines.append(cur)
        for j,l in enumerate(lines[:3]): d.text((x+8,y+th+30+j*18),l,font=font(14),fill=(255,255,255))
    img.save(path,quality=88); print(path,img.size)
if isinstance(meta,dict):
    for line in str(meta.get('error','')).splitlines()[-35:]:
        print('::error::'+line.replace('%','%25'))
if isinstance(meta,dict) or not meta:
    os.makedirs(OUT,exist_ok=True)
    img=Image.new('RGB',(540,960),(40,10,10)); d=ImageDraw.Draw(img)
    d.text((20,20),'TIDAK ADA STILL: render Blender gagal diam-diam',font=font(20,True),fill=(255,255,255))
    img.save(os.path.join(OUT,'contact-still-1.jpg')); img.save(os.path.join(OUT,'contact-still-2.jpg'))
    json.dump({'error':'no stills','out':OUT},open(os.path.join(OUT,'shots.json'),'w'))
    raise SystemExit(0)
half=(len(meta)+1)//2
sheet(meta[:half],os.path.join(OUT,'contact-still-1.jpg'))
sheet(meta[half:],os.path.join(OUT,'contact-still-2.jpg'))

# commit hasil balik ke repo agar bisa diambil tanpa token artifact
try:
    import subprocess, shutil
    dest=os.path.join(HERE,'out-github-result')
    if os.path.isdir(dest): shutil.rmtree(dest)
    shutil.copytree(OUT,dest)
    root=subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip()
    subprocess.run(['git','config','user.email','render@qennan.local'],cwd=root)
    subprocess.run(['git','config','user.name','render-bot'],cwd=root)
    subprocess.run(['git','add','veloz-parkir-sendiri/out-github-result'],cwd=root,check=True)
    subprocess.run(['git','commit','-m','Hasil render still Veloz Parkir Sendiri'],cwd=root)
    r=subprocess.run(['git','push'],cwd=root,capture_output=True,text=True)
    print('GIT PUSH',r.returncode,r.stdout[-500:],r.stderr[-500:])
except Exception as e:
    print('commit hasil gagal',e)
