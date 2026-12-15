"""181-second local pair and synthetic sourced-rights fixture. No real license inferred."""
from regression import *

def exercise_long():
    Path("work").mkdir()
    run("production","intake","--seconds",181,"--owner-turn","181 seconds")
    subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=c=teal:s=320x180:r=2:d=177",
            "-f","lavfi","-i","flite=text=We travel around the world looking for good stories. This week we met an amazing family who changed our minds. Join us today to hear their story.",
            "-af","aresample=48000,volume=0.65,aloop=loop=-1:size=300000","-t","177","-ac","2","episode.mp4"],check=True)
    save("edit_manifest.json",dict(clips=[dict(start=0,end=177,timeline_start=0,transcript="transcript.json",source="episode.mp4")]))
    run("production","approve","--owner-turn","Use this clip")
    run("extract_clips","episode.mp4","edit_manifest.json")
    run("build_reel","clips","work/body.mp4")
    Path("work/captions.srt").write_text("1\n00:00:00,000 --> 00:00:02,500\nWe travel around the world\n")
    save("work/finish.json",dict(intro=dict(title="Travel",duration=2),outro=dict(title="Travel",duration=2,lines=["Join us"]),
        captions_srt="captions.srt",punch_ins=[dict(start=1,end=2)]))
    finish()
    audio("long.wav")
    run("analyze_music","analyze","long.wav","--json","analysis.json")
    d=evidence("long.wav")
    d["selection"]["applied_profile"]="default"
    save("draft.json",d)
    record=Path("MUSIC_LICENSE.md").read_text()
    Path("MUSIC_LICENSE.md").write_text(record.replace("Instagram: permitted","Instagram: denied"))
    run("production","select","--draft","draft.json",fail=True)
    Path("MUSIC_LICENSE.md").write_text(record)
    run("production","select","--draft","draft.json")
    plan("long.wav","--music-start",0)
    run("mix_audio","work/pre.mp4","long.wav","work/master.mp4","--music-start",0,"--bg-volume",.52,"--duck-ratio",2,"--duck-threshold",.06)
    for key in sorted(prod.STANDARD):
        run("export_platforms","work/master.mp4",key,"--candidates")
    save("inspection.json",{k:dict(intro="Travel",boundaries="single clip fixture",punch="flat teal test at 3s",
          captions="We travel around the world",outro="Join us",speech="looped synthetic voice control") for k in prod.STANDARD})
    run("production","inspect","--notes","inspection.json","--export","work/candidates/master_youtube_1080p.mp4",
        "--export","work/candidates/master_ig_reels.mp4")
    deliver()
    for e in load("MUSIC_VERIFICATION.json")["exports"]:
        assert e["timeline"]["container_duration_s"]>180
    feedback([],"Happy with everything")
    print("PASS 181-second local pair and planned zero offset")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        exercise_long()
