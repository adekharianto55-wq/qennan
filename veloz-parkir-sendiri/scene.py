import os, sys, subprocess, urllib.request, tarfile
HERE=os.path.dirname(os.path.abspath(__file__))
if not os.environ.get('VELOZ_NEW_BLENDER'):
    url='https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz'
    dst='/tmp/blender-5.3.1.tar.xz'
    if not os.path.exists('/tmp/blender-5.3.1-linux-x64/blender'):
        print('unduh Blender 5.3.1',flush=True)
        urllib.request.urlretrieve(url,dst)
        with tarfile.open(dst) as t: t.extractall('/tmp')
    env=dict(os.environ); env['VELOZ_NEW_BLENDER']='1'
    r=subprocess.run(['/tmp/blender-5.3.1-linux-x64/blender','-b','--python',os.path.join(HERE,'scene_core.py')],env=env)
    print('blender baru exit',r.returncode,flush=True)
    sys.exit(0)
