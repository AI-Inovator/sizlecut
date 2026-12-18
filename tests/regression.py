"""Offline CLI acceptance fixtures. No owner or license decisions are real."""
from narration import narration
import json, sys, subprocess, tempfile, os, hashlib, wave, shutil
from pathlib import Path
import numpy as np

scripts = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(scripts))
import production as prod
import analyze_music as music
import verify_music as gate

def run(script,*args,fail=False):
    cmd = [sys.executable, str(scripts/(script+".py")), *map(str,args)]
    r = subprocess.run(cmd,capture_output=True,text=True)
    print(r.returncode,script,*args,flush=True)
    if bool(r.returncode) != fail or "Traceback" in r.stderr:
        raise AssertionError(r.stdout+r.stderr)
    return r.stdout+r.stderr

def save(name,data):
    Path(name).write_text(json.dumps(data))

def load(name):
    return json.loads(Path(name).read_text())

def audio(name,bpm=120):
    t = np.arange(24*48000)/48000
    phase = (t*bpm/60)%1
    x = (.35+.65*np.exp(-((t-14)/4)**2))*(.14+.67*np.exp(-10*phase))
    x *= np.sin(t*2*np.pi*(180+np.floor(t*2)%6*36))+.2*np.sin(2*np.pi*t*360)
    with wave.open(name,'wb') as f:
        f.setparams((1,2,48000,0,'NONE',''))
        f.writeframes((x*30000).astype('<i2').tobytes())

def start():
    Path('work').mkdir()
    audio("a.wav")
    audio("b.wav",135)
    assert prod.PROMPT in run("production","intake",fail=True)
    assert prod.PROMPT in run("production","intake",fail=True)
    run("analyze_video","episode.mp4",fail=True)
    run("transcribe","episode.mp4",fail=True)
    run("production","intake","--seconds",12,"--owner-turn","12 seconds please")
    print("Run",load("project_state.json")["run_id"])
    subprocess.run(["ffmpeg","-y","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=10:duration=8",
        "-i",narration(Path("voice.wav")),
        "-af","volume=0.75,apad","-t","8","-ar","48000","-ac","2","episode.mp4"],check=True)
    run("analyze_video","episode.mp4")
    save('edit_manifest.json' ,{'clips':[dict(source="episode.mp4",transcript="transcript.json",start=i,end=i+4,timeline_start=i) for i in (0,4)]})
    run("production","approve","--owner-turn","Yes to both in that order")
    changed=load("edit_manifest.json")
    changed["clips"][1]["source"]="another.mp4"
    with change("edit_manifest.json",changed):
        blocked(prod.project,Path.cwd())
    save('cuts.json',[dict(start=0,end=4),dict(start=4,end=8)])
    run('extract_clips','episode.mp4','cuts.json')
    run('build_reel','clips','work/body.mp4','--crossfade',0)
    save("transcript.json",{"segments":[{"start":0.0,"end":3.0,"text":"We travel around the world",
          "words":[{"start":i/2,"end":(i+1)/2,"word":word} for i,word in enumerate("We travel around the world".split())]}]})
    run("make_captions","--manifest","edit_manifest.json","--output","work/captions.srt")
    cfg=dict(intro=dict(title="Travel",duration=2),outro=dict(title="Travel",duration=2,lines=["Join us"]),punch_ins=[dict(start=1,end=2)])
    save("work/finish.json",cfg)
    run("finish_reel","work/body.mp4","work/finish.json","--output","work/pre.mp4",fail=True)
    cfg["captions_srt"]="captions.srt"
    save("work/finish.json",cfg)
    finish()

def finish():
    run("finish_reel","work/body.mp4","work/finish.json","--output","work/pre.mp4")

