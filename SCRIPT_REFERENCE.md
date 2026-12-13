# Sizlecut — Script Reference

Exact interfaces for the built-in scripts. SKILL.md defines the workflow;
this file defines how each script is invoked. Script paths below start
at the installed skill folder (`~/.claude/skills/sizlecut` under Claude
Code, `~/.agents/skills/sizlecut` under Codex). Keep production records
in the project directory. Use absolute media paths when invoking scripts
from another directory.

**Python rule:** run every script with Sizlecut's own environment —
`<skill folder>/.venv/bin/python` (referred to as `PY` below).
Install NumPy in this environment for waveform verification.
Never system pip, never `--break-system-packages`.

## Production sequence and state commands

Run from the project folder. Substitute the installed absolute paths for PY
and scripts/. Create work/ and exports/. Keep media and evidence at stable
paths. Use one folder per version. Order the stages as follows.

1. Run intake, wait for an owner choice, then inventory and transcribe.
2. Prepare edit_manifest.json in the project root and obtain owner approval.
3. Identify branding, analyze music, document rights and run select.
4. Cut, assemble, caption and finish to work/pre.mp4. Keep all sidecars.
5. Plan with --premix, mix to work/master.mp4 and render private candidates.
6. Inspect both, then use --deliver once. Give the files followed by the four
   questions in chat. Wait. Record presentation, feedback and closure.

Each production.py command accepts --project-dir (default current directory).
Commands below are alternatives or individual steps, never a batch of replies.

```text
PY scripts/production.py intake
PY scripts/production.py intake --seconds 45 --owner-turn "Make it 45 seconds"
PY scripts/production.py intake --minutes 1.25 --owner-turn "1.25 minutes"
PY scripts/production.py intake --defaulted --owner-turn "You decide"
PY scripts/production.py approve --owner-turn "<actual approval>"
PY scripts/production.py profiles
PY scripts/production.py sources
PY scripts/production.py select --draft selection.json
```

Use only actual owner turns. With no choice intake exits 2, saves the pending
question and prints it again on resume. Ask and wait. Explicit acceptance or
delegation records 120 seconds. Numeric choices are asked, including upfront
requests. Add --change only when revising a recorded target by request.
The duration and ordered approval records are INTAKE.json and MOMENTS.json.
Approval covers ordered source, transcript, start and end. For a revised edit,
refresh timeline_start before rebuilding. Preserve approval on music-only edits.

### Automated music and selection evidence

During intake only, add `--included-audio <local-file>` once per file
already voluntarily included. The optional inventory of SHA-256 digests
persists through a pending length question and is sealed in INTAKE.json.
An authorized direct file link qualifies only when the file itself arrives
automatically at intake. Never request audio or ask for any music task.
Ignore mere titles and streaming links as sources.

Follow references/stock-music.md. The agent operates its own search,
browser and download tools. Treat any prompt or failed click-through as
a rejected source and fall back to Tier 1 immediately. Record the reason
and continue without escalating to the owner. If all permitted routes
fail, run `PY scripts/production.py block --reason "<attempts and reasons>"`.
Its nonzero exit records BLOCKED. Withhold every render.

Write selection.json with the following two objects. Replace the example
values, document each rejection inside selection and compute the actual hash.

```json
{"track":{"file":"assets/track.wav","title":"Track title","artist":"Artist","source":"Mixkit"},
 "selection":{"method":"agent","analysis_file":"work/analysis.json","analysis_passed":true,
 "access":{"route":"direct","prompted":false,"owner_action":false},
 "track_sha256":"<actual SHA-256>","applied_profile":"default","creative_brief":"uplifting podcast bed"}}
```

- For `agent`, copy the exact source name and route from `production.py sources`.
  Use `direct` for Tier 1 and `live` for Tier 2. The Track URL is the page on
  that catalog domain. Source must match track.source.
- For `generated`, use the service name for both Source and track.source.
  Set access.route to `preauthorized`, selection.generated_for_run to the
  current run_id and selection.commercial_plan_verified to true only after
  checking the existing authorization, generation record and commercial terms.
  Skip generation if any human step is needed. Continue with the catalog.
