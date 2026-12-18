"""Build a self-contained Apple silicon bundle from pinned release inputs. Developer use only."""
import argparse,hashlib,json,os,plistlib,shutil,subprocess,sys,tarfile,tempfile
from pathlib import Path
from urllib.request import urlopen
SRC=Path(__file__).resolve().parents[1]
INPUTS={
 'elect.zip':('https://github.com/electron/electron/releases/download/v45.7.0/electron-v45.7.0-darwin-arm64.zip',
              '6ccded869a1211225ae94258a0988429fe02aedbdafd979e09fb91c9445a01b3'),
 'pyarm.tar.gz':('https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.12.16%2B20261211-aarch64-apple-darwin-install_only_stripped.tar.gz',
              '3bd0bed8be496ce15ab7cd4e6d0426a43d72c238c3e101a618f078b8204ce937'),
 'ffmpeg-9.0.1-macos-arm64.zip':('https://github.com/video-commander/ffmpeg-builder/releases/download/v9.0.1-4/ffmpeg-9.0.1-macos-arm64.zip',
              'd0384565fc656057fb547704dcf091d3013fb18a27981fd0d1c98b053208d6a2'),
 'chrome.zip':('https://storage.googleapis.com/chrome-for-testing-public/151.0.7922.34/mac-arm64/chrome-headless-shell-mac-arm64.zip',
              'cb46a336dbe3d6f1339c5039c3083e4e5dd8e4379710790e34f8f4a865e2452d')}
