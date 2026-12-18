"""Deterministic local editor. Rank complete spoken thoughts, then budget whole clips in frames."""
import re,math,statistics
from collections import Counter
from pathlib import Path
import production as prod

FPS=30
INTRO=2
OUTRO=3
FILL=re.compile(r'\b(sponsor(?:ed)?|subscribe|discount|promo code|brought to you|welcome (?:to|back)|thank you for listening|this episode|today.s guest|our website|follow us|join us next|thanks for|audio check|visit us|like and share)\b',re.I)
HOOK=re.compile(r'\b(imagine|never|nobody|everybody|surpris\w*|change\w*|discover\w*|why|what if|actually|first|secret|mistake|think|different|believe|problem|truth|really|exactly|biggest|million|nobody|impossible|amazing|instead|important|love|risk)\b',re.I)
def inventory_title(entries):
    for key in ('show','album','series','title'):
        labels={x['tags'].get(key,'').strip() for x in entries}
        if len(labels)==1 and next(iter(labels)):
            return next(iter(labels))[:38]
    # Retain a shared show title if available. Don't invent an official identity.
    import os
    names=[re.split(r'\s+(?:[-–—|]|[Ee]p(?:isode)?\.?\s*\d+|[Ss]\d+[Ee]\d+)',Path(r['path']).stem)[0] for r in entries]
    common=os.path.commonprefix(names).strip(' .-_0123456789')
    return common[:36].replace('_',' ') if len(common)>3 and not re.fullmatch(r'(?:video|recording|episode|IMG|DSC)',common,re.I) else 'Episode highlights'

def tokens(t):
    return set(re.findall(r"[a-z']{4,}",t.lower()))-set('that there this what just have when which they like would more been about from some really then know your very with into could going were think right want'.split())

def pauses(path):
    """Decode once. Use real gaps in the audio, independent of ASR punctuation."""
    import subprocess
    import numpy as np
    # FFmpeg log labels vary between builds. Inspect both channels directly
    # on a 48 kHz clock. A quiet run can cross any number of read buffers.
    rate=48000
    threshold=10**(-35/20)
    minimum=round(.14*rate)
    args=['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file',
          '-format_whitelist','mov,matroska,webm,avi,mpeg,mpegts,asf,flv,ogg',
          '-i',str(path),'-map','0:a:0','-vn','-ac','2','-ar',str(rate),'-f','f32le','-']
    spans=[]
    offset=0
    start=None
    with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as decoder:
        try:
            while raw:=decoder.stdout.read(rate*8*4):
                samples=np.frombuffer(raw,dtype='<f4').reshape(-1,2)
                prod.require(np.isfinite(samples).all(),'invalid episode audio')
                quiet=(np.abs(samples[:,0])<threshold)&(np.abs(samples[:,1])<threshold)
                changes=np.flatnonzero(np.diff(quiet,prepend=start is not None))
                for place in changes:
                    pos=offset+int(place)
                    if quiet[place]:
                        start=pos
                    else:
                        if pos-start>=minimum:spans.append((start/rate,pos/rate))
                        start=None
                offset+=len(quiet)
            prod.require(decoder.wait()==0 and offset,'cannot check episode pauses')
        finally:
            if decoder.poll() is None:decoder.kill()
    if start is not None and offset-start>=minimum:spans.append((start/rate,offset/rate))
    return spans


