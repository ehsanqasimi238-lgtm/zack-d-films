"""Measure pace and pitch of narration takes the same way REFERENCE_12.md measured the 12 reference shorts.

    python scripts/voice_measure.py <folder with *.wav>

Prints one line per take: WPM, mean/max word gap, F0 p10/p50/p90 (Hz) and pitch range in semitones, plus the
distance to the reference target (WPM 170, F0 114-265 Hz = 14.6 st, median ~170 Hz). Lower score = closer.
"""
import glob
import math
import os
import sys

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

REF = {"wpm": 170, "p10": 114, "p50": 170, "p90": 265}
model = WhisperModel("base.en", device="cpu", compute_type="int8")


def f0_stats(x, sr):
    hop, win = int(sr * 0.02), int(sr * 0.04)
    fr = x[: len(x) // hop * hop].reshape(-1, hop)
    rms = np.sqrt((fr ** 2).mean(1) + 1e-12)
    thr = np.percentile(rms, 60)
    f0 = []
    lo, hi = int(sr / 350), int(sr / 70)
    for i in np.where(rms > thr)[0][::2]:
        seg = x[i * hop: i * hop + win]
        if len(seg) < win:
            continue
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, "full")[win - 1:]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[0] > 0 and ac[k] / ac[0] > 0.5:
            f0.append(sr / k)
    return [float(np.percentile(f0, q)) for q in (10, 50, 90)] if f0 else [0, 0, 0]


rows = []
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.wav"))):
    x, sr = sf.read(p, dtype="float32")
    if x.ndim > 1:
        x = x.mean(1)
    segs, _ = model.transcribe(p, word_timestamps=True)
    w = [(t.start, t.end) for s in segs for t in s.words]
    span = w[-1][1] - w[0][0]
    gaps = [b[0] - a[1] for a, b in zip(w, w[1:])]
    p10, p50, p90 = f0_stats(x, sr)
    st = 12 * math.log2(p90 / p10) if p10 else 0
    wpm = len(w) / span * 60
    score = abs(wpm - REF["wpm"]) / 10 + abs(st - 14.6) + abs(p50 - REF["p50"]) / 15
    rows.append((score, os.path.basename(p), wpm, float(np.mean(gaps)), max(gaps), p10, p50, p90, st))
for r in sorted(rows):
    print(f"{r[1]:<22} score={r[0]:5.1f} wpm={r[2]:4.0f} gap_mean={r[3]:.3f} gap_max={r[4]:.2f} "
          f"F0={r[5]:.0f}/{r[6]:.0f}/{r[7]:.0f}Hz range={r[8]:.1f}st")
print("REFERENCE              wpm=170 F0=114/170/265Hz range=14.6st")
