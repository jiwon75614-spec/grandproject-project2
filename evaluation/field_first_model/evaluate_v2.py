"""
v2 데이터(서울 평년 기온 + 0℃ 관람 기준)로 재학습·평가
  - 비교: 모델 / 습성 제외 모델 / 지속성(지금 상태 그대로) / 다수 클래스(항상 더 흔한 답)
  - 지표: 정확도, Brier 점수(확률이 얼마나 맞는지, 낮을수록 좋음)
  - 보정(calibration): 확률 구간별 예측 vs 실제
  - 시험 방식 2가지: 시간순(앞 72일 학습, 뒤 18일 시험) / 무작위 날짜 18일 시험
  - 보정 단계(isotonic): 학습 기간 마지막 14일로 확률을 보정한 버전도 비교
"""
import json
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss
import predict as P

COLS = P.BASE + P.HABIT


def vis_now(p):
    V = P.VISIBLE
    return ((V[p.zA.values] == 1) | (V[p.zB.values] == 1)).astype(int)


def run(df, test_days, label, calib=True):
    train_df, test_df = df[~df.day.isin(test_days)], df[df.day.isin(test_days)]
    tr, te = P.make_pairs(train_df, 0), P.make_pairs(test_df, 1)
    m, mb = P.train(tr, COLS), P.train(tr, P.BASE)
    te = te.copy()
    te["p"] = m.predict_proba(te[COLS])[:, 1]
    te["pb"] = mb.predict_proba(te[P.BASE])[:, 1]
    te["vis"] = vis_now(te)
    rate = tr.target.mean()
    if calib:   # 학습 기간 마지막 14일을 떼어 보정용으로 사용
        days = sorted(train_df.day.unique())
        cal_days = days[-14:]
        tr2 = P.make_pairs(train_df[~train_df.day.isin(cal_days)], 0)
        cal = P.make_pairs(train_df[train_df.day.isin(cal_days)], 2)
        m2 = P.train(tr2, COLS)
        iso = IsotonicRegression(out_of_bounds="clip").fit(m2.predict_proba(cal[COLS])[:, 1], cal.target)
        te["pc"] = iso.predict(m2.predict_proba(te[COLS])[:, 1])
    rows = []
    for n in P.HORIZONS:
        t = te[te.n == n]; y = t.target
        r = {"split": label, "n": n,
             "acc_model": (t.p > .5).eq(y).mean() * 100,
             "acc_no_habits": (t.pb > .5).eq(y).mean() * 100,
             "acc_persistence": (t.vis == y).mean() * 100,
             "acc_majority": max(y.mean(), 1 - y.mean()) * 100,
             "brier_model": brier_score_loss(y, t.p),
             "brier_persistence": brier_score_loss(y, t.vis),
             "brier_base_rate": brier_score_loss(y, np.full(len(y), rate))}
        if calib:
            r["acc_calibrated"] = (t.pc > .5).eq(y).mean() * 100
            r["brier_calibrated"] = brier_score_loss(y, t.pc)
        rows.append(r)
    bins = pd.cut(te.p, np.linspace(0, 1, 6), include_lowest=True)
    rel = te.groupby(bins, observed=True).agg(predicted=("p", "mean"), observed=("target", "mean"), count=("p", "size")).reset_index()
    rel["p"] = rel["p"].astype(str); rel["split"] = label
    return pd.DataFrame(rows), rel


if __name__ == "__main__":
    df = P.prepare(pd.read_csv("fake_porcupine_log_v2.csv"))
    split = int(df.day.max() * 0.8)
    chrono = set(df.day[df.day > split].unique())
    rng = np.random.default_rng(0)
    rand = set(rng.choice(df.day.unique(), len(chrono), replace=False).tolist())
    a, ra = run(df, chrono, "chronological")
    b, rb = run(df, rand, "random_days")
    res, rel = pd.concat([a, b]), pd.concat([ra, rb])
    pd.set_option("display.width", 200)
    print(res.round(3).to_string(index=False))
    print(rel.round(3).to_string(index=False))
    res.round(4).to_csv("eval_v2_metrics.csv", index=False)
    rel.round(4).to_csv("eval_v2_reliability.csv", index=False)