def evidence(track):
    # Synthetic stand-in for a completed transfer. Exists only in the test suite.
    from rights import license_text
    h=prod.sha(track)
    item=dict(title="Test",artist="Kevin MacLeod",source="Incompetech",sha256=h,bytes=Path(track).stat().st_size,
        page="https://incompetech.com/test-fixture",file_url="https://incompetech.com/test-fixture.mp3",
        terms_url="https://incompetech.com/test-fixture",terms="CC BY 4.0",license="CC BY 4.0",route="direct",
        transport="direct",credit="Test by Kevin MacLeod",
        observation="Fixture only Test Attribution Code Kevin MacLeod (incompetech.com) CC BY 4.0 https://creativecommons.org/licenses/by/4.0/")
    save("transfer.json",dict(completed=True,recording=item,credentials=False,prompted=False,owner_action=False,
         run=load("INTAKE.json")["run_id"],checked="2025-12-10"))
    Path("MUSIC_LICENSE.md").write_text(license_text(item,"2025-12-10"))
    return dict(track=dict(file=track,title="Test",artist="Kevin MacLeod",source="Incompetech"),
           selection=dict(track_sha256=h,method="agent",analysis_passed=True,analysis_file="analysis.json",
           access=dict(route="direct",prompted=False,owner_action=False),acquisition="transfer.json",
           acquisition_sha256=prod.sha("transfer.json"),applied_profile="default sizzle"))

def pick(track,bpm=120):
    print(run("analyze_music","analyze",track,"--json","analysis.json"))
    d=evidence(track)
    save("draft.json",d)
    assert "unknown music profile" in run("production","select","--draft","draft.json",fail=True)
    d["selection"]["applied_profile"]="sizzle"
    save("draft.json",d)
    run("production","select","--draft","draft.json")

def plan(track,*extra):
    print(run("analyze_music","plan","--track",track,"--manifest","edit_manifest.json","--intro",2,"--outro",2,
        "--premix","work/pre.mp4","--out","MUSIC_PLAN.json",*extra))

def mix(track,*extra,fail=False):
    run("mix_audio","work/pre.mp4",track,"work/master.mp4","--intro-duration",2,"--fade-duration",.4,
        "--outro-fade",1,"--bg-volume",.38,"--duck-ratio",3,*extra,fail=fail)

def inspect():
    cue=Path("work/"+load("work/finish.json")["captions_srt"]).read_text().splitlines()[2]
    save("inspection.json",{k:dict(intro="Travel",boundaries="pattern at 6s",punch="zoom at 3.4s",
        captions=cue,outro="Join us",speech="synthetic speech control") for k in prod.STANDARD})
    run("production","inspect","--notes","inspection.json","--export","work/candidates/master_youtube_1080p.mp4",
        "--export","work/candidates/master_ig_reels.mp4")

def deliver(fail=False):
    result=run("export_platforms","work/master.mp4","--deliver",fail=fail)
    print(result)
    if not fail:
        print("Hashes",load("REVIEW.json")["rounds"][-1]["files"])

from contextlib import contextmanager
import review as rev
import export_platforms as exporter

@contextmanager
def change(name,value):
    p=Path(name)
    before=p.read_bytes()
    try:
        if value is None: p.unlink()
        elif isinstance(value,bytes): p.write_bytes(value)
        else: save(p,value)
        yield
    finally: p.write_bytes(before)

def blocked(f,*args):
    try: f(*args)
    except (ValueError,TypeError,KeyError,OSError): return
    raise AssertionError(f"accepted {f.__name__}")

def review(cmd,*args,fail=False):
    return run("review",cmd,"--project-dir",".",*args,fail=fail)

