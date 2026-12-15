#!/usr/bin/env python3
"""Sizlecut project operations. Run intake before work, approve before cutting,
select before planning, and inspect the exact candidates before handoff."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import uuid
import re

import analyze_music as music
from analyze_music import sha256_of as sha, write_record as write

PROMPT = "How long would you like this reel to be? About two minutes is the default."
STANDARD = {"youtube-1080", "instagram-reels"}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def unique(items):
    obj = {}
    for key, val in items:
        require(key not in obj, f"duplicate JSON key {key}")
        obj[key] = val
    return obj


def parse(data):
    value = json.loads(data, object_pairs_hook=unique)
    json.dumps(value, allow_nan=False)
    return value


def read(path):
    value = parse(Path(path).read_bytes())
    require(isinstance(value, dict), f"expected a record at {path}")
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def words(s):
    return isinstance(s, str) and s.strip().casefold() not in {
        "", "none", "null", "pending", "unknown", "silence", "no answer", "no response", "tbd", "..."}


def private(p, path):
    path = Path(path).resolve()
    require((p / "work") in path.parents and not (p / "work").is_symlink(),
            "keep premix, master and candidates in the project work folder")
    return path


def intake(state):
    t = state.get("target_duration_s")
    src = state.get("target_duration_source")
    require(music.finite_number(t) and t > 0 and src in ("asked", "defaulted")
            and (src != "defaulted" or t == 120) and words(state.get("owner_turn"))
            and words(state.get("run_id")) and state.get("question") == PROMPT,
            "stage 1 requires the owner’s reply and a positive target. " + PROMPT)
    audio = state.get("intake_audio")
    require(isinstance(audio, list) and all(isinstance(h, str) and re.fullmatch("[a-f0-9]{64}",h)
                                          for h in audio), "missing intake audio inventory")
    return float(t), min(5.0, t * .05)


def choice(state):
    intake(state)
    if state.get('mode')=='desktop':
        require(words(state.get("input_set")) and state["intake_audio"]==[], "missing episode set")
        return {k:state[k] for k in ('mode','run_id','input_set','question','owner_turn','intake_audio',
                                      'target_duration_source','target_duration_s')}
    return {k: state[k] for k in ("run_id", "question", "target_duration_s",
                                  "target_duration_source", "owner_turn", "intake_audio")}


def project(p, approved=True):
    state = read(p / "project_state.json")
    require(digest(read(p / "INTAKE.json")) == digest(choice(state)),
            "stage 1 choice changed. Recover the owner turn or repeat intake")
    for key in ("music_preferences", "caption_preferences"):
        require(isinstance(state.get(key), dict), f"missing {key}")
    if approved:
        approval = read(p / "MOMENTS.json")
        auto=state.get('mode')=='desktop'
        if auto:
            inventory=read(p/'inventory.json')['episodes']
            require(sha(p/'inventory.json')==state['inventory_sha256'] and
                    digest(sorted(r['sha256'] for r in inventory))==state['input_set'] and
                    all(sha(p/r['transcript'])==r['transcript_sha256'] for r in inventory),
                    'episode inventory or transcript differs')
            require(approval.get("decision")=="approved" and approval.get("owner_turn")=="Approve these moments"
                    and approval["manifest"]==sha(p/"edit_manifest.json") and
                    approval["index"]==sha(p/"moments-index.json") and
                    approval["input_set"]==state["input_set"], "local edit changed")
        require(approval.get("run_id") == state["run_id"] and words(approval.get("owner_turn"))
                and approval.get("ordered_moments") == moments(p),
                "stage 5 needs owner approval of the current ordered moments")
    return state


def moments(p):
    manifest = p / "edit_manifest.json"
    music.load_cuts(manifest, 0, 0)
    rows = read(manifest)["clips"]
    require(all(words(r.get("source")) and words(r.get("transcript")) for r in rows), "identify each episode by transcript")
    return [{k:r[k] for k in ("source","transcript","start","end")} for r in rows]


def intake_command(p, a):
    path = p / "project_state.json"
    state = read(path) if path.exists() else {}
    if "run_id" not in state:
        require(not (p / "INTAKE.json").exists(), "restore missing project state before resuming")
        state.update(run_id=uuid.uuid4().hex, question=PROMPT, production_status="awaiting_length",
                     intake_audio=[])
        state.setdefault("music_preferences", {})
        state.setdefault("caption_preferences", {})
        write(path, state)
    if state.get("production_status") == "awaiting_length" and not (p/"INTAKE.json").exists():
        print("Pending length for",state["run_id"])
    if a.seconds is None and a.minutes is None and not a.defaulted:
        if (p / "INTAKE.json").is_file():
            project(p, False)
            print("Recorded seconds:", state["target_duration_s"])
            return
        print(PROMPT)
        raise SystemExit(2)
    require(words(a.owner_turn), "wait for the owner's actual reply")
    require(not re.search(r"\b(?:no (?:owner )?(?:answer|reply|response)|assumed|unanswered|silent(?:ly)?|not asked|did(?:n.t| not) (?:answer|reply)|no input|no (?:owner )?(?:turn|feedback)|no (?:length|duration) (?:provided|given|specified)|did(?:n.t| not) respond|assume|no response received)\b", a.owner_turn, re.I),
            "silence cannot select a duration")
    if a.defaulted:
        durations = re.findall(r"(\d+(?:\.\d+)?)\s*[- ]?\s*(minutes?|mins?|seconds?|secs?|[ms])\b",a.owner_turn,re.I)
        require(all(float(n) * (60 if unit.lower().startswith("m") else 1) == 120
                    for n,unit in durations) and not re.search(r"\d+:\d+",a.owner_turn),
                "conflicting number in default reply. Record an explicit duration instead")
        require(not re.search(r"\b(?:no|not|don.t|instead|except|but)\b", a.owner_turn,re.I),
                "ambiguous default selection. Confirm the actual choice")
        require(re.search(r"\b(default|you (?:decide|choose|pick)|up to you|your (?:call|choice)|yes|sure|ok(?:ay)?|fine|sounds good|two minutes|2 min(?:utes)?)\b",
                          a.owner_turn, re.I), "record explicit default acceptance or delegation")
    if (p / "INTAKE.json").exists():
        project(p, False)
        require(a.change and state.get("production_status") != "complete",
                "resume existing intake or use --change for an explicit new choice")
    state.update(target_duration_s=120 if a.defaulted else
                 a.minutes * 60 if a.minutes is not None else a.seconds,
                 target_duration_source="defaulted" if a.defaulted else "asked",
                 owner_turn=a.owner_turn, production_status="in_progress")
    if not a.defaulted:
        # Catch unambiguous unit conversions and contradictory numeric replies.
        amounts = re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*[- ]?\s*(minutes?|mins?|seconds?|secs?|[ms])\b",a.owner_turn,re.I)
        require(amounts or re.search(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|half|quarter|minute|second|hundred)\b",a.owner_turn,re.I),
                "no length in the owner turn. Ask or record explicit acceptance of the default")
        if len(amounts)==1 and not re.search(r"\b(?:half|quarter)\b",a.owner_turn,re.I):
            number,unit = amounts[0]
            expected = float(number)*(60 if unit.lower().startswith("m") else 1)
            require(abs(state["target_duration_s"] - expected) < .0001, "length disagrees with owner reply")
    records={"INTAKE.json":choice(state),"project_state.json":state}
    journal=p/"intake-pending.json"
    if state.get('mode')=='desktop':write(journal,dict(records=records,digest=digest(records)))
    write(p / "INTAKE.json", records["INTAKE.json"])
    write(path, state)
    if state.get('mode')=='desktop':journal.unlink()
    print("Recorded seconds:", state["target_duration_s"])


def licenses(p):
    paths = [f for f in (p/"exports"/"MUSIC_LICENSE.md", p/"MUSIC_LICENSE.md") if f.is_file()]
    require(paths, "stage 7 needs MUSIC_LICENSE.md")
    require(len(paths) == 1 or paths[0].read_bytes() == paths[1].read_bytes(),
            "conflicting rights records. Keep one current MUSIC_LICENSE.md")
    return paths


def selection(p, status, state, files):
    import verify_music as gate
    sel = gate.mapping(status.get("selection"), "selection")
    method = sel.get("method")
    require(method == "agent" and sel.get("analysis_passed") is True,
            "stage 7 requires a measured selection")
    prefs = state["music_preferences"]
    profiles = gate.profile_list(sel, prefs)
    require(profiles, "select a measured profile, e.g. default")
    track = status["track"]
    title = gate.required_string(track["title"], "title")
    gate.required_string(track.get("source"), "track.source")
    path = (p/gate.required_string(track["file"],"track.file")).resolve()
    h = files.digest(path)
    require(sel.get("track_sha256") == h, "track differs from selection")
    for license_file in licenses(p):
        fields = gate.documented_license(files.read(license_file).decode(), method, title, h)
        gate.source_policy(track,sel,fields,state)
        from rights import verify_receipt
        verify_receipt(p,state,track,sel,fields,files)
    analysis = p/gate.required_string(sel.get("analysis_file"), "analysis_file")
    if "analysis_sha256" in sel:
        require(sel["analysis_sha256"] == files.digest(analysis),"analysis digest mismatch")
    actual = music.analyze_track(str(path))
    require(actual.get("sha256") == h and music.measure_technical(actual)[0], "silent or invalid audio")
    gate.check_analysis(files.json(analysis), actual, sel, method, prefs)
    tempo = gate.relative_tempo(prefs,actual,p,files)
    if tempo and "current_bpm" in prefs["relative_tempo"]:
        require(tempo["current_bpm"]==prefs["relative_tempo"]["current_bpm"],"wrong current BPM")
    if state.get("mode")=="desktop":require(h not in prefs.get("rejected",[]),"rejected music")
    if tempo and (p/"REVIEW.json").is_file():
        last = read(p/"REVIEW.json")["rounds"][-1]
        if last["status"] == "changes_requested" and not last["answers"]["music"]["happy"]:
            require(tempo["previous_track_sha256"] == last["track_sha256"], "wrong rejected track")
    return path, actual


def fingerprints(paths):
    return {str(Path(path).absolute()):sha(path) for path in paths}


def unchanged(records):
    require(isinstance(records,dict) and records, "empty evidence record")
    for name, expected in records.items():
        require(Path(name).is_file() and sha(name) == expected, f"missing or changed evidence: {name}")


def active(preferences):
    return {k:v for k,v in preferences.items() if k != "review_history"}


def selection_stamp(p, status, state, files):
    return digest([choice(state), active(state["music_preferences"]), status["track"], status["selection"],
                   {str(k):v for k,v in files.hashes.items()}])


def selected(p, allowed):
    import verify_music as gate
    state = project(p)
    status = read(p/"MUSIC_STATUS.json")
    require(status.get("state") in allowed, "stage 7 selection or mix state invalid or blocked")
    files = gate.Evidence()
    track, actual = selection(p, status, state, files)
    require(status.get("selection_id") == selection_stamp(p,status,state,files) and files.unchanged(),
            "selection or preferences changed. Repeat stage 7 select")
    return state, status, track, actual, list(files.hashes)


def finish_inputs(p, premix):
    receipt = Path(str(private(p,premix))+".finish.json")
    data = read(receipt)
    unchanged(data["inputs"])
    require(data["premix_sha256"] == sha(premix)
            and str(p/"edit_manifest.json") in data["inputs"], "repeat stage 11 for this edit")
    return data, [receipt, premix, *data["inputs"]]


def plan_context(p, plan, premix, track, manifest):
    state, status, expected, actual, inputs = selected(p, {"SELECTED","MIXED_UNVERIFIED","VERIFIED"})
    require(expected == Path(track).resolve() and Path(manifest).resolve() == p/"edit_manifest.json",
            "plan must use the selected track and current edit_manifest.json")
    music.validate_timing_plan(plan, actual)
    require(plan["track_sha256"] == sha(expected), "track mismatch")
    data, paths = finish_inputs(p, premix)
    target, tol = intake(state)
    cuts, body, segments = music.load_cuts(manifest,plan["intro_s"],plan["outro_s"])
    require(plan["cuts_s"] == cuts and plan["reel_peak_segment_s"] == list(segments[-1][:2])
            and abs(segments[0][0]-plan["intro_s"]) < .001
            and abs(body-data["body_s"]) <= .10
            and all(abs(plan[k]-data[k]) <= .05 for k in ("intro_s","outro_s"))
            and abs(plan["reel_duration_s"]-data["duration_s"]) <= .10
            and abs(plan["reel_duration_s"]-target) <= tol,
            "stage 12 plan must match edit, cards, finished premix and intake")
    constraints = state["music_preferences"].get("placement", {})
    require(isinstance(constraints,dict) and all(k in plan["constraints"] and v == plan["constraints"][k]
            for k,v in constraints.items()), "plan conflicts with active placement directions")
    paths += [*inputs,p/"INTAKE.json",p/"MOMENTS.json",p/"edit_manifest.json"]
    if state.get('mode')=='desktop':
        paths.extend([p/'moments-index.json',p/'inventory.json',*(p/r["transcript"] for r in moments(p))])
    return {"inputs":fingerprints(paths), "selection_id":status["selection_id"],
            "caption_preferences":active(state["caption_preferences"]), "premix":str(Path(premix).resolve()),
            "plan_digest":digest({k:v for k,v in plan.items() if k != "binding"})}


def planned(p, premix, track, allowed):
    plan = read(p/"MUSIC_PLAN.json")
    status = read(p/"MUSIC_STATUS.json")
    require(status["state"] in allowed, "invalid state for this operation")
    if status["state"] == "MIXED_UNVERIFIED":
        prior = status["mixed_master"]
        require(sha(prior["file"]) == prior["sha256"] and prior["plan_sha256"] == sha(p/"MUSIC_PLAN.json")
                and prior["premix"] == str(Path(premix).resolve()), "stale prior mix. Select and plan again")
    require((p/plan["track"]).resolve() == Path(track).resolve(), "plan track path mismatch")
    require(digest(plan.get("binding")) == digest(plan_context(p,plan,premix,track,p/"edit_manifest.json")),
            "stage 12 stale or incomplete plan. Re-plan from this exact premix")
    return plan, status


def mixed(p, master):
    status = read(p/"MUSIC_STATUS.json")
    m = status["mixed_master"]
    require(m["file"] == str(private(p,master)) and m["sha256"] == sha(master)
            and m["plan_sha256"] == sha(p/"MUSIC_PLAN.json"), "stale master or plan. Repeat mix")
    plan, status = planned(p, m["premix"],p/status["track"]["file"],{"MIXED_UNVERIFIED","VERIFIED"})
    return plan, status, m


def candidate_files(p, exports):
    files = {}
    for path in exports:
        path = private(p,path)
        require(path.parent == p/"work/candidates", "use work/candidates only")
        receipt = read(str(path)+".source.json")
        key = receipt["platform"]
        require(key not in files and receipt["candidate"] is True and receipt["export_sha256"] == sha(path),
                "duplicate platform or invalid candidate receipt")
        files[key] = str(path)
    require(STANDARD <= files.keys(), "inspect both standard candidates together")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["intake","approve","profiles","sources","block","select","inspect"])
    parser.add_argument("--project-dir",type=Path,default=Path.cwd())
    parser.add_argument("--owner-turn")
    parser.add_argument("--reason",help="why automated music selection was exhausted")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--seconds",type=float)
    group.add_argument("--minutes",type=float)
    group.add_argument("--defaulted",action="store_true",help="explicit acceptance or delegation only")
    parser.add_argument("--change",action="store_true")
    parser.add_argument("--draft",type=Path)
    parser.add_argument("--export",action="append",default=[])
    parser.add_argument("--notes",help="observations JSON for each platform")
    a = parser.parse_args()
    p = a.project_dir.resolve()
    try:
        if a.command == "sources":
            import verify_music as gate
            print(json.dumps(gate.usable_catalog(),indent=2))
        elif a.command == "block":
            state = project(p)
            require(words(a.reason), "record the sourcing failure")
            if (p/"REVIEW.json").exists():
                require(read(p/"REVIEW.json")["status"] == "changes_requested", "resume review")
            previous = p/"MUSIC_STATUS.json"
            old = read(previous) if previous.is_file() else {}
            old.update(state="BLOCKED",run_id=state["run_id"],reason=a.reason)
            write(previous,old)
            parser.exit(1,"INCOMPLETE PRODUCTION — MUSIC REQUIREMENT NOT MET\n"+a.reason+"\n")
        elif a.command == "profiles":
            print(json.dumps(music.vocabulary(), indent=2))
        elif a.command == "intake":
            p.mkdir(parents=True,exist_ok=True)
            intake_command(p,a)
        elif a.command == "approve":
            state = project(p,False)

            require(words(a.owner_turn) and a.owner_turn.strip(" .!").lower() not in ("no","nope","rejected"),
                    "wait for approval of the selected moments")
            approval=dict(run_id=state["run_id"],owner_turn=a.owner_turn,ordered_moments=moments(p))
            if state.get("mode")=="desktop":
                require(a.owner_turn=="Approve these moments","explicit approval required")
                approval.update(decision="approved",manifest=sha(p/"edit_manifest.json"),
                                index=sha(p/"moments-index.json"),input_set=state["input_set"])
            write(p/"MOMENTS.json",approval)
            project(p)
        elif a.command == "select":
            import verify_music as gate
            state = project(p)
            if (p/"REVIEW.json").exists():
                require(read(p/"REVIEW.json")["status"] == "changes_requested",
                        "resume the open review or start a distinct version")
            draft = read(a.draft)
            files = gate.Evidence()
            selection(p,draft,state,files)
            require(files.unchanged(),"inputs changed during selection")
            write(p/"MUSIC_STATUS.json",dict(state="SELECTED", track=draft["track"],
                  selection=draft["selection"],selection_id=selection_stamp(p,draft,state,files)))
            print("SELECTED")
        else:
            files = candidate_files(p,a.export)
            notes = read(a.notes)
            for key in files:
                require(all(words(notes[key].get(k)) for k in
                        ("intro","boundaries","punch","captions","outro","speech")),
                        "inspect frames and speech on both candidates before continuing")
            write(p/"INSPECTION.json",dict(files=files, notes=notes, hashes=fingerprints(files.values())))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,subprocess.SubprocessError) as e:
        parser.exit(1, f"Blocked at {a.command}: {e}\n")


if __name__ == "__main__":
    main()
