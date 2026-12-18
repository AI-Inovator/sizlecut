# December 18 desktop checks

## Episode speed on Apple Silicon

[Benchmark 1](https://github.com/AI-Inovator/sizlecut/actions/runs/50268542737) ran the pinned engine on a three-CPU virtual Apple M1. A generated English sample lasted 54.3345 seconds. Each row changes one baseline parameter. Times are medians of three full decodes and transcriptions, excluding model load. Throughput is minutes of audio per minute of processing.

| Trial | Wall seconds | Throughput | Changed word tokens | Largest time shift |
| --- | ---: | ---: | ---: | ---: |
| Original | 119.40 | 0.455 | 0 | 0 ms |
| int8 | 54.70 | 0.993 | 0 | 40 ms |
| Beam 1 | 68.99 | 0.788 | 0 | 0 ms |
| English fixed | 58.59 | 0.927 | 0 | 0 ms |
| Two threads | 68.93 | 0.788 | 0 | 0 ms |

The sample had 165 tokens, compared after case folding. Baseline times ranged from 72.85 to 132.86 seconds. These figures describe a short synthetic sample on a shared machine. The desktop selects int8 for episode speech when supported, retaining automatic language detection, beam 5 and the existing thread cap. Music screening keeps its own defaults. The 2.18-fold measured improvement was sufficient to retain the pinned backend in this round. The bundle excludes the VAD runtime. No audio is removed or retimed. Transcript identifiers and receipt checks are unchanged. New moment suggestions use a fresh index.

## Local checks and limits

A pair of synthetic spoken episodes with known sentence timing and fixture catalog responses went through real FFmpeg processing. Both outputs and the master measured a median of −32.46 dBFS in seven 160 ms windows. The one transition at 7.233 seconds fell between sentences. The screen checks exercise Auto and House, a revised edit, a fresh render, an unaccepted copy and rejection of stale approvals. No live license was established by these fixtures.

[Native panel check](https://github.com/AI-Inovator/sizlecut/actions/runs/50272102544) confirmed MPEG-4 type recognition for lowercase, uppercase and compound filenames and the multiple-selection property in both panel configurations. No iCloud container was available. Local tests used simulated dataless flags and four real MP4 files with invalid neighbors. Check the visible picker, actual iCloud placeholders, real podcast timing, perceived loudness, site availability and sustained speed on a physical Mac.

The private build is ad hoc signed. The workflow tests launch, integrity, the full serial suite and packaged inference, then checks a temporary ZIP without publishing it.
