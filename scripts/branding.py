"""Local branding. Never send show metadata to a web search."""
from pathlib import Path
import re,subprocess
import numpy as np
from production import sha,write,read,require

def capture(src,*args):
    return subprocess.check_output(['ffmpeg','-v','error','-nostdin','-protocol_whitelist','file',
        '-format_whitelist','mov,matroska,webm,avi,mpeg,mpegts,image2,png_pipe,jpeg_pipe,webp_pipe',
        '-i',str(src),*args],timeout=25,stderr=subprocess.DEVNULL)

def discover(rows,title):
    key=[r['sha256'] for r in rows]
    logo=Path('work/brand.png')
    if Path('branding.json').exists():
        old=read('branding.json')
        if old['episodes']==key and (not old.get('logo') or logo.exists() and sha(logo)==old['digest']):return old
    sources=[]
    for base in dict.fromkeys(Path(r['path']).parent for r in rows):
        for folder in [base,base/'assets',base/'branding',base/'artwork']:
            if not folder.is_dir() or folder.is_symlink():continue
            for f in sorted(folder.iterdir()):
                if (not f.is_symlink() and f.is_file() and f.suffix.lower() in ('.png','.jpg','.jpeg','.webp')
                    and re.search('logo|cover|artwork|brand|'+re.escape(title),f.stem,re.I) and f.stat().st_size<16000000):
                    sources.append((f,'0:v:0'))
    sources.extend((r['path'],'0:'+str(r['cover'])) for r in rows if r.get('cover') is not None)
    brand=dict(episodes=key,title=title)
    for source,stream in sources:
        try:
            raw=capture(source,'-map',stream,'-frames:v','1','-vf','scale=800:540:force_original_aspect_ratio=decrease',
                   '-c:v','png','-f','image2pipe','-')
            if raw.startswith(b'\x89PNG'):
                logo.write_bytes(raw)
                brand.update(logo=logo.name,digest=sha(logo),origin=str(source))
                break
        except (subprocess.SubprocessError,OSError):continue
    swatches=[]
    for src in ([logo] if brand.get('logo') else [r['path'] for r in rows]):
        try:
            pixels=capture(src,'-map','0:V:0','-frames:v','1','-vf','scale=48:32','-pix_fmt','rgb24','-f','rawvideo','-')
            if pixels:swatches.extend(np.frombuffer(pixels,np.uint8).reshape(-1,3))
        except (subprocess.SubprocessError,OSError):continue
    if not swatches and brand.get('logo'):
        raw=capture(rows[0]['path'],'-map','0:V:0','-frames:v','1','-vf','scale=48:32','-pix_fmt','rgb24','-f','rawvideo','-')
        swatches=np.frombuffer(raw,np.uint8).reshape(-1,3).tolist()
    require(len(swatches)>0,'could not sample brand colors')
    colors,counts=np.unique(np.array(swatches,dtype=int)//24*24+12,axis=0,return_counts=True)
    color=colors[np.argmax(counts*(1+np.ptp(colors,axis=1)/18))]
    # Preserve hue while keeping white titles readable.
    rgb=np.clip(color*min(1.,76/max(1,np.dot(color,[.21,.72,.07]))),12,160).astype(int)
    brand['color']='0x%02X%02X%02X'%tuple(rgb)
    write('branding.json',brand)
    return brand
