---
name: zack-d-films-blender
description: >
  End-to-end pipeline for Zack D Films-style 3D animated myth-busting shorts,
  built 100% in Blender (no Higgsfield, no paid generators). Use whenever the
  user asks for a "Zack D Films style short", "Zack-style video", a 3D animated
  "what really happened" / hidden-mechanism vertical short, or "make me a Zack
  short". Topic research → curiosity-loop script → timed shot plan → Blender
  asset library (Poly Haven CC0 materials/HDRIs/models) → in-camera animation
  with glowing green/red annotations → free local American voiceover (Kokoro)
  → FFmpeg mix → 1080×1920 60 fps MP4 delivered as a GitHub Release.
---

# zack-d-films-blender

Recreates the Zack D Films production line in one Claude chat, driving the
user's live Blender over MCP. Five acts, in order: **SCRIPT → VISUALS →
ANIMATION → VOICE → EDIT.** Every project lives in this GitHub repo.

> Execute Phases 1→9 IN ORDER. Each phase ends in a GATE. The only stops for
> the user are GATE 1 (topic pick) and GATE 3 (script lock).

## USER RULES — LOCKED (2026-12-18, this user; override everything below)

These come from the user's review of the first video ("Your Shadow Stopped
Following You", CONTENT-20261218-0001). Where any later section disagrees,
these win.

1. **Length 30–35 s, never under 30 s.** Script ≈ 85–95 words at the Kokoro
   pace measured on video 1 (am_fenrir 0.94 spoke 81 words in 22.9 s ≈ 3.5
   words/s, much faster than the 2.7 w/s planning figure). Plan ~100 words for
   a 30 s target, then check the real narration length before rendering; if
   it is under 30 s, lengthen the script (add a clue beat), never stretch audio.
2. **No camera shake, no handheld jitter, no whip pans, no crash-zoom snaps.**
   Smooth, slow push-ins / dollies / orbits only. `povkit.cam_shot` enforces
   this unless `K.G["handheld"] = True` (never set it unless the user asks).
3. **No sound effects except a soft whoosh on zoom-in / zoom-out moves**
   (updated 2026-12-18). No music, no hits, thuds, creaks or stingers; the
   user adds the rest. `project.json` `"sfx"` may contain ONLY `"whoosh"`
   entries, each placed on a shot that starts with a smooth push-in or
   pull-out (0.4–0.6 s, level ≤ 0.3, ducked under the voice).
4. **Realistic characters, not shapes.** People = MPFB/MakeHuman CC0
   characters from the kit release (`K.char(id, tag)`, rigged; posed with
   `K.aim/turn/pose_key`), cleaned of printed logos. Animals = built in
   Blender with real fur (see `projects/CONTENT-20261218-0001/realcat.py`:
   metaball body + Geometry-Nodes fur as thin mesh strands). Original designs
   only: take *style* inspiration from references, never copy a specific
   character's look.
5. **Behave like Zack D Films**: follow [ZACK_GRAMMAR.md](ZACK_GRAMMAR.md)
   (studied from the channel; third-person past-tense fiction, strange
   premise in sentence 1, one reframing twist, stop on the twist, calm camera,
   sentence-case captions, no top hook text). It overrides STYLE.md's
   second-person format. Stories stay original.
6. **Show before heavy work**: script approval → storyboard (one test frame
   per shot, with timing + line) → character test renders → voice approval →
   only then the final cloud render.
7. **The user gives the title/topic.** Skip Phase 1 research unless asked.
8. **Talk to the user in Persian (Farsi), simply and step by step**; they are
   not technical. Narration stays American English.
9. **Quality bar = better than Zack D Films.** Every video must meet the
   "Production bar" in [ZACK_GRAMMAR.md](ZACK_GRAMMAR.md): one smooth motivated
   camera move per shot (push-in / crane reveal / parallax dolly / slow orbit,
   rack focus with foreground occlusion, 14–20 mm low angles + 85–100 mm macro
   inserts), motivated key + cool fill + rim lighting with haze, dressed sets,
   acting characters (faces, blinks, hands on props, physical reactions on
   their words), animals that act, rendered motion blur (180°), DOF, AgX, bloom.
   Before the final render, check the storyboard against that list and fix
   any shot that fails it.
10. **Precise voice-over**: Kokoro `am_fenrir` speed ≈ 0.86–0.9 (calm,
    ominous), −14 LUFS, true peak ≤ −1 dBTP, no SFX/music. Shots, captions and
    character beats are keyed to Whisper word times (±2 frames). Captions in
    sentence case as spoken; `"hook_text": ""` (no top title text).