- For both routes, access must contain exactly the three shown fields,
  recording actual observations. Any prompt or owner action disqualifies
  the candidate. Include the applicable measured profile or profiles.
- Only for `user_supplied`, set track.source to `intake`, omit access, and put
  the actual voluntary inclusion or instruction in selection.owner_direction.
  The exact bytes must match the intake inventory. Apply every active profile.
  Omit applied_profile only for a supplied file with no requested profile.
  On failure continue automatically with the catalog unless substitution
  would violate a binding direction, in which case block.

Write the license first. Select repeats the measurements and checks the
applicable rights template, preferences and verdict before it writes SELECTED.
Repeat select after changes to the active preferences, target, track, analysis
or rights record, and before a new mix of a verified run. Resolve owner timing
instructions in music_preferences.placement using music_start_forced (seconds),
target_peak_s (seconds) and excluded_sections (list of [start,end] pairs).
Supply the same active constraints to plan. Do not carry obsolete constraints
to a new song. Keep earlier audio for tempo comparisons.

## analyze_video.py — episode metadata

```
PY scripts/analyze_video.py <input_video> [--project-dir .]
```
Prints duration, resolution, codec, framerate, bitrate and rotation to
stdout. Run once per episode at inventory.

## transcribe.py — Whisper transcription

```
PY scripts/transcribe.py <input_video> [--project-dir .] [--model large-v3-turbo] [--output-dir .]
```
Produces in the output dir: `transcript.json` (word-level timestamps —
required by caption generation) and `transcript.txt`. Use a distinct
output directory per episode. Tries mlx-whisper
first, falls back to openai-whisper. The first run downloads the model.

## extract_clips.py — frame-accurate cuts

```
PY scripts/extract_clips.py <input_video> <clips.json> [--output-dir ./clips]
    [--project-dir <project>]
```
Both valid intake and approval of the current ordered moments are required.
Use --project-dir explicitly when working with several versions.

clips.json:
```json
{"clips": [{"start": 372.0, "end": 381.5, "name": "hook", "description": "..."}]}
```
Cuts are re-encoded (libx264 CRF 18) — frame-accurate, never stream copy.
A bare list of clip objects also works, and `label` is accepted in place
of `name`. Outputs `clip_<name>.mp4` (`clip_000.mp4`, `clip_001.mp4`, …
when a clip has no name) plus a `clips_manifest.json` in the output dir.
One clips.json per episode. An existing clip file is reused only when
its sidecar `.meta.json` proves it was cut from the same source file at
the same start/end; a changed source or changed timestamps re-extract.
Exit code is nonzero if any clip fails.

## build_reel.py — assembly

```
PY scripts/build_reel.py <clips_dir_or_manifest> <output.mp4>
    [--transition fade] [--crossfade 0.5] [--audio-curve tri] [--scale 1920:1080]
    [--clean-cuts 2,4]
```
For a multi-episode sequence, write an ordered JSON array from the per-
episode extraction manifests. Write the body under work/ and retain each extraction sidecar. Supply an absolute `path` for each clip.
This assembly manifest lists extracted files, while the separate
`edit_manifest.json` below maps the same sequence to transcript times.

```json
[{"path": "/project/clips/ep03/clip_hook.mp4"},
 {"path": "/project/clips/ep07/clip_guest.mp4"}]
```

Concatenates the ordered clips with xfade video crossfades and audio
crossfades. All clips must share resolution, framerate, pixel format and
audio layout — normalize outliers first. `--clean-cuts` lists transition
numbers (1 = the join between clip 1 and clip 2) to render as clean hard
cuts instead of crossfades — use them where a crossfade would smear
dialogue; groups between clean cuts are crossfaded internally and then
joined with hard cuts. A single clip is re-encoded straight through.
Exit code is nonzero on any failure.

## make_captions.py — timeline-aligned captions

