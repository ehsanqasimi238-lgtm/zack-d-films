# STYLE.md — house look, measured from the reference short

Reference: a 60.4 s vertical 3D "POV detective puzzle" short (1080×1920, 29.97 fps,
H.264 2.7 Mbps, AAC 44.1 kHz stereo 128 kbps). We copy the **style and grammar**,
never its story, characters, dialogue or shots. Every new video gets an original story.

## Format: second-person POV mystery
- The narrator speaks to the viewer as "you" ("You're a detective and there's a…").
- Cold open in the first 3 s: who you are + the crime/problem. No intro, no greeting.
- Then a **clue chain**: each clue is one beat of ~3–5 s, each clue raises a new
  question ("no signs of forced entry… who had a key?").
- Misdirection beat (a plausible suspect), then the **twist/tell** in the last ~10 s
  that reframes an earlier detail ("and the dog doesn't bark"). End on the tell, not
  a summary. The viewer should be able to solve it from clues shown earlier.
- Narration pace ≈ 2.5 words/s, short sentences, 2–3-word caption chunks.

## Camera
- First-person POV: your hands and arms are visible (gloved/sleeved), holding the
  badge, phone, door handle. Wide lens (~24 mm equivalent, mild distortion).
- Constant slow, smooth drift/push-in inside every shot. **No handheld jitter, no shake,
  no whip-pans** (user rule 2026-12-18).
- ~45 distinct shots in 60 s ≈ **1.3 s average**. Vary size/angle on every cut:
  wide room, low-angle hero, over-the-shoulder, top-down, macro detail (a wound,
  a lock, a phone screen), face close-up with shallow depth of field.
- Strong background blur (DOF) on close-ups; rack-focus from foreground object to
  subject is common.
- Hard cuts only; no fades, dissolves or whips.

## Look
- Palette: saturated **cobalt/royal-blue walls**, cool blue ambient fill, warm amber
  practical lights (pendant lamps) as the only warm accent, desaturated skin.
- Top-down "floor plan" shots: dollhouse view of the set on a flat **cyan** background,
  rooms outlined with glowing neon.
- Realistic PBR materials (marble counters, wood floor, tile, rugs, fabric), soft
  global illumination, slight bloom, light vignette. Clean, no film grain.

## Annotations (rendered in-world, glowing)
- **Red** neon outline/glow on the danger or focus subject (the dog, the body);
  red glowing slash marks on a wound; red crossed-out icon for "no/never".
- **Green** neon outline for control/safe/solution (the leash); dashed green and red
  lines laid across a floor plan to show who could hear/see/cross what.
- Floating icons in 3D space beside the subject: glowing question mark, key,
  crossed speaker, microphone with waveform; yellow squiggle lines for vibration.
- "Ghost" see-through glass/X-ray character to show a hidden person/idea.
- 3D speech-bubble messages flying out of a phone for "blowing up her phone".
- Phone and screen close-ups carry real readable UI text (chat bubbles, call log);
  this is diegetic text and is allowed. Nothing else is written in the frame
  except captions.

## Captions
- One caption chunk at a time, **2–3 words**, switching about once per second,
  synced to the voice. Chunks end where the sentence naturally pauses.
- Bold rounded sans-serif, **white**, ~60–64 px at 1080 wide, soft dark drop shadow,
  no box, no per-word highlight. Centered horizontally, baseline at **≈78% of frame
  height** (about y = 1500 px of 1920). Keep UI/subject out of that band when possible.

## Audio
- Continuous: no dead air except a ~0.3 s tail. Voice-led.
- Loudness is hot and very even: measured **−11.9 LUFS integrated, LRA 2.4 LU, true
  peak ≈ +0.8 dBFS** (slightly clipping). Our target: **−12 LUFS, true peak ≤ −1 dBTP**
  (same loudness, no clipping). **Narration only: no SFX, no music** (the user adds their own).
- The reference's voice tone was not auditioned (audio was measured, not listened to).
  Ours is locked to Kokoro `am_michael` (calm, energetic American).

## What we can and cannot match in Blender (be honest in every report)
- Matches well: camera grammar, pacing, cobalt/amber grade, DOF, neon annotations,
  floor-plan shots, ghost shader, phone-UI close-ups, captions, audio loudness, story
  structure.
- Weaker: photoreal humans and fur animals (the reference looks like a real-time
  engine with film-quality characters). Poly Haven has props, materials and HDRIs but
  no characters. The user approved **CC0 character models** (2026-11-28): MakeHuman
  exports for realistic humans, Quaternius/Kenney for stylized people and animals.
  Humans get closer to the reference; animals/fur stay stylized (no photoreal CC0 dog
  verified). MPFB (MakeHuman's Blender add-on) on Blender 5.3 is untested.
- Cost: hair/SSS faces raise render time well above the plain-scene benchmark.
