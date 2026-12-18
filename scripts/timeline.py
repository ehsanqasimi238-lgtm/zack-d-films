"""Narration timeline shared by project build scripts (inside Blender) and the SFX synth.

- load(): aligns the exact script tokens (script.txt) to faster-whisper word times
  (words.json) with difflib, so captions show the user's words even where Whisper
  spells them differently ("nine-ten" vs "9:10"); unmatched tokens are interpolated.
- shot_times(): resolves project.json "shots" ([spec, name], spec = float seconds or
  int script-word index) into {name: (t0, t1)}. Pure Python, no bpy.
"""
import difflib
import json
import os
import re


def _n(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def tokens(project_dir):
    with open(os.path.join(project_dir, "script.txt"), encoding="utf-8") as f:
        return [w for ln in f if ln.strip() and not ln.lstrip().startswith("#") for w in ln.split()]


def load(project_dir, words_path=None):
    toks = tokens(project_dir)
    with open(words_path or os.path.join(project_dir, "words.json"), encoding="utf-8") as f:
        ws = json.load(f)
    t = [[None, None] for _ in toks]
    sm = difflib.SequenceMatcher(None, [_n(x) for x in toks], [_n(w["w"]) for w in ws], autojunk=False)
    for b in sm.get_matching_blocks():
        for k in range(b.size):
            t[b.a + k] = [ws[b.b + k]["t0"], ws[b.b + k]["t1"]]
    end = ws[-1]["t1"] if ws else 0.0
    i = 0
    while i < len(toks):
        if t[i][0] is not None:
            i += 1
            continue
        j = i
        while j < len(toks) and t[j][0] is None:
            j += 1
        a = t[i - 1][1] if i else 0.0
        b = t[j][0] if j < len(toks) else end
        step = max(b - a, 0.05) / (j - i)
        for k in range(i, j):
            t[k] = [a + step * (k - i), a + step * (k - i + 1)]
        i = j
    return [{"w": w, "t0": round(x[0], 3), "t1": round(x[1], 3)} for w, x in zip(toks, t)]


def shot_times(proj, words, min_len=0.45):
    starts = []
    for spec, _ in proj["shots"]:
        s = float(spec) if isinstance(spec, float) else max(0.0, words[int(spec)]["t0"] - 0.04)
        starts.append(0.0 if not starts else max(s, starts[-1] + min_len))
    dur = float(proj["duration_s"])
    names = [n for _, n in proj["shots"]]
    return {n: (starts[i], starts[i + 1] if i + 1 < len(starts) else dur) for i, n in enumerate(names)}