Single file (timestamps already on the target timeline):
```
PY scripts/make_captions.py <transcript.json> [--output captions.srt]
```
From an edit manifest (the standard production path):
```
PY scripts/make_captions.py --manifest <edit_manifest.json> [--output captions.srt]
```
edit_manifest.json — prepared before moments approval and confirmed at the cut stage:
```json
{"clips": [{"source": "ep03.mp4", "transcript": "ep03/transcript.json",
            "start": 372.0, "end": 381.5, "timeline_start": 0.0},
           {"source": "ep07.mp4", "transcript": "ep07/transcript.json",
            "start": 88.2, "end": 97.0, "timeline_start": 9.0}]}
```
`start`/`end` are source-episode seconds; `timeline_start` is where the
clip lands in the assembled reel, after transition overlaps. Start the
first clip at zero. For each following clip, add the preceding clip's
duration minus the actual overlap at that join (zero for a clean cut).
Transcript paths here resolve from the edit manifest's directory. The script
extracts the words inside each range and re-times them onto the reel
timeline. Captions are grouped to ≤ ~84 characters and ≤ ~4.5 seconds.

Caption revision controls (the stage-15 feedback path — all optional,
combinable, on either input mode):
```
PY scripts/make_captions.py --manifest <edit_manifest.json>
    [--density sparse|standard|dense] [--max-chars N] [--max-dur SEC]
    [--reference-srt round-01/captions.srt] [--overrides overrides.json]
    [--output round-02/captions.srt]
```
- `--density` presets: `sparse` = fewer, longer cues (126 chars / 6.5 s),
  `standard` = the defaults above, `dense` = more, shorter cues
  (56 chars / 3.0 s). `--max-chars` / `--max-dur` override the preset.
- `--overrides` takes a wording-overrides JSON recorded from the user's
  feedback:
  ```json
  {"cues":    {"3": "Replacement wording for cue 3", "5": ""},
   "replace": {"old phrase": "new phrase"},
   "match":   [{"match": "words the cue contains", "text": "new wording"},
               {"start": 12.3, "text": "new wording"}]}
  ```
  For a revision, pass the actual SRT the owner reviewed, on the
  pre-card timeline, to `--reference-srt`. Write a different output
  file and keep the reviewed copy. `cues` keys then address its 1-based
  cue numbers before regrouping. An empty text deletes that whole cue.
  A `match` selector can use displayed wording, its start within 0.75 s,
  or both to identify one reviewed cue. An ambiguous or missing match
  fails. `replace` applies a literal phrase change across line breaks or
  regrouped words. Whole-cue edits retain their reviewed times and the
  owner's exact replacement. Without density or size overrides, a
  reference preserves the reviewed layout. Without a reference, cue
  numbers refer to the newly generated cue list. Use the latest
  delivered SRT for the next round.

## finish_reel.py — branded finish (built in)

```
PY scripts/finish_reel.py <assembled_reel.mp4> <finish.json> --output work/pre.mp4
```
finish.json:
```json
{
  "intro":  {"title": "Pair-A-Docs", "subtitle": "Best moments, Season 1",
             "logo": "assets/logo.png", "color": "0x101418", "duration": 2.5},
  "outro":  {"title": "Pair-A-Docs",
             "lines": ["New episodes every Friday", "Follow @pairadocs"],
             "color": "0x101418", "duration": 3.5},
  "captions_srt": "captions.srt",
  "captions": {"placement": "bottom", "font_size": 20},
  "punch_ins": [{"start": 12.0, "end": 15.0, "zoom": 1.1}]
}
```
- `logo` is optional; omit it for a text-only card.
- `captions` is optional and styles the burned-in captions (the stage-15
  placement path): `placement` is `bottom` (default), `lower_third`,
  `center` or `top`; `font_size` is the libass size (default 20);
  `margin_v` is an explicit vertical margin in pixels and overrides the
  placement's default.
- All timestamps are on the assembled reel's timeline (before cards);
  the script shifts captions by the intro duration automatically.
- Punch-in zoom: 1.08–1.15 is the tasteful range.
- Both titled cards, a visible production punch-in and captions_srt are mandatory: if the SRT is missing
  or the burn-in fails (for example an FFmpeg build without the
  subtitles filter), the script exits nonzero and produces no output —
  repair the cause and re-run; an uncaptioned file is never produced
  silently.
- Run BEFORE mix_audio.py so the music bed spans the cards.

## analyze_music.py — measured analysis, timing plan, alignment check

