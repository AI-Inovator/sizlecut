"""Package source plus one built app, preserving Mac symlinks and executable bits."""
from pathlib import Path
import subprocess,os,stat,sys,zipfile,hashlib,unicodedata
SRC=Path(__file__).resolve().parents[1]
def walk(src,omit=()):
    for p in sorted(src.iterdir()):
        if p.name in omit or p.name in {'.DS_Store','__pycache__'} or p.suffix=='.pyc':
            continue
        if p.is_symlink() or p.is_file():yield p
        elif p.is_dir():yield from walk(p,omit)
def inventory(app):
    # Include every shipped binary and symlink, even inside third-party runtimes.
    keys=set()
    result=['path\tkind\tpermissions\tbytes\tsha256_or_symlink_target']
    for f in sorted(app.rglob('*')):
        key=f.relative_to(app.parent).as_posix()
        normalized=unicodedata.normalize('NFD',key).casefold()
        if normalized in keys:raise ValueError('ambiguous Mac path '+key)
        keys.add(normalized)
        mode=oct(f.lstat().st_mode & 0o777)
        if f.is_symlink():
            value=str(f.readlink())
            if f.readlink().is_absolute() or app not in f.resolve(strict=True).parents:raise ValueError(key)
            kind='link'
        elif f.is_dir():continue
        elif f.is_file():
            with f.open('rb') as src:value=hashlib.file_digest(src,'sha256').hexdigest()
            kind='file'
        else:raise ValueError(key)
        result.append('\t'.join((key,kind,mode,str(f.lstat().st_size),value)))
    return '\n'.join(result)+'\n'

def package(app,dest):
    app=app.resolve(strict=True)
    if app.name!='Sizlecut.app' or not (app/'Contents/MacOS/Sizlecut').is_file():raise ValueError(app)
    if app in dest.resolve().parents:raise ValueError('Archive must be outside the application')
    if sys.platform=='darwin':
        subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict','--verbose=4',str(app)],check=True)
    else:
        subprocess.run([sys.executable,'-B',str(SRC/'tools/seal_check.py'),str(app)],check=True)
    (SRC/'APP-FILES.tsv').write_text(inventory(app),encoding='utf-8')
    srcfiles=list(walk(SRC,('.git','Sizlecut.app','dist','node_modules','.venv')))
    srcfiles=[f for f in srcfiles if f!=SRC/'SHA256SUMS' and f.suffix.lower()!='.zip']
    if any(f.is_symlink() for f in srcfiles):raise ValueError('unexpected source symlink')
    index=''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(SRC).as_posix()+'\n' for f in srcfiles)
    (SRC/'SHA256SUMS').write_text(index)
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as archive:
        for f in [*srcfiles,SRC/'SHA256SUMS']:
            archive.write(f,f.relative_to(SRC))
        # Include every signed resource, empty localization folders and dot-directory.
        for base,dirs,files in os.walk(app,followlinks=False):
            for name in sorted(dirs+files):
                f=Path(base)/name
                key=f.relative_to(app.parent).as_posix()
                if f.is_symlink():
                    target=f.readlink()
                    if target.is_absolute() or app not in f.resolve(strict=True).parents:raise ValueError(key)
                    z=zipfile.ZipInfo(key)
                    z.create_system=3
                    z.external_attr=(stat.S_IFLNK|0o777)<<16
                    archive.writestr(z,str(target).encode())
                else:archive.write(f,key)
    with zipfile.ZipFile(dest) as z:
        if z.testzip() or len(set(z.namelist()))!=len(z.infolist()):raise ValueError('ZIP validation failed')
        print('Checked',len(z.infolist()),'entries and',len(srcfiles),'source files')
if __name__=='__main__':package(Path(sys.argv[1]),Path(sys.argv[2]).absolute())
