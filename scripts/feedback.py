"""Convert review controls to reproducible selection, plan and caption constraints."""
import re,shutil
from pathlib import Path
from production import require,read,sha,write
import analyze_music as music
import verify_music as gate

def parse_time(value):
    if isinstance(value,(float,int)) and not isinstance(value,bool):return float(value)
    parts=str(value).strip().split(':')
    require(len(parts)<=3 and all(re.fullmatch(r'\d+(?:\.\d+)?',v) for v in parts)
            and all(float(v)<60 for v in parts[1:]),'unrecognized time')
    return sum(float(v)*60**n for n,v in enumerate(reversed(parts)))

def length(value):
    if value=='Use the two-minute default':return None
    m=re.fullmatch(r'\s*(\d+(?:\.\d+)?|\.\d+)\s*(m(?:in(?:ute)?s?)?|s(?:ec(?:ond)?s?)?)?\s*',value,re.I)
    if m:return float(m[1])*(60 if (m[2] or '').lower().startswith('m') else 1)
    return parse_time(value)

def steer(prefs,opts,words,prior=None):
    styles=opts.get('styles',[])
    dirs=opts.get('directions',[])
    require(isinstance(styles,list) and isinstance(dirs,list),'invalid direction')
    msg=words.lower().replace('hip-hop','hip hop')
    for key in sorted([*music.DIRECTION_LIMITS,*music.PROFILE_ALIASES],key=len,reverse=True):
        canonical=music.canonical_profile(key)
        if canonical in music.DIRECTION_LIMITS and re.search(r'\b'+re.escape(key)+r'\b',msg):
            dirs=dirs+[canonical];msg=msg.replace(key,' ')
    negative=re.findall(r'\b(?:no|less|without|avoid|not)\s+(?:any |more )?([\w-]+)',msg)
    if negative:prefs['avoid']=sorted(set(prefs.get('avoid',[])+negative))
    styles=styles+[style for style in music.STYLE_LIMITS if style not in negative and re.search(r'\b'+style+r'\b',msg)]
    require(all(x in music.STYLE_LIMITS for x in styles) and all(x in music.DIRECTION_LIMITS for x in dirs),
            'unsupported profile')
    tempo=set()
    if opts.get('tempo') and opts['tempo']!='same':tempo.add(opts['tempo'])
    if re.search(r'\bfaster\b|speed (?:it )?up|increase (?:the )?tempo|higher bpm|quicker',msg):tempo.add('faster')
    if re.search(r'\bslower\b|slow (?:it )?down|decrease (?:the )?tempo|lower bpm',msg):tempo.add('slower')
    require(len(tempo)<=1 and tempo<={'slower','faster'},'conflicting tempo directions')
    if prior:
        if 'relative_tempo' in prefs:prefs.setdefault('tempo_history',[]).append(prefs.pop('relative_tempo'))
        prefs.setdefault('rejected',[]).append(prior['hash'])
        if tempo:
            prefs['relative_tempo']=dict(direction=next(iter(tempo)),previous_track_sha256=prior['hash'],
                previous_track_file=prior['path'],previous_bpm=prior['bpm'])
    if styles or dirs:
        prefs.setdefault('earlier_profiles',[]).append({k:prefs.get(k,[]) for k in ('styles','directions')})
        if styles:prefs['styles']=sorted(set(styles))
        prefs['directions']=sorted(set(dirs))
    if words.strip():prefs['creative_brief']=words

def placement(opts,words,plan):
    result={}
    start,peak=opts.get('start'),opts.get('peak')
    a,b=opts.get('skipFrom'),opts.get('skipTo')
    val=r'(\d+(?::\d+){0,2}(?:\.\d+)?)'
    msg=words.lower()
    m=re.search(r'start(?: (?:at|from))?\s*'+val,msg)
    if m:start=m[1]
    m=re.search(r'peak[^\d]{0,45}'+val,msg)
    if m:peak=m[1]
    m=re.search(r'(?:skip|exclude)\s*'+val+r'\s*(?:through|to|[-–])\s*'+val,msg)
    if m:a,b=m.groups()
    if start not in (None,''):result['music_start_forced']=parse_time(start)
    if peak not in (None,''):result['target_peak_s']=parse_time(peak)
    if a or b:
        left,right=parse_time(a),parse_time(b)
        require(left<right,'skip range must increase')
        result['excluded_sections']=[[left,right]]
    if not result:
        earlier='earlier' in msg or opts.get('move')=='earlier'
        later='later' in msg or opts.get('move')=='later'
        t=plan['track_peak_at_reel_s']
        shift=min(4,plan['reel_duration_s']*.23)
        if 'start' in msg and ('earlier' in msg or 'later' in msg) and 'peak' not in msg:
            result['music_start_forced']=max(0,plan['music_start_s']+(-shift if earlier else shift))
            return result
        delta=-shift if earlier or not later and t>plan['reel_duration_s']/2 else shift
        result['target_peak_s']=max(.1,min(plan['reel_duration_s']-.1,t+delta))
    return result