def candidates(entry):
    from bisect import bisect_left
    t=prod.read(entry['transcript'])
    words=[w for s in t['segments'] for w in s['words'] if w['word'].strip()]
    quiet=pauses(entry['path'])
    ends=[b for a,b in quiet]
    def handle(left,right,leading):
        # The complete fade and an extra frame must fit in measured silence.
        for j in range(bisect_left(ends,left),len(quiet)):
            a,b=quiet[j]
            if a>=right:break
            lo=math.ceil(max(left,a)*FPS-1e-6)
            hi=math.floor(min(right,b)*FPS+1e-6)
            if hi-lo>=FADE+1:
                spare=min(2 if leading else 3,hi-lo-FADE-1)
                return (hi-FADE-1-spare if leading else lo+FADE+1+spare),spare
        return None,0
    parts=[];start=0
    for i,w in enumerate(words):
        nxt=words[i+1] if i+1<len(words) else None
        gap=(nxt['start'] if nxt else entry['duration'])-w['end']
        token=w['word'].strip().rstrip('"”’'+chr(39))
        if (gap>=.20 and re.search(r'[?!.。！？]$',token)
                and not re.search(r'(?:\.{2,}|^(?:Mr|Mrs|Ms|Dr|Sr|Jr|Prof|vs|etc|[A-Z])\.)$',token,re.I)):
            if w['end']>words[start]['start']:parts.append((start,i))
            start=i+1
    indexed=[]
    for k,(a,_) in enumerate(parts):
        for _,b in parts[k:k+4]:
            s,e=words[a]['start'],words[b]['end']
            if e-s>15.5:break
            if e-s<4.2 or b-a<9:continue
            span=words[a:b+1]
            text=' '.join(w['word'].strip() for w in span)
            if FILL.search(text) or len(tokens(text))<4:continue
            if any(v['start']-u['end']>1 for u,v in zip(span,span[1:])):break
            confidence=statistics.mean(w['probability'] for w in span)
            if confidence<.59 or len(set(text.lower().split()))<len(span)*.52:continue
            left=max(0,words[a-1]['end'] if a else 0)
            right=min(entry['duration'],words[b+1]['start'] if b+1<len(words) else entry['duration'])
            lo,trimLeft=handle(max(left,s-.35),s,True)
            hi,trimRight=handle(e,min(right,e+.40),False)
            if lo is None or hi is None:continue
            reasons=[]
            if '?' in text:reasons.append('question')
            if HOOK.search(text):reasons.append('emphasis')
            if re.search(r'\d',text):reasons.append('specific figure')
            if e-s<10 and text[-1] in '.!?':reasons.append('short complete thought')
            score=(confidence*4+min(2,len(tokens(text))/8)+.72*len(reasons)
                +min(1,(right-e+s-left)*1.2)-abs(9-(e-s))*.13
                -(1.4 if re.match(r'^(and|but|so|then|or|yeah|yes|okay|you know|it|that|they)\b',text,re.I) else 0)
                -(1 if text[-1] not in '.!?' else 0))
            context=' '.join(w['word'].strip() for w in words[max(0,a-12):a]+words[b+1:b+13])
            if re.search(r"\b(?:because|until|instead|but then|turned out|realized)\b",text,re.I):
                score+=1.1
                reasons.append('turning point')
            if re.search(r"\b(?:lost|terrified|laugh|cry|loved|afraid|joy|proud|scared)\b",text,re.I):
                score+=.8
                reasons.append('emotional detail')
            if re.search(r"\b(?:and|or|the|because|so|with|then|of|to)[,.!? ”’]*$",text,re.I):continue
            lead=s-lo/FPS
            tail=hi/FPS-e
            indexed.append(dict(lo=lo,hi=hi,trimLeft=trimLeft,trimRight=trimRight,source=entry['path'],transcript=entry['transcript'],quote=text,
                       score=round(score,4),lead=lead,tail=tail,context=context,tone='expressive' if len(reasons)>1 else 'conversational',why=', '.join(reasons) or 'clear statement'))
    return sorted(indexed,key=lambda c:-c['score'])

FADE=3
def overlap(c,r):
    return c['source']==r['source'] and c['lo']<r['hi']+8 and r['lo']<c['hi']+8

def layout(picked,manual=False):
    top=sorted(picked,key=lambda r:-r['score'])
    ordered=[top[0],*top[2::2],*reversed(top[3::2]),top[1]] if len(top)>1 else top
    if manual:ordered=picked
    clips=[];frame=0;clean=[]
    for i,c in enumerate(ordered):
        if i:
            if min(ordered[i-1]['tail'],c['lead'])>=(FADE+.35)/FPS:frame-=FADE
            else:clean.append(i)
        clips.append(dict(source=c['source'],transcript=c['transcript'],start=c['lo']/FPS,end=c['hi']/FPS,
                          timeline_start=frame/FPS,quote=c['quote'],why=c['why']))
        frame+=c['hi']-c['lo']
    return clips,frame,clean

