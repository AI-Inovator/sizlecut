# Example: SXSW Presentation Highlight Reel

## Source Video

- **Event**: SXSW 2025
- **Title**: Driving AI and Cloud Adoption
- **Duration**: 50 min 58 sec
- **Resolution**: 3840x2160 (4K)
- **Codec**: H.264, 23.976fps, AAC stereo
- **Size**: 5.9 GB

## Goal

This historical example illustrates editorial selection only. In a live
production, run intake, record the actual duration choice, inspect the
episode and transcribe it before choosing moments. Use the production
sequence in SCRIPT_REFERENCE.md.

### 1. Analyze

Inventory the presentation via analyze_video.py after intake.

### 2. Transcribe

The example transcript contained 535 segments with word timestamps.

### 3. AI Clip Selection

AI analyzed the transcript and selected 7 segments based on:
- Opening energy and audience engagement
- Speaker credentials (authority building)
- Key statistics ($20 trillion opportunity)
- Quotable insights (80/20 rule for customer success)
- Bold predictions (agentic AI as the future)
- Practical advice (start with baby steps)
- Strong closing call-to-action

### Clips Config

```json
[
  {"start": 2, "end": 8, "label": "opening-hook"},
  {"start": 26, "end": 48, "label": "credentials"},
  {"start": 133, "end": 155, "label": "20T-opportunity"},
  {"start": 666, "end": 702, "label": "80-20-rule"},
  {"start": 1413, "end": 1442, "label": "agentic-future"},
  {"start": 1862, "end": 1895, "label": "baby-steps"},
  {"start": 2077, "end": 2097, "label": "closing-cta"}
]
```

### 4. Fit and approve

The seven ranges total 168 seconds. With six half-second transitions and
two cards totaling five seconds, that gives 170 seconds. Compare the plan
with the actual requested duration and adjust before moments approval.
Record source, transcript, times and timeline offsets in the edit manifest.

### 5. Produce and check

After approval, find branding and follow the automated catalog workflow.
Measure and document the chosen audio before selection. If no permitted
track passes, block. Otherwise extract, assemble, caption, finish, plan,
mix and inspect the two private exports. Deliver both together through
`--deliver` and complete the four-question review.
