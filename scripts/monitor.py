"""Create local display derivatives only. Never used to authorize delivery."""
import base64,json,sys,subprocess,os
from pathlib import Path
import numpy as np
from production import read,digest
from editor import inventory_title
from dashboard import settings
def cmd(f,t=0):
    return ['ffmpeg','-v','error','-nostdin','-threads','2','-protocol_whitelist','file','-format_whitelist',
        'mov,matroska,webm,avi,mpeg,mpegts,ogg,flac,wav,mp3,aac,asf,flv','-ss',str(max(t,0)),'-i',str(f)]
def capture(f,t=0,n=1,d=1):
    vf='scale=176:100:force_original_aspect_ratio=decrease,pad=176:100:(ow-iw)/2:(oh-ih)/2'
    if n>1:vf=f'fps={n/d},'+vf+f',tile={n}x1'
    raw=subprocess.check_output(cmd(f,t)+['-an','-vf',vf,'-frames:v','1','-q:v','5','-f','mjpeg','-'],timeout=45)
    if raw:return 'data:image/jpeg;base64,'+base64.b64encode(raw).decode()
    return capture(f,t) if n>1 else None
def waveform(f,t,d,points,repeat=False):
    args=cmd(f,0 if repeat else t)
    if not repeat:args+=['-t',str(d)]
    raw=subprocess.check_output(args+['-vn','-ac','1','-ar','4000','-f','s16le','-'],timeout=90)
    a=np.frombuffer(raw,dtype='<i2').astype(float)
    if repeat:a=np.resize(np.roll(a,-round(t*4000)),round(d*4000))
    return [int(max(abs(part),default=0)) for part in np.array_split(a,points)]
def probe(path):
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file',
        '-format_whitelist','mov,matroska,webm,avi,mpeg,mpegts,asf,flv,ogg','-show_format','-show_streams','-of','json',str(path)],timeout=45))
    v=next(s for s in data['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic'))
    tags=data['format'].get('tags',{})
    return dict(path=path,duration=float(data['format']['duration']),width=v['width'],height=v['height'],rate=v['r_frame_rate'],tags={k.lower():v for k,v in tags.items()})
def generate(root,data):
    rows=data.get('rows') or [probe(p) for p in data['paths']]
    tiles=root/'Tiles'
    tiles.mkdir(mode=0o700,exist_ok=True)
    def cached(f,t=0,n=1,d=1):
        tile=tiles/digest([str(f),os.stat(f).st_mtime_ns,t,n,d])
        if tile.exists():return tile.read_text()
        result=capture(f,t,n,d)
        if result:tile.write_text(result)
        return result
    media=[dict(name=Path(r['path']).name,thumb=cached(r['path'],min(2,r['duration']/3)),
        width=r['width'],height=r['height'],rate=r['rate'],duration=r['duration']) for r in rows]
    show=inventory_title(rows)
    album=next((rows[0]['tags'][k] for k in ('show','series','album') if rows[0]['tags'].get(k)),None)
    scope=digest(album.casefold() if album else (show.casefold() if show!='Episode highlights' else sorted({str(Path(r['path']).parent) for r in rows})))
    prefs=root/'Preferences'/scope
    event=dict(type='media',media=media,show=show,defaults=settings(read(prefs) if prefs.exists() else {}))
    strips=[];wave=[]
    for c in data.get('clips',[]):
        src=rows[c['media']]['path']
        strips.append(cached(src,c['start'],6,c['duration']))
        if not data.get('song'):wave.extend(waveform(src,c['start'],c['duration'],max(30,round(c['duration']*40))))
    if data.get('song'):wave=waveform(data['song'],data['offset'],data['duration'],4096,True)
    if data.get('key') and media:
        thumb=cached(data['output'],min(3,data['duration']/2)) if data.get('output') else media[0]['thumb']
        if thumb:(tiles/digest(data['key'])).write_text(thumb)
        event['thumb']=thumb
    return dict(event,strips=strips,wave=wave)
if __name__=='__main__':print(json.dumps(generate(Path.cwd(),json.load(sys.stdin))))