def unit():
    for k in music.vocabulary()['canonical']:
        assert music.profile_name(k.upper().replace(' ','-/,'))==k
    for k,v in music.PROFILE_ALIASES.items():
        assert music.profile_name(k)==v
    for k in ["default sizzle","uplifting podcast bed","faster","slower",None,{},{"name":"jazz","swing_review":""}]:
        blocked(music.profile_name,k)
    assert music.measure_selection(dict(bpm=70,loudest_minute_db=-14,onset_density_per_s=1.5),
        {"name":"hip-hop","trap_review":"half-time groove"})[0]
    assert music.measure_selection(dict(bpm=100,loudest_minute_db=-14,onset_density_per_s=.5,dynamics_spread_db=3),
        {"name":"jazz","swing_review":"swing audible"})[0]
    assert music.measure_selection(dict(bpm=122,loudest_minute_db=-14,onset_density_per_s=1.6),["dance","electro"])[0]
    for bad in [None,False,True,"120",0,-1,float("nan"),float("inf")]:
        blocked(prod.intake,dict(target_duration_s=bad,target_duration_source="asked",owner_turn="ok",question=prod.PROMPT,run_id="a"))
    for wanted,d,ok in [(45,47.25,True),(45,47.251,False),(200,205,True),(200,205.01,False)]:
        stream=dict(duration=d,start_time=0)
        assert gate.measured_runtime(stream,stream,dict(duration=d),wanted,min(5,wanted*.05))[2] == ok
    for n,(flag,choice,seconds) in enumerate([(["--seconds",45],"45 seconds",45),(["--minutes",1.25],"1.25 minutes",75),
            (["--defaulted"],"default please",120),(["--defaulted"],"you decide",120)]):
        run("production","intake","--project-dir",str(n),*flag,"--owner-turn",choice)
        assert prod.project(Path(str(n)),False)["target_duration_s"]==seconds
    run("production","intake","--project-dir","blank","--defaulted",fail=True)
    for reply in ["no response, use default","not the default","no answer","unknown"]:
        run("production","intake","--project-dir","blank","--defaulted","--owner-turn",reply,fail=True)
    run("production","intake","--project-dir","blank","--seconds",120,"--owner-turn","45 seconds",fail=True)
    happy={k:dict(happy=True,notes="ok") for k in rev.QUESTION_KEYS}
    for text in ["No","Thanks","Captions are good","Happy with everything except the music","No answer"]:
        blocked(rev.acceptance,text,happy)
    rev.acceptance("I'm happy with everything!",happy)
    rev.acceptance("Overall good. Captions fine. Song great. Timing perfect.",
        {k:dict(happy=True,notes=q) for k,q in zip(rev.QUESTION_KEYS,["Overall good","Captions fine","Song great","Timing perfect"])})
    print("PASS vocabulary, listening exceptions, intake and duration boundaries")

def audio_checks():
    n=music.MATCH_RATE
    g=np.random.default_rng(91)
    ref=g.normal(0,.15,12*n)
    speech=g.normal(0,.09,12*n)
    speech[:2*n]=speech[-2*n:]=0
    plan=dict(intro_s=2,outro_s=2,reel_duration_s=12,track_peak_at_reel_s=7)
    def bed(track,source=ref):
        return gate.bed_evidence(speech+track,speech,source,plan,.1)["pass"]
    assert bed(.2*ref)
    for val in [0,.002,.01]:
        assert not bed(val*ref)
    assert not bed(g.normal(0,.03,12*n))
    for start_s,end_s,expected in [(2,10,False),(3,9,False),(7,7.5,True),(6.75,7.25,False),(4,4.5,True)]:
        r=ref.copy()
        r[int(start_s*n):int(end_s*n)]=0
        assert bed(.2*r,r) == expected,(start_s,end_s)
    speech[5*n:6*n]=0
    def audited(track):
        return gate.bed_evidence(speech+track,speech,ref,plan,.1,require_gaps=True)["pass"]
    assert audited(.2*ref)
    quiet=.2*ref
    quiet[5*n:6*n]=.04*ref[5*n:6*n]
    assert not audited(quiet)
    print("PASS wrong, quiet, muted, cards only, six-second gap, missing peak and natural pauses")

