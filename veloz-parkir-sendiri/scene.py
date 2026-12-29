import os, json, traceback
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.environ.get('OUT_DIR',os.path.join(HERE,'out'))
os.makedirs(OUT,exist_ok=True)
try:
    code=open(os.path.join(HERE,'scene_core.py')).read()
    exec(compile(code,os.path.join(HERE,'scene_core.py'),'exec'),{'__file__':os.path.join(HERE,'scene_core.py'),'__name__':'__main__'})
except Exception:
    tb=traceback.format_exc(); print(tb)
    json.dump({'error':tb},open(os.path.join(OUT,'shots.json'),'w'))
    try:
        from PIL import Image, ImageDraw
        img=Image.new('RGB',(1080,1920),(40,10,10)); d=ImageDraw.Draw(img)
        y=20
        for line in tb.splitlines()[-40:]:
            d.text((20,y),line[:110],fill=(255,255,255)); y+=28
        img.save(os.path.join(OUT,'contact-still-1.jpg')); img.save(os.path.join(OUT,'contact-still-2.jpg'))
        os.makedirs(os.path.join(OUT,'stills'),exist_ok=True)
        img.resize((540,960)).save(os.path.join(OUT,'stills','shot01.png'))
    except Exception as e:
        print('diag fail',e)

# rerun3

# rerun4 commit hasil

# rerun5 anotasi error

# rerun6
