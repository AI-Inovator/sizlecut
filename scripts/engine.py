"""One desktop action per worker. Only a rehashed current pair can enter review."""
import sys, os, secrets, shutil, json, subprocess, tempfile, uuid, re, traceback, time, signal
from datetime import date
from pathlib import Path
import numpy as np
import feedback,branding,dashboard
import production as prod
from production import read,write,require,sha
import analyze_music as music
import editor, transcribe, review, verify_music as verify
import export_platforms as exporter
from rights import assess,license_text

HERE=Path(__file__).resolve().parent
STAGE='Checking the app'
FORMATS={'.mp4','.mov','.m4v','.mkv','.avi','.webm','.mxf','.mpg','.mpeg'}
def report(stage,**details):
    global STAGE
    STAGE=stage
    try:phase=read("MUSIC_STATUS.json")["state"]
    except (OSError,KeyError,ValueError):phase="NOT_STARTED"
    label={"NOT_STARTED":"Music selection pending.","SOURCING":"Checking music and usage rights.",
           "BLOCKED":"No music has cleared the checks.","SELECTED":"Music selected. Timing and mix checks pending.",
           "MIX_FAILED":"Music mix requires another check.","MIXED_UNVERIFIED":"Music mixed. Verifying both videos.",
           "VERIFIED":"Music verified for the last checked pair."}.get(phase,"Music verification pending.")
    print(json.dumps(dict(type='progress',message=stage,music=label,**details)),flush=True)

def run(script,*args,timeout=5400):
    cmd=[sys.executable,'-B',str(HERE/(script+'.py')),*map(str,args)]
    with open('run.log','a',encoding='utf8') as log:
        print(script,*args,file=log,flush=True)
        res=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=log,timeout=timeout)
    if res.returncode:raise ValueError('Stage failed: '+script)

def inventory(paths,root):
    require(paths,'No episodes selected')
    rows=[];seen=set()
    for i,path in enumerate(paths):
        report(f'Checking episode {i+1} of {len(paths)}')
        f=Path(path).resolve(strict=True)
        require(f.is_file() and f.suffix.lower() in FORMATS and root not in f.parents,'Invalid local episode')
        h=sha(f)
        if h in seen:continue
        seen.add(h)
        info=json.loads(subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file',
            '-format_whitelist','mov,matroska,webm,avi,mpeg,mpegts,asf,flv,ogg','-show_format','-show_streams','-of','json',str(f)],
            timeout=120,stderr=subprocess.DEVNULL))
        vs=[s for s in info['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')]
        require(vs and any(s['codec_type']=='audio' for s in info['streams']),'Missing picture or audio')
        duration=float(info['format']['duration'])
        require(0<duration<1e8 and int(vs[0]['width'])>0,'Unreadable media')
        tags=info['format'].get('tags',{})
        rows.append(dict(cover=next((s['index'] for s in info['streams'] if s.get('disposition',{}).get('attached_pic')),None),path=str(f),sha256=h,duration=duration,size=f.stat().st_size,rate=vs[0]['r_frame_rate'],
            width=vs[0]['width'],height=vs[0]['height'],transcript=f'transcripts/{h}/transcript.json',
            tags={k.lower():' '.join(v.split()) for k,v in tags.items() if k.lower() in ('title','show','album','series')}))
    return rows

def transcripts(rows,root):
    model=None
    for i,row in enumerate(rows):
        report(f'Preparing speech for episode {i+1} of {len(rows)} on this Mac')
        dest=Path(row['transcript'])
        if row.get('transcript_sha256') and dest.is_file() and sha(dest)==row['transcript_sha256']:continue
        cache=root/'Transcripts'/sha(HERE/'model.json')/row['sha256']
        cache.mkdir(mode=0o700,parents=True,exist_ok=True)
        saved=cache/'transcript.json'
        try:
            require(read(cache/'receipt.json')==dict(episode=row['sha256'],transcript=sha(saved)),'changed transcript')
            result=read(saved)
            require(result['segments'],'missing transcript')
        except (OSError,KeyError,ValueError):
            title=f'Transcribing episode {i+1} of {len(rows)}'
            report(title,elapsed=0,eta=None)
            started=time.monotonic()
            if model is None:model=transcribe.load_model(episode=True)
            decoding=time.monotonic()
            last=0
            def progress(done,total):
                nonlocal last
                if done<last+5:return
                last=done
                now=time.monotonic()
                eta=max(0,total-done)*(now-decoding)/done
                report(title,elapsed=int(now-started),eta=round(eta))
            result=transcribe.transcribe(model,Path(row['path']),progress=progress)
            require(row['sha256']==sha(row['path']),'source changed')
            transcribe.save_results(result,cache)
            write(cache/'receipt.json',dict(episode=row['sha256'],transcript=sha(saved)))
        transcribe.save_results(result,dest.parent)
        row['transcript_sha256']=sha(dest)
        row['segments']=len(result['segments'])
        write('inventory.json',{'episodes':rows})
    return model