def plan_for(track,prefs):
    from editor import INTRO,OUTRO
    c=prefs.get('placement',{})
    return music.make_plan(track,'edit_manifest.json',INTRO,OUTRO,music_start=c.get('music_start_forced'),
          target_peak=c.get('target_peak_s'),exclude_sections=c.get('excluded_sections'))

def revisions(state,request,package,prior):
    opts=request['options']
    ans=request['answers']
    prefs=state['music_preferences']
    cap=state['caption_preferences']
    change=lambda key:not ans[key]['happy']
    from dashboard import apply
    settings={}
    if change('captions'):settings.update({k:opts[k] for k in ('highlight','font_size') if k in opts})
    if change('music'):
        settings.update({k:opts[k] for k in ('genre','direction','own','tempo') if k in opts})
        state.pop('own_audio',None)
    if 'platform' in opts:settings['platform']=opts['platform']
    apply(state,settings)
    state['iteration']=package['round']+1
    state['previous_caption']=state['caption_file']
    state['caption_edit']={}
    if change('overall'):
        state['treatment']=state.get('treatment',0)+1
        state['overall_note']=ans['overall']['notes']
        note=state['overall_note'].casefold()
        for key in ('title','tagline','outro'):
            if opts.get(key,'').strip():state[key]=opts[key].strip()
        if re.search('less zoom|gentler|calmer|softer|less intense',note):state['zoom']=1.08
        elif re.search('more zoom|bigger|stronger|more energy|punchier',note):state['zoom']=1.15
        else:state['zoom']=1.12 if state.get('zoom',1.10)!=1.12 else 1.10
    if change('captions'):
        note=ans['captions']['notes'].lower()
        density=opts.get('density') or ('sparse' if re.search('fewer|too many|too fast|less',note) else 'dense' if 'more' in note else '')
        location=opts.get('placement') or next((k for k in ['top','lower_third','center','bottom'] if k.replace('_',' ') in note),'')
        overrides=dict(cues=opts.get('cues',{}),replace={})
        cue=re.search(r'(?i)(?:cue|caption|line)\s*#?(\d+)\s*(?:should (?:say|read)|to|:)\s*(.+)',ans['captions']['notes'])
        if cue:overrides['cues'].setdefault(cue[1],cue[2].strip('“”"'))
        if re.search('larger|bigger|bolder',note):cap['font_size']=min(25,cap.get('font_size',17)+2)
        if re.search('smaller|smaller font',note):cap['font_size']=max(13,cap.get('font_size',17)-2)
        if opts.get('find'):
            overrides['replace'][opts['find']]=opts.get('replace','')
            if opts.get('standing'):cap.setdefault('replace',{}).update(overrides['replace'])
        require(not density or density in ('sparse','standard','dense'),'unknown density')
        require(not location or location in ('top','lower_third','center','bottom'),'unknown caption placement')
        if overrides['cues']:
            from make_captions import read_reviewed_srt
            shown=read_reviewed_srt(Path('work')/state['previous_caption'])
            for n,text in overrides['cues'].items():
                require(1<=int(n)<=len(shown) and isinstance(text,str) and not re.search(r'\n\s*\n',text),'invalid cue')
                if not text.strip():state.setdefault('caption_deletions',[]).append(shown[int(n)-1][0])
            require(any(overrides['cues'].get(str(n),t).strip() for n,(_,_,t) in enumerate(shown,1)),'captions required')
        if density:cap['density']=density
        if location:cap['placement']=location
        if not ('highlight' in settings or 'font_size' in settings or overrides['cues'] or overrides['replace'] or density or location or re.search('larger|bigger|bolder|smaller',note)):
            cap['placement']='lower_third' if cap.get('placement','bottom')=='bottom' else 'bottom'
        state.update(caption_edit=dict(density=density,overrides=overrides),caption_file='captions-%04d.srt'%state['iteration'])
    state['repick']=change('music')
    if change('music'):
        if not prefs.get("placement_note"):prefs.pop("placement",None)
        steer(prefs,opts,ans['music']['notes'],prior)
        if opts.get('genre','Auto')!='Auto':apply(state,{'genre':opts['genre']})
    if change('music_clipping_placement'):
        prefs['placement']=placement(opts,ans['music_clipping_placement']['notes'],read('MUSIC_PLAN.json'))
        prefs['placement_note']=ans['music_clipping_placement']['notes']
    elif not change('music'):
        prefs.setdefault('placement',{})['music_start_forced']=package['music_start_s']
    return state

def caption_args(state):
    prefs=state['caption_preferences']
    args=['--manifest','edit_manifest.json','--output',Path('work')/state['caption_file']]
    edit=state.get('caption_edit')
    if edit:
        args+=['--reference-srt',Path('work')/state['previous_caption']]
        rules=edit['overrides']
        density=edit['density']
    else:
        rules={'replace':prefs.get('replace',{})}
        density=prefs.get('density','standard')
    if density:args+=['--density',density]
    write('work/wording.json',rules)
    return args+['--overrides','work/wording.json']
