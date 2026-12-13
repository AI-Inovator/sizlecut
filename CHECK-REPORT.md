# Sizlecut v2.8 | Merge and release checks

**All five conditions passed in the local offline suite.** The agent still
has to operate the music sources and inspect the actual grant for a live
production. The tests exercise the supported scripts with synthetic media.

## Inputs and resolution

A is the GitHub/Qwen build. B is the corrected ChatGPT build. The December
12 brief and final source-check addendum take priority. The two inputs have
the same seven direct and nine browser sources, licensing line and generator
rules. Their complete reference files differ in two places.

| Input | Bytes | SHA-256 |
|---|---:|---|
| A catalog | 25,586 | 82eaa0b4777d3aa97b7514574094baf05f7f88d09615e407c321ad4108983472 |
| B catalog and release copy | 25,839 | 2cf6ab4ee9a35facdc79f7590c9d096b205be38a475cf09f48d8e2251442db5f |

B distinguishes exact words from canonical direction names in “Named
directions” and includes select, profiles and the default token in step 4
of “How the pick is made”. These instructions match the selected code.
The complete B file is unchanged. No catalog edit was necessary.

## Release file origins and changes

Merged means an input was reconciled with the other build or revised for
this release. The tests and evidence remain in the extracted release.
The installer copies the 18 runtime files to both locations.

| File | Origin | Decision and changed passages |
|---|---|---|
| SKILL.md | Merged | B workflow, version metadata and operating contract. Stage 1 inventories voluntary files. Stage 7 replaces the pool, failed-file request, authorization exception and escalation menu. Stage 15, resumption, boundaries and completion now preserve the automated rule through revisions. |
| AGENTS.md | Merged | B commands with the same two-tier rule, voluntary exception and both installation paths. |
| README.md | Merged | B local installation, version, automatic music summary, usage, deliverables, privacy and release contents. |
| SCRIPT_REFERENCE.md | Merged | B command sequence with intake hashes, sources, block, selection JSON, route and generation evidence, labelled rights fields, active-section checks and closure. |
| install.sh | Merged | B manifest, backup, symlink and runtime checks. Requires the extracted v2.8 release, checks the version and runs the source reader in both environments. No fallback to a different repository revision. |
| LICENSE | A | Preserved original MIT notice. |
| SECURITY.md | Merged | A author history. Local release, network boundaries, prompt-free sourcing and existing generation authorization clarified. |
| requirements.txt | Merged | A Apple Silicon minimum plus NumPy and the Intel transcription dependency from the installer. |
| examples/sxsw-highlight-reel.md | Merged | A editorial example. Replaced commercial recording and standalone commands with duration math, intake, selection, verified pair and review. |
| references/stock-music.md | B | Byte-exact source of selection rules and catalog names. |
| references/audio-mixing.md | Merged | A crossfade reference and B current mixer. Removed video-site ripping, early cutoff and standalone overlay recipes. |
| references/ffmpeg-filters.md | Merged | A filter examples scoped to disposable diagnostics. |
| references/hyperframes-assembly.md | Merged | A visual ideas only. Removed alternate mix, fixed runtime, preview and handoff route. |
| references/platform-export-specs.md | Merged | A preset reference rebuilt against B's nine presets. Removed direct release recipes. |
| references/transcription-guide.md | Merged | A technical notes scoped to the intake and approved manifest flow. |
| scripts/analyze_music.py | B | Shared profile validation and timing plan tied to the current selection and finish. |
| scripts/analyze_video.py | B | Intake required before inventory. |
| scripts/transcribe.py | B | Intake required before transcription. |
| scripts/extract_clips.py | B | Current intake and approved moments before cuts. |
| scripts/build_reel.py | B | Verifies ordered clips and records assembly. |
| scripts/finish_reel.py | B | Requires the captioned, branded finish and records its inputs. |
| scripts/make_captions.py | A and B | Identical, retained verbatim. |
| scripts/production.py | Merged | B orchestrator. Rejects extra silence and conflicting duration cases. Records voluntary intake digests, lists sources, records blocked searches, enforces acquisition evidence and rejects conflicting license copies before mix. |
| scripts/mix_audio.py | B | Via planned and selected, invokes full labelled-field rights checks before rendering. Enforces timing, level, ducking, coverage and alignment. |
| scripts/verify_music.py | Merged | B strict parser already covers A’s labelled digest rule. Rejects competing hash labels. Checks catalog digest, page domain and access evidence. Adds A’s active two-second test to B’s shorter windows and records measured dimensions. |
| scripts/export_platforms.py | B | Fresh verification, staged duration recheck, atomic pair publication and automatic review start. |
| scripts/review.py | Merged | B journal, four verdicts, seal and re-hash with explicit bed and dimension checks and a strict boolean receipt flag. |
| tests/installer.py | B | Unchanged dual-location installation simulation. |
| tests/regression.py | Merged | B assertions retained. Both synthetic voluntary tracks are created and registered at intake. Checks the digest before selection. |
| tests/recovery.py | B | Unchanged interruption tests using the updated shared fixture. |
| tests/long_form.py | Merged | B assertions retained. Mock catalog identity, page and direct access evidence replace the generic simulation label. The URL and grant are fixtures only. |
| tests/source_policy.py | New | Positive and negative source, rights, intake and exhaustion cases. |
| tests/media_guards.py | New | Re-hashed wrong-size and wrong-audio candidates, labelled rights and receipt types. |
| evidence/installer.log | New | Both runtime locations across three scenarios. |
| evidence/regression.log | New | Five rounds and corruption checks. |
| evidence/recovery.log | New | Verifier and publication interruption checks. |
| evidence/long_form.log | New | Long local pair with zero offset. |
| evidence/source_policy.log | New | Access and rights checks. |
| evidence/media_guards.log | New | Real media substitutions including expected refusals. |
| CHECK-REPORT.md | New | This release's results replace the historical check report. |
| SHA256SUMS | New | Recomputed over every other packaged file. |