def browse(group,root,folder):
    """Separate read-only application resources. Send catalog keys alone, never project data."""
    require(group and all(k in verify.usable_catalog() for k in group),'excluded music source')
    with tempfile.TemporaryDirectory(prefix='Music-',dir=root/'Sessions') as td:
        # HOME is a new folder in a packaged run. No existing profile is used.
        env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','SIZLECUT_BROWSER','SSL_CERT_FILE','SSL_CERT_DIR',
            'PYTHONUTF8','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE','OPENBLAS_NUM_THREADS') if k in os.environ}
        env.update(HOME=td,TMPDIR=td,PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1')
        if sys.platform!='darwin': # A development runner may require a system trust database and a network proxy.
            for k in ('HOME','HTTPS_PROXY','PYTHONPATH'):
                if k in os.environ:env[k]=os.environ[k]
        with open('run.log','a') as log:
            task=subprocess.Popen([sys.executable,'-B',str(HERE/'catalog.py')],cwd=td,env=env,
                       stdin=subprocess.PIPE,stdout=log,stderr=log)
            try:task.communicate(json.dumps(group).encode(),timeout=180*len(group)+25)
            except subprocess.TimeoutExpired:
                task.kill();task.wait()
        for name in group:
            idx=str(list(verify.catalog()).index(name))
            entry=Path(td)/idx
            if (entry/'observed.json').is_file():
                rec=read(entry/'observed.json')
                require(rec['source']==name and rec['completed'] is True,'incomplete session')
                for item in rec['items']:
                    require(item['source']==name and re.fullmatch('[0-9]{2}\\.audio',item['file'])
                            and (entry/item['file']).is_file() and not (entry/item['file']).is_symlink()
                            and sha(entry/item['file'])==item['sha256'],'invalid transfer')
                shutil.move(str(entry),str(folder/idx))
                yield name,rec['items'],None
            else:
                skip=Path(td)/('skip-'+idx+'.json')
                yield name,[],read(skip)['reason'] if skip.exists() else 'session incomplete'

def instrumental(model,track):
    # Conservative local speech screen, independent of filenames and mood tags.
    if model is None:model=transcribe.load_model()
    samples=music.waveform(track)
    gen,_=model.transcribe(samples,language=None,beam_size=1,condition_on_previous_text=False,vad_filter=False)
    for s in gen:
        if s.no_speech_prob<.35 and s.avg_logprob>-.75 and len(re.findall(r'[^\W\d_]+',s.text))>=3:
            raise ValueError('possible words in the bed')
    return True

def score_track(path,item,edit,prefs,model):
    dashboard.check_track(item,prefs)
    a=music.analyze_track(path)
    profiles=prefs.get('styles',[])+prefs.get('directions',[]) or ['default']
    require(item['sha256'] not in prefs.get('rejected',[]),'previously rejected recording')
    ok,detail=music.measure_selection(a,profiles)
    require(ok,detail)
    assess(item)
    verify.relative_tempo(prefs,a,Path.cwd(),verify.Evidence())
    obs=item['observation'].lower()
    forbidden=['vocals?','choir','lyrics','singing','spa','sleep','ukulele','handclaps?','meditation','relaxation','drone']
    if prefs.get('genre')=='Drone':forbidden.remove('drone')
    if 'ambient' not in profiles:forbidden.append('ambient')
    if not edit['tone'].startswith('reflective'):forbidden+=['chillhop','lo-fi']
    if not re.search('holiday|christmas',' '.join(c['quote'] for c in edit['clips']),re.I):forbidden+=['holiday','novelty','christmas']
    forbidden.extend(map(re.escape,prefs.get('avoid',[])))
    require(not re.search(r'\b(?:'+'|'.join(forbidden)+r')\b',obs),'excluded sound')
    # Source labels constrain instrumentation, never replace the measured verdict.
    tags={'acoustic':'acoustic|guitar|strings|piano','electronic':'synth|electronic|edm',
          'dance':'dance|edm|house|disco','cinematic':'cinematic|film|orchestr|score',
          'country':'country|fiddle|bluegrass','hip hop':'hip.hop|trap','electro':'electro|synth',
          'classical':'classical|orchestra|concerto','soul':'soul|r&b','rock':'rock|electric guitar',
          'more modern electronic':'synth|electronic|edm','more classic organic':'orchestra|acoustic|classical',
          'funkier groovier':'funk|groov','more upbeat dance':'dance|house|disco|edm|beat'}
    for profile in profiles:
        if prefs.get('genre','Auto')!='Auto' and profile==dashboard.profile(prefs['genre']):continue
        if profile in tags or profile in music.STYLE_LIMITS:
            require(re.search(tags.get(profile,profile),obs),'no evidence for '+profile)
    plan=feedback.plan_for(path,prefs)
    offset=plan['music_start_s']
    signal=music.waveform(path,start=offset,duration=plan['reel_duration_s'])
    sec=[float(np.sqrt(np.mean(x*x))) for x in np.array_split(signal,max(1,round(len(signal)/music.MATCH_RATE)))]
    require(max(sec[:2])>.32*max(sec) and min(sec)>.002,'weak entry or rest')
    if plan['section']['loops']:
        # Require rhythmic continuity, no fade to silence or large jump across the wrap.
        beats=a['duration_s']/a['beat_period_s']
        require(abs(beats-round(beats))<.14,'loop seam is off the beat grid')
        for i in np.arange(a['duration_s']-offset,len(signal)/music.MATCH_RATE,a['duration_s']):
            j=round(i*music.MATCH_RATE)
            if j<1600 or len(signal)-j<1600:continue
            levels=[np.sqrt(np.mean(z*z)) for z in (signal[j-1600:j],signal[j:j+1600])]
            require(min(levels)>.008 and max(levels)<min(levels)*3.5,'loop level discontinuity')
    require(a['bpm_confidence']>=.18 and (profiles!=['default'] or abs(a['bpm']-edit['ideal_bpm'])<=27),'tone or pulse mismatch')
    instrumental(model(),path)
    brief=prefs.get('creative_brief','').lower()
    fit=len(editor.tokens(brief)&editor.tokens(obs))
    if 'warm' in brief and re.search('warm|soul|acoustic|gentle',obs):fit+=2
    score=abs(a['bpm']-edit['ideal_bpm'])/25+plan['planned']['mean_cut_to_beat_s']*3-plan['arc_correlation']*.25-.42*fit
    return score,item,path,a,plan

def select_music(edit,model,root,state):
    report('Checking music and licensing')
    pending=[];rejected=[];attempts=[];used=set();chosen=[]
    prefs=state['music_preferences']
    def load():
        nonlocal model
        if model is None:model=transcribe.load_model()
        return model
    base=Path('searches')/uuid.uuid4().hex
    folder=base/'music'
    folder.mkdir(parents=True)
    listing=base/'SEARCH.json'
    def record():
        data=dict(attempts=attempts,rejected=rejected)
        write(listing,data)
        write('SEARCH.json',data)
    write('MUSIC_STATUS.json',dict(state='SOURCING',iteration=state['iteration']))
    rows=verify.catalog()
    for tier in (1,2):
        names=[k for k,r in rows.items() if r['tier']==tier]
        for start in range(0,len(names),4):
            group=names[start:start+4]
            active=[k for k in group if k in verify.usable_catalog()]
            report('Checking catalog sources · '+', '.join(active))
            visits={key:(items,why) for key,items,why in browse(active,root,folder)} if active else {}
            for key in group:
                if key not in active:
                    attempts.append(dict(source=key,completed=0,reason='Excluded by site terms. No request.'))
                    continue
                items,why=visits[key]
                attempts.append(dict(source=key,completed=len(items),reason=why))
                for item in items:
                    path=folder/str(list(rows).index(key))/item['file']
                    if item['sha256'] in used:
                        rejected.append(dict(source=key,title=item['title'],reason='duplicate recording'))
                        continue
                    used.add(item['sha256'])
                    pending.append((item,path))
            record()
            report('Measuring music against the cut')
            for item,path in pending:
                try:chosen.append(score_track(path,item,edit,prefs,load))
                except (ValueError,KeyError,OSError,subprocess.SubprocessError) as exc:
                    rejected.append(dict(source=item['source'],title=item['title'],reason=str(exc)[:180]))
            pending.clear()
            record()
            if chosen and not state.get('own_audio') and len(used)>=8 and sum(bool(x['completed']) for x in attempts)>=2:break
        if chosen and not state.get('own_audio') and len(used)>=8 and sum(bool(x['completed']) for x in attempts)>=2:break
    if not chosen:
        count=sum(a['completed'] for a in attempts)
        if not count:
            why='No music site returned a track with usable permission. Check your connection and choose Resume to retry.'
            if all(a['reason']=='session incomplete' for a in attempts if a['source'] in verify.usable_catalog()):
                why='The music browser could not finish checking any sites. Choose Resume to retry.'
        elif all('no track evidence for style' in r['reason'] for r in rejected):
            why=f"No verified track matched {prefs.get('genre')}. Try Auto to search other styles."
        else:
            why=f'None of {count} recordings passed the rights, sound and timing checks. Try Auto or choose Resume to search again.'
        write('MUSIC_STATUS.json',dict(state='BLOCKED',reason=why,attempts=attempts,rejected=rejected))
        raise ValueError('No verified music for this cut. '+why)
    chosen.sort(key=lambda x:(x[1]['sha256']!=state.get('own_audio'),x[0]))
    for _,item,path,a,plan in chosen[1:]:
        rejected.append(dict(source=item['source'],title=item['title'],reason='weaker timing or tempo fit'))
    record()
    _,item,path,a,plan=chosen[0]
    day=date.today().isoformat()
    write('transfer.json',dict(recording=item,run=state['run_id'],checked=day,credentials=False,completed=True,
        prompted=False,owner_action=False,screened_instrumental=True,pool_sources=sum(bool(x['completed']) for x in attempts)))
    Path('exports/MUSIC_LICENSE.md').write_text(license_text(item,day),encoding='utf8')
    write('analysis.json',a)
    if prefs.get('relative_tempo'):
        prefs['relative_tempo']['current_bpm']=a['bpm']
        write('project_state.json',state)
    profiles=prefs.get('styles',[])+prefs.get('directions',[]) or ['default']
    write('selection.json',dict(track=dict(title=item['title'],source=item['source'],artist=item['artist'],file=str(path)),
          selection=dict(method='agent',analysis_file='analysis.json',analysis_passed=True,track_sha256=sha(path),
          applied_profiles=profiles,access=dict(route=item['route'],prompted=False,owner_action=False),
          acquisition='transfer.json',acquisition_sha256=sha('transfer.json'),creative_brief=prefs.get('creative_brief',edit['tone']),
          rejected=rejected,search_file=str(listing),search_sha256=sha(listing),iteration=state['iteration'])))
    run('production','select','--draft','selection.json')
    return path,plan

def current(receipt,inputs,outputs):
    try:
        rec=read(receipt)
        return rec['key']==prod.digest(inputs) and rec['outputs']==prod.fingerprints(outputs)
    except (OSError,ValueError,KeyError):return False

def checkpoint(receipt,inputs,outputs):
    write(receipt,dict(key=prod.digest(inputs),outputs=prod.fingerprints(outputs)))

def assemble(edit,state):
    import branding
    ready=Path('work/body.mp4')
    meta=Path('work/body.mp4.assembly.json')
    if not (ready.is_file() and meta.exists() and read(meta)==dict(body=sha(ready),manifest=sha('edit_manifest.json'))):
        cut(edit)
    report('Checking captions and branding')
    srt=Path('work')/state['caption_file']
    stamp=str(srt)+'.receipt.json'
    cap=state.get('caption_edit',{})
    if not current(stamp,[sha('edit_manifest.json'),state['caption_file']], [srt]):
        require(state['iteration']==1 or cap,'approved caption copy changed')
        run('make_captions',*feedback.caption_args(state))
        checkpoint(stamp,[sha('edit_manifest.json'),state['caption_file']],[srt])
    cfg=editor.finish_spec(edit)
    outputs=['work/pre.mp4','work/pre.mp4.finish.json','work/finish.json']
    key=[cfg,sha(ready),sha(srt),sha('branding.json'),sha('edit_manifest.json')]
    if not current('work/finish.stamp',key,outputs):
        write('work/finish.json',cfg)
        run('finish_reel','work/body.mp4','work/finish.json','--output','work/pre.mp4')
        checkpoint('work/finish.stamp',key,outputs)

def cut(edit):
    ordered=[{} for r in edit['clips']]
    for j,src in enumerate(dict.fromkeys(r['source'] for r in edit['clips'])):
        report('Cutting selected moments · episode '+str(j+1))
        dest=Path('clips')/str(j)
        cuts=[dict(start=r['start'],end=r['end'],name=str(i)) for i,r in enumerate(edit['clips']) if r['source']==src]
        write('cuts.json',cuts)
        run('extract_clips',src,'cuts.json','--uniform','--output-dir',dest,'--project-dir','.')
        for row in prod.parse((dest/'clips_manifest.json').read_bytes()):
            ordered[int(row['name'])]=dict(path=str((dest/row['path']).resolve()))
    write('ordered.json',ordered)
    report('Assembling the reel')
    run('build_reel','ordered.json','work/body.mp4','--crossfade',edit['fade'],'--clean-cuts',','.join(map(str,edit['clean'])))

def mix(track,plan):
    report('Timing the music and checking speech levels')
    try:prod.planned(Path.cwd(),'work/pre.mp4',track,{'SELECTED'})
    except (KeyError,ValueError,OSError):
        plan['track']=str(Path(track).resolve())
        plan['binding']=prod.plan_context(Path.cwd(),plan,'work/pre.mp4',track,'edit_manifest.json')
        write('MUSIC_PLAN.json',plan)
    for settings in [(2.28,.3,1.25,.16),(2.10,.32,1.45,.13),(1.8,.42,2,.08)]:
        try:
            run('mix_audio','work/pre.mp4',track,'work/master.mp4','--speech-boost',settings[0],
                '--bg-volume',settings[1],'--duck-ratio',settings[2],'--duck-threshold',settings[3])
            return
        except ValueError:
            run('production','select','--draft','selection.json')
    raise ValueError('Music and dialogue did not pass the level checks')

def deliver(p):
    from inspection import inspect
    files={}
    for key in ('youtube-1080','instagram-reels'):
        report('Rendering '+('YouTube' if key=='youtube-1080' else 'Instagram'))
        file=Path('work/candidates/master'+exporter.PRESETS[key]['suffix']+'.mp4')
        try:
            meta=read(str(file)+'.source.json')
            require(meta['master_sha256']==sha('work/master.mp4') and meta['candidate'] is True and
                    meta['export_sha256']==sha(file) and meta['platform']==key,'stale export')
        except (OSError,KeyError,ValueError):
            run('export_platforms','work/master.mp4',key,'--candidates')
        files[key]=file
    report('Inspecting both versions')
    key=prod.fingerprints([*files.values(),HERE/'inspection.py'])
    if not current('work/inspection.stamp',key,['INSPECTION.json']):
        write('notes.json',inspect(files))
        run('production','inspect','--notes','notes.json',*[v for f in files.values() for v in ('--export',f)])
        checkpoint('work/inspection.stamp',key,['INSPECTION.json'])
    for row in read('inventory.json')['episodes']:
        require(sha(row['path'])==row['sha256'] and sha(row['transcript'])==row['transcript_sha256'],'episode changed')
    report('Verifying the full picture, speech and music')
    run('export_platforms','work/master.mp4','--deliver')

def editable(source,delivery=None):
    directory,package,verified=review.current(source)
    _,state,_,last=review.snapshot(source,directory,package,verified)
    require(last['status'] in ('prepared','awaiting_answers','complete'),'pending changes')
    if delivery is not None:require(package['delivery_id']==delivery,'stale original')
    if last['status']=='complete':
        accepted=read(source/'ACCEPTED.json')
        require(accepted==dict(state=sha(source/'project_state.json'),delivery_id=package['delivery_id']),'prior version changed')
        run('review','check','--project-dir',source)
    return state

def fresh(root,paths,payload):
    # No job is allocated until a real length response arrives.
    text=payload['length']
    seconds=feedback.length(text)
    require(seconds is None or seconds>0,'invalid length')
    paths=sorted(set(paths))
    require(paths,'Choose episodes')
    identity=prod.digest(sorted({sha(f) for f in paths}))
    family=root/'Runs'/identity
    family.mkdir(exist_ok=True)
    versions=sorted(family.glob('v[0-9]*'),key=lambda v:int(v.name[1:]))
    if versions and not (versions[-1]/'ACCEPTED.json').exists() and not (
            payload.get('kind')=='copy' and (versions[-1]/'READY.json').is_file()):
        p=versions[-1]
        write(root/'active.json',dict(path=str(p)))
        return p
    origin=payload.get('origin')
    kind=payload.get('kind','variation')
    require(kind in ('variation','copy','again'),'bad version')
    if kind!='variation':
        require(type(origin)==int and 1<=origin<=len(versions),'unknown original')
        if kind=='copy':editable(family/f'v{origin}',payload.get('delivery_id'))
        else:run('review','check','--project-dir',family/f'v{origin}')
    dashboard.apply(dict(music_preferences={},caption_preferences={}),payload.get('settings',{}))
    p=family/f'v{len(versions)+1}'
    p.mkdir()
    for d in ('work','exports','clips'): (p/d).mkdir()
    write(p/'request.json',dict(paths=paths,length=text,seconds=seconds,theme=payload.get('theme',''),
         style=payload.get('style',''),settings=payload.get('settings',{}),folder=payload.get('folder',''),
         origin=origin,delivery_id=payload.get('delivery_id'),kind=kind,replaceSong=payload.get('replaceSong',False),identity=identity,version=len(versions)+1))
    write(root/'active.json',dict(path=str(p)))
    return p

def prepare(root,p):
    req=read('request.json')
    if not Path('project_state.json').exists():
        write('project_state.json',dict(input_set=req['identity'],mode='desktop',iteration=1,caption_file='captions-0001.srt'))
    if not Path('MUSIC_STATUS.json').exists():
        write('MUSIC_STATUS.json',dict(state='NOT_STARTED'))
    if Path('intake-pending.json').is_file():
        bundle=read('intake-pending.json')
        require(prod.digest(bundle['records'])==bundle['digest'],'damaged intake journal')
        for key in ('INTAKE.json','project_state.json'):write(key,bundle['records'][key])
        Path('intake-pending.json').unlink()
    if not Path('INTAKE.json').exists():
        flags=['--defaulted'] if req['seconds'] is None else ['--seconds',req['seconds']]
        run('production','intake','--owner-turn',req['length'],*flags)
    state=prod.project(p,False)
    if 'inventory_sha256' in state:
        require(sha('inventory.json')==state['inventory_sha256'],'inventory changed')
        rows=read('inventory.json')['episodes']
    else:
        rows=read('inventory.json')['episodes'] if Path('inventory.json').exists() else inventory(req['paths'],root)
        require(prod.digest(sorted(r['sha256'] for r in rows))==state['input_set'],'episode identity changed')
        write('inventory.json',dict(episodes=rows))
        transcripts(rows,root)
        report('Finding highlights across every episode')
        show=editor.inventory_title(rows)
        album=next((rows[0]['tags'][k] for k in ('show','series','album') if rows[0]['tags'].get(k)),None)
        scope=prod.digest(album.casefold() if album else (show.casefold() if show!='Episode highlights' else
                        sorted({str(Path(r['path']).parent) for r in rows})))
        prefs=root/'Preferences'/scope
        if req.get('kind')=='copy':
            original=editable(p.parent/f"v{req['origin']}",req.get('delivery_id'))
            for k in ('music_preferences','caption_preferences','platform','title','tagline','outro','zoom','treatment'):
                if k in original:state[k]=original[k]
            for k in ('relative_tempo','placement'):state['music_preferences'].pop(k,None)
        elif prefs.exists():state.update(read(prefs))
        elif req['version']>1:
            previous=read(p.parent/f"v{req['version']-1}"/'project_state.json')
            for k in ('music_preferences','caption_preferences'):state[k]=previous[k]
            for k in ('relative_tempo','placement'):state['music_preferences'].pop(k,None)
        mp=state['music_preferences']
        dashboard.apply(state,req.get('settings',{}))
        mp['excluded_tracks']=[]
        if 'preferred_peak_fraction' in mp:
            mp['placement']=dict(target_peak_s=mp['preferred_peak_fraction']*state['target_duration_s'])
        if req.get('style'):feedback.steer(state['music_preferences'],{},req['style'])
        index={}
        for row in rows:
            cache=root/'Transcripts'/sha(HERE/'model.json')/row['sha256']
            dest=cache/'candidates.json'
            key=[sha(HERE/'editor.py'),row['transcript_sha256']]
            stamp=cache/'candidates.stamp'
            if not current(stamp,key,[dest]):
                write(dest,dict(items=editor.candidates(row)))
                checkpoint(stamp,key,[dest])
            index[row['path']]=[dict(c,source=row['path'],transcript=row['transcript']) for c in read(dest)['items']]
        write('moments-index.json',index)
        used=[]
        for version in range(1,req['version']):
            earlier=p.parent/f'v{version}'
            if (earlier/'ACCEPTED.json').exists():
                accepted=read(earlier/'ACCEPTED.json')
                require(sha(earlier/'project_state.json')==accepted['state'],'prior version changed')
                old=read(earlier/'project_state.json')
            else:
                old=editable(earlier)
            if req.get('kind','variation')=='variation' or req.get('replaceSong'):
                mp['excluded_tracks'].extend(x['track_sha256'] for x in read(earlier/'REVIEW.json')['rounds'])
            mapping={x['sha256']:x['path'] for x in rows}
            used.extend(dict(x,source=mapping[x['episode']]) for x in old['used_moments'])
        if req.get('kind') in ('copy','again'):used=[]
        if req.get('kind')=='again':state['treatment']=req['version']
        state['version_note']=('Automatic edit' if req['version']==1 else
            {'copy':'Editable copy','again':'Fresh automatic run','variation':'New highlights, captions and music'}[req.get('kind','variation')])
        state.update(version=req['version'],scope=scope,excluded=used,theme=req['theme'],show=show,
            production_status='awaiting_moments',inventory_sha256=sha('inventory.json'),
            index_sha256=sha('moments-index.json'),episodes=rows)
        write('project_state.json',state)
    require(sha('moments-index.json')==state['index_sha256'],'changed index')
    for r in rows:
        require(sha(r['path'])==r['sha256'],'source changed')
        if not Path(r['transcript']).exists() or sha(r['transcript'])!=r['transcript_sha256']:
            transcripts(rows,root)
            require(sha('inventory.json')==state['inventory_sha256'],'transcript changed')
    return state,rows

def recover_timeline(p):
    pending=Path('timeline-pending.json')
    if not pending.exists():return
    job=read(pending)
    require(not Path('MOMENTS.json').exists(),'approval already bound')
    state=prod.project(p,False)
    if not state.get('timeline_receipt')==sha(pending):
        require(job['manifest']==state['proposal'],'stale timeline')
        run('production','intake','--change','--owner-turn',job['length'],'--seconds',feedback.length(job['length']))
        state=prod.project(p,False)
        dashboard.apply(state,job['settings'])
        write('edit_manifest.json',job['edit'])
        state.update(production_status='awaiting_moments',proposal=sha('edit_manifest.json'),version_note='Custom sequence',timeline_receipt=sha(pending))
        write('project_state.json',state)
    pending.unlink()

def propose(state,rows,opts):
    changed=opts.get('action')=='change'
    request=read('request.json')
    if opts.get('action') in ('approve','edit','change','length'):
        dashboard.apply(state,opts.get('settings',{}))
    if opts.get('action')=='edit':
        require(opts.get('manifest')==state['proposal']==sha('edit_manifest.json'),'stale edit')
        edit=dashboard.recut(read('edit_manifest.json'),opts['clips'])
        actual=round(5+edit['body_frames']/30,3)
        require(abs(feedback.length(opts['length'])-actual)<.001,'confirm the edited running time')
        write('timeline-pending.json',dict(edit=edit,manifest=state['proposal'],length=opts['length'],settings=opts.get('settings',{})))
        recover_timeline(Path.cwd())
        state=prod.project(Path.cwd(),False)
    if changed or not Path('edit_manifest.json').exists():
        require(not Path('MOMENTS.json').exists(),'approval already bound')
        keep=[]
        if changed:
            require(opts.get('manifest')==sha('edit_manifest.json'),'stale sequence')
            chosen=dashboard.ordered(read('edit_manifest.json'))
            rejected=opts.get('swap',[]) or list(range(len(chosen)))
            keep=[c for i,c in enumerate(chosen) if i not in rejected]
            state['excluded']+=[chosen[i] for i in rejected]
            state['theme']=opts.get('note','')
        if request.get('kind')=='copy' and not changed and opts.get('action')!='length' and 'proposal' not in state:
            source=Path.cwd().parent/f"v{request['origin']}"
            old=editable(source,request.get('delivery_id'))
            edit=read(source/'edit_manifest.json')
            if any('trimLeft' not in c for c in edit['picked']):
                # Re-evaluate legacy cuts against actual pauses, keeping the old version intact.
                edit=editor.choose(rows,state['target_duration_s'])
                state['rebuilt']=True
            elif old['caption_preferences'].get('density')==state['caption_preferences'].get('density'):
                prior=source/'work'/old['caption_file']
                dst=Path('work')/state['caption_file']
                shutil.copy2(prior,dst)
                checkpoint(str(dst)+'.receipt.json',[sha(source/'edit_manifest.json'),state['caption_file']],[dst])
                state['caption_deletions']=old.get('caption_deletions',[])
            require(all(c['source'] in {r['path'] for r in rows} for c in edit['clips']),'source moved')
            require(abs(5+edit['body_frames']/30-state['target_duration_s'])<=min(5,state['target_duration_s']*.05),'copy duration differs')
        else:edit=editor.choose(rows,state['target_duration_s'],state['excluded'],state['theme'],keep)
        write('edit_manifest.json',edit)
        state.update(tone=edit['tone'],proposal=sha('edit_manifest.json'))
        write('project_state.json',state)
    edit=read('edit_manifest.json')
    require(sha('edit_manifest.json')==state['proposal'],'proposal changed')
    if opts.get('action')=='approve':
        require(opts.get('manifest')==state['proposal'] and opts.get('turn')=='Approve these moments','stale or missing approval')
        write('project_state.json',state)
        run('production','approve','--owner-turn',opts['turn'])
        return
    return dict(type='moments',rebuilt=state.get('rebuilt',False),**dashboard.view(state,edit))

def produce(root,p,state):
    edit=read('edit_manifest.json')
    if state.get('iteration',1)>1:
        require(state['review']['last_round']==state['iteration']-1,'wrong revision number')
    if 'used_moments' not in state:
        report('Finding show artwork and colors')
        brand=branding.discover(state['episodes'],edit['show'])
        bypath={r['path']:r['sha256'] for r in state['episodes']}
        state.update(branding=brand,production_status='producing',used_moments=[
            dict(episode=bypath[c['source']],source=c['source'],lo=c['lo'],hi=c['hi']) for c in edit['picked']])
        write('project_state.json',state)
    require(state['branding']==read('branding.json'),'brand evidence changed')
    if state['branding'].get('logo'):require(sha('work/brand.png')==state['branding']['digest'],'logo changed')
    status=read('MUSIC_STATUS.json')
    same=status.get('selection',{}).get('iteration')==state['iteration']
    mixed=False
    if same and status['state'] in ('MIXED_UNVERIFIED','VERIFIED'):
        try:
            _,_,master=prod.mixed(p,'work/master.mp4')
            alignment=read('MUSIC_ALIGNMENT.json')
            mixed=alignment['pass'] is True and alignment['master_sha256']==master['sha256'] and alignment['plan_sha256']==master['plan_sha256']
        except (KeyError,OSError,ValueError):pass
    if not mixed:
        if not same and Path('selection.json').exists() and status['state'] in ('SOURCING','NOT_STARTED'):
            draft=read('selection.json')
            if draft['selection'].get('iteration')==state['iteration']:
                run('production','select','--draft','selection.json')
                status=read('MUSIC_STATUS.json')
                same=True
        if same or (state['iteration']>1 and not state['repick']):
            draft=read('selection.json')
            draft['selection']['iteration']=state['iteration']
            write('selection.json',draft)
            if not same or status['state']!='SELECTED':
                run('production','select','--draft','selection.json')
            _,_,track,_,_=prod.selected(p,{'SELECTED'})
            report('Checking the saved timing against this edit')
            try:plan=prod.planned(p,'work/pre.mp4',track,{'SELECTED'})[0]
            except (OSError,KeyError,ValueError):
                try:plan=feedback.plan_for(track,state['music_preferences'])
                except ValueError as exc:raise ValueError('No valid placement for the approved music') from exc
        else:track,plan=select_music(edit,None,root,state)
        assemble(edit,state)
        mix(track,plan)
    deliver(p)

def review_screen(p,root,opts):
    from make_captions import read_reviewed_srt
    run('review','begin','--project-dir','.')
    directory,package,verified=review.current(p)
    record,state,status,last=review.snapshot(p,directory,package,verified)
    ident=package['delivery_id']
    if last['status']=='complete':
        run('review','check','--project-dir','.')
        prefs={k:state[k] for k in ('music_preferences','caption_preferences','platform') if k in state}
        mp=prefs['music_preferences']
        if 'relative_tempo' in mp:mp.setdefault('tempo_history',[]).append(mp.pop('relative_tempo'))
        if 'placement' in mp:
            placement=mp.pop('placement')
            mp.setdefault('past_placement',[]).append(placement)
            if mp.get('placement_note'):
                mp['preferred_peak_fraction']=package['peak_s']/verified['exports'][0]['timeline']['container_duration_s']
        if not Path('ACCEPTED.json').exists():write(root/'Preferences'/state['scope'],prefs)
        write('ACCEPTED.json',dict(state=sha('project_state.json'),delivery_id=ident))
        write('READY.json',dict(report=sha('MUSIC_VERIFICATION.json'),delivery=sha(directory/'DELIVERY.json'),
              review=sha('REVIEW.json'),project=sha('project_state.json'),status=sha('MUSIC_STATUS.json')))
        if opts.get('action')=='done':
            (root/'active.json').unlink()
            return dict(type='home')
        return dict(type='accepted',directory=str(directory),delivery_id=ident,round=package['round'],**dashboard.details(state,package,verified))
    if opts.get('action')=='answer' and last['status'] in ('prepared','awaiting_answers'):
        require(opts.get('delivery_id')==ident and opts.get('round')==package['round'],'stale review')
        answers=review.validate_answers(opts['answers'])
        complete=all(x['happy'] for x in answers.values())
        require(opts['door'] in (['Happy with everything'] if complete else ['Decide for me','Apply my changes']),'invalid review choice')
        req=dict(delivery_id=ident,round=package['round'],answers=answers,options=opts.get('options',{}),
                 owner_turn=opts['door'] if complete else json.dumps([opts['door'],answers,opts.get('options',{})],ensure_ascii=False))
        if not complete:
            # Retain the original proof and actual reviewed bytes before replacing working evidence.
            archive=Path('rounds')/str(package['round'])
            archive.mkdir(parents=True,exist_ok=True)
            for f in ('MUSIC_PLAN.json','MUSIC_STATUS.json','MUSIC_VERIFICATION.json','MUSIC_ALIGNMENT.json','transfer.json',
                      'selection.json','analysis.json','project_state.json','work/finish.json'):
                shutil.copy2(f,archive/Path(f).name)
            ref=archive/'recording.audio'
            shutil.copy2(status['track']['file'],ref)
            require(sha(ref)==verified['track_sha256'],'rejected reference differs')
            prior=dict(hash=sha(ref),path=str(ref),bpm=read('analysis.json')['bpm'])
            changes=feedback.revisions(state,req,package,prior)
            if not answers['music_clipping_placement']['happy'] and answers['music']['happy']:
                try:preview=feedback.plan_for(ref,changes['music_preferences'])
                except ValueError as exc:raise ValueError('No valid placement for the approved music') from exc
                require(abs(preview['music_start_s']-package['music_start_s'])>.001,'No valid placement for the approved music')
            write(archive/'changes.json',changes)
            req['changes_sha256']=sha(archive/'changes.json')
        write('answers.json',req)
        if last['status']=='prepared':
            run('review','presented','--project-dir','.','--delivery-id',ident)
        run('review','record','--project-dir','.','--answers','answers.json')
        return None
    require(last['status'] in ('prepared','awaiting_answers'),'apply pending revision')
    require(set(package['files'])==prod.STANDARD,'invalid pair')
    write('READY.json',dict(report=sha('MUSIC_VERIFICATION.json'),delivery=sha(directory/'DELIVERY.json'),
          review=sha('REVIEW.json'),project=sha('project_state.json'),status=sha('MUSIC_STATUS.json')))
    return dict(type='review',directory=str(directory),delivery_id=ident,round=package['round'],questions=review.QUESTIONS,
        **dashboard.details(state,package,verified))

def process(root,opts):
    for d in ('Runs','Preferences','Sessions','Transcripts'):(root/d).mkdir(parents=True,exist_ok=True,mode=0o700)
    active=root/'active.json'
    if opts.get('action')=='open':
        key=opts.get('key','')
        require(re.fullmatch(r'[a-f0-9]{64}/v[1-9][0-9]*',key),'bad reel')
        select=root/'Runs'/key
        require(select.resolve()==select and (select/'request.json').is_file(),'bad project')
        write(active,dict(path=str(select)))
        opts=dict(action='resume')
    if opts.get('action')=='new':
        active.unlink(missing_ok=True)
        return dict(type='home')
    if not active.exists() and opts.get('action')=='resume':
        unfinished=[v for v in (root/'Runs').glob('*/v[0-9]*') if (v/'request.json').exists() and not (v/'ACCEPTED.json').exists()]
        if len(unfinished)>1:return dict(type='home')
        if unfinished:write(active,dict(path=str(unfinished[0])))
    if opts.get('action')=='start':
        if active.exists():
            old=Path(read(active)['path'])
            if opts.get('kind')=='copy':
                require(old==root/'Runs'/prod.digest(sorted({sha(f) for f in opts['episodes']}))/f"v{opts['origin']}",'different project')
                if not (old/'ACCEPTED.json').exists():require(opts.get('delivery_id'),'select current review')
                editable(old,opts.get('delivery_id'))
            else:
                require((old/'ACCEPTED.json').exists(),'resume unfinished work')
                run('review','check','--project-dir',old)
        p=fresh(root,opts['episodes'],opts)
    elif not active.exists():return dict(type='home')
    else:p=Path(read(active)['path'])
    require(p.resolve()==p and p.parent.parent==root/'Runs' and re.fullmatch(r'v[1-9]\d*',p.name),'missing active project')
    os.chdir(p)
    if Path('project_state.json').exists():read('project_state.json')
    elif Path('INTAKE.json').exists() and not Path('intake-pending.json').exists():
        raise ValueError('missing project state')
    if Path('MUSIC_STATUS.json').exists():read('MUSIC_STATUS.json')
    review.recover(p)
    while True:
        dirs=review.directories(p)
        record=read('REVIEW.json') if Path('REVIEW.json').exists() else {}
        if dirs and (record.get('current_round')!=len(dirs) or record.get('status')!='changes_requested'):
            screen=review_screen(p,root,opts)
            if screen:return screen
            opts={}
            continue
        if dirs:
            state=read('project_state.json')
            if state['iteration']==len(dirs):
                review.snapshot(p,*review.current(p))
                snapshot=Path('rounds')/str(len(dirs))/'changes.json'
                require(sha(snapshot)==record['rounds'][-1]['changes_sha256'],'revision instructions changed')
                next_state=read(snapshot)
                require(next_state['iteration']==len(dirs)+1 and next_state['run_id']==state['run_id'],'incorrect revision')
                for k in ('music_preferences','caption_preferences'):
                    next_state[k]['review_history']=state[k]['review_history']
                next_state.update(production_status='producing',review=state['review'])
                Path('READY.json').unlink(missing_ok=True)
                write('project_state.json',next_state)
        state,rows=prepare(root,p)
        if Path('timeline-pending.json').exists():
            recover_timeline(p)
            state=prod.project(p,False)
        if not Path('MOMENTS.json').exists():
            require(not dirs and 'used_moments' not in state,'lost approved evidence')
            if opts.get('action')=='length':
                text=opts['length']
                seconds=feedback.length(text)
                flags=['--defaulted'] if seconds is None else ['--seconds',seconds]
                run('production','intake','--change','--owner-turn',text,*flags)
                state=prod.project(p,False)
                state.pop('proposal',None)
                Path('edit_manifest.json').unlink(missing_ok=True)
                state['production_status']='awaiting_moments'
                write('project_state.json',state)
            screen=propose(state,rows,opts)
            if screen:return screen
        prod.project(p)
        if opts.get('action')=='relax':
            require(read('MUSIC_STATUS.json')['state']=='BLOCKED' and (state['iteration']==1 or state['repick']),'no blocked search')
            dashboard.apply(state,dict(genre='Auto',direction='',own=''))
            write('project_state.json',state)
        require(shutil.disk_usage(p).free>2*1024**3,'Insufficient disk space')
        produce(root,p,state)
        opts={}

def main():
    os.umask(0o077)
    try:
        data=json.load(sys.stdin)
        root=Path(data['root']).resolve()
        with __import__('contextlib').chdir(root):
            event=process(root,data)
        event['library']=dashboard.library(root)
        if (root/'active.json').is_file():
            p=Path(read(root/'active.json')['path'])
            event['key']=p.parent.name+'/'+p.name
        print(json.dumps(event),flush=True)
        return 0
    except Exception as exc:
        msg='The editor stopped while '+STAGE.lower()+'. Your saved progress is intact.'
        if 'speech for the chosen' in str(exc):
            print(json.dumps(dict(type='length',message='There is not enough distinct, complete speech for that length. Choose a different length or keep the current proposal.')),flush=True)
            return 0
        if 'disk space' in str(exc):msg='There is too little space for both videos.'
        if 'No verified music' in str(exc):msg='INCOMPLETE PRODUCTION — MUSIC REQUIREMENT NOT MET. ' + str(exc)
        if 'No valid placement' in str(exc):msg='INCOMPLETE PRODUCTION — MUSIC REQUIREMENT NOT MET. The approved track cannot meet that placement. It has been kept.'
        if 'Music and dialogue' in str(exc):msg='INCOMPLETE PRODUCTION — MUSIC REQUIREMENT NOT MET. We could not confirm clear speech and audible music in the pauses. Resume to remix. No video was released.'
        if ('music' in STAGE.lower() or 'catalog' in STAGE.lower() or 'production' in str(exc).lower()) and not msg.startswith('INCOMPLETE'):
            msg='INCOMPLETE PRODUCTION — MUSIC REQUIREMENT NOT MET. '+STAGE+' stopped. The next pass will check the saved selection and retry the affected stage.'
        if STAGE.startswith('Checking episode'):msg='An episode could not be read with both picture and sound.'
        try:
            with (root/'errors.log').open('a') as log:traceback.print_exc(file=log)
        except Exception:pass
        print(json.dumps(dict(type='blocked',message=msg,relax='No verified music' in str(exc),library=dashboard.library(root) if 'root' in locals() else [])),flush=True)
        return 1
if __name__=='__main__':sys.exit(main())
