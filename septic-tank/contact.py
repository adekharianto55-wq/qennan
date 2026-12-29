import json, os
from PIL import Image, ImageDraw, ImageFont
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.environ.get('OUT_DIR',os.path.join(HERE,'out'))
meta=json.load(open(os.path.join(OUT,'shots.json')))
def font(s,bold=False):
    p='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    return ImageFont.truetype(p,s) if os.path.exists(p) else ImageFont.load_default()
def sheet(items,path,cols=6):
    tw,th,labelh=270,480,92
    rows=(len(items)+cols-1)//cols
    img=Image.new('RGB',(cols*tw,rows*(th+labelh)),(18,24,38)); d=ImageDraw.Draw(img)
    for i,m in enumerate(items):
        x=(i%cols)*tw; y=(i//cols)*(th+labelh)
        img.paste(Image.open(f"{OUT}/stills/shot{m['shot']:02d}.png").resize((tw,th)),(x,y))
        d.rectangle([x,y+th,x+tw,y+th+labelh],fill=(18,24,38))
        d.text((x+8,y+th+6),f"{m['shot']:02d} {m['pose']}",font=font(15,True),fill=(255,214,64))
        cap=m['caption']; lines=[]; cur=''
        for w in cap.split():
            if d.textlength(cur+' '+w,font=font(14))>tw-16: lines.append(cur); cur=w
            else: cur=(cur+' '+w).strip()
        lines.append(cur)
        for j,l in enumerate(lines[:3]): d.text((x+8,y+th+30+j*18),l,font=font(14),fill=(255,255,255))
    img.save(path,quality=88); print(path,img.size)
half=(len(meta)+1)//2
sheet(meta[:half],os.path.join(OUT,'contact-still-1.jpg'))
sheet(meta[half:],os.path.join(OUT,'contact-still-2.jpg'))

# commit hasil balik ke repo (perbaikan: push HEAD:main dari detached HEAD Actions)
try:
    import subprocess, shutil
    dest=os.path.join(HERE,'out-github-result')
    if os.path.isdir(dest): shutil.rmtree(dest)
    shutil.copytree(OUT,dest)
    root=subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip()
    subprocess.run(['git','config','user.email','render@qennan.local'],cwd=root)
    subprocess.run(['git','config','user.name','render-bot'],cwd=root)
    subprocess.run(['git','add','veloz-parkir-sendiri/out-github-result'],cwd=root,check=True)
    subprocess.run(['git','commit','-m','Hasil render still Septic Tank X-ray'],cwd=root)
    r=subprocess.run(['git','push','origin','HEAD:main'],cwd=root,capture_output=True,text=True)
    print('GIT PUSH',r.returncode,r.stdout[-800:],r.stderr[-800:])
    if r.returncode!=0:
        print('::warning::GIT PUSH GAGAL '+(r.stderr[-400:].replace(chr(10),' | ')))
except Exception as e:
    print('commit hasil gagal',e)