11. **Delivery package** (in `videos\<CONTENT-ID>_<slug>\`): `final.mp4`,
    clean `narration.wav`, `captions.srt` (from words.json) and
    `sfx_cues.txt` (timestamped sound-effect suggestions for the user's own
    SFX pass). Make them with `scripts/deliver_extras.py <project_dir>
    <out_dir>` (runs in Blender's Python; add `"sfx_cues": [[word_index,
    "idea"], …]` to project.json for word-level ideas). Send the MP4 in chat;
    list the other files.

### Hard-won technical notes (Blender 5.3 + this machine)
- Geometry-Nodes **hair curves do not render** (Cycles or EEVEE) on this
  build; convert strands to mesh with Curve to Mesh (3-sided profile, Scale =
  Radius) and shade with Principled BSDF (+ sheen).
- Lamp shadows that must read (silhouettes, ears): point light radius ≤ 4 mm;
  a 15 mm source blurs a 7× projected shadow into a blob.
- Metaballs at threshold 0.6 show ~0.4× the element radius; scale radii ~1.8×.
- Never switch the user's Blender window to a test scene and leave it there;
  build into scene `SHADOW`-style names, switch back in `finally`, and save
  the `.blend` into the project folder.
- Cloud voice: `torch==2.8.0` pinned in produce.yml (newer torch broke
  spaCy). Run `stage=voice` first, let the user approve, commit
  `narration.wav` + `words.json` + `duration_s`, then run `stage=all`.
- This user's network to GitHub file hosts is slow and drops long
  connections: download big files with ranged 1 MB `curl.exe -r` pieces and
  verify the SHA-256 from the release asset `digest`.
- Deliver the MP4 to `<project folder>\videos\<CONTENT-ID>_<slug>.mp4`.

## Runtime contract (LOCKED)

| Job | Tool | Never use |
|---|---|---|
| 3D scenes, characters, animation, render | **Blender 5.x via MCP** (`execute_blender_code`, `look`, `get_scene_info`) | Higgsfield, any cloud video model |
| Materials, HDRIs, realistic props | **Poly Haven only** (CC0) — `search_assets`/`import_asset` with `source:"polyhaven"`, or direct download from `api.polyhaven.com` if the MCP library is switched off | Sketchfab, `generate_3d` (unless the user asks) |
| Characters / animals | **CC0 only** (user-approved 2026-11-28): MakeHuman exports (realistic humans), Quaternius, Kenney, Poly Pizza filtered to `CC0`. Check each asset's licence page and log its URL in `CREDITS.md` | Mixamo, any CC-BY, "free for personal use" |
| Narration | **Kokoro-82M** (Apache-2.0, local, free) — American English, voice `am_fenrir` (speed 0.94), energetic storyteller delivery matched to the 12 reference shorts | Paid TTS, cloned voices from third parties |
| Word timing | **faster-whisper** (local) | — |
| Assembly / mix / QC | **FFmpeg + FFprobe** (local) | — |
| Storage / delivery | **GitHub** — public repo, one folder per project, final MP4 as a Release asset | Committing MP4s into git history |

- **Format:** 1080×1920 (9:16), **60 fps**, MP4, H.264 + AAC, **30–35 s**
  (never under 30 s; see USER RULES). Verify with FFprobe after render; never trust the requested
  settings alone.
- **Before starting any task, state the estimated time first.** **Token
  budget per video: 100k–200k Claude tokens, hard max 200k (floor ≈ 50k).**
  State the planned budget up front, work lean (batch tool calls, filter
  logs, view few frames), warn at ≈150k, stop and ask before exceeding 200k,
  and report approximate usage when the video is done.
- **100% Blender visuals (user requirement):** every pixel comes from a
  Blender render of scenes we build; assets are CC0 imports. No AI
  image/video generators, no other 3D/game engines, no `generate_3d`.
  Captions are Blender text objects, not post overlays. Allowed non-Blender
  tools are for non-picture work only: Kokoro (voice), Whisper (timing),
  FFmpeg (join/mix/encode). The `fast` profile's FFmpeg in-between frames
  are the one exception; use `quality` (every frame rendered) when the user
  wants strictly Blender-only frames.
- **Zero local load / 0% C drive:** all heavy work (Blender render, Kokoro,
  Whisper, FFmpeg) runs on **GitHub Actions** (free for public repos). Do not
  pip-install the voice stack or render on the user's laptop; do not write
  caches or renders to C:. The only local write is the final MP4 (below).
- **Engine:** read valid engine identifiers at runtime, assign inside
  `try/except TypeError`. Cloud runners have no GPU. **Measured by
  `benchmark.yml` (4-vCPU runner, 1080×1920, trivial scene, one frame):
  Cycles CPU 32 spp + denoise = 61 s/frame; EEVEE under `xvfb-run` = 111
  s/frame; later sustained runs: 32 spp 59 s, 16 spp 40 s, 8 spp 25.5 s;
  FFmpeg 30→60 fps interpolation ≈ 73 s per 300 output frames.** So default
  to **Cycles CPU, low samples + denoise**. A 30 s
  60 fps short is 1800 frames ≈ 30 runner-hours, split into a job matrix of
  ≤20 chunks (≈1.5–2 h wall for simple scenes, more for rich ones) and
  stitched in a final job. Re-measure with the real scene on the first
  chunk and update the estimate before promising a finish time.
- **Profiles (`profiles.json`): PERMANENT DEFAULT = `quality`** (every frame
  rendered by Blender at true 60 fps, 32 spp; the user's permanent decision —
  never switch to `fast` unless they explicitly ask again). `fast` is
  optional only: Cycles CPU 16 spp +
  denoise, low bounces, **render at 30 fps (motion blur on), then FFmpeg
  `minterpolate` to 60 fps in Phase 8**. The file is true 60 fps H.264/AAC
  but half the frames are synthesized; say so in the report. `quality` =
  32 spp, every frame rendered at 60 fps (the default). Shot
  timecodes are in seconds, so both profiles share the same plan. Frames per
  10 s block = `render_fps × 10`.
- **Production engine:** Actions → **produce** (`project`, `profile`,
  `release`) runs voice (Kokoro + Whisper), the ≤20-way parallel Cycles
  render, FFmpeg join/interpolate/mix/loudnorm and a QC gate, then
  optionally a GitHub Release. Verified end-to-end on `DEMO-0001`
  (2026-11-28). A project is `projects/<ID>/{project.json, script.txt,
  build.py}`; `build.py` defines `build(profile, fps)` that creates the
  whole scene from scratch; use `scripts/polyhaven.py` for CC0 materials and
  HDRIs. Not built yet: caption renderer, floor-plan/phone-UI/ghost kits,
  characters (see the gaps list in the memory/README).
- **Time estimates are estimates** until measured by a real Actions run.
- **Shader nodes by type, never by name** (names are localized):
  `next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")`.
  Colors go on node inputs, not `material.diffuse_color`.
- **Characters never talk.** No lip-sync. They emote and gesture only
  (pose + shape keys). The narrator is external.
- **No on-screen words** in renders; annotations are shapes. No real brand /
  studio / IP names or logos.
- **Never expose tool names, phase names or internals in chat.** The user sees
  creative substance and the two approval gates.
- **Licensing:** log every Poly Haven asset id in
  `projects/<ID>/CREDITS.md` (CC0, credit appreciated, not required).

## Project layout (source of truth, committed at every gate)

```
projects/<CONTENT-YYYYMMDD-NNNN>/
├── manifest.json      # style formula, asset ids, per-block status, voice, beat map, edit map
├── script.md          # locked narration (GATE 3)
├── scene_plan.md      # timed shot list per 10 s block (GATE 4)
├── build/             # Blender Python: assets.py, block01.py … (rebuilds the scene from zero)
├── edit_map.json      # punch-ins / shakes (if any post-side)
├── CREDITS.md         # Poly Haven asset ids
└── (gitignored) renders/, audio/, textures/, *.blend
```
The `.py` build scripts are committed; heavy binaries are not. A scene must be
reproducible from `build/` + Poly Haven ids alone.

## STYLE OVERRIDE
Read [STYLE.md](STYLE.md) before Phase 3. It was measured from the user's
reference short and wins over the house formula below wherever they differ
(POV second-person clue-chain format, ~1.3 s shots, cobalt/amber grade, neon
red/green annotations, 2–3-word captions at ≈78% height, −12 LUFS audio).
Diegetic text on phone/screens is allowed; nothing else is written in-frame
except captions. Stories are always original; never copy the reference's plot.

## The house formula (what makes it "a Zack video")

1. **Curiosity loop script** — opens a question, closes it in the last line
   with a reframing kicker.
2. **Perfect consistency** — every recurring person/object/place is built
   ONCE as a Blender collection in the asset library and *instanced* in every
   shot. Same mesh, same material, every time.
3. **Signature 3D look** — glossy stylized-realistic: Poly Haven PBR
   materials, warm low sun (Sun lamp ~4–5 strength, warm tint), cobalt sky
   (Poly Haven clear-sky HDRI), soft AO, filmic/AgX view transform, slight
   bloom.
4. **Glowing annotations** — neon-green emissive outlines/arrows/rectangles
   for "look here / how it works"; red dashed trajectories, red glowing
   cracks and red impact bursts for danger/physics. Built as curve/mesh
   objects with Emission shaders + compositor Glare (bloom).
5. **One recognizable narrator voice** — locked Kokoro voice for the channel.
6. **Zoom-ins** done **in-camera** as slow focal-length push-ins — no
   post-upscale, so no pixelation. **No screen shake** (USER RULES).

## PIPELINE

### Phase 1 — RESEARCH
Skip if the user named a topic. Otherwise 2–3 web searches for what is hot
this week; for each anchor find a history/science story with (a) a myth
everyone believes, (b) a documented "actually…" angle, (c) strong physical /
visual potential. Present **3–5 options**, one line each:
`**Topic** — why it's hot now + the hidden angle`. Wait.
**GATE 1:** a picked topic.

### Phase 2 — ANGLE
One sentence: *"Everyone believes X — but [experts] now think Y, and the real
mechanism is Z."* It must flip the familiar story. Every factual claim must
be sourceable; note sources in `script.md`.
**GATE 2:** an angle with a genuine, verifiable flip.

### Phase 3 — SCRIPT (curiosity loop)
- Length **30–35 s** (never under 30 s) ≈ **95–110 words** at the measured
  Kokoro pace (~3.3–3.5 words/s incl. pauses); never exceed 35 s.
- 5 beats: **Myth → Twist → Mechanism A → Mechanism B → Kicker.**
- Rewrite pass: cut hedges, concretize numbers, kill adjectives that don't
  render, natural American English, short spoken sentences, one beat per line.
Show it in chat and ask one approve/tweak question.
**GATE 3:** approved script → commit `script.md`. Hands-off from here.

### Phase 4 — SCENE PLAN
Blocks of 10 s (N = ceil(duration/10)), **6–9 hard cuts per block**
(~1.0–1.6 s per shot). Per shot:
`[t0–t1] SIZE/ANGLE — subject + action — annotation — assets — camera move`.
Rules: vary size + angle on every cut; ≥1 MACRO eye/detail shot; ≥1 gag beat
(vanish-poof, deadpan reveal); green/red annotation grammar; every shot names
its roster assets. Also write the **asset roster**: every character, object,
environment in ≥2 shots, plus damage/wear states (intact / cracked /
breached). Post the plan as a compact table, commit, proceed.
**GATE 4:** every block has timed shots; every shot maps to roster assets.

### Phase 5 — ASSET LIBRARY (the consistency backbone)
1. **Look key** — one scene setup: HDRI + sun + color management + bloom +
   ground material, rendered as one 9:16 still. Save its settings in
   `manifest.json` as the locked style formula; every block reuses them.
2. **Roster assets** — one collection per entry (`ASSET_<name>`):
   - people / animals → **CC0 rigged models first** (MakeHuman export for
     realistic humans; Quaternius or Kenney for stylized people and animals),
     dressed/retextured with Poly Haven fabrics; build from primitives only
     if no CC0 model fits. Never use a model whose licence you could not
     confirm as CC0. Full-body turnaround still for QC;
   - props → Poly Haven model if a fitting one exists, else modeled, always
     Poly Haven PBR materials; scale by `world_bounding_box`, sit on ground;
   - environments → Poly Haven HDRI + textured ground/walls (`min_size_m ≥ 2`
     so textures don't visibly tile); **empty plates, no characters**;
   - damage states → separate collections derived from the base asset
     (boolean cracks, displaced pieces), never a fresh remodel.
3. `look` at each asset, fix drift, write ids to `CREDITS.md`, commit
   `build/assets.py`.
**GATE 5:** every roster entry exists as a collection. Never animate with a
missing asset.

### Phase 6 — ANIMATION (one Blender scene per block)
For each block write `build/blockNN.py` that:
- links/instances only the roster collections that block shows;
- creates one camera per shot and binds them to **timeline markers**
  (`marker.camera`) for hard cuts at the planned timecodes (60 fps);
- keyframes character poses/emotes (no mouth sync), object physics beats,
  annotation reveals (emission strength / curve bevel-factor build-on);
- adds camera energy: whip-ins, crash zooms (focal-length keys), noise-
  modifier shake on impact beats and block boundaries;
- renders to a **PNG sequence** in `renders/blockNN/` with
  `use_overwrite=False` + `use_placeholder=True` (crash-safe resume: a
  restart skips finished frames).
Preview first at 25–35 % resolution and `look` at key frames; full render
only after the preview passes QC (style match vs look key, aspect, cut count).
Record each block's status in `manifest.json`; commit the build script.
**GATE 6:** all N blocks rendered, frame count = `render_fps × 10` per block
(300 in `fast`, 600 in `quality`), no gaps.

### Phase 7 — VOICE (one continuous take)
- Kokoro, `lang_code="a"` (American English), voice **`am_michael`**
  (calm, confident, warm). Channel-locked once chosen; alternatives:
  `am_fenrir` (more punch), `af_heart` (female, top-graded).
- `python scripts/voice_kokoro.py projects/<ID>/script.md projects/<ID>/audio/narration.wav`
  — one beat per line; the script inserts short natural pauses between beats.
- Target length N×10 − 1.5 s. Adjust Kokoro `--speed` within 0.92–1.08 or
  tighten a line and regenerate. **Never time-stretch audio.**
- `python scripts/word_timing.py …/narration.wav …/audio/words.json`, then
  derive the **beat map** (timestamp of every beat keyword) into the manifest.
**GATE 7:** one narration ≤ N×10 s, words.json, beat map.

### Phase 8 — EDIT
1. Encode each block's PNG sequence → `blockNN.mp4` (`render_fps`, H.264).
2. Concat blocks (re-encode, uniform fps). In `fast`, run the profile's
   `minterpolate` filter once on the stitched video to reach 60 fps, then
   sample frames at every cut timecode and at fast-motion beats to check
   for ghosting; if a cut ghosts, re-render that block at 60 fps.
3. Punch-ins/shakes are already in-camera; only add post punches if a beat
   moved after voice timing (keep scale ≤ 1.06 to avoid softness).
4. Lay narration from t=0; **no SFX, no music** (the user adds their own);
   `loudnorm=I=-12:TP=-1.0:LRA=4`; trim to narration end + 0.4 s.
   Output `final.tmp.mp4` → validate → rename `final.mp4`.
5. **QC probe:** 1080×1920, 60 fps, H.264, AAC present, duration ≈ narration
   + tail, no black/frozen frames (sample frames with `look` or FFmpeg
   `blackdetect`/`freezedetect`).
**GATE 8:** one validated `final.mp4`.

### Phase 9 — DELIVER (GitHub)
Commit all text artifacts, then
`gh release create <CONTENT-ID> renders/final.mp4 --title "<title>" --notes-file projects/<ID>/script.md`
(from the Actions job), then download that one MP4 into
`C:\Users\Hp Pro Book\Documents\Dush Fable 3D Blender videos\<CONTENT-ID>.mp4`
(`gh release download`), check it with FFprobe, and hand the user both the
Release URL and the local path. **For this user** the local path is
`C:\Users\Zahra Jan\zack D films\videos\<CONTENT-ID>_<slug>.mp4` and the repo is
`ehsanqasimi238-lgtm/zack-d-films` (portable git/gh in `%LOCALAPPDATA%\Programs`).

### After delivery
Offer (one line each, never run unasked): YouTube title/description/hashtags
pass; a Cycles re-render of the hero shot; saving the style+voice as the
channel profile.

## RETRY LADDER (Blender failures)
1. Python error → read the traceback, fix the build script, rerun that block
   only (finished frames are skipped).
2. Look drift → re-apply the locked style formula from the manifest.
3. Render too slow → lower EEVEE samples, disable raytracing on that block,
   simplify volumetrics; never drop below 1080×1920 / 60 fps for the final.
4. Never drop a block, never leave a gap. After ~8 attempts on one block,
   stop and surface it.

## FINAL QC CHECKLIST
- [ ] One 1080×1920, 60 fps, H.264/AAC MP4; narration synced; no dead air > 1 s.
- [ ] Every recurring element identical across blocks (same collection).
- [ ] Annotations: green = reveal, red = danger/physics; no on-screen words.
- [ ] ≥1 macro detail shot; ≥1 gag beat; kicker closes the loop.
- [ ] Zoom-ins on reveals; shakes on impacts/boundaries; no pixelated zooms.
- [ ] All materials/HDRIs from Poly Haven, logged in CREDITS.md.
- [ ] No brand/IP names; characters never lip-sync; no Higgsfield anywhere.
- [ ] Everything committed; final MP4 attached to a GitHub Release.
