"""Objective sample checks. These measurements do not imply human viewing."""
import subprocess,json
import numpy as np
from pathlib import Path
from production import read, require
from make_captions import read_reviewed_srt
from analyze_music import waveform, MATCH_RATE
from editor import INTRO

def frame(path,t,crop=False,zoom=False):
    filters=[]
    if crop:filters.append('crop=1080:608:0:656')
    if zoom:
        filters.append('crop=%d:%d'%(round(1920/zoom/2)*2,round(1080/zoom/2)*2))
    filters.append('scale=480:270:flags=area')
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','2','-ss',f'{t:.5f}',
        '-i',str(path),'-map','0:v:0','-frames:v','1','-vf',','.join(filters),'-pix_fmt','gray','-f','rawvideo','-'],
         timeout=45)
    return np.frombuffer(raw,dtype=np.uint8).astype(float).reshape(270,480)

def inspect(files):
    edit=read('edit_manifest.json')
    cfg=read('work/finish.json')
    info=read('work/pre.mp4.finish.json')
    item=read('transfer.json')['recording']
    from editor import finish_spec
    require(cfg==finish_spec(edit),'branding or caption styling differs')
    intro=info['intro_s']
    samples={'intro':intro/2,'outro':info['duration_s']-info['outro_s']/2}
    for i,r in enumerate(edit['clips'][1:3]):
        samples['cut'+str(i+1)]=intro+r['timeline_start']+.15
    punches=cfg['punch_ins']
    p=punches[0]
    samples['punch']=intro+(p['start']+p['end'])/2
    captions=read_reviewed_srt(Path('work')/cfg['captions_srt'])
    state=read('project_state.json')
    require(captions,'empty captions')
    deletions=state.get('caption_deletions',[])
    require(len(captions)>=len(edit['clips'])-len(deletions),'missing timed speech')
    for row in edit['clips']:
        a=row['timeline_start']
        require(any(a<=lo<a+row['end']-row['start'] for lo,hi,t in captions)
                or any(a<=t<a+row['end']-row['start'] for t in deletions),'uncaptioned clip')
    for lo,hi,txt in sorted(captions,key=lambda c:len(c[2]),reverse=True):
        for frac in (.5,.8,.2,.9,.1):
            mid=lo+(hi-lo)*frac
            if mid-lo>.08 and hi-mid>.08 and not any(q['start']-.1<=mid<=q['end']+.1 for q in punches):
                samples['captions']=intro+mid
                break
        if 'captions' in samples:break
    require('captions' in samples,'no readable caption window')
    base={k:frame('work/master.mp4',t) for k,t in samples.items()}
    before=frame('work/body.mp4',samples['captions']-intro)
    zoom=frame('work/body.mp4',samples['punch']-intro,zoom=p['zoom'])
    source=frame('work/body.mp4',samples['punch']-intro)
    def err(x,y):return np.abs(x-y).mean()
    punch=base['punch'][:155]
    require(err(punch,zoom[:155])<err(punch,source[:155]),'zoom absent from sampled picture')
    voice=waveform('work/pre.mp4')
    import verify_music as gate
    import analyze_music as analysis
    plan=read('MUSIC_PLAN.json')
    reference=waveform(plan['track'],start=plan['music_start_s'],duration=plan['reel_duration_s'])
    def check_gaps(audio):
        levels=gate.gap_levels(gate.dialogue_residual(audio,voice),voice,reference,plan,analysis.MAX_TIMING_ERROR)
        require(levels['pass'],'Music and dialogue failed the pause check')
        return f"{len(levels['samples'])} pauses, median {levels['median_dbfs']} dBFS (need -36, each at least -42)"
    master_gaps=check_gaps(waveform('work/master.mp4'))
    out={}
    for key,file in files.items():
        vertical=key=='instagram-reels'
        comments={}
        metadata=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_format',str(file)]))
        credit=metadata['format']['tags']['comment']
        require(all(tag in credit for tag in (item['title'],item['artist'],item['page'],
            __import__('rights').assess(item))),'missing embedded credit')
        for name,t in samples.items():
            a=frame(file,t,vertical)
            delta=err(a,base[name])
            require(delta<12 and a.std()>3,'empty or mismatched sample '+name)
            comments[name]=f'{t:.2f}s, luma SD {a.std():.1f}, mean error {delta:.2f}/255 vs master'
            if name in ('intro','outro'):
                bright=int((a[60:225,20:460]>185).sum())
                require(bright>60,'empty title card')
                comments[name]+=f', {bright} bright title pixels'
            if name=='captions':
                band={'top':slice(0,110),'center':slice(74,200),'lower_third':slice(115,None),'bottom':slice(155,None)}[cfg['captions']['placement']]
                glyphs=int(((a[band]>180)&(a[band]-before[band]>36)).sum())
                require(glyphs>45,'no visible caption difference')
                comments[name]+=f', {glyphs} bright added pixels, {len(captions)} cues'
            if name=='punch':comments[name]+=', closer to centered crop than original'
        comments['boundaries']=', '.join(comments.pop(k) for k in list(comments) if k.startswith('cut')) or 'Single shot between cards'
        mix=waveform(file)
        comments['music']=f'Master {master_gaps}. Export {check_gaps(mix)}.'
        n=min(len(voice),len(mix))
        x,y=voice[:n],mix[:n]
        corr=float(np.dot(x,y)/max(1e-12,np.linalg.norm(x)*np.linalg.norm(y)))
        require(corr>.45,'weak speech correlation')
        comments['speech']=f'Speech correlation {corr:.3f}, 16 kHz mono analysis peak {np.max(np.abs(y)):.3f}. Independent window checks follow.'
        out[key]=comments
    return out