def choose(inventory,target,exclude=(),theme='',keep=()):
    index=prod.read('moments-index.json')
    terms=tokens(theme)
    documents=Counter()
    for candidates_for_episode in index.values():
        vocabulary=set()
        for c in candidates_for_episode:vocabulary.update(tokens(c['quote']))
        documents.update(vocabulary)
    pool=[]
    for source,items in index.items():
        for item in items:
            if any(overlap(item,r) for r in exclude):continue
            c=dict(item)
            keys=tokens(c['quote'])
            c['score']+=sum(math.log((len(index)+1)/documents[k]) for k in keys)/max(1,len(keys))
            if terms&keys:
                c['score']+=4
                c['why']+=', matches '+sorted(terms&keys)[0]
            c['_keys']=keys
            pool.append(c)
    goal=round((target-INTRO-OUTRO)*FPS)
    tol=min(5,.05*target)*FPS-2
    picked=list(keep)
    use=Counter(c['source'] for c in picked)
    # Reserve speech-free handles in frame units. Re-evaluate the actual ordered
    # overlaps before committing a choice, including after a change request.
    while True:
        remaining=goal-(layout(picked)[1] if picked else 0)
        if picked and abs(remaining)<=min(tol,18):break
        best=None
        prior=[tokens(c['quote']) for c in picked]
        for c in pool:
            length=c['hi']-c['lo']
            left=remaining-length
            if left < -tol-FADE*3:continue
            if any(overlap(c,b) for b in picked):continue
            keys=c['_keys']
            repeated=max((len(keys & v)/max(1,len(keys)) for v in prior),default=0)
            if repeated>.75:continue
            if left<145:
                left=goal-layout(picked+[c])[1]
                if left < -tol:continue
            rank=c['score']-repeated*3-1.8*use[c['source']]
            if abs(left)<=tol:rank+=12-abs(left)*.13
            elif left<130:rank-=20
            if best is None or rank>best[0]:best=(rank,c)
        if not best:break
        c=best[1];picked.append(c);use[c['source']]+=1
        if abs(goal-layout(picked)[1])<=tol:break
    for c in picked:c.pop('_keys',None)
    prod.require(picked,'Not enough distinct complete speech for the chosen length')
    clips,frame,clean=layout(picked)
    prod.require(clips and abs(goal-frame)<=tol,'Not enough distinct complete speech for the chosen length')
    text=' '.join(c['quote'] for c in clips)
    speed=len(text.split())/(frame/FPS)
    mood='driving' if speed>2.8 else 'reflective' if speed<2.1 else 'curious'
    flavor='personal storytelling' if re.search(r'\b(?:love|family|my|feel|afraid)\b',text,re.I) else 'question-led discussion' if '?' in text else 'conversation'
    return dict(clips=clips,tone=mood+' '+flavor,ideal_bpm={'driving':132,'reflective':110,'curious':122}[mood],
                body_frames=frame,show=inventory_title(inventory),clean=clean,fade=FADE/FPS,picked=picked)

def finish_spec(edit):
    state=prod.read('project_state.json')
    prefs=state['caption_preferences']
    brand=prod.read('branding.json')
    rows=edit['clips']
    punch=[]
    for i in sorted({0,len(rows)//2,len(rows)-1}):
        c=rows[i]
        t=c['timeline_start']+.75+state.get('treatment',0)%4*.2
        punch.append(dict(start=t,end=min(t+2.2,c['timeline_start']+c['end']-c['start']-.1),zoom=state.get('zoom',1.10)))
    card=dict(title=state.get('title',edit['show']),color=brand['color'])
    if brand.get('logo'):card['logo']=brand['logo']
    style=dict(highlight=prefs.get('highlight','#FFE34D'),placement=prefs.get('placement','bottom'),font_size=prefs.get('font_size',17))
    if style['placement']=='bottom':style['margin_v']=94
    return dict(intro=dict(**card,duration=INTRO,subtitle=state.get('tagline','Selected moments')),
                outro=dict(**card,duration=OUTRO,lines=[state.get('outro','Watch the full conversation')]),
                captions_srt=state['caption_file'],captions=style,punch_ins=punch)
