# Audio mixing in Sizlecut v2.8

Follow SKILL.md stages 7 and 12–15 and the exact commands in SCRIPT_REFERENCE.md.
The agent retrieves audio only under stock-music.md. Skip any prompted
route. When no permitted track qualifies, stop with BLOCKED.

## Signal path

Finish the dialogue, cards, punch-ins and captions before planning.
The mixer revalidates the selected track, rights and plan before decoding
audio. It loops decoded PCM at 48 kHz when needed, applies the planned
offset, then ducks the bed against the dialogue and limits the final mix.

| Parameter | Initial value |
|---|---|
| Intro gain | 0.7 |
| Intro length | Planned card length |
| Transition | 0.4 s |
| Bed gain | 0.38 |
| Speech gain | 1.8 |
| Duck threshold and ratio | 0.04 and 3 to 1 |
| Final fade | 1 s ending at the reel boundary |

Adjust for the episode and rerun the gated mix. Inspect the intro, body,
planned peak and outro of each export. Never patch a delivered file in place.
A changed mix requires fresh alignment, exports, inspection and verification.

## Audio crossfade curves

| Curve | Character | Best For |
|-------|-----------|----------|
| `tri` | Linear, predictable | Default for most transitions |
| `qsin` | Smooth, natural | Speech crossfades |
| `hsin` | Even smoother | Cinematic transitions |
| `log` | Front-weighted | Quick transition effect |
| `exp` | Back-weighted | Dramatic reveals |
| `squ` | Even energy | Music transitions |

