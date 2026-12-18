"""Project-backed editor commands. Never authorize publication here."""
import re,unicodedata
from pathlib import Path
import production as prod,editor,analyze_music as music
from production import require,read,sha,write
FAMILIES=read(Path(__file__).with_name('music-styles.json'))['families']
FAMILY={s:f for f,names in FAMILIES.items() for s in names}
MEASURES=dict(zip(FAMILIES,('soul','country','electronic','hip hop','jazz','dance','rock','cinematic','pop','soul','funk','rock','classical','acoustic'),strict=True))
def profile(style):
    if style.lower() in music.STYLE_LIMITS:return style.lower()
    if style in ('Drone','New Age','Chillout / Lounge'):return 'ambient'
    if style in ('House','Techno','EDM','Disco','Dance-pop','Trance'):return 'dance'
    if style in ('Folk','Singer-songwriter','Traditional folk','Indie folk','Bossa nova'):return 'acoustic'
    return MEASURES[FAMILY[style]]
def plain(text):
    return ' '.join(re.findall('[a-z0-9]+',unicodedata.normalize('NFKD',text.casefold()).encode('ascii','ignore').decode()))
def matches(style,observation):
    require(style in FAMILY,'unknown style')
    names=style.split(' / ')
    if '(' in style:
        base,sub=style[:-1].split(' (')
        names=[style,sub] if base=='Indian classical' else [style,base,*sub.split(', ')]
    text=' '+plain(observation)+' '
    return any(' '+plain(n)+' ' in text and not re.search(r'\b(?:no|not|without|non) '+plain(n)+r'\b',text) for n in names)
def check_track(item,mp):
    require(item['sha256'] not in mp.get('excluded_tracks',[]),'already used')
    g=mp.get('genre','Auto')
    if g!='Auto':require(g in FAMILY and profile(g) in mp.get('styles',[]) and matches(g,item['observation']),'no track evidence for style')
def describe(item,edit,mp,a):
    if mp.get('genre','Auto')!='Auto':return mp['genre']
    for s in sorted(FAMILY,key=len,reverse=True):
        if matches(s,item['observation']) and music.measure_selection(a,[profile(s)])[0]:return s
    return {'driving':'Driving instrumental','reflective':'Reflective instrumental','curious':'Rhythmic instrumental'}[edit['tone'].split()[0]]
def apply(state,opts):
    require(type(opts)==dict,'invalid settings')
    mp,cp=state['music_preferences'],state['caption_preferences']
    for k,dest,allowed in [('platform',state,('both','youtube','instagram')),('placement',cp,('center','top','bottom','lower_third')),
            ('font_size',cp,range(13,26)),('highlight',cp,('#FFE34D','#70FFD5','#FFA1CE','#A3D8FF','#FFB075','#FFFFFF')),
            ('density',cp,('dense','sparse','standard'))]:
        if k in opts and opts[k] not in (None,''):
            require(opts[k] in allowed,'unknown setting')
            dest[k]=opts[k]
    if 'genre' in opts:
        g=opts['genre']
        require(g=='Auto' or g in FAMILY,'unknown style')
        mp.update(genre=g,styles=[] if g=='Auto' else [profile(g)])
    if 'direction' in opts:
        d=opts['direction']
        require(not d or d in music.DIRECTION_LIMITS,'unknown direction')
        mp['directions']=[d] if d else []
    if 'own' in opts:
        h=opts['own']
        require(h=='' or re.fullmatch('[a-f0-9]{64}',h),'invalid local audio')
        if h:state['own_audio']=h
        else:state.pop('own_audio',None)
    if 'tempo' in opts:
        require(opts['tempo'] in ('','faster','slower','same'),'invalid tempo')
        mp['tempo_choice']=opts['tempo'] or 'same'
def settings(state):
    mp,cp=state.get('music_preferences',{}),state.get('caption_preferences',{})
    return dict(platform=state.get('platform','both'),placement=cp.get('placement','bottom'),font_size=cp.get('font_size',17),
        highlight=cp.get('highlight','#FFE34D'),density=cp.get('density','standard'),genre=mp.get('genre','Auto'),
        direction=next(iter(mp.get('directions',[])),''))
