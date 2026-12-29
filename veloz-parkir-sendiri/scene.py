import os, sys, subprocess, urllib.request, tarfile, traceback
HERE=os.path.dirname(os.path.abspath(__file__))
def ann(m):
    for line in str(m).splitlines(): print('::error::'+line.replace('%','%25'),flush=True)
try:
    if not os.environ.get('VELOZ_NEW_BLENDER'):
        url='https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz'
        dst='/tmp/blender-5.3.1.tar.xz'
        if not os.path.exists('/tmp/blender-5.3.1-linux-x64/blender'):
            ann('unduh Blender 5.3.1')
            urllib.request.urlretrieve(url,dst)
            ann('unduh selesai '+str(os.path.getsize(dst)))
            with tarfile.open(dst) as t: t.extractall('/tmp')
        env=dict(os.environ); env['VELOZ_NEW_BLENDER']='1'
        r=subprocess.run(['/tmp/blender-5.3.1-linux-x64/blender','-b','--python',os.path.join(HERE,'scene_core.py')],env=env,capture_output=True,text=True)
        ann('blender baru exit '+str(r.returncode))
        ann('\n'.join((r.stdout+r.stderr).splitlines()[-25:]))
except Exception:
    ann(traceback.format_exc())
