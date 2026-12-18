"""Check arm64 slices, executables, package containment and every runtime asset digest."""
import hashlib,json,os,plistlib,struct,sys
from pathlib import Path

def check(ok,what):
    if not ok:raise ValueError(str(what))

def cpu(f):
    with f.open('rb') as stream:b=stream.read(1024)
    if b[:4]==b'\xcf\xfa\xed\xfe':return [struct.unpack_from('<I',b,4)[0]]
    if b[:4] in (b'\xca\xfe\xba\xbe',b'\xca\xfe\xba\xbf'):
        stride=20 if b[3]==190 else 32
        return [struct.unpack_from('>I',b,8+i*stride)[0] for i in range(struct.unpack_from('>I',b,4)[0])]
    return []
def audit(app):
    app=app.resolve(strict=True)
    contents=app/'Contents'
    r=contents/'Resources'
    icon='18e882b78ca6955a8aab35aac6399e661388ebd83a5d28c60ef81e0657935f5b'
    for item in (Path(__file__).resolve().parents[1]/'desktop/Sizlecut.icns',r/'Sizlecut.icns'):
        check(hashlib.sha256(item.read_bytes()).hexdigest()==icon,item)
    print('PASS source and packaged icon SHA-256',icon)
    sp=r/'python/lib/python3.12/site-packages'
    info=plistlib.loads((contents/'Info.plist').read_bytes())
    check(info['CFBundleIdentifier']=='com.agy.sizlecut' and info['CFBundleExecutable']=='Sizlecut',info)
    helpers=sorted((contents/'Frameworks').glob('*.app'))
    expected={'Sizlecut Helper'+suffix for suffix in ('',' (GPU)',' (Plugin)',' (Renderer)')}
    check({f.stem for f in helpers}==expected,'unexpected helper bundles')
    ids=set()
    for helper in helpers:
        data=plistlib.loads((helper/'Contents/Info.plist').read_bytes())
        check(all(data[key]==helper.stem for key in ('CFBundleName','CFBundleExecutable','CFBundleDisplayName')),helper)
        identifier=data['CFBundleIdentifier']
        check(identifier.startswith('com.agy.sizlecut.helper') and identifier not in ids,identifier)
        ids.add(identifier)
        executable=helper/'Contents/MacOS'/helper.stem
        check(os.access(executable,os.X_OK) and 0x0100000c in cpu(executable),executable)
        print('PASS',helper.name,identifier,'and matching executable')
    for exe in [contents/'MacOS/Sizlecut' ,r/'python/bin/python3.12',r/'browser/chrome-headless-shell',
                sp/'playwright/driver/node',r/'media/bin/ffmpeg',r/'media/bin/ffprobe']:
        check(os.access(exe,os.X_OK) and 0x0100000c in cpu(exe),exe)
    for name in ('ctranslate2','faster_whisper','av','numpy','tokenizers','bs4','playwright'):
        check((sp/name/'__init__.py').is_file(),name)
    check(not (sp/'onnxruntime').exists(),'unexpected telemetry runtime')
    guide=r/'app/Sizlecut-Guide.pdf'
    check(guide.read_bytes().startswith(b'%PDF-') and guide.read_bytes()==(Path(__file__).resolve().parents[1]/'desktop/Sizlecut-Guide.pdf').read_bytes(),'guide missing or differs')
    entries=json.loads((r/'runtime.json').read_text())
    check(set(entries)=={str(f.relative_to(r)) for d in ('app','engine','model') for f in (r/d).rglob('*') if f.is_file()},'incomplete manifest')
    for name,h in entries.items():check(hashlib.sha256((r/name).read_bytes()).hexdigest()==h,name)
    total=0
    for f in app.rglob('*'):
        if f.is_symlink():
            check(not f.readlink().is_absolute() and app in f.resolve(strict=True).parents,f)
        elif f.is_file() and (f.suffix in ('.so','.dylib','.node') or os.access(f,os.X_OK)):
            arches=cpu(f)
            if not arches and f.suffix not in ('.so','.dylib','.node'):continue
            check(0x0100000c in arches,f)
            total+=1
    print('Checked',len(entries),'assets and',total,'arm64 native components. Symlinks contained.')
if __name__=='__main__':audit(Path(sys.argv[1]))
