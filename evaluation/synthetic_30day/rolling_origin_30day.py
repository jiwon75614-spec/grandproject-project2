import argparse
import os

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

POOL = {"burrow_entrance": 0, "tyre_shelter": 0, "wall_side_sand": 1, "bush_pile": 2, "viewing_window": 3}
WI = {"clear": 0, "cloudy": 1, "rain": 2}
HZ = [5, 10, 15, 20, 30]
COLS = ["zA", "zB", "prev_zA", "dwell", "recent_vis", "w_now", "temp_now", "humid_now", "light_now",
        "w_arr", "temp_arr", "hour", "to_sunset", "to_feed", "weekend", "n"]
CATP = {"zA", "zB", "prev_zA", "w_now", "w_arr"}
HGB = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, random_state=0)


def prep_pooled(df):
    df = df.copy()
    df["zA"] = df.zone_A.map(POOL)
    df["zB"] = df.zone_B.map(POOL)
    df["w_id"] = df.weather.map(WI)
    parts = []
    for _, g in df.groupby("day"):
        g = g.copy()
        z = g.zA.values
        dw = np.zeros(len(z), int)
        pv = np.full(len(z), -1)
        for i in range(1, len(z)):
            if z[i] == z[i - 1]:
                dw[i], pv[i] = dw[i - 1] + 1, pv[i - 1]
            else:
                dw[i], pv[i] = 0, z[i - 1]
        g["dwell"] = dw
        g["prev_zA"] = np.where(pv < 0, z, pv)
        g["recent_vis"] = g.visible_any.rolling(30, min_periods=1).mean()
        parts.append(g)
    return pd.concat(parts)


def pairs(df, seed):
    rng = np.random.default_rng(seed)
    out = []
    for d, g in df.groupby("day"):
        g = g.reset_index(drop=True)
        for n in HZ:
            now, later = g.iloc[:-n], g.iloc[n:]
            wa = later.w_id.values.copy()
            wr = rng.random(len(wa)) < 0.15
            wa[wr] = rng.integers(0, 3, wr.sum())
            out.append(pd.DataFrame({
                "day": d, "zA": now.zA.values, "zB": now.zB.values, "prev_zA": now.prev_zA.values,
                "dwell": now.dwell.values, "recent_vis": now.recent_vis.values, "w_now": now.w_id.values,
                "temp_now": now.temp.values, "humid_now": now.humidity.values, "light_now": now.light.values,
                "w_arr": wa, "temp_arr": later.temp.values + rng.normal(0, 1.5, len(later)),
                "hour": now.minute_of_day.values / 60,
                "to_sunset": (now.sunset_minute - now.minute_of_day).values,
                "to_feed": 840 - now.minute_of_day.values,
                "weekend": now.weekend.values, "n": n,
                "vis_now": now.visible_any.values, "target": later.visible_any.values}))
    return pd.concat(out, ignore_index=True)


def rolling_origin(dfp, P, first, last, cache):
    os.makedirs(cache, exist_ok=True)
    for d in range(first, last + 1):
        f = os.path.join(cache, f"day{d:02d}.csv")
        if os.path.exists(f):
            continue
        tr = P[P.day < d]
        te = P[P.day == d].copy()
        m = HistGradientBoostingClassifier(categorical_features=[c in CATP for c in COLS], **HGB).fit(tr[COLS], tr.target)
        te["p_model"] = m.predict_proba(te[COLS])[:, 1]
        te["p_persist"] = te.vis_now.astype(float)
        te["p_const"] = dfp[dfp.day < d].visible_any.mean()
        te[["day", "n", "target", "vis_now", "p_model", "p_persist", "p_const"]].to_csv(f, index=False)
        print(f"day index {d}: trained on day indices 0-{d - 1} ({len(tr)} pairs)", flush=True)
    R = pd.concat([pd.read_csv(os.path.join(cache, f"day{d:02d}.csv")) for d in range(first, last + 1)], ignore_index=True)
    R["train_days"] = R.day
    R["report_day"] = R.day + 1
    for k in ["model", "persist", "const"]:
        R["se_" + k] = (R["p_" + k] - R.target) ** 2
    return R


def summarize(S, label, B=1000, seed=20261215):
    g = S.groupby("report_day").agg(model=("se_model", "sum"), persist=("se_persist", "sum"), const=("se_const", "sum"),
                                    cnt=("target", "size"), vis=("target", "sum"))
    pt = {k: g[k].sum() / g.cnt.sum() for k in ["model", "persist", "const"]}
    rng = np.random.default_rng(seed)
    out = []
    for c in ["persist", "const"]:
        bs = []
        for _ in range(B):
            ix = rng.integers(0, len(g), len(g))
            tot = g.cnt.values[ix].sum()
            bs.append((g.model.values[ix].sum() - g[c].values[ix].sum()) / tot)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        out.append({"set": label, "vs": c, "days": len(g), "pairs": int(g.cnt.sum()),
                    "visible_share": round(g.vis.sum() / g.cnt.sum(), 3),
                    "brier_model": round(pt["model"], 4), "brier_baseline": round(pt[c], 4),
                    "diff": round(pt["model"] - pt[c], 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4),
                    "rel_%": round((pt["model"] - pt[c]) / pt[c] * 100, 1),
                    "days_model_better": int(((g.model / g.cnt) < (g[c] / g.cnt)).sum())})
    return out, g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="SPOT_porcupine_synthetic_dataset_v2.csv")
    ap.add_argument("--first", type=int, default=60)
    ap.add_argument("--last", type=int, default=89)
    ap.add_argument("--cache", default=os.path.join(".cache", "rolling"))
    ap.add_argument("--out", default=".")
    a = ap.parse_args()

    df0 = pd.read_csv(a.data)
    dfp = prep_pooled(df0)
    P = pairs(dfp, 0)
    R = rolling_origin(dfp, P, a.first, a.last, a.cache)
    print("forecast days", R.day.nunique(), "report days", R.report_day.min(), "-", R.report_day.max(), "rows", len(R))

    S10 = R[R.n == 10]
    rows = []
    o, g10 = summarize(S10, f"10-min, report days {a.first + 1}-{a.last + 1}")
    rows += o
    o, _ = summarize(R, f"all horizons, report days {a.first + 1}-{a.last + 1}")
    rows += o
    if (S10.report_day >= 73).any():
        o, _ = summarize(S10[S10.report_day >= 73], "10-min, report days 73-90 (overlap with locked set)")
        rows += o
    res = pd.DataFrame(rows)
    print(res.to_string(index=False))
    os.makedirs(a.out, exist_ok=True)
    res.to_csv(os.path.join(a.out, "rolling_origin_summary.csv"), index=False)

    daily = pd.DataFrame({"report_day": g10.index, "train_days": g10.index - 1, "pairs": g10.cnt.values, "visible": g10.vis.values,
                          "brier_model": (g10.model / g10.cnt).round(4).values,
                          "brier_persistence": (g10.persist / g10.cnt).round(4).values,
                          "brier_constant": (g10.const / g10.cnt).round(4).values})
    daily.to_csv(os.path.join(a.out, "rolling_origin_daily_10min.csv"), index=False)

    yh = S10.p_model > 0.5
    y = S10.target == 1
    print("10-min confusion model TP,FP,FN,TN:", int((yh & y).sum()), int((yh & ~y).sum()), int((~yh & y).sum()), int((~yh & ~y).sum()))


if __name__ == "__main__":
    main()
