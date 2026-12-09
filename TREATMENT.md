# TREATMENT — ASTRAL AGE v1: The First Sigil
## Pilot for an 80s New Age space magic fantasy series (60 seconds, vertical 1080x1920, 24 fps)

## Logline
A hooded traveller follows a waking sigil across a nebula sea — 8 shots, 60 seconds,
1 traveller, 12 runes, 4 synth chords — and comes home carrying a star.

## One idea, one payoff
One idea: the sigil wakes, the traveller answers, the traveller returns changed.
Payoff (last shot): the same traveller from shot 1, now holding a small glowing star.

## Character canon (LOCKED — verbatim in every shot; one draw function, no re-description)
TRAVELLER: hooded figure, deep-violet cloak #2A1B4E, cyan rim-light #7DF9FF on the
hood edge, face hidden in hood shadow, slim silhouette, tall pointed hood, staff in
right hand topped with a small glowing cyan orb, cloak hem flares at the bottom.
Same silhouette, same palette, same proportions in shot 1 and shot 8 (bookend).
Negative lock: same wardrobe, no new jewellery, no colour change, no face ever shown.

## Shot list (8 shots x 7.5 s; stills sampled at each shot's midpoint: 3.75, 11.25,
## 18.75, 26.25, 33.75, 41.25, 48.75, 56.25 s)
1.  0.0–7.5   THE CALL — traveller centre-frame before a huge glowing sigil ring,
    violet/teal nebula behind. Title "ASTRAL AGE" + "EPISODE 1 · THE FIRST SIGIL"
    on screen from frame 1. HOOK: bright sigil + traveller + title, no fade-up.
2.  7.5–15    NEBULA SEA — wide nebula sky, chrome tetrahedron + rings floating,
    stars twinkling; traveller small on a ridge at the bottom, looking up.
3.  15–22.5   THE SIGIL WAKES — close on a glowing sigil circle, 12 runes rotating
    slowly; traveller's hand reaching toward it, staff orb flaring.
4.  22.5–30   CRYSTAL SPIRES — crystal cavern, chrome crystals catching light;
    traveller walking between spires (walking bob, cloak sway).
5.  30–37.5   THE CHROME GATE — huge chrome ring portal, light pouring through;
    traveller stepping through, rim-light flaring.
6.  37.5–45   SYNTH SUN — retro 80s synthwave sun over a neon grid horizon,
    magenta/orange; traveller on a ridge in silhouette.
7.  45–52.5   STAR MAP — constellation lines forming a map in the sky; traveller
    looking up, staff raised, a sigil burning in the sky.
8.  52.5–60   THE RETURN — same framing as shot 1: traveller centre-frame, now
    holding a small glowing star in the left hand; title "ASTRAL AGE" +
    "A NEW SERIES · EVERY FRIDAY". Bookend callback to shot 1.

## Beat sheet (sub-beats inside each shot — a visual change every ~2 s)
- Shot 1: sigil ignites (0.5 s) → title lands (1.0 s) → traveller's orb pulses (3 s)
  → stars brighten (5 s).
- Shots 2–7: slow Ken Burns push-in throughout; one event per shot (tetrahedron
  turns, runes rotate, crystals flare, gate light bursts, sun stripes descend,
  constellation connects).
- Shot 8: star rises from the traveller's hand (55 s) → title lands (56 s) → hold.

## Cue map (audio — one schedule, shared by picture and sound)
- 4 chords, 15 s each: Am9 → Fmaj7 → Cmaj7 → G6. Detuned sine pads, slow attack.
- Pentatonic pluck arpeggio (sine + harmonic), one note per 0.5 s, quiet.
- Whoosh (filtered noise sweep) at each shot cut; soft chime at the sigil ignite
  (0.5 s) and at the star rise (55 s); low sine boom under the chrome gate (33 s).
- Fade in 1 s, fade out 2 s. Target ~-16 LUFS (measured with ffmpeg loudnorm).

## Motion rules (from remotion-motion-craft / motion-design, translated to PIL)
- No linear easing: ease-out for entrances, ease-in-out for Ken Burns.
- Entrance = opacity + scale + position together; staggered by 3–6 frames.
- Five layers per shot: background mesh (nebula gradient) → assets (chrome/crystals)
  → graphics/type (title, runes) → colour grade (violet/teal overlay) → grain+vignette.
- Idle breathing: everything on screen >2 s gets micro-motion (sine bob ±2 px,
  glow pulse ±8%).
- One hero colour per shot: cyan sigil glow (shots 1, 3, 7, 8), chrome white (2, 5),
  magenta sun (6), crystal teal (4). Glow only on the hero element.
- Hold ≥1 s after each title lands.

## Style / palette (one theme object)
- bg deep space #0B0620 → violet #2A1B4E → teal #0E3A4A; nebula magenta #FF4D8D,
  cyan #7DF9FF, chrome #E8F0FF, gold #FFC46B, synth-sun orange #FF7A3D.
- Fonts: DejaVu Sans Bold (display, local system font — no download, no CDN).
- Text: max 8 words per on-screen line; title ≥ 90 px tall at 1080x1920 so it
  reads at 248x441 still size. Safe area: centre 900x1400; bottom 320 px clear
  of critical text.

## Rejected concepts (recorded before build)
- R1 "CHROME ORACLE" — chrome priestess reads tarot in a neon temple. REJECTED:
  a priestess face drawn procedurally in PIL is a drift risk; a wrong-looking
  face in a still loses criterion 5, and the concept is too close to the
  strongest likely rival (a chrome-priestess video).
- R2 "DRAGON OF THE NEBULA" — crystal dragon weaves constellations above a
  sleeping city. REJECTED: dragon anatomy in procedural PIL is high-risk (a bad
  dragon reads as a glitch); the traveller-bookend requirement is lost; one
  creature doing one thing for 90 s risks a flat middle (criterion 4).

## Render pipeline (enowdev motion-video pattern; Engine B PIL + ffmpeg)
- One schedule (fps 24, 60 s, 1440 frames, 8 shots) imported by picture and sound.
- frame(i): pure function of frame index; seeded random only (random.Random(424242)).
- Render at 1080x1920 directly with numpy gradients precomputed per shot;
  per-frame work = copy background + Ken Burns crop + animated overlays + grade.
- Frames piped raw (RGB24) to ffmpeg (libx264, CRF 18, yuv420p, threads 1 for
  byte-determinism, fixed creation_time metadata); audio WAV (numpy synth)
  muxed as AAC 192k. No PNGs written to disk for frames.
- Contact sheet of 8 sample frames (one per shot midpoint) inspected BEFORE the
  full render; keyframes.jpg made with the kit's exact commands AFTER.
