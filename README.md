# ASTRAL AGE v1: The First Sigil — 8 shots, 60s, 1 hooded traveller, 12 runes, 4 synth chords — the first sigil wakes over the nebula sea

[![make.fun bounty](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/muhamadyusufseptian6-lab/makefun-u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/muhamadyusufseptian6-lab/makefun-u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series,
rendered entirely from code. A hooded traveller follows a waking sigil across
a nebula sea — and comes home carrying a star.

## The video

- **Format:** 1080×1920 vertical, 24 fps, 60 seconds, H.264 + AAC.
- **8 shots × 7.5 s:** THE CALL → NEBULA SEA → THE SIGIL WAKES → CRYSTAL SPIRES
  → THE CHROME GATE → SYNTH SUN → STAR MAP → THE RETURN.
- **Character:** one hooded traveller (deep-violet cloak, cyan rim-light, staff
  with a glowing orb), drawn by a single canonical function — the same
  silhouette in the first shot and the last.
- **Sound:** original synth score, generated from formulas — 4 chords
  (Am9 → Fmaj7 → Cmaj7 → G6), a pentatonic pluck arpeggio, whooshes at every
  cut, chimes at the sigil ignite and the star rise, a low boom at the gate.
- **Everything original:** characters, visuals, and audio are all made by this
  program. No real people, no borrowed clips, art, music, logos, or characters.

## How it was made

`generate_video.py` renders every frame as a pure function of the frame
number (seeded RNG only, `random.Random(424242)`), pipes raw frames to
ffmpeg, and muxes the synthesized WAV into `video.mp4`:

```sh
python3 generate_video.py --out video.mp4
```

- Frames: numpy gradients + nebula blobs, PIL drawing (sigils, chrome
  geometry, crystals, synth sun, constellation), one 5-layer stack per shot
  (background mesh → assets → graphics/type → colour grade → vignette).
- Motion: Ken Burns push-in + pan per shot (ease-in-out, never linear),
  entrance = opacity + scale together, breathing micro-motion on everything
  that holds still, a hold after each title lands.
- Audio: numpy synthesis (detuned sine pads, plucks, filtered-noise whooshes,
  harmonic chimes), soft-clipped and normalised to −1 dBFS peak.
- Deterministic: the same run writes the same bytes (seeded RNG,
  single-thread x264, fixed `creation_time` metadata) — verified by rendering
  twice and comparing sha256.

`keyframes.jpg` is the judge's sheet: 8 stills at equal spacing (1/16, 3/16,
…, 15/16 of the duration), made with the kit's exact ffmpeg commands.

## The entrypoint

`main.py` (standard library only) copies `keyframes.jpg` to
`$MAKEFUN_OUTPUT_DIR/entry.png` and prints the path — that is the image the
judge sees.

## Files

- `video.mp4` — the pilot (1080×1920, 60 s, H.264 + AAC).
- `keyframes.jpg` — the 8-still sheet (1004×886).
- `generate_video.py` — the program that made the video.
- `main.py` — the entrypoint (stdlib only).
- `test_astral_age.py` — the gate tests (video gate, sheet gate, output-dir
  rule, stdlib-only, determinism probe).
- `TREATMENT.md` — shot list, beat sheet, cue map, motion rules.
- `BUILD-REPORT.md` — study, mock-judge, and build log.

## Bounty

[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) — $2, top 10.
Closes 11 December 2026, 09:00 WIB.

---
Referral: `515temp1`
