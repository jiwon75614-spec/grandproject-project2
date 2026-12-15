"""28 Nov 2026 field detector-error propagation (Appendix D, Tables D2 & D5).

Reproduces Report Appendix D Table D2 (earlier five-state deployed model on the 70 field pairs)
and Table D5 (per-scene detector confusion matrix with and without the rock mask):
- Model: earlier five-state deployed model (evaluation/field_first_model/porcupine_predictor_v2_nocrowd.js)
- Inputs: field_labels_1128.csv (ground truth) and real_detect_compare.csv (MegaDetector V6 box counts:
  ai_boxes = all saved detections, porc_boxes = rock detections excluded).
- Proxy zone rule: when detector counts change visibility state relative to human labels, newly visible
  detections are assigned to the default visible zone (wall_side_sand / 벽쪽모래) and missed detections
  are assigned to the default hidden zone (tyre_shelter / 타이어은신처), matching the Table D2 proxy check.
- Uncertainty: 10-minute moving-block bootstrap (B = 10,000, seed = 0) on the 70 overlapping pairs.

Run from the repository root or inside evaluation/field_detection/:
    python evaluation/field_detection/field_detect_impact_table_d2.py
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIRST_DIR = REPO / "evaluation" / "field_first_model"

sys.path.insert(0, str(FIRST_DIR))
import predict as P
import field_eval as F

P.FORECAST_WEATHER_ERR = 0.0
P.FORECAST_TEMP_ERR = 0.0
HIDDEN_ZONES = ("굴입구", "타이어은신처")
PROXY_VISIBLE = "벽쪽모래"
PROXY_HIDDEN = "타이어은신처"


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


def flat_five_state(p, feats):
    X = pd.DataFrame(index=p.index)
    for col, pre, k in (("zA", "zA", 5), ("zB", "zB", 5), ("prev_zA", "prev", 5), ("w_now", "wnow", 3), ("w_arr", "warr", 3)):
        for i in range(k):
            X[f"{pre}_{i}"] = (p[col] == i).astype(float)
    for c in ["dwell", "hour", "n", "temp_now", "humid_now", "light_now",
              "temp_arr", "to_sunset", "to_feed", "recent_vis", "weekend"]:
        X[c] = p[c].astype(float)
    return X[feats]


def apply_detector_counts(df_human, counts):
    df_m = df_human.copy()
    for i, c_raw in enumerate(counts):
        c = int(c_raw)
        if c == 0:
            if df_m.loc[i, "zone_A"] not in HIDDEN_ZONES:
                df_m.loc[i, "zone_A"] = PROXY_HIDDEN
            if df_m.loc[i, "zone_B"] not in HIDDEN_ZONES:
                df_m.loc[i, "zone_B"] = PROXY_HIDDEN
        elif c == 1:
            if df_m.loc[i, "zone_A"] in HIDDEN_ZONES:
                df_m.loc[i, "zone_A"] = PROXY_VISIBLE
            if df_m.loc[i, "zone_B"] not in HIDDEN_ZONES:
                df_m.loc[i, "zone_B"] = PROXY_HIDDEN
        else:
            if df_m.loc[i, "zone_A"] in HIDDEN_ZONES:
                df_m.loc[i, "zone_A"] = PROXY_VISIBLE
            if df_m.loc[i, "zone_B"] in HIDDEN_ZONES:
                df_m.loc[i, "zone_B"] = PROXY_VISIBLE
        df_m.loc[i, "visible_any"] = int(c > 0)
    return df_m


def f1_score_bin(y, p):
    yh = (p > 0.5).astype(int)
    tp = int(((yh == 1) & (y == 1)).sum())
    fp = int(((yh == 1) & (y == 0)).sum())
    fn = int(((yh == 0) & (y == 1)).sum())
    return (2.0 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 0.0


def block_boot(d, L=10, B=10000, seed=0):
    rng = np.random.default_rng(seed)
    n = len(d)
    k = int(np.ceil(n / L))
    starts = rng.integers(0, n - L + 1, (B, k))
    idx = (starts[:, :, None] + np.arange(L)).reshape(B, -1)[:, :n]
    m = d[idx].mean(axis=1)
    return np.percentile(m, [2.5, 97.5])


def score_df(model, df_built, horizon):
    pairs = P.make_pairs(P.prepare(df_built), 0)
    t = pairs[pairs.n == horizon].reset_index(drop=True)
    if len(t) == 0:
        return t, np.array([])
    X = flat_five_state(t, model["features"])
    p = 1.0 / (1.0 + np.exp(-np.array([raw_score(model, r) for r in X.values])))
    return t, p


def main():
    model = load_first_model()
    lab = pd.read_csv(FIRST_DIR / "field_labels_1128.csv", encoding="utf-8-sig")
    rdc = pd.read_csv(HERE / "real_detect_compare.csv", encoding="utf-8-sig")
    assert len(lab) == len(rdc) == 102

    # 1) Table D5: per-scene detector check on 99 clearly labelled scenes
    clean = rdc[rdc["uncertain"] == 0]
    d5_rows = []
    for label, pred_col in [("Any animal box", "ai"), ("Rock area masked (deployed rule)", "ai_porc")]:
        yt = clean["human"].values
        yp = clean[pred_col].values
        tp = int(((yt == 1) & (yp == 1)).sum())
        fp = int(((yt == 0) & (yp == 1)).sum())
        fn = int(((yt == 1) & (yp == 0)).sum())
        tn = int(((yt == 0) & (yp == 0)).sum())
        d5_rows.append({
            "detector_output": label,
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "agreement_pct": round((tp + tn) / len(clean) * 100, 1),
            "recall": round(tp / (tp + fn), 2),
            "precision": round(tp / (tp + fp), 2),
        })
    d5_df = pd.DataFrame(d5_rows)

    # 2) Table D2 (10-min horizon, 70 pairs) + multi-horizon summary
    df_human = F.build(lab)
    df_all = apply_detector_counts(df_human, rdc["ai_boxes"].values)
    df_excl = apply_detector_counts(df_human, rdc["porc_boxes"].values)

    t_h, p_h = score_df(model, df_human, 10)
    _, p_all = score_df(model, df_all, 10)
    _, p_excl = score_df(model, df_excl, 10)
    y = t_h.target.values.astype(float)

    gap_all = np.abs(p_all - p_h) * 100.0
    gap_excl = np.abs(p_excl - p_h) * 100.0

    d2_rows = [
        {
            "current_state_source": "Human labels (reference)",
            "pairs": len(y),
            "gap_vs_human_pp": "",
            "gap_ge_10pp": "",
            "brier": round(float(np.mean((p_h - y) ** 2)), 3),
            "brier_4dp": round(float(np.mean((p_h - y) ** 2)), 4),
            "f1": round(f1_score_bin(y, p_h), 3),
        },
        {
            "current_state_source": "All saved detections",
            "pairs": len(y),
            "gap_vs_human_pp": round(float(gap_all.mean()), 1),
            "gap_ge_10pp": f"{int((gap_all >= 10.0).sum())}/{len(y)}",
            "brier": round(float(np.mean((p_all - y) ** 2)), 3),
            "brier_4dp": round(float(np.mean((p_all - y) ** 2)), 4),
            "f1": round(f1_score_bin(y, p_all), 3),
        },
        {
            "current_state_source": "Rock detections excluded",
            "pairs": len(y),
            "gap_vs_human_pp": round(float(gap_excl.mean()), 1),
            "gap_ge_10pp": f"{int((gap_excl >= 10.0).sum())}/{len(y)}",
            "brier": round(float(np.mean((p_excl - y) ** 2)), 3),
            "brier_4dp": round(float(np.mean((p_excl - y) ** 2)), 4),
            "f1": round(f1_score_bin(y, p_excl), 3),
        },
    ]
    d2_df = pd.DataFrame(d2_rows)

    d_gap = gap_excl - gap_all
    d_brier = (p_excl - y) ** 2 - (p_all - y) ** 2
    g_lo, g_hi = block_boot(d_gap, L=10, B=10000, seed=0)
    b_lo, b_hi = block_boot(d_brier, L=10, B=10000, seed=0)
    ci_df = pd.DataFrame([
        {
            "metric": "Mean absolute probability gap (pp), rock excluded - all detections",
            "block_min": 10, "resamples": 10000,
            "diff": round(float(d_gap.mean()), 2),
            "ci_95_low": round(float(g_lo), 2),
            "ci_95_high": round(float(g_hi), 2),
        },
        {
            "metric": "Brier score, rock excluded - all detections",
            "block_min": 10, "resamples": 10000,
            "diff": round(float(d_brier.mean()), 4),
            "ci_95_low": round(float(b_lo), 4),
            "ci_95_high": round(float(b_hi), 4),
        },
    ])

    # 3) Multi-horizon table using the same deployed five-state model
    hz_rows = []
    for n in [5, 10, 15, 20, 30]:
        th, ph = score_df(model, df_human, n)
        if len(th) == 0:
            continue
        _, pa = score_df(model, df_all, n)
        _, pe = score_df(model, df_excl, n)
        yn = th.target.values.astype(float)
        ga = np.abs(pa - ph) * 100.0
        ge = np.abs(pe - ph) * 100.0
        hz_rows.append({
            "horizon_min": n,
            "pairs": len(yn),
            "brier_human": round(float(np.mean((ph - yn) ** 2)), 4),
            "brier_rock_excluded": round(float(np.mean((pe - yn) ** 2)), 4),
            "gap_pp_rock_excluded": round(float(ge.mean()), 2),
            "ge_10pp_rock_excluded": int((ge >= 10.0).sum()),
            "brier_all_detections": round(float(np.mean((pa - yn) ** 2)), 4),
            "gap_pp_all_detections": round(float(ga.mean()), 2),
            "ge_10pp_all_detections": int((ga >= 10.0).sum()),
        })
    hz_df = pd.DataFrame(hz_rows)

    pd.set_option("display.width", 220)
    print("--- Table D2 (10-min horizon, deployed five-state HGB) ---")
    print(d2_df.to_string(index=False))
    print("\n--- Table D2 Rock-Exclusion 95% CIs (10-min block bootstrap, B=10,000) ---")
    print(ci_df.to_string(index=False))
    print("\n--- Table D5 (Per-scene detector check, 99 clean scenes) ---")
    print(d5_df.to_string(index=False))
    print("\n--- Multi-horizon detector impact (deployed five-state HGB) ---")
    print(hz_df.to_string(index=False))

    d2_df.to_csv(HERE / "real_detect_impact_table_d2.csv", index=False, encoding="utf-8-sig")
    ci_df.to_csv(HERE / "real_detect_impact_table_d2_ci.csv", index=False, encoding="utf-8-sig")
    hz_df.to_csv(HERE / "real_detect_impact_by_horizon.csv", index=False, encoding="utf-8-sig")
    d5_df.to_csv(HERE / "real_detect_table_d5.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
