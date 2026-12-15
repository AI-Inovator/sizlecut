# Local export presets

Use the mixed, aligned master. Preserve the recorded duration including
cards. The exporter scales and pads without cropping or stretching.
Local media are H.264 with AAC. The table describes the local presets.
Check current publication requirements separately if publishing is requested.

| Preset | Frame | Audio | Delivery |
|---|---|---|---|
| `youtube-4k` | 3840×2160 | 192k | On request |
| `youtube-1080` | 1920×1080 | 192k | Required |
| `linkedin` | 1920×1080 | 128k | On request |
| `linkedin-square` | 1080×1080 | 128k | On request |
| `tiktok` | 1080×1920 | 128k | On request |
| `tiktok-letterbox` | 1080×1920 | 128k | On request |
| `instagram-reels` | 1080×1920 | 192k | Required |
| `instagram-feed` | 1080×1080 | 128k | On request |
| `twitter` | 1920×1080 | 128k | On request |

Render each preset with `--candidates`, inspect every file together, then
use one `--deliver` invocation. Review the resulting round. Additional
presets never replace the standard pair. See SCRIPT_REFERENCE.md.

The two standard exports copy the verified stereo AAC stream at its original sample rate. Desktop adds the music credit to each file and checks the metadata during inspection. Extra presets are available only in interactive agent projects.
