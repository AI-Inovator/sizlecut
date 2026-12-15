#!/usr/bin/env python3
"""Resume the post-delivery review with begin. After showing files and questions,
mark presented. Record the owner's actual response, then check closure."""
import argparse
from datetime import datetime, timezone
import fcntl
from pathlib import Path
import re

import production as prod
from production import read, write, sha, require, digest, words

QUESTIONS = [
    ("overall", "Are you happy with the reel?"),
    ("captions", "Do you want any changes to the captions at all? If you do: "
                 "where should they sit, how many of them should there be, "
                 "and what should they say? If you give me exact words, your "
                 "words go in — they win over the transcript."),
    ("music", "Is the music right — the track itself, its style and its tempo?"),
    ("music_clipping_placement", "And where the music is cut and placed in the "
                                 "reel — where it starts, which part of the "
                                 "track plays, where it peaks — does that work "
                                 "for you?"),
]
QUESTION_KEYS = [key for key, _ in QUESTIONS]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_answers(raw):
    if not isinstance(raw, dict):
        raise ValueError("answers must be a JSON object keyed by the four review areas")
    unknown = sorted(set(raw) - set(QUESTION_KEYS))
    if unknown:
        raise ValueError(f"unknown review areas: {', '.join(unknown)} "
                         f"(expected {', '.join(QUESTION_KEYS)})")
    answers = {}
    for key in QUESTION_KEYS:
        entry = raw.get(key)
        if not isinstance(entry, dict) or not isinstance(entry.get("happy"), bool):
            raise ValueError(
                f"answers.{key} must be an object with \"happy\": true or false "
                "— every one of the four questions needs her answer")
        notes = entry.get("notes", "")
        if not isinstance(notes, str):
            raise ValueError(f"answers.{key}.notes must be a string")
        answers[key] = {"happy": entry["happy"], "notes": notes}
    return answers


def acceptance(turn, answers):
    """Keep the response text. A general yes to just one area is insufficient."""
    require(words(turn), "wait for an explicit reply")
    if not all(a["happy"] for a in answers.values()):
        return
    text = " ".join(turn.casefold().split()).strip(" .!")
    blanket = re.fullmatch(
        r"(?:(?:yes|yep|yeah)[, ]+)?(?:(?:i am|i.m) )?(?:"
        r"(?:very |really )?(?:happy|satisfied) with (?:everything|all (?:of it|four)|it all)"
        r"|(?:everything|all four|it all|all of it)(?: is| looks| sounds| works|.s| are)? (?:good|great|perfect|right|fine|approved)"
        r"|all (?:good|approved)|yes to all(?: four)?|(?:i )?(?:love|approve) (?:it all|everything|all four)"
        r"|no changes(?: needed| at all)?|happy with everything[, ]+no changes)",text)
    if blanket:
        return
    require(not re.search(r"\b(?:not happy|unhappy|dislike|don't like|change it|try again|too loud|too quiet)\b",text),
            "reply conflicts with approval")
    quotes = [a["notes"].strip().casefold() for a in answers.values()]
    require(all(words(q) and q in text for q in quotes) and len(set(quotes)) == 4,
            "record distinct supporting quotes for all four approvals or clarify overall acceptance")


def authorized(p, report, recorded=False):
    require(read(p/"PAIR_STATUS.json") == {"verified_sha256":sha(p/"MUSIC_VERIFICATION.json")},
            "failed or interrupted check. Reverify the pair")
    state = prod.project(p)
    status = read(p/"MUSIC_STATUS.json")
    require(report["pass"] is True and report["delivery_ready"] is True and
            report["music_status_state"] == status["state"] == "VERIFIED"
            and report["checks"] and all(c["pass"] is True for c in report["checks"])
            and report["run_id"] == state["run_id"], "current verification required")
    exports = report["exports"]
    require(prod.STANDARD <= {e["platform"] for e in exports}
            and len(exports) == len({e["platform"] for e in exports}) == len({e["sha256"] for e in exports}),
            "both distinct verified exports required")
    shapes = {"youtube-1080":[1920,1080], "instagram-reels":[1080,1920]}
    for e in exports:
        if e["platform"] in shapes:
            require(e["dimensions"] == shapes[e["platform"]] and e["bed"]["pass"] is True,
                    "standard pair needs measured dimensions and audible music")
    prod.unchanged(report["files"])
    if not recorded:
        require(digest(state) == report["project_hash"] and digest(status) == report["status_hash"],
                "project or selection changed after verification")


def validate_files(directory, package):
    require(prod.STANDARD <= package["files"].keys(), "missing standard pair")
    require(sha(directory/"MUSIC_LICENSE.md") == package["license_sha256"],"rights copy changed")
    for platform,h in package["files"].items():
        file = directory/(platform+".mp4")
        receipt = read(str(file)+".source.json")
        require(receipt.get("candidate") is False and sha(file) == h and receipt == dict(platform=platform,candidate=False,
            master_sha256=package["master_sha256"],export_sha256=h,delivery_id=package["delivery_id"]),
            f"changed delivery or receipt: {platform}")


