"""
가정 변경 시험 (assumption-shift test)

질문: 모델이 '우리가 넣은 특정 가정값'을 그대로 외운 것인가, 아니면 가정이 조금 달라져도 버티는가?
방법: 기본 가정(v2)으로 만든 90일 전체로 모델을 학습(= 배포 모델과 같은 방식)한 뒤,
      가정을 하나씩 바꿔 '새로 만든 90일'(다른 난수 seed)에서 시험한다.
      - control: 가정은 같고 난수만 다름 → 기준 성능
      - 나머지: 한 가지 가정만 바꿈 / combined: 여러 가정을 동시에 바꿈
비교: 지속성(지금 상태 그대로), 다수 클래스, 학습 기간 평균 확률(base rate)
"""
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss
import predict as P
import sim_param as S

COLS = P.BASE + P.HABIT
VARIANTS = {
    "control (same assumptions, new data)": {},
    "feeding at 13:00 (not 14:00)": {"feed_time": 13 * 60},
    "feeding at 15:00 (not 14:00)": {"feed_time": 15 * 60},
    "no feeding-time emergence": {"feed_on": False},
    "weaker rain effect": {"rain_hide": 5.0, "rain_move": 1.5},
    "no visitor avoidance": {"crowd_move": 0.0, "crowd_hide": 0.0},
    "weaker sunset/daytime pattern": {"sunset_gain": 0.5, "sunset_hide": 1.0},
    "animals move independently": {"follow": 0.02},
    "combined (15:00, weak rain, no crowd effect, weak sunset)":
        {"feed_time": 15 * 60, "rain_hide": 5.0, "rain_move": 1.5, "crowd_move": 0.0,
         "crowd_hide": 0.0, "sunset_gain": 0.5, "sunset_hide": 1.0},
}

if __name__ == "__main__":
    base = P.prepare(S.simulate(0))
    tr = P.make_pairs(base, 0)
    model = P.train(tr, COLS)
    rate = tr.target.mean()
    rows = []
    for name, prm in VARIANTS.items():
        df = P.prepare(S.simulate(7, prm))
        te = P.make_pairs(df, 1)
        p = model.predict_proba(te[COLS])[:, 1]
        V = P.VISIBLE
        vis = ((V[te.zA.values] == 1) | (V[te.zB.values] == 1)).astype(int)
        for n in (5, 10, 30):
            k = (te.n == n).values; y = te.target.values[k]
            rows.append({"variant": name, "n": n,
                         "visible_rate": y.mean() * 100,
                         "acc_model": ((p[k] > .5) == y).mean() * 100,
                         "acc_persistence": (vis[k] == y).mean() * 100,
                         "acc_majority": max(y.mean(), 1 - y.mean()) * 100,
                         "brier_model": brier_score_loss(y, p[k]),
                         "brier_persistence": brier_score_loss(y, vis[k]),
                         "brier_base_rate": brier_score_loss(y, np.full(len(y), rate))})
        print("done:", name)
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 220)
    print(res.round(3).to_string(index=False))
    res.round(4).to_csv("assumption_shift_results.csv", index=False)
