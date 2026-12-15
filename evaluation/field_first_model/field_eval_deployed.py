"""11/28 현장 70쌍(10분 뒤) — 운영 배포 모델(혼잡도 제외 HGB v2, porcupine_predictor_v2_nocrowd.js)로 재평가 + 95% CI

- 장면·정답·쌍 구성: field_eval.py 와 동일 (field_labels_1128.csv → F.build → P.prepare → P.make_pairs)
- 확률: 배포 JS 파일 안의 트리(globalThis.PORCUPINE_MODEL, 32개 입력, crowd 없음)를 그대로 읽어 계산
  (같은 행을 node 로 JS rawScore 에 넣은 값과 일치하는지 별도 확인: field_eval_deployed_jscheck.js)
- 기준선: (1) 현재 상태 유지 = 지금 보이면 1, 아니면 0  (2) 합성 학습 데이터 평균 확률 = field_eval.py 와 같은 값
- 95% CI: 행 차이 d_i = (p_i - y_i)^2 - (b_i - y_i)^2 의 평균.
  70쌍은 모두 긴영상 한 구간의 연속 1분 간격이고 10분 예측창이 서로 겹치므로,
  행 단위 부트스트랩 대신 이동 블록 부트스트랩(블록 10분, 10,000회, 백분위수)을 주 방법으로 쓰고
  블록 5·20분과 행 단위(i.i.d.) 결과를 민감도로 함께 남김.
"""
import json, re
import numpy as np, pandas as pd
import predict as P, field_eval as F

P.FORECAST_WEATHER_ERR = 0.0
P.FORECAST_TEMP_ERR = 0.0
JS = "porcupine_predictor_v2_nocrowd.js"
H = 10

# 1) 배포 모델 읽기
src = open(JS, encoding="utf-8").read()
M = json.loads(re.search(r"globalThis\.PORCUPINE_MODEL = (\{.*?\});\n", src, re.S).group(1))
FEATS = M["features"]
assert len(FEATS) == 32 and "crowd" not in FEATS


def raw(x):
    s = M["baseline"]
    for tree in M["trees"]:
        i = 0
        while True:
            f, thr, miss_left, l, r, leaf, val = tree[i]
            if leaf:
                s += val; break
            v = x[f]
            i = (miss_left and l or r) if (v is None or np.isnan(v)) else (l if v <= thr else r)
    return s


def flat(p):  # export_v2_nocrowd.py 의 flat 과 동일
    X = pd.DataFrame(index=p.index)
    for col, pre, k in (("zA", "zA", 5), ("zB", "zB", 5), ("prev_zA", "prev", 5), ("w_now", "wnow", 3), ("w_arr", "warr", 3)):
        for i in range(k):
            X[f"{pre}_{i}"] = (p[col] == i).astype(float)
    for c in ["dwell", "hour", "n", "temp_now", "humid_now", "light_now", "temp_arr", "to_sunset", "to_feed", "recent_vis", "weekend"]:
        X[c] = p[c].astype(float)
    return X[FEATS]


# 2) 현장 쌍 (field_eval.py 와 동일 절차)
lab = pd.read_csv("field_labels_1128.csv", encoding="utf-8-sig")
df = P.prepare(F.build(lab))
pairs = P.make_pairs(df, 0)
V = P.VISIBLE
pairs["vis_now"] = ((V[pairs.zA.values] == 1) | (V[pairs.zB.values] == 1)).astype(int)
t = pairs[pairs.n == H].reset_index(drop=True)
assert len(t) == 70
X = flat(t)
t["p_deployed"] = 1 / (1 + np.exp(-np.array([raw(r) for r in X.values])))

# 기존(혼잡도 포함) 결과 파일과 같은 쌍인지 확인
old = pd.read_csv("field_eval_pairs.csv")
old10 = old[old.n == H].reset_index(drop=True)
same_rows = bool(np.allclose(old10[["zA", "zB", "hour", "target", "vis_now", "dwell", "temp_now", "light_now", "recent_vis"]].values, t[["zA", "zB", "hour", "target", "vis_now", "dwell", "temp_now", "light_now", "recent_vis"]].values))

tr = P.make_pairs(P.prepare(pd.read_csv("fake_porcupine_log_v2.csv")), 0)
base_rate = tr.target.mean()

y = t.target.values.astype(float)
p = t.p_deployed.values
b_pers = t.vis_now.values.astype(float)
b_rate = np.full(len(y), base_rate)
t["p_old_crowd_model"] = old10.p.values
X.assign(target=y).to_csv("field_eval_deployed_X.csv", index=False)


def brier(q):
    return float(np.mean((q - y) ** 2))


def acc(q):
    return float(np.mean((q > .5) == y))


def block_boot(d, L, B=10000, seed=0):
    rng = np.random.default_rng(seed)
    n = len(d)
    if L == 1:
        idx = rng.integers(0, n, (B, n))
    else:
        k = int(np.ceil(n / L))
        starts = rng.integers(0, n - L + 1, (B, k))
        idx = (starts[:, :, None] + np.arange(L)).reshape(B, -1)[:, :n]
    m = d[idx].mean(1)
    return np.percentile(m, [2.5, 97.5])


rows, ci_rows = [], []
for name, q in [("HGB v2 혼잡도 제외 (배포)", p), ("현재 상태 유지", b_pers), ("합성 학습 평균 확률", b_rate)]:
    rows.append({"모델": name, "n": len(y), "Accuracy(%)": round(acc(q) * 100, 1), "Brier": round(brier(q), 3)})
for name, q in [("현재 상태 유지", b_pers), ("합성 학습 평균 확률", b_rate)]:
    d = (p - y) ** 2 - (q - y) ** 2
    for L in (10, 5, 20, 1):
        lo, hi = block_boot(d, L)
        ci_rows.append({"기준선": name, "블록(분)": L if L > 1 else "1(i.i.d.)", "ΔBrier(HGB−기준선)": round(d.mean(), 3),
                        "95%CI_low": round(lo, 3), "95%CI_high": round(hi, 3), "0 포함": bool(lo <= 0 <= hi)})
res, ci = pd.DataFrame(rows), pd.DataFrame(ci_rows)
pd.set_option("display.width", 200)
print("같은 70쌍(기존 결과 파일과 행 일치):", same_rows, "| 학습 평균 확률:", round(base_rate, 4),
      "| 실제 보임 비율:", round(y.mean(), 3))
print(res.to_string(index=False)); print(ci.to_string(index=False))
t.to_csv("field_eval_deployed_pairs.csv", index=False, encoding="utf-8-sig")
res.to_csv("field_eval_deployed_results.csv", index=False, encoding="utf-8-sig")
ci.to_csv("field_eval_deployed_ci.csv", index=False, encoding="utf-8-sig")
