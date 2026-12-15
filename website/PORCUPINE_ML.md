> 현재 포큐파인 운영 연결은 [SPOT_PYTHON_API.md](SPOT_PYTHON_API.md)를 참고하세요. 아래는 이전 연결 및 다른 동물용 참고 자료이며, 포큐파인의 현재 상태·예측은 제공된 원본 함수가 우선합니다.

# 행동 로그 기반 포큐파인 가시성 예측

## 현재 구현

과거 행동 로그로 학습하되 현재 동물의 구역·체류 시간은 입력하지 않습니다. 현재 상태를 로그에서 재생해 아는 척하거나 임의로 구역을 가정하는 처리도 없습니다. 웹 화면과 API 응답에서 현재 동물 구역·체류 시간·구역별 확률을 제거했습니다.

예측 입력은 시각, 현재 날씨·기온·습도·조도, 도착 시점 날씨·기온 예보, 이동 시간입니다. 현재 보임 상태는 기존 가까운 범위 규칙에만 선택적으로 쓰며 랜덤포레스트 특징에는 들어가지 않습니다. 현재 가시성 관측이 없어도 확률 계산은 가능합니다.

## 로그는 어디에 쓰이나요?

한 날짜 안에서 과거의 시각·환경과 5/10/15/20/30분 뒤 기록된 visible(0/1)을 연결합니다. 예를 들어 14:00 환경과 14:15의 보임 상태가 하나의 학습 쌍입니다. 미래 상태는 학습 정답이며 예측 입력으로 전달되지 않습니다. 과거 구역 이동 기록은 생성된 가시성 기록의 배경이고, 현재 구역은 특징에서 제외했습니다.

첨부 합성 로그 25,200행, 60일 중 앞 48일에서 96,960쌍을 학습하고 나머지 12일의 24,240쌍으로 시험했습니다. 날짜 경계를 넘는 쌍을 만들지 않으며 누락된 분이 있을 때도 정확한 시각으로 짝을 맞춥니다.

이는 정확한 현재 상태를 알고 다음 움직임을 추적하는 모델이 아니라, 과거 행동에서 학습한 조건별 관찰 가능성입니다. 첨부 자료는 합성 데이터이므로 실제 동물원 정확도로 해석하지 않습니다.

## 모델과 검증

200개 트리의 랜덤포레스트, min_samples_leaf=40, max_depth=16, max_features=None, random_state=0을 사용합니다. 미래 visible을 직접 예측하는 2개 클래스이며 특징은 12개입니다. zone, dwell, 현재 visible은 특징에 없습니다. Python과 웹 계산 324개 입력을 대조합니다.

현재 시험에서 환경 포함 모델의 전체 보임 정확도는 예측 간격에 따라 약 68.3~70.0%, 시간 기준 모델은 약 71.9~73.0%였습니다. 비 관련 조건에서는 환경 포함 88.55%, 시간 기준 77.30%였습니다. 전체 성능이 환경 변수로 개선됐다고 주장하지 않습니다. 자세한 합성 시험 결과와 Brier 오차는 synthetic_evaluation.csv에 있습니다.

## 실행

다운로드한 코드 묶음을 풀고 Python 3.11 이상에서:

```bash
python3 -m pip install numpy pandas scikit-learn==1.8.0
python3 train_export.py
```

Windows에서는 python3 대신 py를 사용할 수 있습니다. 출력은 output/porcupine.rf.gz, manifest.json, parity.json, synthetic_evaluation.csv입니다. 학습·시험 및 예시 확률만 확인하려면 python3 predict.py를 실행합니다.

사이트 소스에서 모델을 교체하는 명령:

```bash
python3 backend/porcupine/train_export.py
node scripts/import-porcupine-model.mjs backend/porcupine/output
npm run build
```

같은 사이트에 재배포하면 새 모델을 사용합니다. 실제 로그를 확보하면 같은 열 형식 CSV를 --data 경로로 지정하고 날짜 구분·성능 검증·출처 표기를 함께 갱신해야 합니다.

## 서버 연결

현재 호스팅은 JavaScript Worker이므로 Python에서 학습한 트리를 웹용 파일로 옮겨 같은 모델을 계산합니다. 별도 상주 Python 서버는 필요 없습니다.

- shared/porcupine-inputs.json: 환경·예보 입력과 가까운 도보 범위 기준. 동물 위치 설정은 없습니다.
- worker/porcupine.mjs의 demoInput: 나중에 센서와 기상청 도착 예보로 교체할 어댑터. 현재 환경·예보는 가정값입니다.
- GET /api/predict?animal_id=african_porcupine&eta_minutes=15: 지도 현재 시각과 이동 시간을 사용.
- POST /api/porcupine/predict: 시간·환경만 입력하는 읽기 전용 계산. 현재 동물 구역을 보내도 사용하거나 반환하지 않습니다.
- GET /api/porcupine/config: 데이터 출처와 특징 목록. requires_current_location=false.

입력 예:

```json
{"time_str":"14:00","now":{"weather":"흐림","temp":14,"humidity":65,"light":15000},"forecast":{"weather":"비","temp":11},"walk_min":15}
```

기존 현재 보임 + 가까운 도보 10분 이내 규칙과 관람시간 안내를 유지합니다. 확률은 5/10/15/20/30분 중 가장 가까운 간격을 사용합니다. 30분 초과 요청에는 최대 30분 결과임을 표시합니다.

## 변경 파일

- backend/porcupine/predict.py, train_export.py: 행동 로그의 미래 가시성 학습, 현재 구역·체류 특징 제거.
- shared/porcupine-rf.mjs, porcupine-manifest.json, porcupine-model-data.mjs: 2클래스 새 모델과 웹 계산.
- shared/porcupine-inputs.json: 동물 위치 설정 제거.
- worker/porcupine.mjs, worker/api.mjs: 위치 없이 입력 검증·계산·응답.
- src/PorcupinePrediction.tsx, src/main.tsx: 팝업 안내, 현재 가시성 만료 시에도 확률 계산 유지.
- public/porcupine-prediction.html, .js: 구역·체류 입력과 현재 위치·구역 확률 표시 제거.
- scripts/import-porcupine-model.mjs, prepare-deliverables.mjs: 새 모델 계약 및 다운로드 갱신.
- tests/porcupine.test.mjs, test_porcupine_history.py: 현재 위치 미사용, 학습 정답 구성, 원본 Python 대조 검증.

기존 지도·GPS·길찾기 알고리즘 파일은 수정하지 않습니다.