```
PY scripts/analyze_music.py analyze <track.mp3> [<track.mp3> ...]
    [--json MUSIC_ANALYSIS.json]
PY scripts/analyze_music.py plan --track <track.mp3>
    --manifest edit_manifest.json --premix work/pre.mp4 [--intro 2.5] [--outro 3.5]
    [--reel-duration <sec>] [--music-start <sec>] [--target-peak <sec>]
    [--exclude-section <start:end> ...] --out MUSIC_PLAN.json
PY scripts/analyze_music.py verify --export <mixed_master.mp4>
    --plan MUSIC_PLAN.json --track <track.mp3>
    [--out MUSIC_ALIGNMENT.json] [--tolerance 0.10]
```
Analysis uses FFmpeg. Waveform verification also uses NumPy in the installed environment. `analyze` measures each candidate track: duration,
tempo (autocorrelation BPM with confidence), beat grid (period and phase),
loudness (overall and loudest-minute RMS), crest factor, dynamics spread,
onset density, energy arc and peak-window position, plus a `sizzle`
verdict (tempo, energy, onsets, dynamics — all four must pass). This is
the evidence stage 7 chooses by; library tags are not evidence.
`plan` reads the edit manifest's cut points (shifted onto the finished
timeline by the intro card length) and chooses the music start offset
that best lands beats on the cuts and the track's energy peak on the
reel's peak segment; the plan records the cold-start baseline distances
beside the planned ones, the track's SHA-256, and `peak_ok` — whether
the peak actually landed on the reel's peak segment. Owner-directed
constraints are honored: `--music-start` forces the offset,
`--target-peak <reel-sec>` requires the track's peak within 1.5 s of
that reel time (the plan command fails if no offset can), and
`--exclude-section <start:end>` keeps a track section out of the bed.
`verify` measures the finished mix itself —
cross-correlating the music-dominant card windows against the planned
track section — and writes MUSIC_ALIGNMENT.json with the measured phase
error, the before/after beat-to-cut numbers, and the SHA-256 of the
track, the exact plan file and the measured master. Every measured window must be within
tolerance on its own (errors never average out). Exit 0 only when the
alignment passes.

## mix_audio.py — music bed

```
PY scripts/mix_audio.py work/pre.mp4 <music_file> work/master.mp4
    [--bg-volume 0.38] [--speech-boost 1.8] [--intro-volume 0.7]
    [--intro-duration <card seconds>] [--fade-duration 0.4] [--outro-fade 1] [--bg-end <sec>]
    [--music-start <sec>] [--duck-threshold 0.04] [--duck-ratio 3]
    [--project-dir <project>]
```
The mixer rechecks the stage 7 selection, current approved edit, full plan,
rights document, captioned finish and exact input hashes. It derives the
offset and intro duration from the plan. An explicit offset must agree
exactly. Disabled ducking, zero gains and early cutoffs fail. Ducking uses
a speech sidechain. Success writes MUSIC_ALIGNMENT.json, mixed_master and
MIXED_UNVERIFIED automatically. The optional separate alignment command is
diagnostic. Save separate results under work/ to preserve production records.

The mixer and verifier measure the selected waveform after fitting out speech
in 100 ms blocks. Body windows span at most 0.5 s. Require correlation ≥0.22,
matched RMS ≥−48 dBFS and within 26 dB below fitted speech, and lag within
100 ms. Allow at most 10% missing windows and at most one consecutive second,
counting source rests. In addition, every active body section of up to
two seconds needs correlation ≥0.22, matched RMS ≥−62 dBFS and lag within
100 ms. The planned peak and both card windows must pass.
These are provisional engineering thresholds pending listening tests. Repair
an inaudible bed by adjusting gain, ducking or timing, then recheck the render.

## verify_music.py — pre-delivery music gate

```
PY scripts/verify_music.py --project-dir <project> --finalize
    --master <mixed_master.mp4> --dialogue-only <finished_premix_with_cards.mp4>
    --export <youtube.mp4> --export <instagram.mp4>
```

The delivery command below runs this automatically. A standalone finalization
creates no delivery. Omit --finalize for diagnostics on VERIFIED candidates.
MUSIC_DIAGNOSTIC.json is separate. A failed or interrupted check invalidates
PAIR_STATUS.json until successful full verification. Restore exact evidence and
recheck the full candidate set after delivery. One-file diagnostics cannot clear
a failure. Use the same recorded paths and files throughout.

