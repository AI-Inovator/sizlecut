"""Offline examples of the catalog routes and fail-closed refusals."""
from regression import *

def routes():
    catalog = json.loads(run("production","sources"))
    assert [sum(item["tier"] == n for item in catalog.values()) for n in (1,2)] == [6,9]
    assert 'NCS' not in catalog and gate.catalog()['NCS']['route']=='blocked'
    assert list(gate.usable_catalog())==list(catalog)
    state = dict(run_id="current", intake_audio=["a"*64])
    def allowed(source,method,route,**details):
        fields = dict(source=source,license="Offline fixture")
        sel = dict(method=method,access=dict(route=route,prompted=False,owner_action=False),**details)
        return dict(source=source),sel,fields,state
    for source,row in catalog.items():
        t,s,f,p = allowed(source,"agent",row["route"])
        f["track url"]="https://www."+row["domain"]+"/fixture"
        gate.source_policy(t,s,f,p)
        for change_access in ({"prompted":True},{"owner_action":True},{"prompted":0},{"route":"other"}):
            blocked(gate.source_policy,t,dict(s,access={**s["access"],**change_access}),f,p)
        for field,value in (("track url",f"https://{row['domain']}.invalid/test"),
                            ("source","unlisted"),("license","CC BY-NC"),("license","CC BY-ND")):
            blocked(gate.source_policy,t,s,{**f,field:value},p)
    blocked(gate.source_policy,*allowed("unlisted","agent","direct"))
    t,s,f,p = allowed("Suno","generated","preauthorized",generated_for_run="current",commercial_plan_verified=True)
    f.update(service="Suno")
    f["plan tier"]="Pro"
    blocked(gate.source_policy,t,s,f,p)
    for wrong in (dict(generated_for_run="previous"),dict(commercial_plan_verified=False),
                  dict(access=None),dict(access=dict(route="preauthorized",owner_action=True,prompted=False))):
        blocked(gate.source_policy,t,{**s,**wrong},f,p)
    blocked(gate.source_policy,t,s,{**f,"plan tier":"Free"},p)
    print("PASS 6 eligible direct and 9 live sources, 1 historical exclusion, prompt and owner-action refusals, generated access refused")

def intake():
    for turn in ("Sure, 45 seconds", "assume default", "no duration provided, use default"):
        run("production","intake","--defaulted","--owner-turn",turn,fail=True)
    audio("included.wav")
    run("production","intake","--included-audio","included.wav",fail=True)
    run("production","intake","--seconds",12,"--owner-turn","12 seconds")
    audio("late.wav",110)
    run("production","intake","--included-audio","late.wav",fail=True)
    p=load("INTAKE.json")
    h=prod.sha("included.wav")
    assert p["intake_audio"]==[]
    t,s = dict(source="intake"),dict(method="user_supplied",track_sha256=h)
    blocked(gate.source_policy,t,s,{},p)
    blocked(gate.source_policy,t,dict(s,track_sha256=prod.sha("late.wav")),{},p)
    record=f"Track: Test\nTrack SHA-256: {h}\nSource: user-supplied at her direction\nRights: not verified\nDate: 2026-12-10\n"
    args=("user_supplied","Test",h)
    blocked(gate.documented_license,record,*args)
    for bad in (record.replace("Track SHA-256: ",""),record.replace("Track SHA-256","Comment"),
                record.replace(h,"a"*64),record+"Track SHA-256: "+h,record+"SHA256: "+h,
                record+"Artist: rights verified",record+"License: verified"):
        blocked(gate.documented_license,bad,*args)
    Path("exports").mkdir()
    Path("exports/MUSIC_LICENSE.md").write_text(record)
    Path("MUSIC_LICENSE.md").write_text("other")
    blocked(prod.licenses,Path.cwd())
    save("edit_manifest.json",{"clips":[dict(source="e",transcript="t",start=0,end=8,timeline_start=0)]})
    run("production","approve","--owner-turn","Yes")
    run("production","block","--reason","No eligible route",fail=True)
    assert load("MUSIC_STATUS.json")["state"]=="BLOCKED"
    blocked(prod.selected,Path.cwd(),{"SELECTED"})
    print("PASS intake, exact labelled digest, conflicting rights and exhausted pool")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        routes()
        intake()
