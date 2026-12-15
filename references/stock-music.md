# Sizlecut music policy

Every run starts empty. The original 16 v2.8 identities retain their order for audit purposes. One row is excluded. Only six direct sources and nine live-session sources are eligible. Their historical notes about retrying, terms and access do not authorize a request. The following controls take precedence over the notes.

* Use only the 16 listed identities and their own HTTPS hosts. No credentials, sign-ins, account recovery, paid libraries, email, generator, preloaded bed, volunteered track or link. Never ask the owner to download, paste, sign in or prepare anything.
* Stop a source on any prompt, permission request, account or email gate, sign-in, CAPTCHA, access refusal, uncertain page, redirect to another site or failed click. Do not answer, close a prompt to continue, retry the gate, use a stream as the download or reconstruct a media URL. Discard the entire visit. Move on.
* NCS is excluded. Its historical row is a record of the decision. The [NCS terms](https://ncs.io/usage-policy/terms) prohibit automated downloads. Do not contact NCS for an automated production. A public track page or credit alone cannot clear this restriction.
* Try Tier 1 in table order. Tier 2 needs the site's visible control and a completed native download in the same monitored browser session. A public link, playing preview, HTTP success or partial file is insufficient. Validate the final host, bytes, size, decode, duration and SHA-256 before admitting a file. Seek 8–12 recordings across at least two completed sources. A single completed source requires exhaustion of every eligible route and a recorded reason for every failure. Zero qualified picks is BLOCKED.
* Measure real audio against the actual cut. Recheck the per-track grant and required credit, commercial promotion, synchronization, edits, both platforms, monetization and claim restrictions. Apply scripts/rights.py to the captured evidence. It recognizes scoped CC BY grants, CC0, worldwide public domain covering both works and qualifying Mixkit, Pixabay and StreamBeats terms. A site name never grants permission. A free label or archive's territorial public-domain statement is insufficient. This conservative filter can reject otherwise usable tracks. Preserve the original credit, license, link and edit notice. Include credit in MUSIC_LICENSE.md and the handoff text, never on the outro.
* Scripts cannot guarantee a site will remain available, accurately detect all prompts or prevent third-party claims. Review the live evidence recorded in the project before diagnosing a hold. Never turn missing evidence into permission.

**Tier 1 — six eligible direct sources and one historical exclusion**

| Source | Access (verified) | License essentials |
|---|---|---|
| **Mixkit** — mixkit.co/free-stock-music/ | Track pages carry direct MP3s at `assets.mixkit.co/music/<id>/<id>.mp3`; plain download, **no account** (verified by download) | Mixkit License: free, no attribution required, commercial video use allowed. No redistribution of the standalone track |
| **NCS (excluded)** — ncs.io | BLOCKED before browser launch. No download route. | Its terms prohibit bots and automated downloading. Never contact it for production. |
| **Incompetech (Kevin MacLeod)** — incompetech.com | Catalog searchable by tempo, mood and genre; MP3s under `incompetech.com/music/royalty-free/mp3-royaltyfree/`. Site verified live (some networks time out on it — retry once, then move on) | CC BY 4.0: free with attribution — the exact credit line Incompetech specifies must go in MUSIC_LICENSE.md and the video description |
| **TeknoAXE** — teknoaxe.com | Site verified live; per-track MP3 downloads from track pages. Downloads run through the track pages' direct-download endpoint (**verified by download** Dec 12, 2026; the served file can carry a short server-warning prefix ahead of the audio — confirm every TeknoAXE file decodes before it enters the pool) | CC BY 4.0 with attribution, per the site's published terms — verify per track. Huge electronic / rock / cinematic catalog, much of it high-energy |
| **Scott Buckley** — scottbuckley.com.au/library/ | Downloads from the track pages, no account (**verified by download** — a full MP3 pulled in the Dec 12, 2026 retest) | CC BY 4.0 with attribution. Cinematic and uplifting catalog |
| **Audionautix (Jason Shaw)** — audionautix.com | Direct MP3s at `audionautix.com/Music/<Title>.mp3`, no account (verified by download) | CC BY 4.0 with attribution |
| **Silverman Sound Studios** — silvermansound.com | Direct MP3s under `silvermansound.com/wp-content/uploads/` linked from the free-music pages, no account (**verified by download** — a 320 kbps MP3 pulled Dec 2026) | Creative Commons with a credit line ("use any track straight away with a credit line"); a Pro Licence exists for no-credit use. Credit line in MUSIC_LICENSE.md |

**Tier 2 — live-session sources (no sign-in; grab in-session)**

| Source | Access (verified) | License essentials |
|---|---|---|
| **Pixabay Music** — pixabay.com/music/ | No-account MP3 download (independently confirmed Oct 2026). The site bot-walls some automated fetchers (HTTP 403): if a fetch is refused, do not fight the wall — use another source | Pixabay Content License: free commercial use, no attribution. Some tracks are Content ID-registered (shield icon) — prefer unshielded tracks; if one is used, keep the license certificate as evidence |
| **Free Music Archive** — freemusicarchive.org | Browse track pages; downloads served from files.freemusicarchive.org, no account. The download route runs through the site's own pages in a live session — no direct file route was script-verifiable in the Dec 12, 2026 test | Per-track Creative Commons. **CC0 and CC BY are the safe flavors. Reject CC BY-NC (non-commercial) and any ND variant outright**; avoid BY-SA (share-alike can attach to the video) unless nothing else fits and it is flagged in MUSIC_LICENSE.md |
| **StreamBeats (Harris Heller)** — streambeats.com | Site verified live; 1,500+ tracks across 11+ genres, downloads offered free from the genre pages, through the site's own flow in a live session — no direct file route was script-verifiable in the Dec 12, 2026 test | Site's own terms, read Dec 2026: free download, DMCA-safe, **no attribution required**, perpetual license, monetization allowed. Built for streamers/creators — strong electronic, lo-fi and rock catalog |
| **Free Stock Music** — free-stock-music.com | Site verified live; downloads from track pages in a live session — no direct file route was script-verifiable in the Dec 12, 2026 test | Per-track licenses, many CC flavors — apply the same flavor rules as Free Music Archive (reject NC and ND) and record the exact license per track |
| **Purple Planet Music** — purple-planet.com | Site verified live; downloads from track pages (MP3/WAV) in a live session — no direct file route was script-verifiable in the Dec 12, 2026 test. The licensing page is script-driven and could not be read from this machine (Dec 2026) — read the exact terms on the track page in-session before use | Free downloads with attribution under their licensing terms (paid licenses remove the credit requirement). Verify the current terms per track — see the caveat in the Access column |
| **Serpent Sound Studios (Alexander Nakarada)** — serpentsoundstudios.com | Site verified live; downloads from track pages in a live session — no direct file route was script-verifiable in the Dec 12, 2026 test | CC BY 4.0 with attribution per his published terms — verify per track. Large cinematic / folk / world catalog |
| **ccMixter** — ccmixter.org | Track pages and an API (`ccmixter.org/api/query`) for search; access is flaky from some machines (a failed connection, then success on recheck, Dec 12, 2026) — retry once, then move on; dig.ccmixter.org is an alternate front end. The file host refuses scripted fetches (HTTP 403 in the Dec 12, 2026 test) — grab through the site in a live session | Per-track Creative Commons — same flavor rules as Free Music Archive: reject NC and ND |
| **Loyalty Freak Music** — loyaltyfreakmusic.com | Site verified live; homepage states the catalog is under Creative Commons licenses with free MP3 downloads on the site (other formats via Bandcamp; some album pages route the download through Bandcamp's free-download flow — if a route reaches an email gate, abandon it and fall back; never enter an email address) | Per-track Creative Commons — same flavor rules (reject NC and ND). Quirky, warm, acoustic/electronic catalog |
| **Open Music Archive** — openmusicarchive.org | Site verified live; the archive's own statement: out-of-copyright recordings, digitised and distributed freely, searchable and downloadable in a live session — no direct file route was script-verifiable in the Dec 12, 2026 test; the site rate-limited one check (HTTP 429) and answered the next, so retry once | Public-domain / out-of-copyright recordings — vintage classical, jazz and folk. A period flavor source, rarely sizzle energy; still measure before use |

## Search and measurement

Use bounded batches from the catalog. The browser receives only source names. Screen titles and tags locally, compare tempo, beat grid, dynamic range, peak placement, section length and onset density. Desktop honors measured profiles and review directions. Only a clean loop with a verified waveform may cover a shorter recording. Preserve the verified acquisition when keeping an approved track.

## Where to look, by genre and tempo

Start the search where the tone lives; measure everything anyway.

| The reel wants | Tempo zone | Look first at |
|---|---|---|
| Funk, soul, groove under banter | 95–125 BPM | ccMixter, Loyalty Freak Music, Free Music Archive |
| Upbeat pop / rock energy | 115–150 BPM | Mixkit, TeknoAXE, StreamBeats, Silverman Sound |
| Dance / electronic drive | 118–150 BPM | StreamBeats, TeknoAXE, Free Stock Music |
| Cinematic, orchestral, emotional | 85–130 BPM | Scott Buckley, Serpent Sound Studios, Purple Planet, Audionautix |
| Warm acoustic / folk | 85–120 BPM | Loyalty Freak Music, Free Stock Music, Serpent Sound Studios |
| Corporate-safe motivational | 105–135 BPM | Mixkit, Silverman Sound, Incompetech |
| Jazz / lounge / vintage | 80–120 BPM | Free Music Archive, Open Music Archive, Incompetech |
| Classical / period | any (rarely sizzle) | Open Music Archive, Scott Buckley |
| Dark synth / synthwave | 95–140 BPM | TeknoAXE, StreamBeats |

## Named directions — what her words mean in numbers

At intake or in the post-delivery review (SKILL.md stage 15), the user
can steer the music with a named direction. Each direction below is a binding
adjustment to the selection criteria for that re-pick — it replaces the
default sizzle band where they differ — and the measured numbers are
still the evidence. Save her exact words in creative_brief and the canonical direction
in `music_preferences` (in its `directions` list) and in
`MUSIC_STATUS.json`.

| Direction (say it in these words) | Tempo (measured) | Energy profile | Notes |
|---|---|---|---|
| **More upbeat / dance** | 118–150 BPM | Loudest-minute RMS ≥ −18 dBFS; onset density ≥ 1.5/s; a driving, four-on-the-floor or insistent groove | The dance direction. Look first at StreamBeats, TeknoAXE. Still instrumental under dialogue — no vocal hooks |
| **More energy / bigger** | 125–160 BPM | RMS ≥ −16 dBFS; dynamics spread ≥ 2.5 dB; peak must land on the reel's peak segment | Bigger, not just faster: reject anything that measures flat |
| **Calmer / lighter** | 85–115 BPM | RMS between −24 and −18 dBFS; onset density 0.6–1.2/s | A deliberate step down from the sizzle band — her direction outranks the default band; record the deviation |
| **More cinematic** | 90–130 BPM | Dynamics spread ≥ 3 dB; crest up to 24 dB allowed | Orchestral sources first (Scott Buckley, Serpent Sound, Purple Planet) |
| **Funkier / groovier** | 95–125 BPM | Onset density ≥ 1.2/s; groove over bombast | ccMixter, Loyalty Freak first |
| **More modern / electronic** | 110–140 BPM | Synth-led; onset density ≥ 1.2/s | StreamBeats, TeknoAXE |
| **More classic / organic** | 85–120 BPM | Acoustic or orchestral instruments; no synth-led tracks | Serpent Sound, Open Music Archive, Scott Buckley first |

Her free-form words always apply alongside a direction — "more upbeat
but warmer" means the dance band above, chosen from the warm end of it.
A direction never widens the pool: the licensing line above is absolute
whatever direction she names.

## Styles — the list she picks from, and what each name means in numbers

She can also steer by **style** at intake or in the review. Offer the
list in plain words — dance, hip hop,
electronic, electro, cinematic, rock, pop, country, funk, jazz,
ambient, acoustic, soul, classical — and let her name one or more. The style is a direction,
and the agent picks a catalog track within the
style. Each style below is a concrete
measured profile; apply it as binding criteria for the pick, the same
way a named direction binds. Record chosen styles in
`music_preferences` (its `styles` list) and in `MUSIC_STATUS.json`.

| Style | Tempo (measured) | Energy profile | Look first at |
|---|---|---|---|
| **Dance** | 118–150 BPM | RMS ≥ −18 dBFS; onset density ≥ 1.5/s; four-on-the-floor or insistent groove | StreamBeats, TeknoAXE |
| **Hip hop** | 80–115 BPM (trap may measure ~65–75 half-time or ~130–150 double-time — judge the groove, not just the number) | RMS ≥ −20 dBFS; onset density ≥ 1.0/s; beat-forward, head-nod pulse | ccMixter, Free Music Archive, StreamBeats |
| **Electronic** | 110–140 BPM | RMS ≥ −19 dBFS; onset density ≥ 1.2/s; synth-led | StreamBeats, TeknoAXE, Free Stock Music |
| **Electro** | 120–140 BPM | RMS ≥ −18 dBFS; onset density ≥ 1.4/s; electro-funk / electro-house drive, synth-bass led | TeknoAXE, StreamBeats |
| **Cinematic** | 85–130 BPM | Dynamics spread ≥ 3 dB; crest up to 24 dB; a build and a peak the plan can place | Scott Buckley, Serpent Sound Studios, Purple Planet, Audionautix |
| **Rock** | 110–160 BPM | RMS ≥ −17 dBFS; onset density ≥ 1.3/s; live drums/guitars or driving synth-rock | TeknoAXE, Mixkit, StreamBeats |
| **Pop** | 100–135 BPM | RMS ≥ −19 dBFS; onset density ≥ 1.1/s; bright, immediate hook energy — instrumental only | Mixkit, Silverman Sound |
| **Country** | 90–130 BPM | RMS ≥ −20 dBFS; onset density ≥ 1.0/s; real guitars and fiddle, instrumental only | Mixkit, Free Stock Music, Audionautix |
| **Funk** | 95–125 BPM | RMS ≥ −20 dBFS; onset density ≥ 1.2/s; groove over bombast | ccMixter, Loyalty Freak Music |
| **Jazz** | 80–140 BPM | RMS ≥ −22 dBFS; onset density 0.7–1.3/s (swing reads lower — do not fail a track on onsets alone); dynamics spread ≥ 2 dB | Free Music Archive, Incompetech, Open Music Archive |
| **Ambient** | 60–100 BPM | RMS −26 to −20 dBFS; onset density 0.2–0.8/s; **must still have movement, an energy arc and a placeable peak** | Incompetech, Free Music Archive, Scott Buckley |
| **Acoustic** | 85–125 BPM | RMS ≥ −22 dBFS; onset density 0.7–1.3/s; real instruments, no synth lead | Loyalty Freak Music, Free Stock Music, Serpent Sound Studios |
| **Soul / R&B** | 85–115 BPM | RMS ≥ −21 dBFS; onset density ≥ 0.9/s; warm, vocal-free groove | ccMixter, Free Music Archive |
| **Classical** | 70–140 BPM | Wide dynamics expected (spread ≥ 3 dB); a recognizable peak passage | Open Music Archive, Serpent Sound Studios, Scott Buckley |

RMS in the tables is the loudest contiguous minute's RMS (whole track
when shorter). Dynamics spread is the population standard deviation of
two-second RMS levels in dB. Crest is peak level minus overall RMS, in
dB. A passing numerical profile still needs the listening judgment in
its row. The operator records whether the track has lyrics, the stated
groove or instrumentation, a clean loop when needed and a peak that
works on this edit.

Two standing cautions:

- **Ambient is her call, not a loophole.** The selection criteria below
  exclude ambient and drone tracks for a sizzle brief by default. If
  she names ambient as her style, her choice outranks that exclusion —
  record it as her decision — but it does not outrank measurement: a
  flat, pulseless drone still fails, because there is no arc to time
  and no peak to place. Pick the most alive track the style offers.
- **A style never widens the pool either.** Every style is served from
  the same licensed sources above; a style name is not a reason to
  fetch a commercial track, whatever genre she names.

## Selection criteria — applied by measurement, not by tags

Before searching, the reel's tone and energy are named in
`project_state.json` (stage 4, from the transcripts) and the user's
recorded `music_preferences` are read. Her stated preferences outrank
every default below.

A candidate survives only if ALL of these hold, measured by
`analyze_music.py` where a measurement exists:

- **Content match.** The style fits the named tone (e.g. warm expert
  banter wants funk, soul or modern groove — not corporate synth, not
  cinematic trailer bombast). This is a judgment Claude makes and stands
  behind; "close enough" is a rejection reason, not a pass.
- **Instrumental.** No lyrics anywhere under dialogue. If a track has an
  instrumental version, only that version is a candidate.
- **Tempo.** Measured 100–160 BPM for a sizzle reel (target 110–150).
  Library BPM tags are not evidence; the measured value decides.
- **Energy.** Loudest-minute RMS at or above −21 dBFS and onset density
  at or above 1.0 per second, measured over the section that would
  actually be used.
- **Dynamics.** Per-2s loudness spread at least 1.5 dB and crest factor
  between 4 and 20 dB — alive, not a flat drone and not a squashed wall.
  (This is the analyzer's `sizzle` verdict: all four must pass.)
- **Length and timing slack.** Duration at least the finished reel
  length, or cleanly loopable — and prefer at least ~20 s of slack, so
  the timing plan (stage 12) can place the track's peak on the reel's
  peak segment. A track whose peak cannot reach the reel's peak is a
  weaker pick even if everything else passes.
- **Strong start.** The track is already moving at the chosen start
  point, or reaches a strong beat within ~2 s of it
  (`first_strong_beat_s` in the analysis).

**Hard exclusions** (reject on sight, whatever the measurements):
ambient, drone or pads-only tracks (unless she has named ambient as
her style in the review — see the Styles section; a flat, pulseless
drone fails even then); corporate ukulele / handclap
clichés; holiday or novelty tracks unless the content is holiday;
lo-fi or chillhop unless the content is calm; anything tagged
meditation, sleep, spa or relaxation for a sizzle brief; tracks whose
hook is a vocal.

## Evidence before mixing

Keep the visit receipt and observations, track, analysis, selection, timing plan and rights record together. See SCRIPT_REFERENCE.md. Each new selection needs a fresh recorded visit. If nothing passes, stop without a release.