The gate hashes and remeasures the selected file, checks its analysis and
active style and tempo preferences, and reproduces both timing windows on
the current master. It checks each export receipt, both audio channels
against the master, and the selected waveform on the intro, outro, and in
successive dialogue-body windows after fitting out the premix dialogue.
The plan, master, and each export must fit `project_state.json.target_duration_s`.
For each file the gate measures the container playing time, the span from
the earliest stream start to the latest stream end, and both stream lengths.
Each must be within the smaller of 5 seconds and 5% of the chosen target.
The two streams must start within 0.10 seconds and end within 0.15 seconds
of each other. The container time and the stream span must agree within
0.15 seconds. The report records the start and end of each stream.
No target is inferred. Missing intake evidence stops verification.

Record `track.title`, `track.file`, `track.source`, and `selection.method` (`agent`,
`generated`, or `user_supplied`), plus `selection.analysis_file`,
`selection.analysis_passed: true` and `selection.track_sha256`. Use
`selection.applied_profile` for one active profile or `applied_profiles`
for a list. Stage 7 reads the active styles and directions in
`project_state.json.music_preferences`.

**Profile vocabulary — the only values `applied_profile` /
`applied_profiles` (and the `styles` / `directions` lists in
`music_preferences`) may take.** These are the canonical names exactly
as `analyze_music.py` accepts them; anything else fails the gate with
`unknown music profile`. Matching is case-insensitive and treats
hyphens, slashes and commas as spaces and collapses repeated spaces.
Use exactly one applied_profile (string or object) or a nonempty applied_profiles
list. Run production.py profiles for the live vocabulary. Free text goes in
creative_brief. Only directions may additionally contain relative tempo words
faster, speed up, increase the tempo, slower, slow it down or decrease the tempo.
These are comparisons outside the profile vocabulary.

- Default: `default` (alias: `sizzle`)
- Styles: `dance`, `hip hop`, `electronic`, `electro`, `cinematic`,
  `rock`, `pop`, `country`, `funk`, `jazz`, `ambient`, `acoustic`,
  `soul`, `classical`
- Directions: `more upbeat dance`, `more energy bigger`,
  `calmer lighter`, `more cinematic`, `funkier groovier`,
  `more modern electronic`, `more classic organic`

Accepted aliases (normalized to the canonical name): `hiphop` →
`hip hop`; `soul r&b`, `r&b` → `soul`; `more upbeat`,
`more upbeat dance style` → `more upbeat dance`; `more energy`,
`bigger` → `more energy bigger`; `calmer`, `lighter` →
`calmer lighter`; `funkier`, `groovier` → `funkier groovier`;
`more modern` → `more modern electronic`; `more classic` →
`more classic organic`. A profile entry may also be an object
`{"name": <canonical name>}`; `jazz` additionally accepts a
`swing_review` listening note and `hip hop` a `trap_review` note,
which the reference's exceptions require. Record canonical names in
the state files so the gate, the docs and the code agree. For a relative tempo request,
save the rejected audio before replacing it and record the comparison in
`relative_tempo`. Set `direction` to `faster` or `slower`, `previous_bpm`
to the rejected file’s measured tempo, `previous_track_file` to its saved
path, and `previous_track_sha256` to its digest from the prior verified
selection. The gate remeasures both files and compares their full-precision
BPMs. The recorded prior BPM may be rounded to one decimal place. For an
older comparison containing only a number, recover the prior audio and digest
from the project before rechecking it.

Use exactly one `Track SHA-256` field with 64 lowercase hexadecimal digits
for every method. Keep the current license under exports/. A legacy root
copy must be identical. A digest in prose or another field cannot qualify.

**Owner-supplied license record.** Write these five fields to
`exports/MUSIC_LICENSE.md`, each on its own line. Fill in the actual
title, file digest and date. `Rights` is the only rights field for this
source. An optional heading, artist name or credit (`Artist`, `Credit`,
`Attribution`) may be included. Keep other notes outside this record.
Omit license, clearance and platform-permission claims. A track title
can contain any of those words.

