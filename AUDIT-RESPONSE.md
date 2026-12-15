# Sizlecut 3.0 dashboard · Run 5 fix response

15 December 2026 · Apple silicon compact edition

The prior workspace was empty. I recovered Sizlecut-3.0-Dashboard-Compact-arm64.zip from the saved files and verified its SHA-256 and source manifest. I rebuilt the runtime from the pinned downloads and wheels. The supplied Run 5 results describe the earlier build. They do not establish macOS acceptance for this revision.

## 1. Broken application seal

**Fixed in the builder and re-sealed in the supplied ZIP. Apple verification remains pending.** The previous application retained stale signature data after resource edits. The recovered ZIP independently failed the resource comparison at Contents/Resources/THIRD-PARTY.md. The precise failing file in the separate Mac build cannot be inferred from that finding.

- **tools/build.py** finishes all application writes and the resource audit first. On macOS it ad-hoc signs nested executables, frameworks, helper apps and finally Sizlecut.app. It requires a successful Apple deep, strict check before promoting the staged directory. No application content changes afterwards.
- **tools/audit.py** enforces the original icon digest in the source and the packaged resources. **tools/archive.py** rejects an unverified seal and writes both inventory files outside the app.
- **.github/workflows/macos.yml** verifies the Mac build and its copied launch target before use and after testing. **tools/assess.sh** prints the actual execution assessment and both exit codes. A failed strict check or a broken-resource diagnostic fails the check. The workflow records a policy rejection separately.
- **The delivered app** was signed ad hoc on Linux using the hash-pinned rcodesign 0.29.0. **tools/seal_check.py** independently checked its resource tables, nested code hashes and signature bindings. Strict Apple verification, the verbatim Mac policy outcome and Finder behavior require macOS. I cannot guarantee a particular Finder prompt. This is a private, unnotarized build.

## 2. Unsupported narration filter

**Fixed at all three call sites.** tests/narration.py generates a deterministic local 48 kHz, 16-bit mono WAV with changing pitch, harmonics, amplitude and pauses. It uses wave and the already bundled NumPy. It uses no system voice, network, speech service or additional binary.

| Call site | Preserved behavior |
| --- | --- |
| tests/workflow.py, also used by tests/interface.py | 24 seconds, dialogue level and looping. The existing mocked word timings drive approval, captions, transitions and revision rounds. |
| tests/regression.py | 8 seconds, original gain, padding, stereo conversion and original transcript fixtures. All mix, export and tamper checks retained. |
| tests/long_form.py | 177 seconds of body audio with the original loop length and gain, plus the two cards. The test still requires both checked exports to exceed 180 seconds. |

The waveform is deliberately nonverbal. No test at these sites judges spoken words by ear or compares actual recognition output with a transcript. They test media energy, timing, verification and workflow state. The direct transcription call before intake must fail. No intelligible-speech substitute was needed. All 49 assertion statements in these three files matched the original syntax trees.

## 3. Preventing another incomplete run

tools/test_all.py attempts all 18 suites serially and returns failure if any failed. tests/interface.py and tests/bridge.cjs target the just-built bundle in CI. The bridge uses that build’s Python. The workflow retains two fresh launch attempts and two isolated installer calls. The optional mirror wrapper in tools/mirror.py can locate the checked model outside a compact app. Existing embedded-model paths are preserved. No desktop setup step was added.

Desktop code, engine scripts, catalog references and dependency pins match the recovered ZIP byte for byte. Music verification, immediate prompt abandonment, NCS exclusion and mandatory checked delivery are unchanged. No repository upload, account action, notarization or security-settings change took place.