The historical reports in B's evidence folder (E2E-TEST-REPORT,
Sizlecut-v2.7-release-checks, V27-FIX-REPORT and V27-GAP-CLOSURE-REPORT)
and the four old logs (suite, extended, recovery and installer) describe
prior builds. They are excluded to avoid presenting old results as current.
No caches, production audio or credentials are included.

## Music handling

The local agent searches the catalog in order. It uses live browser access
only for Tier 2 and abandons a prompted route immediately. Generation is
optional with existing authorization, a current-run record and verified
commercial terms. A voluntarily supplied authorized direct file link only
counts if the file arrives automatically during intake. A title or streaming
link cannot qualify. The intake exception retains the unverified-rights
declaration. Unusable files trigger automatic fallback where allowed.
Exhaustion produces a nonzero BLOCKED status with no deliverable.

The tree, including filenames, logs and tests, has zero matches for the six
excluded names and the retired source category. The scan also checked
case, whitespace and punctuation variants. The source table check read
seven direct routes and nine live routes.

## Verification

First, the four original B programs ran unchanged against the merged core.
After adding v2.8 provenance requirements, the two fixture updates above
supplied the additional inputs. All four reran along with the two new
programs, sequentially. No expected failure was converted to a success.
The negative test logs include deliberate nonzero results and FAIL lines.

| Gate | Verdict | Evidence |
|---|---|---|
| Intake | PASS | Pending question survives restart. Numeric and fractional replies, explicit default and delegation work. Silence, missing source and contradictory numeric evidence block. |
| Music | PASS | Master and both exports checked. Muted, quiet, wrong, cards-only, six-second gap and missing peak cases rejected. Each standard export separately rejected substituted speech with a tone, even with a matching receipt hash. |
| Exact rights | PASS | Missing, bare, mislabelled, duplicate, conflicting and wrong-file records rejected. Simulated denied Instagram use blocked selection. |
| Delivered bytes | PASS | Verified 1920×1080 and 1080×1920, both 12.010 s. The 181 s run produced 181.013 s and 181.012993 s. Each 320×180 substitution was refused. Removing and replacing 33 dependencies blocked closure in all 66 cases. |
| Review and installation | PASS | Five review rounds with track, timing, caption and combined changes. Premature, stale and incomplete approvals blocked. Interrupted handoff recovered. All 18 files matched in each simulated clean install, upgrade and repeat install. |

Runtime for these checks was Linux, Python 3.12.16, NumPy 2.3.5 and
FFmpeg 7.1.6 with flite, libass and drawtext. The installer simulation
stubs macOS and package provisioning. The tests run individually with
Python from tests/. Run installer, source_policy, media_guards, regression,
recovery and long_form in that order. The media tests require ffprobe.

## Limits

No live license was cleared and no live source, generator, Whisper model
download, native Mac install or real Claude Code or Codex interaction was
tested here. Source availability comes from the supplied December 12 report.
The scripts validate records, hashes, decoded media and declared access.
They cannot authenticate a conversation or establish the truth of an
agent's license or access statements. The operating agent must check those
facts. Audibility thresholds still need listening validation on representative
podcast material. Existing projects without the new intake and source
evidence cannot be certified as v2.8 by relabelling their old records.
