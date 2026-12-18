# zack D films — project notes for Claude

This folder is the production repo for Zack D Films-style 3D shorts made in Blender
(GitHub: `ehsanqasimi238-lgtm/zack-d-films`). Use the `zack-d-films-blender` skill for every
video and follow its **USER RULES** and `ZACK_GRAMMAR.md` (both in this folder and in the
installed skill).

## The user's locked rules (short version)
- Talk to the user in **Persian (Farsi)**, simply and step by step; they are not technical.
- The user gives the **title/topic**. Length **30–35 s**, never under 30 s.
- **No camera shake**, no whips, no crash-zoom snaps — smooth moves only.
- **No music, no SFX except a soft whoosh on zoom-in/zoom-out moves** (2026-12-18). Topic must
  score 8–9/10 after 10–15 scoring rounds; storyboard is sent before any Blender build. Deliver
  `narration.wav`, `captions.srt`, `sfx_cues.txt` with the MP4 (`scripts/deliver_extras.py`).
- **Realistic characters**: MakeHuman (MPFB) CC0 humans from the kit release; animals built
  with real fur (`projects/CONTENT-20261218-0001/realcat.py`). Original designs only.
- Story format and quality bar: third-person creepy fiction with one twist (see
  `ZACK_GRAMMAR.md` → "Production bar"); aim to beat Zack D Films on quality.
- Order of approvals: script → storyboard → character tests → voice → final cloud render.

## Machine notes
- Portable git/gh: `%LOCALAPPDATA%\Programs\MinGit\cmd` and `%LOCALAPPDATA%\Programs\gh\bin`
  (prepend to PATH in each PowerShell call). No winget, no system Python, no FFmpeg locally.
- Blender 5.3 via MCP; run Python helpers inside Blender. Never leave the user's Blender on a
  test scene; save `.blend` into the project folder.
- Network to GitHub file hosts is slow: download big files in 1 MB ranged `curl.exe -r` pieces,
  verify SHA-256 from the release asset digest.
- Finished video 1: `videos/CONTENT-20261218-0001_shadow.mp4` (+ `_extras/`).
