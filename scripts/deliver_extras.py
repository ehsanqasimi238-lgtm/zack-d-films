"""Write the user's sound-design helpers next to a delivered video.

Run (any Python 3, e.g. Blender's): python deliver_extras.py <project_dir> <out_dir>
- captions.srt   : 2-3-word caption chunks from words.json (same chunking rule as the burned-in captions)
- sfx_cues.txt   : one line per shot cut + every word listed in project.json "sfx_cues" (suggestions only;
                   the video itself carries no SFX — the user adds their own)
"""
import json
import os
import sys


def ts(t):
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def main(project_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    words = json.load(open(os.path.join(project_dir, "words.json"), encoding="utf-8"))
    proj = json.load(open(os.path.join(project_dir, "project.json"), encoding="utf-8"))
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        ln = len(" ".join(x["w"] for x in cur))
        if w["w"][-1] in ".?!,:;" or len(cur) >= 3 or (nxt and ln + 1 + len(nxt["w"]) > 20):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    with open(os.path.join(out_dir, "captions.srt"), "w", encoding="utf-8") as f:
        for k, ch in enumerate(chunks, 1):
            t1 = chunks[k][0]["t0"] if k < len(chunks) else ch[-1]["t1"] + 0.3
            text = " ".join(x["w"].strip(".,!?;:\"") for x in ch)
            f.write(f"{k}\n{ts(ch[0]['t0'])} --> {ts(min(t1, ch[-1]['t1'] + 0.3))}\n{text}\n\n")
    rows = []
    for spec, name in proj.get("shots", []):
        t = float(spec) if isinstance(spec, float) else (words[int(spec)]["t0"] if int(spec) < len(words) else 0.0)
        rows.append((t, f"cut -> {name}", "(whoosh/transition if you like)"))
    for idx, idea in proj.get("sfx_cues", []):
        if idx < len(words):
            rows.append((words[idx]["t0"], f"word '{words[idx]['w']}'", idea))
    rows.sort(key=lambda r: r[0])
    with open(os.path.join(out_dir, "sfx_cues.txt"), "w", encoding="utf-8") as f:
        f.write("# Sound-effect cue suggestions (the video itself has narration only).\n")
        f.write("# time    | where            | idea\n")
        for t, where, idea in rows:
            f.write(f"{t:7.2f}s | {where:<16} | {idea}\n")
    print("EXTRAS_OK", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
