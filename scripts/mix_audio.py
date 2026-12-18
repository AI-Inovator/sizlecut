#!/usr/bin/env python3
"""Mix the verified selection under a finished captioned premix in project/work.
The plan supplies the offset. Ducking, audible coverage and alignment are required.
On success writes MUSIC_ALIGNMENT.json and transitions to MIXED_UNVERIFIED.
"""
import production as prod
import analyze_music as analysis
import verify_music as gate
import subprocess
import json
import sys
import os
import argparse
import math
from pathlib import Path
import tempfile


SAMPLE_RATE = 48000

# States in which a mix (or a corrective re-mix) may run. Stage 7 ends at
# SELECTED; a mix that passed alignment verification sits at
# MIXED_UNVERIFIED until the stage-14 gate promotes it to VERIFIED.
MIXABLE_STATES = ("SELECTED", "MIXED_UNVERIFIED")


def find_project_dir(start):
    """Walk upward from a file or directory looking for MUSIC_STATUS.json."""
    here = Path(start).resolve()
    if here.is_file():
        here = here.parent
    for candidate in (here, *here.parents):
        if (candidate / "MUSIC_STATUS.json").is_file():
            return candidate
    return None


def probe_input(path):
    """Return the source duration and demuxer name."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_format", path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    return float(data["format"]["duration"]), data["format"]["format_name"]


def build_volume_expression(intro_vol, intro_dur, fade_dur, bg_vol, bg_end, outro_fade):
    """Build FFmpeg volume expression for music envelope."""
    # A short reel can reach its final fade before the intro ramp has finished.
    # Apply the two gains independently and allow either ramp to have zero length.
    if fade_dur > 0:
        body = (f"{intro_vol}+({bg_vol}-{intro_vol})*"
                f"clip((t-{intro_dur})/{fade_dur},0,1)")
    else:
        body = f"if(lt(t,{intro_dur}),{intro_vol},{bg_vol})"
    if outro_fade > 0:
        end = f"clip(({bg_end + outro_fade}-t)/{outro_fade},0,1)"
    else:
        end = f"lt(t,{bg_end})"
    return f"({body})*({end})".replace(",", "\\,")


def run_ffmpeg(args):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", *map(str, args)],
        capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"FFmpeg exited {result.returncode}: {result.stderr[-800:].strip()}")


def ride_music(pcm,video,plan,start,count,boost,bed_volume):
    """Smooth dialogue-aware gain before sidechain compression. Preserve stereo and timing."""
    import numpy as np
    voice=analysis.waveform(video)
    rate=analysis.MATCH_RATE
    lo,hi=plan['intro_s'],plan['reel_duration_s']-plan['outro_s']
    n=math.ceil((hi-lo)/.5)
    samples=np.memmap(pcm,dtype='<f4',mode='r+').reshape(-1,2)[start:start+count]
    prod.require(len(samples)==count and n>0,'automatic mix requires a full decoded music section')
    edges=np.linspace(lo,hi,n+1)
    gains=[]
    def rms(a):return float(np.sqrt(np.mean(a*a)))
    for a,b in zip(edges,edges[1:]):
        speech=rms(voice[round(a*rate):round(b*rate)])*boost*.5
        raw=rms(samples[round(a*SAMPLE_RATE):round(b*SAMPLE_RATE)].mean(axis=1))
        # Aim 12 dB under dialogue, retaining a quiet bed during pauses.
        target=min(.072,max(.024,speech*.28))
        gains.append(min(3.2,max(.025,2*target/(max(raw,.0001)*bed_volume))))
    # Bounded attack/release. Straddle each transition on the louder side to
    # keep short hesitations intelligible and avoid sample discontinuities.
    pos=[0.];level=[1.]
    for t,prev,new in zip(edges,[1.]+gains,gains+[1.]):
        t0=t-(.12 if new<prev else 0)
        pos.extend([t0,t0+.12]);level.extend([prev,new])
    for i in range(0,len(samples),SAMPLE_RATE):
        region=samples[i:i+SAMPLE_RATE]
        region*=np.interp((i+np.arange(len(region)))/SAMPLE_RATE,pos,level)[:,None]
    samples.flush()


def mix_audio(video_path, music_path, output_path,
              intro_vol=0.7, intro_dur=None, fade_dur=0.4,
              bg_vol=0.38, bg_end=None, outro_fade=1,
              speech_boost=1.8, music_start=None,
              duck_threshold=0.04, duck_ratio=3.0, ducking=True,
              project_dir=None):
    """Mix a planned, sample-accurate music bed on the finished reel's timeline."""
    output = Path(output_path)
    try:
        for path in (video_path, music_path):
            if not Path(path).is_file():
                raise ValueError(f"input file not found: {path}")
            if output.exists() and output.samefile(path):
                raise ValueError("the output would overwrite an input")
        resolved_project = (Path(project_dir) if project_dir
                            else find_project_dir(video_path))
        prod.require(resolved_project, "resume stage 7 or pass --project-dir")
        p = resolved_project.resolve()
        output = prod.private(p,output)
        prod.require(output.suffix.lower() == ".mp4", "use a private MP4 master")
        plan,status = prod.planned(p,video_path,music_path,MIXABLE_STATES)
        stamps = prod.fingerprints([p/"MUSIC_PLAN.json",p/"MUSIC_STATUS.json",p/"project_state.json"])
        prod.require(str(output) not in plan["binding"]["inputs"], "master would overwrite evidence")
        prod.require(music_start is None or music_start == plan["music_start_s"], "use planned offset")
        music_start = plan["music_start_s"]
        if intro_dur is None:
            intro_dur = plan["intro_s"]
        prod.require(ducking and 1 < duck_ratio <= 20 and 0 < duck_threshold < 1
                     and min(intro_vol,bg_vol,speech_boost) > 0, "require live ducking and positive levels")
        settings = (intro_vol, intro_dur, fade_dur, bg_vol, outro_fade,
                    speech_boost, music_start, duck_threshold, duck_ratio)
        if bg_end is not None:
            settings += (bg_end,)
        if any(not math.isfinite(x) or x < 0 for x in settings):
            raise ValueError("mix settings must be finite and nonnegative")
        seconds, container = probe_input(video_path)
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("could not measure the finished reel duration")
        samples = round(seconds * SAMPLE_RATE)
        if bg_end is None:
            outro_fade = min(outro_fade, seconds)
            bg_end = seconds - outro_fade
        prod.require(bg_end + outro_fade >= seconds - .001, "early bed cutoff")
        end_sample = min(samples, round((bg_end + outro_fade) * SAMPLE_RATE))
        start_sample = round(music_start * SAMPLE_RATE)
        expression = build_volume_expression(intro_vol, intro_dur, fade_dur,
                                             bg_vol, bg_end, outro_fade)
        # Decode once before looping. Reopening a compressed stream can replay
        # encoder delay on each wrap. Raw stereo PCM has no codec priming or
        # container timestamps. A disk spool bounds RAM even for long tracks.
        with tempfile.TemporaryDirectory(prefix=".sizlecut-mix-", dir=output.parent) as tmp:
            pcm = Path(tmp) / "music.f32le"
            # Bound decoding to the portion needed for this mix.
            needed = max(1, start_sample + end_sample)
            run_ffmpeg(["-i", music_path, "-map", "0:a:0", "-af",
                        f"aresample={SAMPLE_RATE},atrim=end_sample={needed}",
                        "-ac", "2", "-ar", SAMPLE_RATE, "-f", "f32le", pcm])
            available = pcm.stat().st_size // 8  # two float32 channels
            if available == 0:
                raise ValueError("music stream contains no decoded samples")
            if prod.read(p/'project_state.json').get('mode')=='desktop':
                if needed>available:
                    import numpy as np
                    prod.require(plan['section']['loops'] or needed-available<2400,'unplanned loop')
                    # Repeat on the decoded clock, with separate gain automation for each
                    # occurrence. A short taper eliminates sample discontinuities.
                    with pcm.open('rb') as src,pcm.open('ab') as dst:
                        left=needed-available
                        while left:
                            src.seek(0)
                            block=min(left,available)
                            remaining=block*8
                            while remaining:
                                data=src.read(min(1<<20,remaining))
                                prod.require(data,'short PCM read')
                                dst.write(data)
                                remaining-=len(data)
                            left-=block
                    out=np.memmap(pcm,dtype='<f4',mode='r+').reshape(-1,2)
                    for j in range(available,needed,available):
                        n=min(480,available//2,needed-j)
                        out[j-n:j]*=np.linspace(1,0,n)[:,None]
                        out[j:j+n]*=np.linspace(0,1,n)[:,None]
                    out.flush()
                    available=needed
                ride_music(pcm,video_path,plan,start_sample,end_sample,speech_boost,bg_vol)
            start_sample %= available
            speech = (f"[0:a:0]aresample={SAMPLE_RATE}:async=1:first_pts=0,"
                      f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                      f"apad=whole_len={samples},atrim=end_sample={samples},"
                      f"volume={speech_boost}")
            music = (f"[1:a:0]atrim=start_sample={start_sample}:end_sample={start_sample + end_sample},"
                     f"asetpts=N/SR/TB,afade=t=in:d=0.05,"
                     f"volume={expression}:eval=frame,apad=whole_len={samples},"
                     f"atrim=end_sample={samples}[bed]")
            speech += ",asplit=2[speech][key]"
            music += (f";[bed][key]sidechaincompress=threshold={duck_threshold}:"
                      f"ratio={duck_ratio}:attack=20:release=350:makeup=1[music]")
            bed = "[music]"
            # Keep the historical 1/2 amix gain, including during padded pauses.
            # Oversampled, latency-compensated limiting preserves the planned
            # alignment while leaving headroom for the final AAC transcode.
            mixed = (f"[speech]{bed}amix=inputs=2:duration=first:normalize=1,"
                     f"aresample=192000,alimiter=limit=0.86:level=0:latency=1,"
                     f"aresample={SAMPLE_RATE},atrim=end_sample={samples}[aout]")
            staged = Path(tmp) / ("render" + output.suffix)
            print(f"Mixing {seconds:.3f}s of {Path(video_path).name} with "
                  f"{Path(music_path).name} from {music_start:.3f}s.")
            # Matroska can omit DTS on reordered frames. Encode those frames
            # on their presentation clock before writing an MP4 master.
            video_codec = (["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p"]
                           if "matroska" in container.split(",") else ["-c:v", "copy"])
            run_ffmpeg(["-i", video_path, "-stream_loop", "-1", "-f", "f32le",
                        "-ar", SAMPLE_RATE, "-ac", "2", "-i", pcm,
                        "-filter_complex", ";".join((speech, music, mixed)),
                        "-map", "0:v:0", "-map", "[aout]", *video_codec,
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", staged])
            if staged.stat().st_size == 0:
                raise ValueError("FFmpeg did not produce a master")
            alignment = analysis.verify_alignment(staged,plan,music_path)
            prod.require(alignment["pass"], "alignment failed. Check both cards and re-plan")
            ref = analysis.waveform(music_path,start=music_start,duration=plan["reel_duration_s"])
            bed = gate.bed_evidence(analysis.waveform(staged),analysis.waveform(video_path),
                                    ref,plan,analysis.MAX_TIMING_ERROR,
                                    prod.read(p/"project_state.json").get("mode")=="desktop")
            if not bed["pass"]:
                prod.write(output.parent/"mix-diagnostic.json",bed)
            prod.require(bed["pass"], "check music level, speech, peak and coverage. "
                         f"Missing {bed['missing_fraction']:.1%}, longest gap {bed['longest_missing_s']}s")
            prod.unchanged(stamps)
            prod.unchanged(plan["binding"]["inputs"])
            plan_hash = prod.sha(p/"MUSIC_PLAN.json")
            alignment.update(export=str(output),plan_sha256=plan_hash)
            status.update(state="MIXED_UNVERIFIED", mixed_master=dict(file=str(output),
                          sha256=prod.sha(staged),plan_sha256=plan_hash,
                          premix=str(Path(video_path).resolve())))
            prod.write(p/"MUSIC_ALIGNMENT.json",alignment)
            prod.write(p/"MUSIC_STATUS.json",status)
            os.replace(staged, output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError,
            subprocess.SubprocessError) as error:
        print(f"[ERROR] Check stages 1, 7, 11 and 12 before mixing: {error}", file=sys.stderr)
        return False
    print(f"[done] {output.name} ({output.stat().st_size / (1024 * 1024):.1f} MB)")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="Path to video file")
    parser.add_argument("music", help="Path to music file (WAV, MP3, etc.)")
    parser.add_argument("output", help="Output video path")
    parser.add_argument("--intro-volume", type=float, default=0.7)
    parser.add_argument("--intro-duration", type=float, default=None)
    parser.add_argument("--fade-duration", type=float, default=0.4)
    parser.add_argument("--bg-volume", type=float, default=0.38)
    parser.add_argument("--bg-end", type=float, default=None)
    parser.add_argument("--outro-fade", type=float, default=1)
    parser.add_argument("--speech-boost", type=float, default=1.8)
    parser.add_argument("--music-start", type=float, default=None,
                        help="Start this far into the music track "
                             "(from the analyze_music.py timing plan)")
    parser.add_argument("--duck-threshold", type=float, default=0.04,
                        help="Sidechain ducking threshold (default: 0.04)")
    parser.add_argument("--duck-ratio", type=float, default=3.0,
                        help="Sidechain ducking ratio (default: 3)")
    parser.add_argument("--no-ducking", action="store_true",
                        help="Unsupported in production. Always refuses.")
    parser.add_argument("--project-dir", default=None,
                        help="Sizlecut project directory holding MUSIC_STATUS.json, "
                             "MUSIC_LICENSE.md and MUSIC_PLAN.json (default: "
                             "discovered upward from the video file)")
    args = parser.parse_args()

    ok = mix_audio(
        args.video, args.music, args.output,
        intro_vol=args.intro_volume,
        intro_dur=args.intro_duration,
        fade_dur=args.fade_duration,
        bg_vol=args.bg_volume,
        bg_end=args.bg_end,
        outro_fade=args.outro_fade,
        speech_boost=args.speech_boost,
        music_start=args.music_start,
        duck_threshold=args.duck_threshold,
        duck_ratio=args.duck_ratio,
        ducking=not args.no_ducking,
        project_dir=args.project_dir
    )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
