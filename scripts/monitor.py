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
    if not any(s['codec_type']=='audio' for s in data['streams']):raise ValueError('no audio')
    tags=data['format'].get('tags',{})
    return dict(path=path,duration=float(data['format']['duration']),width=v['width'],height=v['height'],rate=v['r_frame_rate'],tags={k.lower():v for k,v in tags.items()})
def generate(root,data):
    rows=data.get('rows') or [probe(p) for p in data['paths']]
    tiles=root/'Tiles'
    tiles.mkdir(mode=0o700,exist_ok=True)
    def cached(f,t=0,n=1,d=1):
        tile=tiles/digest([str(f),os.stat(f).st_mtime_ns,t,n,d])
        if tile.exists():return tile.read_text()
        try:result=capture(f,t,n,d)
        except (OSError,subprocess.SubprocessError):
            if data.get('picking'):return None
            raise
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

def cloud_only(path,info):
    # Darwin SF_DATALESS, including modern File Provider placeholders without a suffix.
    return path.name.lower().endswith('.icloud') or bool(getattr(info,'st_flags',0)&0x40000000)

def pick(root,selection):
    import stat
    skipped=[];rows=[];seen=set()
    def walk(f):
        def skip(reason):skipped.append(f.name+' — '+reason)
        try:
            info=f.lstat()
            if stat.S_ISLNK(info.st_mode):return skip('This is a link. Select the original file.')
            if cloud_only(f,info):return skip('Only in cloud storage. This Mac has no local copy.')
            if f.name.startswith('.'):return skip('Hidden item.')
            if root==f or root in f.parents:return skip('This is part of a saved Sizlecut project.')
            if f in seen:return skip('Already selected.')
            seen.add(f)
            if stat.S_ISDIR(info.st_mode):
                if (f/'project_state.json').exists() or (f/'DELIVERY.json').exists():
                    return skip('Saved project folder. Choose source episodes.')
                children=sorted(f.iterdir())
                if not children:return skip('Empty folder.')
                for child in children:walk(child)
                return
            if not stat.S_ISREG(info.st_mode):return skip('Not a regular file.')
            if f.suffix.lower() not in {'.mp4','.mov','.m4v','.mkv','.avi','.webm','.mpg','.mpeg'}:
                return skip('Unsupported file type. Choose a video such as MP4 or MOV.')
            if f.name.lower() in {'instagram-reels.mp4','youtube-1080.mp4'}:
                return skip('This looks like a finished reel. Choose a source episode.')
            if not info.st_size:return skip('Empty file.')
            r=probe(str(f))
            if not 0<r['duration']<1e8 or not r['width'] or not r['height']:return skip('No playable video.')
            rows.append(r)
        except PermissionError:skip('This Mac cannot read it with the current permissions.')
        except FileNotFoundError:skip('File no longer available.')
        except StopIteration:skip('No video picture.')
        except (ValueError,KeyError):skip('Missing sound or timing information.')
        except subprocess.TimeoutExpired:skip('The video took too long to open.')
        except (OSError,subprocess.CalledProcessError):skip('Could not read this video. It may be incomplete.')
    for raw in selection:walk(Path(raw))
    event=generate(root,dict(rows=rows,picking=True)) if rows else dict(type='media',media=[])
    return dict(event,accepted=[r['path'] for r in rows],skipped=skipped)

if __name__=='__main__':
    data=json.load(sys.stdin)
    print(json.dumps(pick(Path.cwd(),data['selection']) if 'selection' in data else generate(Path.cwd(),data)))
