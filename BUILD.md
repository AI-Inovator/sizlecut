# Compact dashboard developer build · Run 5 fixes

This is a private Apple silicon development build. The app prepares a verified local speech cache on first use. No owner setup is required. The compact ZIP omits model.bin. Its expected size is 1,617,884,929 bytes. The four small model files and the checksums for all five files are bundled.

## Release sequence

The macOS 15 arm64 workflow builds into an empty dist directory with Python 3.12 and Node 24. The input archives, Apple silicon wheels and speech files are hash pinned. The build needs access to the pins or a populated build cache. tools/build.py finishes all copies, metadata, permissions, icon and manifest updates before auditing the resources. It applies free ad-hoc signatures to nested code from the inside out and signs the application last. A failed strict Apple verification prevents promotion of the staging directory. The only subsequent operation on the staged app is a directory rename.

Developer commands on the Mac build host follow. No owner action is involved.

```sh
python3 -B tools/build.py
python3 -B tools/audit.py dist/Sizlecut.app
python3 -B tools/native.py dist/Sizlecut.app
/bin/bash tools/assess.sh dist/Sizlecut.app
```

The assessment records both exit statuses and the raw spctl output. Check the exact packaged copy with the same assessment, substituting its path. A policy rejection can accompany an intact ad-hoc signature. Any strict verification failure blocks acceptance. Keep all Mac protections enabled. No notarization or distribution approval is claimed.

The Linux staging path accepts only the pinned x86_64 rcodesign executable from apple-codesign 0.29.0. The upstream musl tarball SHA-256 is dbe85cedd8ee4217b64e9a0e4c2aef92ab8bcaaa41f20bde99781ff02e600002. Pass its executable path with --rcodesign. tools/seal_check.py checks that specific signing layout, including the CodeDirectory bindings and every resource. Only the Apple workflow can establish the native verdict.

## Test scope

The workflow checks the original bundle and a ditto copy in a path with spaces. It uses fresh temporary directories for two independent launch probes. Each probe verifies the dashboard, prepares the pinned speech model in its own profile and runs worker preflight. The separate optional installer exercise uses an isolated home, its own verified speech cache and the unchanged signed app. Mirror activation still requires its full preflight.

tools/test_all.py runs 18 suites sequentially and reports all failures at the end. The workflow supplies the application path, bundled Python interpreter, media tools and Chrome Headless Shell. On a compatible non-Mac development host the runner uses host Python, Node, FFmpeg and SIZLECUT_BROWSER. SIZLECUT_TEST_APP defaults to the sibling Sizlecut.app. Run scripts/preflight.py separately with SIZLECUT_MODEL pointing to a verified external cache. The generated 48 kHz PCM fixture exercises audio processing. Transcript text, instrumental checks and rights observations in production exercises are fixtures. No fixture establishes a real license.

## Packaging

tools/archive.py takes the sealed application directory and a fresh ZIP path outside the source tree. It verifies the seal before archiving, regenerates APP-FILES.tsv and SHA256SUMS outside the application, and checks the ZIP for CRC errors and duplicate names. Preserve file modes and symlinks during extraction. No publishing action is configured.
