# Developer build notes

**Compact desktop copy.** On first use the app retrieves the 1.62 GB large-v3-turbo weight file from a pinned public Hugging Face revision over HTTPS. It checks size and SHA-256 before using the local cache. No owner setup or account is needed. A blocked or invalid transfer stops preparation. The full desktop archive includes the weights. The optional agent mirrors require the full archive.

The review archive uses the existing 3.0 arm64 runtime, with source, app resources and local model preparation updated together. The original executables retain ad hoc code pages. The bundle has changed since its original resource seal. No fresh signature or notarization was requested or attempted. This archive has no validated Finder launch or public distribution clearance.

The developer-only builder in tools/build.py stages an unsigned bundle from verified inputs in a new output directory. It expects Python 3.12, pip, unzip, network access to the pinned resources or a populated cache, and sufficient free space. The cache uses turbo/ for the five model files. The wheel list remains in requirements.txt. The reference archive is produced with tools/archive.py, using Sizlecut.app as input and a new ZIP outside the source directory as output. The archive includes source digests and an inventory of the bundle.

For offline checks on a development host with matching Python packages, point SIZLECUT_MODEL to the model directory and SIZLECUT_BROWSER to the host's Chrome Headless Shell. Use FFmpeg with libass, libx264, AAC, drawtext, flite and the filters named in preflight.py. The regression suite uses generated speech, synthetic music and simulated rights observations. Tests do not grant production permissions.

```sh
python3 -B tools/audit.py Sizlecut.app
python3 -B tools/native.py Sizlecut.app
python3 -B scripts/preflight.py
for test in desktop_contract fail_closed interface installer session_guard source_policy media_guards regression recovery long_form intake_resume desktop_loop workflow
do
  python3 -B "tests/$test.py" || exit 1
done
node --test tests/desktop.cjs
```

The native scanner checks architecture, code pages and library names only. It does not validate an outer signature. A developer on a Mac must establish actual launch, graphical interaction, real season quality and site availability before claiming them. Do not disable security controls. The public distribution work, including corresponding-source preparation, remains separate. No automatic publication is configured.
