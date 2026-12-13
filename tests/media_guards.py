"""Exercise real media failures even with refreshed candidate hashes."""
from regression import *

def exercise_media():
    start()
    pick("a.wav")
    plan("a.wav")
    record=Path("MUSIC_LICENSE.md").read_text()
    for bad in (record.replace("Track SHA-256: ",""),record.replace("Track SHA-256","Memo"),
                record.replace(prod.sha("a.wav"),prod.sha("b.wav"))):
        with change("MUSIC_LICENSE.md",bad.encode()):
            mix("a.wav",fail=True)
            assert not Path("work/master.mp4").exists()
    mix("a.wav")
    render()
    original=load("INSPECTION.json")
    for key,path in original["files"].items():
        for kind in ("shape","speech"):
            args=["-i",path]
            if kind=="shape":
                args+=["-vf","scale=320:180","-c:a","copy"]
            else:
                # Leave an audible signal on the cards but remove the selected bed.
                args+=["-i","work/pre.mp4","-f","lavfi","-i","sine=f=997:d=12",
                       "-filter_complex","[1:a][2:a]amix=inputs=2:duration=first[a]",
                       "-map","0:v","-map","[a]","-c:v","copy","-ac","2","-c:a","aac"]
            subprocess.run(["ffmpeg","-v","error","-y",*args,"bad.mp4"],check=True)
            receipt=path+".source.json"
            h=prod.sha("bad.mp4")
            with change(path,Path("bad.mp4").read_bytes()), change(receipt,{**load(receipt),"export_sha256":h}), change(
                    "INSPECTION.json",{**original,"hashes":{**original["hashes"],path:h}}):
                deliver(True)
                report=load("MUSIC_VERIFICATION.json")
                name=("streams:" if kind=="shape" else "selected_track_in_export:")+Path(path).name
                assert any(c["check"]==name and c["pass"] is False for c in report["checks"]),report["checks"]
                assert not list(Path("exports").glob("round-*"))
                print("PASS",key,kind,"substitution refused with matching candidate hash")
    deliver()
    feedback([],"Happy with everything")
    receipt="exports/round-0001/youtube-1080.mp4.source.json"
    with change(receipt,{**load(receipt),"candidate":0}):
        review("check",fail=True)
    review("check")
    print("PASS strict receipt flag, restored pair and review")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        exercise_media()