def digest(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def obtain(cache,name,url,expected):
    item=cache/name
    item.parent.mkdir(parents=True,exist_ok=True)
    if not item.exists():
        tmp=item.with_suffix('.part')
        with urlopen(url,timeout=180) as source,tmp.open('wb') as dest:
            shutil.copyfileobj(source,dest)
        if digest(tmp)!=expected:raise ValueError('Unverified input '+name)
        tmp.replace(item)
    if digest(item)!=expected:raise ValueError('Changed input '+name)
    return item
def run(*args):
    subprocess.run(list(map(str,args)),check=True)
def resources(res,cache):
    for folder in ('engine/scripts','engine/references','app','model'):
        dst=res/folder
        if dst.exists():shutil.rmtree(dst)
        dst.mkdir(parents=True)
    for sub,types in [('scripts',('.py','.json')),('references',('.md',)),('desktop',('.js','.cjs','.css','.json','.html','.pdf'))]:
        for f in (SRC/sub).iterdir():
            if f.suffix in types:shutil.copy2(f,res/('app' if sub=='desktop' else 'engine/'+sub)/f.name)
    for name,h in json.loads((SRC/'scripts/model.json').read_text()).items():
        if name=='model.bin':continue
        p=obtain(cache,'turbo/'+name,'https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/4df90f75321148c3a29a9e2351b7ddf8f5b115a8/'+name,h)
        shutil.copy2(p,res/'model'/name)
    for f in (SRC/'tools/whisper-LICENSE',SRC/'LICENSE',SRC/'THIRD-PARTY.md'):
        shutil.copy2(f,res/f.name)
    hashes={str(f.relative_to(res)):digest(f) for folder in ('engine','app','model')
            for f in sorted((res/folder).rglob('*')) if f.is_file()}
    (res/'runtime.json').write_text(json.dumps(hashes,indent=2)+'\n')
def bundle(where,cache):
    for k,(url,h) in INPUTS.items():
        source=obtain(cache,k,url,h)
        if k.endswith('.zip'):run('unzip','-qo',source,'-d',where)
    app=where/'Sizlecut.app'
    (where/'Electron.app').rename(app)
    info=app/'Contents/Info.plist'
    plist=plistlib.loads(info.read_bytes())
    for key in list(plist):
        if key.endswith('UsageDescription') or key in ('ElectronAsarIntegrity','NSAppTransportSecurity'):del plist[key]
    plist.update(CFBundleDisplayName='Sizlecut',CFBundleName='Sizlecut',CFBundleExecutable='Sizlecut',
       CFBundleIconFile='Sizlecut.icns',CFBundleIdentifier='com.agy.sizlecut',CFBundleVersion='3.0.0',
       CFBundleShortVersionString='3.0.0',LSMinimumSystemVersion='14.0',LSApplicationCategoryType='public.app-category.video')
    info.write_bytes(plistlib.dumps(plist))
    (app/'Contents/MacOS/Electron').rename(app/'Contents/MacOS/Sizlecut')
    # Electron derives its helper executable path from the main executable name.
    for helper in list((app/'Contents/Frameworks').glob('Electron Helper*.app')):
        new=helper.stem.replace('Electron','Sizlecut')
        plistfile=helper/'Contents/Info.plist'
        sub=plistlib.loads(plistfile.read_bytes())
        sub.update(CFBundleName=new,CFBundleDisplayName=new,CFBundleExecutable=new,
                   CFBundleIdentifier='com.agy.sizlecut.helper'+('' if new=='Sizlecut Helper' else '.'+new.split('(')[-1].rstrip(')').lower()),
                   CFBundleVersion='3.0.0',CFBundleShortVersionString='3.0.0')
        plistfile.write_bytes(plistlib.dumps(sub))
        (helper/'Contents/MacOS'/helper.stem).rename(helper/'Contents/MacOS'/new)
        helper.rename(helper.with_name(new+'.app'))
    r=app/'Contents/Resources'
    (r/'default_app.asar').unlink()
    (r/'electron.icns').unlink(missing_ok=True)
    shutil.copy2(SRC/'desktop/Sizlecut.icns',r/'Sizlecut.icns')
    (where/'LICENSE').rename(r/'Electron-LICENSE')
    (where/'LICENSES.chromium.html').rename(r/'LICENSES.chromium.html')
    (where/'chrome-headless-shell-mac-arm64').rename(r/'browser')
    (where/'macos-arm64').rename(r/'media')
    with tarfile.open(cache/'pyarm.tar.gz') as t:t.extractall(r,filter='data')
    sp=r/'python/lib/python3.12/site-packages'
    shutil.rmtree(sp,ignore_errors=True)
    extra=['--no-index','--find-links',cache/'wheels'] if (cache/'wheels').is_dir() else []
    run(sys.executable,'-m','pip','--isolated','--disable-pip-version-check','install','--no-input',
        '--no-deps','--require-hashes','--only-binary=:all:','--no-compile','--target',sp,
        '--platform','macosx_14_0_arm64','--implementation','cp','--python-version','3.12','--abi','cp312',
        *extra,'-r',SRC/'requirements.txt')
    shutil.rmtree(sp/'bin',ignore_errors=True)
    for f in (r/'python/bin').iterdir():
        if f.name not in ('python','python3','python3.12'):f.unlink()
    for f in [r/'browser/chrome-headless-shell',r/'python/bin/python3.12',sp/'playwright/driver/node',
              r/'media/bin/ffmpeg',r/'media/bin/ffprobe',app/'Contents/MacOS/Sizlecut']:f.chmod(0o755)
    resources(r,cache)
    return app
def seal(app, signer=None):
    # The last writes to the staged bundle are signatures, inside out.
    if sys.platform == 'darwin':
        fw=app/'Contents/Frameworks'
        def sign(item):
            run('/usr/bin/codesign','--force','--sign','-','--timestamp=none',item)
        for framework in sorted(fw.glob('*.framework')):
            root=framework/'Versions/Current'
            for path in ('Helpers/*','Libraries/*.dylib','Resources/ShipIt'):
                for item in sorted(root.glob(path)):
                    if item.is_file() and not item.is_symlink():sign(item)
            sign(framework)
        for helper in sorted(fw.glob('*.app')):sign(helper)
        sign(app)
        run('/usr/bin/codesign','--verify','--deep','--strict','--verbose=4',app)
    else:
        # Reproducible staging on Linux. Never substitute it for Apple verification.
        if not signer or digest(signer)!='dab9a7465f96aba3c81e793775510f745b91a46b6418e89f7317b5d8fc7bcea2':
            raise ValueError('Expected pinned rcodesign 0.29.0 Linux x86_64')
        run(signer.resolve(),'sign',app)
        run(sys.executable,'-B',SRC/'tools/seal_check.py',app)
        print('Cross-host ad hoc seal only. Apple codesign verification pending.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=Path.home()/'Library/Caches/SizlecutBuild')
    p.add_argument('--output',type=Path,default=SRC/'dist/Sizlecut.app')
    p.add_argument('--rcodesign',type=Path,help='Pinned Linux staging tool only')
    a=p.parse_args()
    target=a.output.absolute()
    if target.exists() or target.name!='Sizlecut.app':p.error('Choose a new output folder ending in Sizlecut.app')
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        app=bundle(Path(work),a.cache.resolve())
        run(sys.executable,'-B',SRC/'tools/audit.py',app)

        seal(app,a.rcodesign)
        app.rename(target)
    print('Built',target)
if __name__=='__main__':main()
