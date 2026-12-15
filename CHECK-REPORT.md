# Sizlecut 3.0 dashboard · Run 5 acceptance check

15 December 2026 · One compact arm64 ZIP · Tested on Linux x86_64

**Local verdict — 18 of 18 suites passed. Native Mac acceptance is pending.** This host cannot run the Apple silicon app, Apple codesign or spctl. I did not start a remote workflow. The earlier Mac results in the supplied brief belong to the previous build.

## Acceptance criteria

| Brief item | Outcome | Evidence |
| --- | --- | --- |
| 1. Full macOS test loop | **Mac pending. Linux PASS** | The serial run executed all 18 suites through the final panel test. Exit 0. The formerly blocked interface test passed at 1480 × 900 and 1024 × 680. The bundled Mac FFmpeg executable was inspected statically. Runtime FFmpeg tests used Linux 7.1.6. |
| 2. Strict signature and assessment | **Mac pending. Cross-host checks PASS** | The app was signed ad hoc after resource assembly. The resource checker rejected the old app, then accepted the replacement and eight nested bundles. Apple codesign and spctl were unavailable. There is no new spctl output to quote. The workflow prints both results verbatim and rechecks both seals after testing. |
| 3. Two fresh-profile packaged launches | **Mac pending. Worker probes PASS twice** | Two separate home directories, shared verified speech cache, two successful 4.2-second media round trips, browser tests and model loads. The worker returned healthy twice. These were Python worker tests. Neither was a launch of the macOS Electron executable. |
| 4. No new owner tasks and fail-closed music | **PASS within tested scope** | Identical desktop, scripts and references. All 15 sources exhausted with no release. NCS blocked before access. Prompts and invalid rights aborted. Both output formats rejected replaced dialogue/music mixes. A verified pair and revisions succeeded using fixture grants. Live catalog availability was outside this run. |
| 5. Single agent and reporting | **PASS** | One agent. No delegation, GitHub upload, external workflow launch, account action, paid upgrade, notarization or change to a Mac protection. |

A rejection by local execution policy can occur with a good seal. A failed strict verification or explicit broken-resource diagnostic fails this build check. No Finder outcome or public distribution readiness is asserted.

## Build and integrity evidence

- Recovered baseline SHA-256 was `14addc61916634ad39296fcfa152743bb9cf72022e7e4e654e519abb0fc524bb`. All original source checksums passed.
- Rebuilt with verified archives for Electron 45.7.0, Python 3.12.16, FFmpeg 9.0.1 and Chrome Headless Shell 151.0.7922.34, plus 23 hash-pinned wheels. Final app contains 4,037 regular files and 20 symlinks. Desktop code, production scripts, references and requirements match the recovered source. Within the app only the signing notice, CodeResources and the main executable changed. The first 33,552 executable bytes before its signature are identical.
- Resource audit passed for 44 assets and four helper identities. Source and packaged icon SHA-256 both equal `18e882b78ca6955a8aab35aac6399e661388ebd83a5d28c60ef81e0657935f5b`. Native scanner verified 197 arm64 images, 183,864 code-page hashes and bundled non-system dependency names.
- The final Linux ad-hoc signing pass used rcodesign 0.29.0. The independent checker validated 3,787 outer v2 entries, 3,773 legacy entries, nested hashes, symlinks, code pages, identifiers and special slots. Outer CDHash is `ac5ad1174861afd027dd601a9c0bb1b1376bb927`. CodeResources SHA-256 is `d5d5d1b39ac332843c758483166ebb8bbc789e17dadadccbe872cca53013b83b`.
- Compact preparation fetched and verified 1,617,884,929 bytes outside the app. Model SHA-256 was `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da`. Both cache rechecks worked with an unreachable proxy. The Linux runtime logged a UCX diagnostic-socket permission error and automatic float32 conversion. Both worker processes returned healthy and exited 0.
- The three replaced fixtures retain all 49 original assertion statements. Repeated generation gave identical 408,492-frame WAV files. FFmpeg decoded the gain, pad and loop paths at exactly 8, 24 and 177 seconds with signal in every second. No occurrence of the missing filter remains anywhere in tests. The output tests judge signal, timing and workflow state. Transcripts and catalog responses are fixtures.

## Suite record

| Suites | Observed results |
| --- | --- |
| desktop, media, interface | Checked release refusal, opaque playback, both viewports, labels, menus and owner controls. |
| fail_closed, session_guard, source_policy, desktop_contract | Exhaustion, NCS, credential and prompt refusal, license evidence, intake and speech-safe cuts. |
| installer | Both targets, repeat, previous environments, rollback, mismatch, symlink and unknown destination refusal. Wrapper cache locations also passed with a separate interpreter stub. Actual Mac installer invocations remain pending. |
| media_guards, regression, recovery | Substituted audio and dimensions rejected on both platforms. Full acceptance and interruption recovery completed. |
| long_form, desktop_loop | Checked 181-second pair, zero offset and verified loop from a 12-second bed into a 15.3-second reel. |
| intake_resume, workflow | Asked and defaulted durations, approved moments, restored checkpoints, four delivered rounds and closure. |
| variation, bridge, panel | Distinct second version, preserved original, range playback, thumbnail, library, caption and genre changes, 139 style bindings and 139 off-style refusals. |

The suites ran in sequence with a local harness. The six affected installer, interface, bridge, desktop, media and fail-closed checks then passed again against the final tree. Selected real output is in evidence/run5-local.log. Older evidence files are historical.

The new runner was separately exercised with a simulated interface exit 8. It attempted every suite, reported the failure and returned nonzero. Workflow YAML and shell syntax passed. A call-order simulation verified 14 native signing invocations followed by strict verification. Five simulated assessment cases covered acceptance, policy rejection, failed verification, damaged resources and an unexpected error. Simulations establish control flow only.
