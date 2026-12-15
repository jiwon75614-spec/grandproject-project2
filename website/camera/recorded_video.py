import json
import os

import cv2
import numpy as np


def detect_cuts(path, cache_path=None, ratio=15.0, min_abs=2.0, min_gap_sec=0.5):
    size = os.path.getsize(path)
    if cache_path and os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as f:
                cached = json.load(f)
            if cached.get("video_bytes") == size:
                return cached["cuts"]
        except (OSError, ValueError, KeyError):
            pass
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    prev = None
    diffs = []
    while cap.grab():
        ok, frame = cap.retrieve()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(frame, (96, 54), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(g - prev).mean()))
        prev = g
    cap.release()
    d = np.array(diffs)
    median = float(np.median(d[1:])) if len(d) > 2 else 0.0
    limit = max(min_abs, ratio * max(median, 1e-3))
    cuts = []
    for i in range(1, len(d)):
        if d[i] >= limit:
            t = round(i / fps, 3)
            if not cuts or t - cuts[-1] >= min_gap_sec:
                cuts.append(t)
    if cache_path:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump({"video_bytes": size, "fps": fps, "median_diff": median, "limit": limit, "cuts": cuts}, f)
    return cuts


def segment_index(cuts, t):
    return sum(1 for c in cuts if c <= t + 1e-6)
