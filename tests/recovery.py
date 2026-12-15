"""Inject interruptions between verifier, publication and review commits."""
from regression import *
from unittest.mock import patch
from types import SimpleNamespace

def recover_tests():
    start()
    pick("a.wav")
    plan("a.wav")
    run("mix_audio","work/pre.mp4","a.wav","work/master.mp4")
    render()
    p=Path.cwd()
    master=p/"work/master.mp4"
    before=prod.fingerprints([master,p/"work/pre.mp4"])
    for target in (10,14):
        choice={**load("INTAKE.json"),"target_duration_s":target,"owner_turn":f"{target} seconds"}
        with change("INTAKE.json",choice),change("project_state.json",{**load("project_state.json"),**choice}):
            for name in (master,*list((p/"work/candidates").glob("*.mp4"))):
                blocked(exporter.check_delivery_duration,name,p)
    print("PASS measured file refusals above and below tolerance")
    def stop(*args,**kwargs):
        raise KeyboardInterrupt
    def interrupted(fn,*args):
        try: fn(*args)
        except KeyboardInterrupt:return
        raise AssertionError("interruption injection did not run")
    real=subprocess.run
    def intercept(*args,**kwargs):
        if any(Path(str(x)).name=="verify_music.py" for x in args[0]):
            intercept.seen=True
            return SimpleNamespace(returncode=0,stdout="",stderr="")
        return real(*args,**kwargs)
    intercept.seen=False
    save("MUSIC_VERIFICATION.json",dict(delivery_ready=True,**{"pass":True}))
    with patch.object(exporter.subprocess,"run",side_effect=intercept):
        blocked(exporter.deliver,p,master)
        assert intercept.seen, "the verifier call was not intercepted"
    assert not list(Path("exports").glob("round-*"))
    print("PASS skipped verifier with handwritten pass and exit zero blocked")
    with patch.object(exporter.os,"rename",side_effect=stop):
        interrupted(exporter.deliver,p,master)
    assert not list(Path("exports").glob("round-*"))
    review("begin",fail=True)
    print("PASS interrupted before publish, no partial pair")
    with patch.object(rev,"begin",side_effect=stop):
        interrupted(exporter.deliver,p,master)
    assert len(list(Path("exports/round-0001").glob("*.mp4")))==2
    assert not Path("REVIEW.json").exists()
    review("check",fail=True)
    assert "Are you happy" in review("begin")
    d=load("REVIEW.json")["rounds"][0]["delivery_id"]
    with patch.object(rev,"recover",side_effect=stop):
        interrupted(rev.advance,p,SimpleNamespace(command="presented",delivery_id=d))
    review("check",fail=True)
    assert "awaiting_answers" in review("begin")
    print("PASS resumed both after publication and during review journal commit")
    save("happy.json",dict(round=1,delivery_id=d,owner_turn="All good",answers={k:dict(happy=True) for k in rev.QUESTION_KEYS}))
    with change("MUSIC_LICENSE.md",None):review("record","--answers","happy.json",fail=True)
    assert load("project_state.json")["production_status"]!="complete"
    review("record","--answers","happy.json")
    review("check")
    prod.unchanged(before)
    print("PASS interruption recovery and closure")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        recover_tests()
