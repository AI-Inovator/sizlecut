# Third-party components

**Compact desktop copy.** On first use the app retrieves the 1.62 GB large-v3-turbo weight file from a pinned public Hugging Face revision over HTTPS. It checks size and SHA-256 before using the local cache. No owner setup or account is needed. A blocked or invalid transfer stops preparation. The full desktop archive includes the weights. The optional agent mirrors require the full archive.

This Mac development build contains independently licensed components. Sizlecut's project license covers the original code only. The build inputs and exact SHA-256 digests are in tools/build.py, scripts/model.json and requirements.txt. Inside the app, paths below start in Contents/Resources.

| Runtime component | Origin and notices |
|---|---|
| Electron 45.7.0 for arm64 | [Upstream release](https://github.com/electron/electron/releases/tag/v45.7.0), Electron-LICENSE and LICENSES.chromium.html |
| Chrome Headless Shell 151.0.7922.34 | [Chrome for Testing](https://googlechromelabs.github.io/chrome-for-testing/), browser/ABOUT and browser/LICENSE.headless_shell |
| CPython 3.12.16 | [Standalone Python build](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211), python/lib/python3.12/LICENSE.txt |
| Python wheels | Hash-pinned in requirements.txt. Individual distribution metadata, licenses and native dependencies under python/lib/python3.12/site-packages, including PyAV, NumPy, CTranslate2, faster-whisper, tokenizers, Playwright and its driver |
| Whisper large-v3-turbo | [Original project](https://github.com/openai/whisper), [converted model](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/tree/4df90f75321148c3a29a9e2351b7ddf8f5b115a8), whisper-LICENSE |
| FFmpeg and FFprobe 9.0.1 | [Exact binary release](https://github.com/video-commander/ffmpeg-builder/releases/tag/v9.0.1-4), [build recipes](https://github.com/video-commander/ffmpeg-builder/tree/v9.0.1-4), [FFmpeg source](https://ffmpeg.org/releases/ffmpeg-9.0.1.tar.xz). The build enables GPL and version 3. See media/LICENSES for FFmpeg, x264, x265 and related libraries. |

FFmpeg and FFprobe run as separate processes. The executable code is supplied by the upstream build. The completed application is signed ad hoc after the resources are in place. No notarization is performed. This archive is a development handoff. Before public distribution provide the complete corresponding sources and build scripts for copyleft components, retain their notices and review the redistribution terms of each bundled binary. A link to a project home page alone does not establish compliance.

No stock tracks, source episodes, extracted clips, models trained on episodes or user accounts are included. Evidence for the prior build is historical only. The recordings remain separate from this software.