def ordered(edit):
    table={(x['source'],x['lo'],x['hi']):x for x in edit['picked']}
    return [table[c['source'],round(c['start']*30),round(c['end']*30)] for c in edit['clips']]
def recut(edit,changes):
    original=ordered(edit)
    require(isinstance(changes,list) and 0<len(changes)<=len(original),'empty timeline')
    seen=set();picked=[]
    for op in changes:
        i=op['id']
        require(type(i)==int and 0<=i<len(original) and i not in seen,'duplicate clip')
        seen.add(i)
        c=original[i].copy()
        a,b=op.get('left',0),op.get('right',0)
        require(all(type(t)==int and t>=0 for t in (a,b)) and c['hi']-c['lo']-a-b>=45,'trim too far')
        if a or b:
            require(a<=c.get('trimLeft',0) and b<=c.get('trimRight',0),'trim would cut speech or a fade')
            c['lo']+=a;c['hi']-=b
            c.update(lead=c['lead']-a/30,tail=c['tail']-b/30,why='Trimmed pause',
                     trimLeft=c['trimLeft']-a,trimRight=c['trimRight']-b)
        picked.append(c)
    clips,frames,clean=editor.layout(picked,manual=True)
    return dict(edit,clips=clips,picked=picked,body_frames=frames,clean=clean)
def view(state,edit):
    return dict(settings=settings(state),show=state['show'],target=state['target_duration_s'],version=state['version'],
        manifest=sha('edit_manifest.json'),requested=bool(state.get('own_audio')),
        clips=[dict(episode=Path(c['source']).name,media=next(i for i,r in enumerate(state['episodes']) if r['path']==c['source']),
               start=c['start'],duration=c['end']-c['start'],at=2+c['timeline_start'],quote=c['quote'],why=c['why'],
               trimLeft=x.get('trimLeft',0),trimRight=x.get('trimRight',0),
               fadeIn=x['lead']>=3.35/30,fadeOut=x['tail']>=3.35/30) for c,x in zip(edit['clips'],ordered(edit))])
def details(state,package,verified):
    from make_captions import read_reviewed_srt
    from rights import assess
    edit=read('edit_manifest.json')
    item=read('transfer.json')['recording']
    a=read('analysis.json')
    return dict(**view(state,edit),track=package['track'],artist=item['artist'],license=item['license'],credit=assess(item),
        timing=package['timing'],peak=package['peak_s'],tone=state['tone'],bpm=a['bpm'],musicStart=package['music_start_s'],
        chosen=describe(item,edit,state['music_preferences'],a),ownMatched=state.get('own_audio')==item['sha256'],
        duration=verified['exports'][0]['timeline']['container_duration_s'],
        cues=[dict(time=a+2,end=b+2,text=t) for a,b,t in read_reviewed_srt(Path('work')/state['caption_file'])])
def library(root):
    reels=[]
    for p in (root/'Runs').glob('*/v[0-9]*'):
        if not re.fullmatch('[a-f0-9]{64}',p.parent.name) or not re.fullmatch('v[1-9][0-9]*',p.name) or p.resolve()!=p:continue
        try:
            s=read(p/'project_state.json')
            status=('Ready' if (p/'ACCEPTED.json').exists() else 'Waiting for your review') if (p/'READY.json').exists() else 'Building'
            changes=s.get('version_note','Automatic edit')
            if (p/'REVIEW.json').is_file():
                for x in read(p/'REVIEW.json')['rounds']:
                    faults=[{'music_clipping_placement':'timing'}.get(k,k) for k,v in (x.get('answers') or {}).items() if not v['happy']]
                    if faults:changes+=' · Updated '+', '.join(faults)
            key=p.parent.name+'/'+p.name
            thumb=root/'Tiles'/prod.digest(key)
            reels.append(dict(id=key,name=s.get('title') or s.get('show','New reel'),version=int(p.name[1:]),thumb=thumb.read_text() if thumb.exists() else '',
                status=status,date=int((p/'request.json').stat().st_mtime*1000),length=s.get('target_duration_s',0),changes=changes))
        except (OSError,KeyError,ValueError):continue
    return sorted(reels,key=lambda r:-r['date'])
