#!/usr/bin/env python3
"""Render private --candidates into work/candidates. After inspection, use
MASTER --deliver to verify and publish the entire pair in a new round directory.
No individual platform is a delivery operation. See SCRIPT_REFERENCE.md.
"""
import production as prod
import review
import uuid
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def fit(width, height):
    # dar includes the source sample aspect ratio. Round to chroma-safe
    # dimensions before padding onto the square-pixel platform canvas.
    return (f"scale=w='max(2,2*round(min({width},{height}*dar)/2))':"
            f"h='max(2,2*round(min({height},{width}/dar)/2))':flags=lanczos,"
            f"setsar=1,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black")



PRESETS = {
    "youtube-4k": {
        "label": "YouTube 4K",
        "vf": fit(3840, 2160),
        "crf": "18",
        "preset": "slow",
        "profile": None,
        "level": None,
        "audio_br": "192k",
        "audio_sr": "48000",
        "max_duration": None,
        "suffix": "_youtube_4k",
    },
    "youtube-1080": {
        "label": "YouTube 1080p",
        "vf": fit(1920, 1080),
        "crf": "20",
        "preset": "slow",
        "profile": None,
        "level": None,
        "audio_br": "192k",
        "audio_sr": "48000",
        "max_duration": None,
        "suffix": "_youtube_1080p",
    },
    "linkedin": {
        "label": "LinkedIn 1080p",
        "vf": fit(1920, 1080),
        "crf": "22",
        "preset": "medium",
        "profile": "main",
        "level": "4.0",
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 600,
        "suffix": "_linkedin",
    },
    "linkedin-square": {
        "label": "LinkedIn Square",
        "vf": fit(1080, 1080),
        "crf": "22",
        "preset": "medium",
        "profile": "main",
        "level": "4.0",
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 600,
        "suffix": "_linkedin_sq",
    },
    "tiktok": {
        "label": "TikTok Vertical",
        "vf": fit(1080, 1920),
        "crf": "22",
        "preset": "medium",
        "profile": None,
        "level": None,
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 600,
        "suffix": "_tiktok",
    },
    "tiktok-letterbox": {
        "label": "TikTok Letterboxed",
        "vf": fit(1080, 1920),
        "crf": "22",
        "preset": "medium",
        "profile": None,
        "level": None,
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 600,
        "suffix": "_tiktok_lb",
    },
    "instagram-reels": {
        "label": "Instagram Reels",
        "vf": fit(1080, 1920),
        "crf": "22",
        "preset": "medium",
        "profile": None,
        "level": None,
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 180,
        "suffix": "_ig_reels",
    },
    "instagram-feed": {
        "label": "Instagram Feed Square",
        "vf": fit(1080, 1080),
        "crf": "22",
        "preset": "medium",
        "profile": None,
        "level": None,
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 60,
        "suffix": "_ig_feed",
    },
    "twitter": {
        "label": "Twitter / X",
        "vf": fit(1920, 1080),
        "crf": "23",
        "preset": "medium",
        "profile": "baseline",
        "level": "4.2",
        "audio_br": "128k",
        "audio_sr": "44100",
        "max_duration": 140,
        "suffix": "_twitter",
    },
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def publish(video, receipt, target):
    # Cooperating writers serialize the pair. Readers always verify both hashes.
    # Restore a previous video if publishing the new receipt fails.
    directory = os.open(target.parent, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        backup = video.parent / "prior-video"
        if target.exists():
            try:
                os.link(target, backup)
            except OSError:
                shutil.copy2(target, backup)
        os.replace(video, target)
        try:
            os.replace(receipt, Path(str(target) + ".source.json"))
        except OSError:
            if backup.exists():
                os.replace(backup, target)
            else:
                target.unlink()
            raise
    finally:
        os.close(directory)


def find_project_dir(*starts):
    """Walk upward from each start (file or directory) for MUSIC_STATUS.json."""
    for start in starts:
        here = Path(start).resolve()
        if here.is_file():
            here = here.parent
        for candidate in (here, *here.parents):
            if (candidate / "MUSIC_STATUS.json").is_file():
                return candidate
    return None


def load_json(path, title):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read {title} ({path}): {error}")
    if not isinstance(data, dict):
        raise ValueError(f"{title} must be a JSON object: {path}")
    return data


def music_status(project):
    status_path = project / "MUSIC_STATUS.json"
    if not status_path.is_file():
        raise ValueError(
            f"delivery gate: stage 7 state missing — {status_path} does not "
            "exist; resume from stage 7 (music selection) and rebuild the "
            "music state before exporting")
    return load_json(status_path, "music status")


def check_delivery_duration(path, project):
    """Measure the file about to be delivered against the recorded target.

    The stage-14 gate measured the candidates it was handed; delivery
    re-measures the exact bytes it places, so a stale, hand-edited or
    mismatched verification record cannot deliver an off-length reel.
    Tolerance is the skill's convention (SKILL.md stages 4 and 14, and
    verify_music.py): the smaller of 5 seconds and 5% of the target.
    """
    state_path = project / "project_state.json"
    if not state_path.is_file():
        raise ValueError(
            f"delivery gate: stage 1 state missing — {state_path} does not "
            "exist; resume from stage 1 (project state and intake) before "
            "delivering")
    state = prod.project(project)
    target = state.get("target_duration_s")
    if type(target) not in (int, float) or not math.isfinite(target) or target <= 0:
        raise ValueError(
            "delivery gate: project_state.json has no valid "
            "target_duration_s — the reel length is not on record; resume "
            "from stage 1 (intake) and record it before delivering")
    target = float(target)
    tolerance = min(5.0, 0.05 * target)
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(path)], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"delivery gate: cannot probe the export {path}: "
                         f"{result.stderr.strip()[-400:]}")
    info = json.loads(result.stdout)
    streams = info.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    if len(videos) != 1 or len(audios) != 1:
        raise ValueError(
            "delivery gate: the export must carry exactly one video and "
            "one audio stream to be measured against the target length")
    durations, starts, ends = {}, {}, {}
    for name, stream in (("video", videos[0]), ("audio", audios[0])):
        try:
            duration = float(stream["duration"])
            start = float(stream["start_time"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"delivery gate: the export's {name} stream "
                             "has no usable timing to measure")
        if not (math.isfinite(duration) and duration > 0 and math.isfinite(start)):
            raise ValueError(f"delivery gate: the export's {name} stream "
                             "has invalid timing")
        durations[name], starts[name], ends[name] = duration, start, start + duration
    try:
        playback = float(info["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("delivery gate: the export has no usable container duration")
    if not math.isfinite(playback) or playback <= 0:
        raise ValueError("delivery gate: the export has an invalid container duration")
    span = max(ends.values()) - min(starts.values())
    measured = {**durations, "stream span": span, "container": playback}
    off = [f"{name} {value:.3f}s" for name, value in measured.items()
           if abs(value - target) > tolerance]
    aligned = (abs(starts["video"] - starts["audio"]) <= 0.10
               and abs(ends["video"] - ends["audio"]) <= 0.15
               and abs(playback - span) <= 0.15)
    if off or not aligned:
        detail = "; ".join(off) if off else "streams not aligned"
        raise ValueError(
            f"delivery gate: the finished reel does not fit the recorded "
            f"target length — target {target:g}s ± {tolerance:g}s "
            f"(the smaller of 5s and 5%); measured {detail}. The export "
            "is not delivered; return to the stage whose output is "
            "off-length and re-run the gate on the repaired files")
    return target, tolerance


def require_project(input_path, output_dir, project_dir):
    if project_dir:
        project = Path(project_dir).resolve()
        if not (project / "MUSIC_STATUS.json").is_file():
            raise ValueError(f"delivery gate: no MUSIC_STATUS.json in --project-dir {project}")
        return project
    project = find_project_dir(input_path, output_dir, Path.cwd())
    if project is None:
        raise ValueError(
            "delivery gate: stage 7 state missing — no Sizlecut project "
            "(MUSIC_STATUS.json) found above the input video; resume from "
            "stage 7 (music selection) to rebuild the production state, "
            "then re-enter at this stage; or pass --project-dir")
    return project


def deliver(project, source):
    """Only a successful verifier invocation in THIS call can release files."""
    inspection = prod.read(project/"INSPECTION.json")
    files = prod.candidate_files(project,inspection["files"].values())
    prod.require(files == inspection["files"], "incorrect inspection platform")
    prod.unchanged(inspection["hashes"])
    plan, status, master = prod.mixed(project, source)
    history = review.prior(project)
    command = [sys.executable,"-B",str(Path(__file__).with_name("verify_music.py")),"--finalize",
               "--project-dir",str(project),"--master",str(source),"--dialogue-only",master["premix"]]
    for platform,path in files.items():
        prod.require(platform in PRESETS,"unknown preset")
        command.extend(["--export",path])
    result = subprocess.run(command,capture_output=True,text=True)
    if result.returncode:
        raise ValueError("Fresh verification failed. Repair before delivery. " + result.stdout[-1600:] + result.stderr[-300:])
    report_path = project/"MUSIC_VERIFICATION.json"
    verified_hash = sha256(report_path)
    prod.require("REPORT "+verified_hash in result.stdout.splitlines(), "verification report changed")
    report = prod.read(report_path)
    review.authorized(project,report)
    if prod.project(project).get("mode")=="desktop":
        prod.require(set(files)==prod.STANDARD,"desktop requires exactly the standard pair")
    prod.require(report["master_sha256"] == sha256(source), "master mismatch")
    exports = project/"exports"
    exports.mkdir(exist_ok=True)
    prod.require(not exports.is_symlink(), "use project exports directory")
    number = len(history)+1
    target = exports/f"round-{number:04d}"
    prod.require(not target.exists(),"resume review of the existing delivery")
    finished = prod.read(master["premix"]+".finish.json")
    package = dict(master_sha256=report["master_sha256"],run_id=report["run_id"], round=number, delivery_id=uuid.uuid4().hex,
                   report_sha256=verified_hash, history=history, files={}, prepared_at=review.now(),
                   track_sha256=report["track_sha256"],music_start_s=plan["music_start_s"],
                   peak_s=plan["track_peak_at_reel_s"], captions=[finished["srt_sha256"],finished["style"]],
                   track=status["track"]["title"],source=status["track"]["source"],method=status["selection"]["method"],
                   timing=[plan["baseline_cold_start"]["mean_cut_to_beat_s"],plan["planned"]["mean_cut_to_beat_s"]])
    with tempfile.TemporaryDirectory(prefix=".pair-",dir=project/"work") as tmp:
        stage = Path(tmp)/"release"
        stage.mkdir()
        license_path = prod.licenses(project)[0]
        shutil.copyfile(license_path,stage/"MUSIC_LICENSE.md")
        package["license_sha256"] = sha256(stage/"MUSIC_LICENSE.md")
        prod.require(package["license_sha256"] == report["files"][str(license_path.resolve())],
                     "rights record changed")
        for entry in report["exports"]:
            platform = entry["platform"]
            candidate = Path(files[platform])
            prod.require(str(candidate) == entry["file"],"candidate path changed")
            video = stage/(platform+".mp4")
            shutil.copyfile(candidate,video)
            prod.require(sha256(video) == entry["sha256"], "changed candidate bytes")
            check_delivery_duration(video,project)
            receipt = dict(platform=platform,candidate=False,master_sha256=report["master_sha256"],
                           export_sha256=entry["sha256"],delivery_id=package["delivery_id"])
            prod.write(str(video)+".source.json",receipt)
            package["files"][platform] = entry["sha256"]
        review.revision(package)
        prod.write(stage/"DELIVERY.json",package)
        review.validate_files(stage,package)
        review.authorized(project,report)
        prod.require(sha256(report_path) == verified_hash and review.prior(project) == history,
                     "state changed during handoff")
        os.rename(stage,target)
    review.begin(project)


def export(input_path, platform, output_dir, candidates=False, project_dir=None):
    if platform not in PRESETS:
        raise ValueError(f"Unknown platform {platform!r}. Available: {', '.join(PRESETS)}")
    source = Path(input_path).resolve(strict=True)
    preset = PRESETS[platform]
    target = Path(output_dir).resolve() / f"{source.stem}{preset['suffix']}.mp4"
    project = require_project(source, output_dir, project_dir)
    if not candidates:
        raise ValueError("individual delivery disabled. Use MASTER --deliver after inspection")
    prod.require(target.parent == project/"work/candidates" and not (project/"work").is_symlink(),
                 "candidate destination must be project/work/candidates")
    plan,status,master = prod.mixed(project,source)
    al = prod.read(project/"MUSIC_ALIGNMENT.json")
    prod.require(al["pass"] is True and al["master_sha256"] == master["sha256"]
              and al["plan_sha256"] == master["plan_sha256"], "repeat alignment before export")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sizlecut-export-", dir=target.parent) as tmp:
        video, receipt = Path(tmp) / "video.mp4", Path(tmp) / "receipt.json"
        initial = source.stat()
        source_hash = sha256(source)
        cmd = ["ffmpeg", "-v", "error", "-xerror", "-y", "-i", str(source),
               "-map", "0:v:0", "-map", "0:a:0", "-vf", preset["vf"], "-c:v", "libx264",
               "-preset", preset["preset"], "-crf", preset["crf"], "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", preset["audio_br"], "-ar", preset["audio_sr"]]
        if platform in prod.STANDARD:
            cmd=cmd[:-6]+["-c:a","copy"]
        if prod.read(project/"project_state.json").get("mode")=="desktop":
            credit=next(x for x in prod.licenses(project)[0].read_text(encoding="utf8").splitlines() if x.startswith("Attribution: "))
            cmd+=["-map_metadata","-1","-metadata","comment="+credit+" | "+prod.read(project/"transfer.json")["recording"]["page"]]
        if preset["profile"]:
            cmd += ["-profile:v", preset["profile"]]
        if preset["level"]:
            cmd += ["-level:v", preset["level"]]
        print(f"Exporting for {preset['label']}...")
        if preset["max_duration"]:
            print(f"  Preset duration guidance: {preset['max_duration']}s. Rendering the full master.")
        result = subprocess.run(cmd + ["-movflags", "+faststart", str(video)], capture_output=True, text=True)
        if result.returncode:
            raise ValueError(f"FFmpeg failed: {result.stderr[-1000:]}")
        if not video.is_file() or not video.stat().st_size:
            raise ValueError("FFmpeg produced an empty export")
        if sha256(source) != source_hash:
            raise ValueError("Master changed during export")
        current = source.stat()
        if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns, current.st_ctime_ns) != (
            initial.st_dev, initial.st_ino, initial.st_size, initial.st_mtime_ns, initial.st_ctime_ns
        ):
            raise ValueError("Master changed during export")
        receipt.write_text(json.dumps({"master_sha256": source_hash, "export_sha256": sha256(video),
                                       "platform": platform, "candidate": True}, indent=2) + "\n", encoding="utf-8")
        publish(video, receipt, target)
    print("Private candidate rendered. Inspection and pair verification pending.")
    return str(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",nargs="?")
    parser.add_argument("platform",nargs="?",choices=list(PRESETS))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list",action="store_true")
    mode.add_argument("--candidates",action="store_true")
    mode.add_argument("--deliver",action="store_true")
    parser.add_argument("--output-dir",help="only project/work/candidates")
    parser.add_argument("--project-dir")
    a = parser.parse_args()
    if a.list:
        for key,item in PRESETS.items():
            print(key,item["label"])
        return
    if not a.video or (a.deliver and (a.platform or a.output_dir)) or (a.candidates and not a.platform):
        parser.error("use MASTER PRESET --candidates or MASTER --deliver")
    try:
        source = Path(a.video).resolve(strict=True)
        p = require_project(source,a.output_dir or source,a.project_dir)
        with (p/".handoff.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if a.candidates:
                export(source,a.platform,a.output_dir or p/"work/candidates",True,p)
            else:
                deliver(p,source)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ArithmeticError,
            subprocess.SubprocessError) as error:
        parser.exit(1,f"Blocked. Check mix, inspection and review state: {error}\n")


if __name__ == "__main__":
    main()