def revision(package):
    if not package["history"]:
        return
    prior_round = package["history"][-1]
    answers = prior_round["answers"]
    same = prior_round["track_sha256"] == package["track_sha256"]
    require(same == answers["music"]["happy"], "keep approved music and replace rejected music")
    require((prior_round["captions"] == package["captions"]) == answers["captions"]["happy"],
            "preserve approved captions or revise rejected captions")
    if same:
        require((prior_round["music_start_s"] == package["music_start_s"]) ==
                answers["music_clipping_placement"]["happy"], "apply the placement verdict to the new plan")
    require(prior_round["files"] != package["files"], "re-deliver a revised render before opening a round")


def directories(p):
    dirs = sorted((p/"exports").glob("round-*"),key=lambda d:int(d.name[6:]))
    require(all(d.is_dir() and not d.is_symlink() and d.name == f"round-{i:04d}"
                for i,d in enumerate(dirs,1)), "restore missing round directory")
    return dirs


def prior(p):
    dirs = directories(p)
    if not dirs:
        require(not any((p/f).exists() for f in ("REVIEW.json","REVIEW_SEAL.json","REVIEW_PENDING.json")),
                "restore previous delivery")
        return []
    require(not (p/"REVIEW_PENDING.json").exists(), "resume review first")
    review = read(p/"REVIEW.json")
    seal = read(p/"REVIEW_SEAL.json")
    require(review["status"] == "changes_requested" and review["current_round"] == len(dirs)
            and seal["review"] == digest(review) and seal["package"] == sha(dirs[-1]/"DELIVERY.json")
            and review["rounds"][-1]["delivery_id"] == read(dirs[-1]/"DELIVERY.json")["delivery_id"],
            "resume current review. Only a changes request opens another delivery")
    return review["rounds"]


def current(p):
    dirs = directories(p)
    require(dirs, "no delivered pair. Finish delivery before review")
    directory = dirs[-1]
    package = read(directory/"DELIVERY.json")
    report = read(p/"MUSIC_VERIFICATION.json")
    require(len(dirs) == package["round"] == len(package["history"])+1
            and package["report_sha256"] == sha(p/"MUSIC_VERIFICATION.json")
            and package["run_id"] == report["run_id"]
            and package["master_sha256"] == report["master_sha256"]
            and package["track_sha256"] == report["track_sha256"]
            and package["files"] == {e["platform"]:e["sha256"] for e in report["exports"]},
            "delivery differs from current verification")
    validate_files(directory,package)
    return directory, package, report


def save(p, directory, review, state, status):
    # Commit all mirrors with a recoverable journal. A partial commit never passes check.
    seal = dict(package=sha(directory/"DELIVERY.json"),review=digest(review),
                project=digest(state),status=digest(status))
    updates = {"REVIEW.json":review,"MUSIC_STATUS.json":status,
               "project_state.json":state,"REVIEW_SEAL.json":seal}
    write(p/"REVIEW_PENDING.json",dict(updates=updates,checksum=digest(updates)))
    recover(p)


def recover(p):
    path = p/"REVIEW_PENDING.json"
    if path.exists():
        journal = read(path)
        updates = journal["updates"]
        require(digest(updates) == journal["checksum"], "corrupt review transaction")
        for key in ("REVIEW.json","MUSIC_STATUS.json","project_state.json","REVIEW_SEAL.json"):
            write(p/key,updates[key])
        path.unlink()


def snapshot(p, directory, package, report):
    require(not (p/"REVIEW_PENDING.json").exists(), "resume review transaction with begin")
    review = read(p/"REVIEW.json")
    state = read(p/"project_state.json")
    status = read(p/"MUSIC_STATUS.json")
    require(read(p/"REVIEW_SEAL.json") == dict(package=sha(directory/"DELIVERY.json"),
            review=digest(review), project=digest(state), status=digest(status)),
            "review, project, delivery or verdict changed")
    last = review["rounds"][-1]
    require(review["rounds"][:-1] == package["history"] and review["status"] == last["status"]
            and last["delivery_id"] == package["delivery_id"]
            and last["files"] == package["files"] and last["run_id"] == package["run_id"]
            and last["round"] == review["current_round"] == package["round"]
            and last["questions"] == dict(QUESTIONS), "review is for a different round")
    authorized(p,report,recorded=last["status"] in ("complete","changes_requested"))
    return review,state,status,last


