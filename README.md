# zack-d-films-blender

Zack D Films-style 3D animated myth-busting shorts, made entirely with free tools:

- **Blender 5.x** for scenes, characters, animation and rendering (driven by Claude over MCP)
- **Poly Haven** (CC0) for every material, HDRI and realistic prop
- **Kokoro-82M** for a local American-English voiceover (`am_fenrir`)
- **faster-whisper** for word timing, **FFmpeg** for the final mix
- Output: 1080×1920, 60 fps, H.264/AAC MP4, published as a GitHub Release

The full pipeline is in [SKILL.md](SKILL.md).

## Setup

Nothing heavy runs on the author's laptop. Rendering, voice (Kokoro), word timing (Whisper) and FFmpeg all run on GitHub Actions (free for public repos). `requirements.txt` is installed on the runner, not locally.

Run the speed benchmark: Actions tab → **benchmark** → Run workflow.

Videos are 20–35 s, 1080×1920, 60 fps.

## Layout

- `SKILL.md`: the production pipeline (phases, gates, QC)
- `scripts/voice_kokoro.py`: narration from a one-beat-per-line script
- `scripts/word_timing.py`: word timestamps for the beat map
- `projects/<CONTENT-ID>/`: one folder per short (script, shot plan, Blender build scripts, credits)

Renders, audio, textures and `.blend` files are gitignored. Each final video is attached to a GitHub Release.
