# Run 5 fixes · 15 December 2026

Final ad-hoc sealing, strict Mac verification gates, independent archive checks and a local PCM narration fixture. The native workflow now exercises all 18 suites, reports failures together and keeps model data outside the signed bundle. See CHECK-REPORT.md for current evidence.

# Desktop review revision · 14 December 2026

Owner-confirmed intake, sequence approval, verified review and revision rounds, persistent preferences, per-version exclusions and staged recovery now run inside the desktop application. Bundled multilingual large-v3-turbo replaces the earlier speech model. The editor samples local branding and budgets speech-safe transitions. Rights checks cover additional conditional grants and measured short-track loops. The active desktop release check is round-aware. See the new check report for limits and test results. Earlier entries below are historical.

# Sizlecut 3.0.0 · December 13, 2026

Based on [AI-Inovator/sizlecut v2.8](https://github.com/AI-Inovator/sizlecut/tree/aadf69c71222e4579e9d93fa75e126758e53fb2e), commit `aadf69c71222e4579e9d93fa75e126758e53fb2e`.

This archive contains a cross-built Apple silicon development app, its source, the hardened local engine and test evidence. [CHECK-REPORT.md](CHECK-REPORT.md) separates measured results from outstanding native Mac checks. [APP-FILES.tsv](APP-FILES.tsv) lists every shipped app file and link with its mode, byte count and hash or link target. The following tables cover every source change by path.

## Job 1 · Harden the engine

### NCS exclusion and music access

**NCS is excluded from production.** Its [terms under “Using ncs.io fairly”](https://ncs.io/usage-policy/terms) prohibit automated downloads, scraping and bots. A no-account option for human visitors cannot authorize this workflow. Sizlecut preserves the original 16 names and stable slot numbering for audit. The usable catalog contains **six direct sources and nine live-session sources**. No replacement source was added.

There is no NCS entry URL in the acquisition worker. The scheduler skips it before starting a browser. The source listing omits it, the domain and its subdomains are denied, and selection and rights checks reject it. No live NCS download was attempted. The checks prove exclusion only. No browser fixture counts as a live NCS flow. A detected prompt ends the visit without entering anything. No credentials, outside audio, user-supplied tracks, copied links or generated beds are accepted. Exhaustion blocks release.

| File | Change |
|---|---|
| references/stock-music.md | Updated the binding policy, preserved the v2.8 source identities and order, marked NCS excluded and removed its style recommendations. Clarified completed downloads, rights evidence and block behavior. |
| scripts/catalog.py | Added fixed catalog entry pages, source-specific discovery, ordered acquisition, a cancellable direct-download worker, same-session click handling, staged copies, hash receipts and source-level discard. Removed any NCS entry URL. |
| scripts/session.py | Added fresh anonymous browser contexts, approved-domain HTTPS checks, permission and prompt monitoring, download cancellation, bounded file size, type checks and full audio decode. Rejects NCS origins. |
| scripts/rights.py | Added validation of artist, title, recording, source, URL, credit and grant. Checks the actual transfer against the search record, downloaded bytes, saved observation and run. Generates the license and edit notice. |
| scripts/verify_music.py | Pinned the revised policy. Separated the historical catalog from the usable source list. Rejects unlisted, blocked, generated, owner-supplied, prompted and wrong-route selections. Retained waveform, runtime, peak, speech, pairing and integrity thresholds. |
| scripts/production.py | Added automatic intake and local edit evidence for desktop. Binds input hashes, inventory, transcripts, selected moments, timing and rights. Preserves explicit owner choices and approvals in interactive mode. Lists only usable sources. |
| scripts/review.py | Removed the former unverified owner-supplied license path from handoff. Retained agent review and release checks. |

### Installation and first run

| File | Change |
|---|---|
| install.sh | Replaced system provisioning with a locator for the matching self-contained app. Used only by optional agent installs. Leaves existing installs alone if no runtime is available. |
| tools/mirror.py | Added locked, staged updates to both agent folders. Checks existing folder identities, rejects symlink traps and version mismatches, validates both copies and restores both on activation failure. Keeps backups. |
| scripts/preflight.py | Added a local media smoke render and decode with real titles, zoom and captions, a browser launch, catalog exclusion check and offline model load. |
| requirements.txt | Locked 23 Python wheels by version and SHA-256 for Apple silicon and CPython 3.12. Excludes ONNX Runtime and automatic dependency expansion. |
| scripts/model.json | Pinned the four local English speech-model assets. |
| scripts/transcribe.py | Replaced first-run speech downloads and machine-specific backends with local CPU inference. Added local-only media decoding, word-level output, model checks, network restrictions and explicit VAD and telemetry disablement. |

### Real episode production

| File | Change |
|---|---|
| scripts/engine.py | Added the production coordinator. Inventories and hashes inputs, caches validated transcripts, directs local selection, dispatches eligible sources, scores measured candidates, checks for speech in music, renders and verifies the pair. Reports progress and one terminal state. |
| scripts/editor.py | Added word-timed highlight ranking, overlap and repetition avoidance, cross-episode coverage, frame budgeting, metadata-based show titles, tone estimates, punch-ins and visible music credit. |
| scripts/analyze_video.py | Restricted probing to the file protocol. |
| scripts/extract_clips.py | Added local input restrictions and a uniform edit mode for mixed sources. Normalizes chosen intervals to 1080p, 30 fps and 48 kHz stereo with aligned lengths. Separated cache identities. |
| scripts/build_reel.py | Bounded decoder and filter concurrency for multi-clip assembly and selected the faster intermediate encode preset. |
| scripts/finish_reel.py | Fits title and credit text to the canvas and bounds punch-in filter threads. |
| scripts/analyze_music.py | Vectorized cumulative audio energy and bounded the strongest-section search. Added a continuous-section option so desktop music never requires a loop. |
| scripts/mix_audio.py | Added dialogue-aware stereo gain with smooth transitions and private failure diagnostics. Preserved sidechain compression, limiting, timing and the original verification limits. |
| scripts/inspection.py | Added objective comparisons of cards, cut boundaries, zoom, subtitle pixels and speech against the master. Checks credit text in each export and the expected end card. |
| scripts/export_platforms.py | Copies the checked AAC stream into both standard outputs, embeds credit in desktop metadata, avoids bytecode writes in the verifier and releases only the complete checked desktop pair. Keeps interactive review for agent projects. |

### Interactive workflow and references

| File | Change |
|---|---|
| AGENTS.md | Separates desktop behavior from interactive agent work. Records privacy, source and release requirements. |
| SKILL.md | Updated both local agent contracts for the packaged runtime, catalog-only sourcing and evidence. Retained interactive duration, moment approval, revision and post-delivery choices. |
| SCRIPT_REFERENCE.md | Documents desktop input and output, the agent wrapper, browser worker, track and rights records, profiles and verification commands. |
| references/audio-mixing.md | Describes adaptive gain, the two bounded settings and unchanged acceptance limits. |
| references/hyperframes-assembly.md | Updated the built-in finish reference for 3.0. |
| references/platform-export-specs.md | Corrected standard AAC handling and documented the credit metadata check. |
| references/transcription-guide.md | Replaced setup and remote model guidance with the bundled English model, local cache and limitations. |

## Job 2 · Electron Mac app

The app uses the original two-minute default automatically. Select episodes and press Start. The app either reveals two verified files or explains the block. No interactive agent, owner setup, credentials, command line or Homebrew are needed in this flow.

| File | Change |
|---|---|
| desktop/package.json | Added the Electron application entry point, version, build and test commands. |
| desktop/main.cjs | Added the native video picker, single-window lifecycle, sandbox, network denial for the renderer, asset checks, worker environment, progress, sleep prevention, failure messages and Finder reveal. Includes a developer-only cold launch check. |
| desktop/preload.cjs | Exposes only file selection, start, status and reveal over the isolated bridge. Returns no Electron object. |
| desktop/check.cjs | Added an independent Node verification of run location, passed report, pair markers, license, receipts, dimensions and both video hashes before revealing the release. |
| desktop/index.html | Added the local selection screen, accessible live status and content security policy. |
| desktop/ui.css | Added the Mac window layout, colors, decorative waveform, focus states and progress treatment. |
| desktop/ui.js | Handles selection, busy lockout, progress, blocked retry, completion and reveal. |
| desktop/Sizlecut.icns | Added a multi-resolution Mac icon using the three-bar Sizlecut mark. |
| tools/build.py | Pins and assembles Electron, standalone Python, native packages, speech assets, media tools and browser. Rewrites the application and **all four helper bundle names, binaries, display names, executable keys and identifiers**. Ad hoc signs and audits the development bundle. |
| tools/audit.py | Checks app identity, helper names, distinct IDs, executable modes, arm64 slices, contained symlinks, model and runtime digests, package presence and absence of the excluded VAD runtime. |
| tools/native.py | Parses arm64 Mach-O slices, load commands and embedded code directories. Recomputes code-page hashes and checks non-system library names. |
| tools/archive.py | Builds a single ZIP with the sources and app, preserving executability, framework links and hidden dependencies. Checks normalized path collisions, generates inventories and verifies ZIP entries. |
| tools/whisper-LICENSE | Includes the upstream Whisper license. |
| .github/workflows/macos.yml | Added an Apple silicon build, native signature verification, two fresh launch tests from a path with spaces, offline checks and optional installer runs. Prepared for execution on macOS. |
| Sizlecut.app/ | Added the assembled ad hoc development app. Its exact file-by-file contents are recorded in APP-FILES.tsv. |

## Verification and release files

| File | Change |
|---|---|
| tests/installer.py | Replaced the old package-manager simulation with dual activation, repeat, rollback, existing environments, path quoting, symlink and mismatch tests. |
| tests/source_policy.py | Exercises six eligible direct and nine live entries, the historical exclusion and invalid access paths. |
| tests/session_guard.py | Tests rejection before dispatch and negative browser scenarios for prompts, email, permissions, forms and invalid downloads. |
| tests/fail_closed.py | Tests exhausted sources, no rendering, invalid input, changed grants and offline restrictions. |
| tests/regression.py | Updated offline selection evidence and retained controlled failure cases, revision cycles and acceptance checks. |
| tests/long_form.py | Updated evidence for the independent 181-second regression. |
| tests/desktop.cjs | Added release acceptance and tamper tests for both files, reports, markers, receipts, license, symlinks and wrong paths. |
| tests/interface.py | Exercises the renderer with a simulated native bridge at the default and minimum sizes. |
| evidence/installer.log | Fresh simulated installation and rollback results. |
| evidence/source_policy.log | Operational catalog and refused access results. |
| evidence/session_guard.log | Exclusion and negative browser results. |
| evidence/fail_closed.log | Empty pool, missing media, permission and offline control results. |
| evidence/regression.log | Updated production and review fixture output. |
| evidence/long_form.log | Updated long edit results. |
| evidence/media_guards.log | Re-ran the original media substitution and receipt protections. |
| evidence/recovery.log | Re-ran the original interruption and recovery protections. |
| evidence/desktop.log | Independent Node release checker results. |
| evidence/interface.log | Renderer state and layout results. |
| evidence/sources.json | Live source outcomes, transfer lengths, hashes and reasons for skipping. No stock audio is bundled. |
| evidence/production.json | Reduced real-run input, cut, music, delivery and verification measurements without transcripts or local paths. |
| evidence/production-recheck.log | Independent diagnostic run from the final packaged verifier on the actual production candidates. |
| evidence/preflight.log | Final packaged scripts and model tested with the isolated Linux equivalents of all pinned dependencies. |
| evidence/bundle.log | Final helper, architecture, library and code-page checks. |
| README.md | Explains app usage, local data, automatic choices and development-build limits. |
| BUILD.md | Documents the developer build, cold start, release process, test commands and optional agent mirrors. |
| SECURITY.md | Describes privacy boundaries, browser restrictions, sensitive local records and trust limits. |
| THIRD-PARTY.md | Identifies bundled dependencies, license locations and distribution considerations. |
| CHECK-REPORT.md | Replaced the prior release report with current findings, production metrics and untested items. |
| CHANGELOG.md | Added this file-by-file release record. |
| APP-FILES.tsv | Added a complete application inventory with modes, byte counts, SHA-256 values and symbolic link targets. |
| SHA256SUMS | Regenerated checksums for the source, documentation, evidence and app inventory. |

The original LICENSE, examples/sxsw-highlight-reel.md, references/ffmpeg-filters.md, scripts/make_captions.py, tests/media_guards.py and tests/recovery.py are unchanged.

## Release status

The two-episode run delivered two checked 120.233-second MP4s. One live Tier 2 source completed in two separate sessions. Eight other Tier 2 sources did not complete. Only explicit track-level CC BY 4.0 grants with matching evidence currently qualify automatically. The Mac app targets Apple silicon, macOS 14 or later, and English dialogue. Native Mac installation, Finder behavior, Developer ID signing and notarization remain unverified or outstanding. The app is a development build.