def rejection_tests():
    for key in exporter.PRESETS:
        run("export_platforms","work/pre.mp4",key,fail=True)
        run("export_platforms","work/pre.mp4",key,"--candidates",fail=True)
    assert not Path("work/candidates").exists()
    for name in ["MUSIC_STATUS.json","MUSIC_LICENSE.md","MUSIC_PLAN.json","analysis.json","project_state.json",
                 "a.wav","transfer.json","work/pre.mp4","MOMENTS.json","INTAKE.json","work/captions.srt"]:
        for val in [None,b"corrupt"]:
            with change(name,val):
                mix("a.wav",fail=True)
                assert not Path("work/master.mp4").exists()
    with change("MUSIC_LICENSE.md",prod.sha("a.wav").encode()):mix("a.wav",fail=True)
    with change("MUSIC_STATUS.json",{**load("MUSIC_STATUS.json"),"state":"BLOCKED"}):mix("a.wav",fail=True)
    ed=load("edit_manifest.json")
    ed["clips"][1]["timeline_start"]=3.8
    with change("edit_manifest.json",ed): mix("a.wav",fail=True)
    with change("MUSIC_PLAN.json",{"music_start_s":0,"track_sha256":prod.sha("a.wav")}):mix("a.wav",fail=True)
    for settings in [("--bg-volume",0),("--no-ducking",),("--bg-end",3),("--music-start",0),
                     ("--bg-volume",.00001),("--duck-ratio",20,"--duck-threshold",.001)]:
        mix("a.wav",*settings,fail=True)
        assert not Path("work/master.mp4").exists()
    print("PASS direct mixer and all export preset refusals")

def render():
    for k in sorted(prod.STANDARD):
        run("export_platforms","work/master.mp4",k,"--candidates")
    inspect()

def verify(both=True,fail=False):
    args=["--project-dir",".","--master","work/master.mp4","--dialogue-only","work/pre.mp4",
          "--export","work/candidates/master_youtube_1080p.mp4"]
    if both: args += ["--export","work/candidates/master_ig_reels.mp4"]
    run("verify_music",*args,fail=fail)

def feedback(rejected,words):
    review("check",fail=True)
    current=load("REVIEW.json")["rounds"][-1]
    assert current["status"]=="prepared"
    for k,v in current["files"].items():
        assert prod.sha(f"exports/round-{current['round']:04d}/{k}.mp4")==v
    assert "Are you happy" in review("begin")
    data=dict(round=current["round"],delivery_id=current["delivery_id"],owner_turn=words,
              answers={k:dict(happy=k not in rejected,notes=words) for k in current["questions"]})
    record=["record","--answers","answers.json"]
    review(*record,fail=True)
    review("presented","--delivery-id","stale",fail=True)
    review("presented","--delivery-id",current["delivery_id"])
    assert "awaiting_answers" in review("begin")
    review(*record,fail=True)
    for bad in [dict(owner_turn=""),dict(delivery_id="old"),dict(round=0),dict(answers={}),
                dict(answers={**data["answers"],"captions":{"happy":1}})]:
        save("answers.json",{**data,**bad})
        review(*record,fail=True)
    save("answers.json",data)
    review(*record)
    review("check",fail=bool(rejected))

def corruptions():
    report=load("MUSIC_VERIFICATION.json")
    directory=Path("exports/round-%04d"%load("REVIEW.json")["current_round"])
    paths=[*report["files"],*directory.iterdir(),"REVIEW.json","MUSIC_STATUS.json","project_state.json",
           "MUSIC_VERIFICATION.json","REVIEW_SEAL.json","PAIR_STATUS.json"]
    for name in paths:
        for value in [None,b'{}']:
            with change(name,value):
                review("check",fail=True)
        print("BLOCK deleted and replaced",name)
    for name,field in [("project_state.json","review"),("MUSIC_STATUS.json","verdict"),
            ("project_state.json","target_duration_source"),("REVIEW.json","current_round")]:
        obj=load(name)
        del obj[field]
        with change(name,obj): review("check",fail=True)
    with change("MUSIC_VERIFICATION.json",{**report,"exports":report["exports"][:1]}): review("check",fail=True)
    print("PASS",len(paths),"dependencies independently removed and replaced")
    review("check")
    with change("MUSIC_ALIGNMENT.json",{}): verify(fail=True)
    with change("PAIR_STATUS.json",None): review("check",fail=True)
    review("check",fail=True)
    verify(False)
    review("check",fail=True)
    verify()
    review("check")