def begin(p):
    recover(p)
    directory, package, report = current(p)
    path = p/"REVIEW.json"
    if not path.exists() or read(path)["current_round"] < package["round"]:
        authorized(p,report)
        if package["history"]:
            require(read(path)["rounds"] == package["history"],"restore earlier review")
        else:
            require(not (p/"REVIEW_SEAL.json").exists(), "restore the missing review")
        last = {k:v for k,v in package.items() if k != "history"}
        last.update(questions=dict(QUESTIONS),status="prepared",answers=None)
        review = dict(status="prepared",current_round=last["round"],rounds=package["history"]+[last])
        save(p,directory,review,read(p/"project_state.json"),read(p/"MUSIC_STATUS.json"))
    review,state,status,last = snapshot(p,directory,package,report)
    if last["status"] in ("complete","changes_requested"):
        print("Run check for closure." if last["status"] == "complete" else "Apply the recorded changes.")
        return
    for platform in package["files"]:
        entry = next(e for e in report["exports"] if e["platform"] == platform)
        print(directory/(platform+".mp4"),entry["timeline"]["container_duration_s"],"seconds")
    print("Track",package["track"],"source",package["source"],"from",package["music_start_s"],"s. Peak",package["peak_s"],
          "s. Mean beat distance before/after",package["timing"])
    print("Permissions documented", directory/"MUSIC_LICENSE.md")
    print("Review pending. Include these four questions after the files in the same message and wait.")
    for key,q in QUESTIONS:
        print(q)
    print("Internal round",package["round"],"delivery_id",package["delivery_id"],last["status"])


def summary(last):
    return dict(status=last["status"],rounds_recorded=last["round"],last_round=last["round"],
                last_recorded_at=last["recorded_at"],delivery_id=last["delivery_id"])


def verdict(last):
    return dict(round=last["round"],recorded_at=last["recorded_at"],delivery_id=last["delivery_id"],
                **{k+"_"+field:v for k,entry in last["answers"].items() for field,v in entry.items()})


def advance(p,a):
    directory,package,report = current(p)
    review,state,status,last = snapshot(p,directory,package,report)
    if a.command == "check":
        require(last["status"] == "complete" and state["production_status"] == "complete"
                and state["review"] == summary(last) and status["verdict"] == verdict(last)
                and words(last["owner_turn"]) and words(last["presented_at"])
                and all(e["happy"] is True for e in validate_answers(last["answers"]).values()),
                "incomplete review. Resolve every area for this delivery")
        acceptance(last["owner_turn"],last["answers"])
        print("PASS closure. Recorded acceptance of all four areas for this verified delivery.")
        return
    if a.command == "presented":
        require(last["status"] == "prepared" and a.delivery_id == last["delivery_id"],
                "confirm presentation of this round only")
        review["status"] = last["status"] = "awaiting_answers"
        last["presented_at"] = now()
        save(p,directory,review,state,status)
        print("Awaiting owner feedback")
        return
    require(last["status"] == "awaiting_answers" and a.answers, "present this round and wait for a reply")
    raw = read(a.answers)
    require(raw["delivery_id"] == last["delivery_id"] and type(raw["round"]) is int
            and raw["round"] == last["round"] and words(raw["owner_turn"]), "missing reply or stale round")
    answers = validate_answers(raw["answers"])
    complete = all(e["happy"] for e in answers.values())
    review["status"] = last["status"] = "complete" if complete else "changes_requested"
    acceptance(raw["owner_turn"],answers)
    last.update(answers=answers,owner_turn=raw["owner_turn"],recorded_at=now())
    if state.get('mode')=='desktop' and complete and raw.get('options',{}).get('platform'):
        from dashboard import apply
        apply(state,{'platform':raw['options']['platform']})
        last['platform']=state['platform']
    if state.get('mode')=='desktop' and not complete:
        last['changes_sha256']=raw['changes_sha256']
        last['options']=raw['options']
        require(last['changes_sha256']==sha(p/'rounds'/str(last['round'])/'changes.json'),'revision record missing')
    status["verdict"] = verdict(last)
    state["review"] = summary(last)
    state["production_status"] = "complete" if complete else "in_review"
    for group, keys in (("music_preferences",["music","music_clipping_placement"]),
                        ("caption_preferences",["captions"])):
        state[group].setdefault("review_history",[]).append(
            dict(delivery_id=last["delivery_id"],owner_turn=last["owner_turn"],**{k:answers[k] for k in keys}))
    save(p,directory,review,state,status)
    print("Four approvals recorded. Run check." if complete else
          "Changes requested. Offer to revise independently or follow specific directions. Re-deliver and review.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["begin","presented","record","check"])
    parser.add_argument("--project-dir",required=True,type=Path)
    parser.add_argument("--answers")
    parser.add_argument("--delivery-id")
    a = parser.parse_args()
    p = a.project_dir.resolve()
    try:
        with (p/".handoff.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if a.command == "begin":
                begin(p)
            else:
                advance(p,a)
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,ArithmeticError) as exc:
        parser.exit(1,f"Review blocked: {exc}\n")


if __name__ == "__main__":
    main()
