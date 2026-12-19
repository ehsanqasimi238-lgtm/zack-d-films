"""Compute the render job matrix (<= 20 chunks) for a project. Writes to $GITHUB_OUTPUT."""
import json
import math
import os
import re
import sys

project, profile = sys.argv[1], sys.argv[2]
profiles = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "profiles.json")))
if not re.fullmatch(r"[A-Za-z0-9_-]+", project) or profile == "default" or profile not in profiles:
    sys.exit("invalid project or profile")

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
proj = json.load(open(os.path.join(root, "projects", project, "project.json")))
prof = json.load(open(os.path.join(root, "profiles.json")))[profile]
if not 1 <= proj["duration_s"] <= 60:
    sys.exit("duration_s must be within 1-60 s")

fps = prof["render_fps"]
frames = round(proj["duration_s"] * fps)
n_chunks = max(1, min(60, int(prof.get("chunks", proj.get("chunks", 20)))))  # >20 queues behind the free-plan concurrency limit
chunk = math.ceil(frames / n_chunks)
include, idx, s = [], 0, 1
while s <= frames:
    e = min(s + chunk - 1, frames)
    include.append({"idx": idx, "start": s, "end": e})
    s, idx = e + 1, idx + 1
only = [int(x) for x in re.findall(r"\d+", os.environ.get("ONLY_CHUNKS", ""))]
if only:  # partial re-render: keep chunk boundaries identical, render only the listed indexes
    include = [c for c in include if c["idx"] in only]
    if not include:
        sys.exit("only_chunks matched no chunk")
    split = max(1, int(os.environ.get("SPLIT") or 1))
    if split > 1:  # heavy scenes: cut each re-rendered chunk into sub-jobs chunk_NNNN_a/b/c (sorted order = time order)
        sub = []
        for c in include:
            n = c["end"] - c["start"] + 1
            step = math.ceil(n / split)
            for k in range(split):
                s0 = c["start"] + k * step
                if s0 > c["end"]:
                    break
                sub.append({"idx": c["idx"], "sub": "_" + "abcdefgh"[k], "start": s0, "end": min(s0 + step - 1, c["end"])})
        include = sub
for c in include:
    c.setdefault("sub", "")

with open(os.environ["GITHUB_OUTPUT"], "a") as f:
    f.write(f"matrix={json.dumps({'include': include})}\nfps={fps}\nframes={frames}\n")
print(f"{project}/{profile}: {frames} frames @ {fps} fps in {len(include)} chunks of <= {chunk}")
