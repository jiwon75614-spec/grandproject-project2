"""28 Nov 2026 field evaluation (70 ten-minute pairs) — Final deployed pooled HGB model + 95% CIs.

Reproduces Report Table 4 ("Final model" row) and Table 5 (Zoo, 28 Nov paired Brier differences):
- Scene & pair construction: identical to evaluation/field_first_model/field_eval_deployed.py
  (field_labels_1128.csv -> field_eval.build -> predict.prepare -> predict.make_pairs, n = 10 min).
- Final pooled model: reads the exported 300-tree JSON (porcupine-hgb-model.json, 4 zone states
  with hidden zones pooled and crowd input removed) from website/shared/porcupine-hgb-model.json
  (or a local porcupine-hgb-model.json if present).
- Baselines:
  (1) Persistence: 1 if visible now, else 0
  (2) Constant: synthetic v2 training-set average visibility rate (~29.6%)
  (3) First model: earlier five-state deployed model (porcupine_predictor_v2_nocrowd.js)
- 95% CI: moving-block bootstrap (block length L = 10 min, B = 10,000 resamples, seed = 0)
  plus sensitivity checks for L = 5, 20 and 1 (i.i.d.), matching field_eval_deployed.py.

Run from the repository root or inside evaluation/field_pooled_model/:
    python evaluation/field_pooled_model/field_eval_pooled.py
"""
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIRST_DIR = REPO / "evaluation" / "field_first_model"
WEB_JSON = REPO / "website" / "shared" / "porcupine-hgb-model.json"
WEB_ZIP = REPO / "website" / "SPOT_Website_GitHub_Source.zip"

sys.path.insert(0, str(FIRST_DIR))
import predict as P
import field_eval as F

P.FORECAST_WEATHER_ERR = 0.0
P.FORECAST_TEMP_ERR = 0.0
H = 10
TO_POOLED = np.array([0, 1, 2, 0, 3])  # burrow_entrance(0) & tyre_shelter(3) -> pooled hidden(0)


def load_pooled_model():
    local_json = HERE / "porcupine-hgb-model.json"
    if local_json.exists():
        return json.loads(local_json.read_text(encoding="utf-8"))
    if WEB_JSON.exists():
        return json.loads(WEB_JSON.read_text(encoding="utf-8"))
    with zipfile.ZipFile(WEB_ZIP, "r") as zf:
        raw_bytes = zf.read("SPOT_Website/shared/porcupine-hgb-model.json")
    return json.loads(raw_bytes.decode("utf-8"))


