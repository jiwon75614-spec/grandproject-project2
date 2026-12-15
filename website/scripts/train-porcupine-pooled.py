"""Train the four-state porcupine HGB from an unchanged SPOT v2 CSV."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "spot_porcupine" / "1_web"))
from predict import FEED_TIME, HORIZONS, WEATHERS, make_pairs, prepare

LEGACY_ZONE_NAMES = ["굴입구", "벽쪽모래", "덤불더미", "타이어은신처", "관람창앞"]
ZONES = ["가려짐", "벽쪽모래", "덤불더미", "관람창앞"]
TO_POOLED = np.array([0, 1, 2, 0, 3])
RAW_ZONES = {
    "burrow_entrance": "굴입구", "tyre_shelter": "굴입구",
    "wall_side_sand": "벽쪽모래", "bush_pile": "덤불더미", "viewing_window": "관람창앞",
}
WRITTEN_WEATHER = dict(zip(("clear", "cloudy", "rain"), WEATHERS, strict=True))
NUMERIC = [
    "dwell", "hour", "n", "temp_now", "humid_now", "light_now", "temp_arr",
    "to_sunset", "to_feed", "recent_vis", "weekend",
]
SEED = 20261202


def design(pairs):
    zone_vectors = [
        np.eye(len(ZONES), dtype=int)[TO_POOLED[pairs[field].to_numpy(dtype=int)]]
        for field in ("zA", "zB", "prev_zA")
    ]
    weather_vectors = [
        np.eye(len(WEATHERS), dtype=int)[pairs[field].to_numpy(dtype=int)]
        for field in ("w_now", "w_arr")
    ]
    return np.column_stack([*zone_vectors, *weather_vectors, pairs[NUMERIC]])


def fit(features, targets):
    return HistGradientBoostingClassifier(
        max_iter=300, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=40,
        l2_regularization=1, early_stopping=False, random_state=0,
    ).fit(features, targets)


def metrics(truth, probability):
    truth = np.asarray(truth, dtype=bool)
    guessed = probability > .50
    tp = int(np.sum(guessed & truth))
    fp = int(np.sum(guessed & ~truth))
    fn = int(np.sum(~guessed & truth))
    return {
        "n": len(truth), "positives": int(truth.sum()), "brier": float(np.mean((probability - truth) ** 2)),
        "accuracy": float(np.mean(guessed == truth)), "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "tp": tp, "fp": fp, "fn": fn,
    }


def export(model):
    names = [f"{prefix}_{index}" for prefix, count in
        [("zA", 4), ("zB", 4), ("prev", 4), ("wnow", 3), ("warr", 3)] for index in range(count)]
    trees = [[
        [int(n["feature_idx"]), float(n["num_threshold"]), int(n["missing_go_to_left"]),
         int(n["left"]), int(n["right"]), int(n["is_leaf"]), float(n["value"])]
        for n in prediction[0].nodes
    ] for prediction in model._predictors]
    return {
        "features": [*names, *NUMERIC], "baseline": float(model._baseline_prediction[0, 0]),
        "trees": trees, "zones": ZONES, "weathers": WEATHERS, "visible": [0, 1, 1, 1],
        "horizons": HORIZONS, "feed_time": FEED_TIME,
    }


def field_evaluation(model, pairs, features, output):
    pairs = pd.read_csv(pairs)
    vectors = pd.read_csv(features)
    assert len(pairs) == len(vectors) == 70
    assert pairs["target"].equals(vectors["target"].astype(int))
    pairs["zA"] = pairs["zA"].astype(int)
    observed = TO_POOLED[pairs["zA"].to_numpy()]
    run = 0
    old, previous = observed[0], observed[0]
    for i, zone in enumerate(observed):
        if zone != old:
            previous, old, run = old, zone, 0
        pairs.loc[i, "dwell"] = run
        pairs.loc[i, "prev_zA"] = (0, 1, 2, 4)[previous]
        run += 1
    pairs["w_now"] = vectors[["wnow_0", "wnow_1", "wnow_2"]].to_numpy().argmax(axis=1)
    pairs["w_arr"] = vectors[["warr_0", "warr_1", "warr_2"]].to_numpy().argmax(axis=1)
    for column in NUMERIC:
        if column != "dwell":
            pairs[column] = vectors[column]
    x = design(pairs)
    p = model.predict_proba(x)[:, 1]
    target = pairs["target"].to_numpy()
    pooled_zones = TO_POOLED[pairs["zA"].to_numpy(dtype=int)]
    persistence = (pooled_zones != 0) | (TO_POOLED[pairs["zB"].to_numpy(dtype=int)] != 0)
    pd.DataFrame({"arrival_visible": target, "probability": p, "persistence": persistence.astype(int)}).to_csv(
        output / "field_predictions.csv", index=False)
    return metrics(target, p), metrics(target, persistence.astype(float)), x, p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_csv", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--field-pairs", type=Path)
    parser.add_argument("--field-features", type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    history = pd.read_csv(args.source_csv).sort_values(["day", "minute_of_day"])
    for field in ("zone_A", "zone_B"):
        history[field] = history[field].map(RAW_ZONES)
    history["weather"] = history["weather"].map(WRITTEN_WEATHER)
    assert len(history) == 37_800 and history["day"].nunique() == 90
    assert not history[["zone_A", "zone_B", "weather"]].isna().any().any()
    earlier, later = [prepare(g) for g in (history[history.day < 72], history[history.day >= 72])]
    train, test = make_pairs(earlier, seed=SEED), make_pairs(later, seed=SEED+1)
    x_train, x_test = design(train), design(test)
    model_test = fit(x_train, train.target)
    p_test = model_test.predict_proba(x_test)[:, 1]
    ten = test.n.to_numpy() == 10
    assert (len(train), len(test)) == (145_440, 36_360)
    model = fit(np.concatenate([x_train, x_test]), pd.concat([train.target, test.target], ignore_index=True))
    metadata = {
        "source_sha256": hashlib.sha256(args.source_csv.read_bytes()).hexdigest(),
        "source_rows": len(history), "deployment_pair_count": len(train) + len(test),
        "synthetic_train_days": 72, "synthetic_holdout_days": 18,
        "sklearn": sklearn.__version__, "synthetic_holdout": metrics(test.target, p_test),
        "synthetic_holdout_10min": metrics(test.target.to_numpy()[ten], p_test[ten]),
        "synthetic_training_base_rate": float(pd.concat([train.target, test.target]).mean()),
    }
    cases = x_test[::max(1, len(x_test) // 512)]
    if args.field_pairs and args.field_features:
        result, baseline, x_field, _ = field_evaluation(model, args.field_pairs, args.field_features, args.output_dir)
        metadata["field_10min"] = result
        metadata["field_persistence"] = baseline
        truth = pd.read_csv(args.field_pairs)["target"].to_numpy()
        metadata["field_constant"] = metrics(truth, np.full(len(truth), metadata["synthetic_training_base_rate"]))
        cases = np.concatenate([cases, x_field])
    for name, content in (
        ("porcupine-hgb-model.json", export(model)),
        ("pooled-model-metrics.json", metadata),
        ("python-parity.json", {"vectors": cases.tolist(), "probabilities": model.predict_proba(cases)[:, 1].tolist()}),
    ):
        (args.output_dir / name).write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
