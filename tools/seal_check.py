"""Independent checks for the pinned cross-host app. No Apple policy or trust verdict."""
import hashlib
from pathlib import Path
import plistlib
import struct
import sys
from audit import check
from native import section, inspect

def directory(exe, info=None, resources=None):
    inspect(exe)  # code pages
    b=section(exe.read_bytes())
    i=32
    for _ in range(struct.unpack_from('<I',b,16)[0]):
        cmd,size=struct.unpack_from('<II',b,i)
        if cmd==0x1d:
            off,n=struct.unpack_from('<II',b,i+8)
            sig=b[off:off+n]
            break
        i+=size
    else:raise ValueError(exe)
    slots={}
    for j in range(struct.unpack_from('>I',sig,8)[0]):
        key,pos=struct.unpack_from('>II',sig,12+8*j)
        slots[key]=sig[pos:pos+struct.unpack_from('>I',sig,pos+4)[0]]
    cd=slots[0]
    flags,base,ident,count,_,limit=struct.unpack_from('>6I',cd,12)
    check(flags&2 and limit==off and cd[36:38]==bytes([32,2]),exe)
    if info:
        check(count>=3 and cd[ident:].split(b'\0')[0].decode()==plistlib.loads(info)['CFBundleIdentifier'],exe)
        for i,data in ((1,info),(2,slots[2]),(3,resources)):
            check(cd[base-i*32:base-(i-1)*32]==hashlib.sha256(data).digest(),f'{exe} special slot {i}')
    return hashlib.sha256(cd).digest()[:20]

def bundle(path):
    app=path.suffix=='.app'
    root=path/('Contents' if app else 'Versions/A')
    info=(root/('Info.plist' if app else 'Resources/Info.plist')).read_bytes()
    exe=plistlib.loads(info)['CFBundleExecutable']
    binary=root/'MacOS'/exe if app else root/exe
    raw=(root/'_CodeSignature/CodeResources').read_bytes()
    digest=directory(binary,info,raw)
    seals=plistlib.loads(raw)
    entries=seals['files2']
    expected=set()
    def visit(parent):
        for p in sorted(parent.iterdir()):
            name=p.relative_to(root).as_posix()
            if p==binary or name in ('Info.plist','PkgInfo','_CodeSignature'):continue
            if p.is_symlink():
                check(entries[name]['symlink']==str(p.readlink()),p)
            elif p.parent==root/'Frameworks' and p.suffix in ('.app','.framework'):
                check(bundle(p)==entries[name]['cdhash'],p)
            elif p.is_dir():
                visit(p)
                continue
            elif 'cdhash' in entries[name]:
                check(directory(p)==entries[name]['cdhash'],p)
            else:
                with p.open('rb') as f:check(hashlib.file_digest(f,'sha256').digest()==entries[name]['hash2'],p)
            expected.add(name)
    visit(root)
    check(expected==set(entries),sorted(expected.symmetric_difference(entries))[:6])
    for name,item in seals['files'].items():
        with (root/name).open('rb') as f:
            check(hashlib.file_digest(f,'sha1').digest()==(item['hash'] if isinstance(item,dict) else item),name)
    print('PASS',path.name,len(entries),'v2 entries,',len(seals['files']),'v1 entries, CDHash',digest.hex())
    return digest

if __name__=='__main__':bundle(Path(sys.argv[1]).resolve(strict=True))
