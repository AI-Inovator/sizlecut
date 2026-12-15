"""Cross-host checks. Validate the arm64 code-page hashes and dylib locations.
These checks cannot establish identity trust, Gatekeeper acceptance or notarization.
"""
from pathlib import Path
import hashlib,struct,sys
from audit import cpu,check

def section(b):
    magic=b[:4]
    if magic==b'\xcf\xfa\xed\xfe':return b
    for i in range(struct.unpack_from('>I',b,4)[0]):
        big=magic[3]==191
        arch,_,off,size=struct.unpack_from('>IIQQ' if big else '>IIII',b,8+i*(32 if big else 20))
        if arch==0x100000c:return b[off:off+size]
    raise ValueError('missing arm64')
def inspect(f):
    b=section(f.read_bytes())
    n=struct.unpack_from('<I',b,16)[0]
    i=32;sig=None;libs=[];rpaths=[]
    for _ in range(n):
        command,size=struct.unpack_from('<II',b,i)
        if command==0x1d:
            off,length=struct.unpack_from('<II',b,i+8)
            sig=b[off:off+length]
        if command in (0xc,0x80000018,0x8000001f,0x8000001c):
            path=b[i+struct.unpack_from('<I',b,i+8)[0]:i+size].split(b'\0')[0].decode()
            (rpaths if command==0x8000001c else libs).append(path)
        i+=size
    check(sig is not None,'unsigned '+str(f))
    magic,_,n=struct.unpack_from('>III',sig)
    check(magic==0xfade0cc0, f)
    hashes=0
    for j in range(n):
        slot,pos=struct.unpack_from('>II',sig,12+j*8)
        if slot!=0:continue
        cd=sig[pos:]
        magic,_,v,flags,where,_,_,pages,limit=struct.unpack_from('>9I',cd)
        length,alg,_,power=struct.unpack_from('>BBBB',cd,36)
        check(magic==0xfade0c02 and alg in (1,2,3,4) and 0<limit<=off,f)
        step=(1<<power) if power else limit
        check((limit+step-1)//step==pages,f)
        for page in range(pages):
            chunk=b[page*step:min(limit,(page+1)*step)]
            hashed=hashlib.new({1:'sha1',2:'sha256',3:'sha256',4:'sha384'}[alg],chunk).digest()[:length]
            check(hashed==cd[where+page*length:where+(page+1)*length],f)
        hashes+=pages
    check(hashes,f)
    return hashes,libs,rpaths

def main(root):
    root=root.resolve()
    allcode=[f for f in root.rglob('*') if f.is_file() and not f.is_symlink() and 0x100000c in cpu(f)]
    total=0;external=set();embedded=set()
    for f in allcode:
        count,libs,rpaths=inspect(f)
        total+=count
        for path in libs:
            if path.startswith(('/System/Library/','/usr/lib/')):continue
            if path.startswith('@loader_path/') and (f.parent/path[13:]).is_file():continue
            if path.startswith('@') and any(str(g).endswith('/'+Path(path).name) for g in allcode):
                embedded.add(path)
                continue
            external.add((f.name,path))
    for x in sorted(external):print('Unresolved',*x)
    check(not external,'Unbundled dependencies')
    print('PASS',len(allcode),'arm64 images,',total,'code-page hashes. All non-system library names present.')
if __name__=='__main__':main(Path(sys.argv[1]))