def load_first_model():
    src = (FIRST_DIR / "porcupine_predictor_v2_nocrowd.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"globalThis\.PORCUPINE_MODEL = (\{.*?\});\n", src, re.S).group(1))


def raw_score(model, x):
    s = model["baseline"]
    for tree in model["trees"]:
        i = 0
        while True:
            f, thr, miss_left, l, r, leaf, val = tree[i]
            if leaf:
                s += val
                break
            v = x[f]
            i = (l if miss_left else r) if (v is None or np.isnan(v)) else (l if v <= thr else r)
    return s


def flat_pooled(p, feats):
    X = pd.DataFrame(index=p.index)
    for col, pre in (("zA", "zA"), ("zB", "zB"), ("prev_zA", "prev")):
        mapped = TO_POOLED[p[col].to_numpy(dtype=int)]
        for i in range(4):
            X[f"{pre}_{i}"] = (mapped == i).astype(float)
    for col, pre in (("w_now", "wnow"), ("w_arr", "warr")):
        for i in range(3):
            X[f"{pre}_{i}"] = (p[col] == i).astype(float)
    for c in ["dwell", "hour", "n", "temp_now", "humid_now", "light_now",
              "temp_arr", "to_sunset", "to_feed", "recent_vis", "weekend"]:
        X[c] = p[c].astype(float)
    return X[feats]


def flat_five_state(p, feats):
    X = pd.DataFrame(index=p.index)
    for col, pre, k in (("zA", "zA", 5), ("zB", "zB", 5), ("prev_zA", "prev", 5), ("w_now", "wnow", 3), ("w_arr", "warr", 3)):
        for i in range(k):
            X[f"{pre}_{i}"] = (p[col] == i).astype(float)
    for c in ["dwell", "hour", "n", "temp_now", "humid_now", "light_now",
              "temp_arr", "to_sunset", "to_feed", "recent_vis", "weekend"]:
        X[c] = p[c].astype(float)
    return X[feats]


def brier(y, q):
    return float(np.mean((q - y) ** 2))


def acc(y, q):
    return float(np.mean((q > 0.5) == y))


def confusion_and_f1(y, q):
    yh = (q > 0.5).astype(int)
    tp = int(((yh == 1) & (y == 1)).sum())
    fp = int(((yh == 1) & (y == 0)).sum())
    fn = int(((yh == 0) & (y == 1)).sum())
    tn = int(((yh == 0) & (y == 0)).sum())
    f1 = (2.0 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 0.0
    return tp, fp, fn, tn, f1


def block_boot(d, L, B=10000, seed=0):
    rng = np.random.default_rng(seed)
    n = len(d)
    if L == 1:
        idx = rng.integers(0, n, (B, n))
    else:
        k = int(np.ceil(n / L))
        starts = rng.integers(0, n - L + 1, (B, k))
        idx = (starts[:, :, None] + np.arange(L)).reshape(B, -1)[:, :n]
    m = d[idx].mean(axis=1)
    return np.percentile(m, [2.5, 97.5])


def main():
    m_pooled = load_pooled_model()
    m_first = load_first_model()

    lab = pd.read_csv(FIRST_DIR / "field_labels_1128.csv", encoding="utf-8-sig")
    df = P.prepare(F.build(lab))
    pairs = P.make_pairs(df, 0)
    V = P.VISIBLE
    pairs["vis_now"] = ((V[pairs.zA.values] == 1) | (V[pairs.zB.values] == 1)).astype(int)
    t = pairs[pairs.n == H].reset_index(drop=True)
    assert len(t) == 70, f"Expected 70 pairs, got {len(t)}"

    X_pooled = flat_pooled(t, m_pooled["features"])
    X_first = flat_five_state(t, m_first["features"])
    p_pooled = 1.0 / (1.0 + np.exp(-np.array([raw_score(m_pooled, r) for r in X_pooled.values])))
    p_first = 1.0 / (1.0 + np.exp(-np.array([raw_score(m_first, r) for r in X_first.values])))

    tr = P.make_pairs(P.prepare(pd.read_csv(FIRST_DIR / "fake_porcupine_log_v2.csv")), 0)
    base_rate = float(tr.target.mean())

    y = t.target.values.astype(float)
    b_pers = t.vis_now.values.astype(float)
    b_rate = np.full(len(y), base_rate)

    t["p_pooled"] = p_pooled
    t["p_first_model"] = p_first
    t["p_persistence"] = b_pers
    t["p_constant"] = b_rate

    rows = []
    for name, q in [
        ("Final model: HGB pooled (no crowd)", p_pooled),
        ("First model: HGB five-state (no crowd)", p_first),
        ("Persistence (now = later)", b_pers),
        ("Constant (training mean 29.6%)", b_rate),
    ]:
        tp, fp, fn, tn, f1 = confusion_and_f1(y, q)
        rows.append({
            "method": name,
            "n": len(y),
            "accuracy_pct": round(acc(y, q) * 100, 1),
            "brier": round(brier(y, q), 3),
            "brier_4dp": round(brier(y, q), 4),
            "f1": round(f1, 3),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        })

    ci_rows = []
    for name, q in [
        ("Persistence", b_pers),
        ("Constant (29.6%)", b_rate),
        ("First model (five-state)", p_first),
    ]:
        d = (p_pooled - y) ** 2 - (q - y) ** 2
        for L in (10, 5, 20, 1):
            lo, hi = block_boot(d, L, B=10000, seed=0)
            ci_rows.append({
                "baseline": name,
                "block_min": L if L > 1 else "1 (i.i.d.)",
                "diff_brier": round(float(d.mean()), 3),
                "diff_brier_4dp": round(float(d.mean()), 4),
                "ci_95_low": round(float(lo), 3),
                "ci_95_high": round(float(hi), 3),
                "ci_95_low_4dp": round(float(lo), 4),
                "ci_95_high_4dp": round(float(hi), 4),
                "excludes_zero": bool(hi < 0 or lo > 0),
            })

    res_df = pd.DataFrame(rows)
    ci_df = pd.DataFrame(ci_rows)

    pd.set_option("display.width", 220)
    print(f"Field pairs (n={H} min): {len(y)} | Training mean: {base_rate:.4f} | Observed visible: {y.mean():.3f}")
    print("\n--- Table 4 (Zoo, 28 Nov) ---")
    print(res_df.to_string(index=False))
    print("\n--- Table 5 (Paired Brier 95% CIs, B=10,000, seed=0) ---")
    print(ci_df.to_string(index=False))

    t.to_csv(HERE / "field_eval_pooled_pairs.csv", index=False, encoding="utf-8-sig")
    res_df.to_csv(HERE / "field_eval_pooled_results.csv", index=False, encoding="utf-8-sig")
    ci_df.to_csv(HERE / "field_eval_pooled_ci.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