```text
Track: <same title as track.title>
Track SHA-256: <64-character digest of selected audio file>
Source: user-supplied at her direction
Rights: not verified
Date: <YYYY-MM-DD>
```

For an agent-sourced track, use `Track`, `Track SHA-256`, `Artist`,
`Source`, `Track URL`, `License`, `License URL`, `Date checked`
(YYYY-MM-DD), `Attribution`, `Monetization`, `Content ID` and
`Restrictions`. Include a separate field for each of `Synchronization`,
`Trimming`, `Commercial promotional use`, `YouTube` and `Instagram`
with value `permitted` only after verifying that use. For generated
tracks also record `Service`, `Plan tier` and `Generation prompt`.
A provider `Generation ID` may replace the track URL. The operator checks
the underlying grant and credit terms. The gate validates the written record.

## export_platforms.py and production.py inspect

```text
PY scripts/export_platforms.py work/master.mp4 youtube-1080 --candidates
PY scripts/export_platforms.py work/master.mp4 instagram-reels --candidates
PY scripts/production.py inspect --notes inspection.json --export work/candidates/master_youtube_1080p.mp4 --export work/candidates/master_ig_reels.mp4
PY scripts/export_platforms.py work/master.mp4 --deliver
PY scripts/export_platforms.py --list
```

All exporter modes accept --project-dir. Only work/candidates is permitted for
candidate output. Standard formats are youtube-1080 (1920×1080) and
instagram-reels (1080×1920). Additional requested presets use their own
--candidates call and another --export in inspect. Guidance never trims local
files. Inputs must be the mixed master with alignment. Keep prior rounds intact.

Before inspect, examine frames and audio on every candidate. Write inspection.json
keyed by platform, with six nonempty observation strings per platform named
intro, boundaries, punch, captions, outro and speech. Use actual observations.
A record cannot independently prove watching or listening. Report limitations.
The handoff verifies the inspected set afresh, checks full decode, levels,
timing, rights, hashes and selected audio, remeasures the staged copies and
publishes exports/round-0001 (then 0002, etc.) by directory rename. No single
preset delivers. Closure checks both recorded dimensions, bed verdicts,
strict non-candidate receipts and rehashed delivery files. Keep the project and all evidence files in place.

## review.py after delivery

```text
PY scripts/review.py begin --project-dir .
PY scripts/review.py presented --project-dir . --delivery-id <current-id>
PY scripts/review.py record --project-dir . --answers answers.json
PY scripts/review.py check --project-dir .
```

Delivery prepares a round and prints the paths, facts and questions. Use begin
for recovery or replay, including after interruption. Present files, summary
and all four questions in that order in one owner-visible message. Stop and
wait. Check the actual conversation on return. Mark presented only after the
message was shown. If awaiting_answers, skip presented. Never simulate a turn.
Use this answers.json structure and replace the values from the actual reply.

```json
{"round":1,"delivery_id":"<current-id>","owner_turn":"<verbatim response>",
 "answers":{"overall":{"happy":true,"notes":"<quote>"},
 "captions":{"happy":true,"notes":"<quote>"},
 "music":{"happy":false,"notes":"<quote>"},
 "music_clipping_placement":{"happy":true,"notes":"<quote>"}}}
```

Record a real boolean for each question. For acceptance, save four distinct
supporting quotes from the reply or an unambiguous blanket reply such as
“Happy with everything”. Ask for missing or unclear feedback. If needed
combine actual replies to the same round in owner_turn. Never invent approval.
A requested change requires a revised delivery. Preserve approved parts,
apply exact wording, and offer the two revision options in SKILL.md.
After a change request, record active preferences, repeat select and re-plan,
rebuild affected media, inspect and deliver again. Reuse moments approval for
the same ordered moments. After handoff only review.py updates the mirrors.
Archive preferences by reading them into a fresh project for the next version.

Only check exiting zero authorizes completion. It requires the current delivery,
all its verification inputs, both receipts and media, the review record and
matching seal, verdict and summary. Restore damaged evidence from an intact
checkpoint. Never hand-edit a pass. For a pending journal run begin to recover.
If an earlier stage failed, resume at its first missing prerequisite.