def exercise():
    unit()
    audio_checks()
    start()
    pick("a.wav")
    plan("a.wav")
    rejection_tests()
    run("mix_audio","work/pre.mp4","a.wav","work/master.mp4")
    run("export_platforms","work/master.mp4","youtube-1080","--candidates","--output-dir","exports",fail=True)
    render()
    fake={"pass":True,"delivery_ready":True}
    save("MUSIC_VERIFICATION.json",fake)
    review("begin",fail=True)
    review("check",fail=True)
    with change("MUSIC_ALIGNMENT.json",{}): deliver(True)
    for name in ["work/candidates/master_youtube_1080p.mp4","MUSIC_LICENSE.md","work/pre.mp4","MUSIC_PLAN.json",
                 "work/master.mp4","work/captions.srt","edit_manifest.json","INSPECTION.json"]:
        with change(name,b"corrupt"): deliver(True)
    for field,value in [("target_duration_s",20),("target_duration_source",None),("music_preferences",{"styles":["funk"]})]:
        with change("project_state.json",{**load("project_state.json"),field:value}): deliver(True)
    with change("MUSIC_STATUS.json",dict(state="VERIFIED")):
        run("export_platforms","work/pre.mp4","--deliver",fail=True)
        run("export_platforms","work/pre.mp4","youtube-1080","--candidates",fail=True)
    assert not Path("exports/round-0001").exists()
    deliver()
    orig=prod.sha("MUSIC_VERIFICATION.json")
    verify(False)
    assert prod.sha("MUSIC_VERIFICATION.json")==orig and not load("MUSIC_DIAGNOSTIC.json")["delivery_ready"]
    feedback(["music"],"Keep the captions. Choose faster music.")
    deliver(True)
    state=load("project_state.json")
    state["music_preferences"].update(directions=["faster"],relative_tempo=dict(direction="faster",
        previous_track_file="a.wav",previous_track_sha256=prod.sha("a.wav"),previous_bpm=120))
    save("project_state.json",state)
    pick("b.wav",135)
    plan("b.wav")
    mix("b.wav")
    render()
    deliver()
    feedback(["music_clipping_placement"],"Same track, start later in it.")
    state=load("project_state.json")
    offset=load("MUSIC_PLAN.json")["music_start_s"]+.25
    state["music_preferences"]["placement"]={"music_start_forced":offset}
    save("project_state.json",state)
    run("production","select","--draft","draft.json")
    plan("b.wav","--music-start",offset)
    mix("b.wav")
    render()
    deliver()
    feedback(["captions"],"Change cue one to Here we go.")
    save("replace.json",{"cues":{"1":"Here we go."}})
    run("make_captions","--manifest","edit_manifest.json","--reference-srt","work/captions.srt",
        "--overrides","replace.json","--output","work/new.srt")
    assert "Here we go." in Path("work/new.srt").read_text()
    cfg=load("work/finish.json")
    cfg["captions_srt"]="new.srt"
    save("work/finish.json",cfg)
    finish()
    run("production","select","--draft","draft.json")
    plan("b.wav","--music-start",offset)
    mix("b.wav")
    render()
    deliver()
    feedback(["captions","music_clipping_placement"],"Raise captions and move music back.")
    state=load("project_state.json")
    offset-=.15
    state["music_preferences"]["placement"]={"music_start_forced":offset}
    save("project_state.json",state)
    cfg["captions"]={"placement":"top"}
    save("work/finish.json",cfg)
    finish()
    run("production","select","--draft","draft.json")
    plan("b.wav","--music-start",offset)
    mix("b.wav")
    render()
    deliver()
    feedback([],"Happy with everything")
    corruptions()
    print("PASS completed acceptance fixtures")

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        exercise()
