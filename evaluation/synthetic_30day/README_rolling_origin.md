# rolling_origin_daily_10min.csv 계산 코드

## 파일
- `rolling_origin_30day.py`: 12월 15일 오전 노트북 Claude Science에서 돌린 계산을 파일 하나로 옮긴 것. 학습·예측·기준선·bootstrap 부분은 그때 코드와 같아.
- `rolling_origin_daily_10min.csv`: 12월 15일 오전에 실제로 나온 결과 원본 (바탕화면\STDT 보고서 자료).
- `SPOT_porcupine_synthetic_dataset_v2.csv`: 계산에 쓴 합성 데이터 (simulator v2).
- 코드 출력: `rolling_origin_summary.csv`, `rolling_origin_daily_10min.csv`

## 재현 확인
- scikit-learn 1.7.2로 이 코드를 Day 89, 90에 돌려 보니 원본 csv와 모델·지속성·상수 Brier가 소수 넷째 자리까지 같았어.
- scikit-learn 1.9.1로 돌리면 지속성·상수는 같지만 모델 값이 조금 달라져 (Day 90: 0.0728 대신 0.0688). 똑같이 재현하려면 1.7.2를 써.

## 쓴 모델
- 최종 배포 모델(pooled HGB)과 같아.
- 은신 구역 통합: `burrow_entrance`와 `tyre_shelter`를 같은 값(0)으로 묶음 (코드의 `POOL`).
- 혼잡도 제외: 입력 열 `COLS` 16개에 crowd 관련 열이 없음.

## 학습 방식
- rolling-origin (expanding window). 예측하는 날 d마다 `P.day < d`인 모든 날로 처음부터 다시 학습하고, `P.day == d`인 날만 예측해.
- 데이터의 day 열은 0~89. 보고서 Day 61~90 = 코드의 day index 60~89 (`--first 60 --last 89`, 30일).
- 시간 간격 5, 10, 15, 20, 30분 쌍을 모두 학습에 쓰고, 일별 표는 10분 쌍만 집계해.

## 모델 설정
- `HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, random_state=0)`
- 범주형 입력: zA, zB, prev_zA, w_now, w_arr
- 쌍 만들기 시드 0 (도착 날씨 15% 무작위 교체, 도착 기온 표준편차 1.5 잡음)
- 원래 실행: scikit-learn 1.7.2. bootstrap은 날짜 단위 1,000회, 시드 20261215.

## 기준선
- 지속성: 지금 보이면 1, 아니면 0
- 상수: 예측하는 날 전까지의 전체 평균 보임 비율

## 데이터
- `SPOT_porcupine_synthetic_dataset_v2.csv` (simulator v2, 3,329,156 bytes)

## 다시 돌리는 법
```
python rolling_origin_30day.py --data SPOT_porcupine_synthetic_dataset_v2.csv --first 60 --last 89 --out results
```
30번 학습해서 시간이 꽤 걸려. 중간에 끊겨도 `.cache\rolling`에 하루씩 저장돼서 다시 켜면 이어서 해.
