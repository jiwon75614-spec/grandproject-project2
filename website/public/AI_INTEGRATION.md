# 영상 AI와 미래 예측 AI 연결 매뉴얼

## 현재 사이트의 예측·영상 연결

포큐파인 v2와 일본원숭이의 HGB 예측은 Cloudflare Worker에서 계산합니다. 영상 관측이 없거나 만료되면 현재 가시성은 ‘알 수 없음’이며, 예측에는 표시된 예시 상태를 사용합니다.

- 조회는 `GET /api/predict?animal_id=african_porcupine&eta_minutes=10` 또는 `animal_id=japanese_macaque`입니다.
- 영상 상태는 기존 장치 인증을 사용해 `POST /api/porcupine/live-state`로 전송합니다. JSON에 `species: "porcupine"` 또는 `species: "macaque"`를 추가하세요. 기존 포큐파인 영상 프로그램은 종 필드 없이도 연결됩니다.
- 상태의 `zone_A`, `zone_B`, `prev_zone_A`, `dwell_A`, `recent_visible_ratio`를 보냅니다. 전체 영상 상태 문서나 이 다섯 필드와 `species`를 붙인 간편 문서를 받습니다. 간편 문서에서 관측 시각을 생략하면 서버 수신 시각을 사용합니다.
- 일본원숭이 구역은 내실, 바위굴, 탁자, 바위벽, 관람창앞입니다. 위치와 체류시간은 인증된 전송에서만 읽으며 공용 조회 응답에는 포함하지 않습니다.
- 포큐파인 v2 예측은 혼잡도 입력 없이 계산합니다. 일본원숭이 모델의 혼잡도 입력은 0.3으로 고정합니다.

아래는 이전 영상 연동과 테스트 구조를 설명하는 참고 자료입니다.

## 공통 계약

`shared/contracts.json`이 상태 값과 세 동물 ID, 유효 시간, 예측 특징의 기준입니다. 목록과 기본 상태는 `shared/catalog.json`을 사용합니다.

| 동물 | animal_id | 기존 공식 안내 구역 |
|---|---|---|
| 아프리카포큐파인 | `african_porcupine` | 꼬마동물마을 |
| 일본원숭이 | `japanese_macaque` | 원숭이마을 |
| 바위너구리 | `rock_hyrax` | 열대동물관 관련 자료 · 현재 위치 확인 필요 |

2026년 재조성 자료에는 일본원숭이와 바위너구리 등의 이동 **계획**이 있습니다. 완료된 현재 위치로 단정하지 않습니다.

## 1. 영상 분류기 학습

1. 동물마다 실제 관람 시점의 고정 카메라 영상을 수집합니다. 촬영 허가와 실제 촬영 시각을 기록합니다.
2. `visible`과 `invisible` 폴더로 사람이 라벨링한 이미지를 만듭니다. 판정 불가능한 프레임은 확정 라벨에 억지로 넣지 않습니다.
3. 같은 원본 영상의 인접 프레임을 학습·검증에 나누지 않습니다. 날짜/원본 영상 단위로 `train`, `val`, 독립 `test`를 분리합니다.
4. YOLO11 분류의 `yolo11n-cls.pt`는 초기 가중치로만 사용합니다. 그 자체가 가시성 모델은 아닙니다.

```sh
yolo classify train model=yolo11n-cls.pt data=/absolute/path/dataset epochs=30 imgsz=224
```

수치는 시작 설정이며 성능을 보장하지 않습니다. 세 동물이 모두 포함된 단일 분류기 대신 카메라·동물별로 검증된 모델을 연결할 수 있습니다. 배경·조명·카메라 구도에 편향되지 않았는지 독립 영상으로 확인하고, 임계값을 검증 데이터에서 결정합니다.

## 2. 영상 입력 파일과 실행 위치

실행 코드는 `backend/video_worker.py`입니다. `--video`에 파일 경로 또는 허용된 라이브 스트림 주소, `--model`에 **추가 학습한** `best.pt`를 전달합니다. `visible`, `invisible` 두 클래스가 아니면 실행을 거부합니다.

녹화 영상은 실시간 현장 정보가 아니므로, 웹 시연에는 반드시 `--recorded-demo`를 사용합니다.

```sh
python -m backend.video_worker --animal african_porcupine --video videos/porcupine.mp4 --model models/porcupine/best.pt --api http://localhost:8787 --recorded-demo
```

이 명령은 재생 중 분석 결과를 `POST /api/demo/visibility`에 보냅니다. 프론트엔드에는 `SIMULATED`로 표시됩니다. Python 서버 8000에도 같은 데모 endpoint가 있습니다.

실제 라이브 스트림을 연결할 때는 서버 환경과 PC 환경에 같은 `AI_WRITE_TOKEN`을 설정한 뒤 `--recorded-demo` 없이 실행합니다. 환경 변수 값은 팀이 직접 발급·보관합니다.

```sh
python -m backend.video_worker --animal japanese_macaque --video STREAM_URL --model models/macaque/best.pt --api http://localhost:8000
```

분석 결과는 약 2초 간격으로 전송합니다. 저신뢰 프레임은 `UNKNOWN`, 전환은 3회 연속 같은 상태 후 적용합니다. 영상 읽기 종료/실패에도 `UNKNOWN`을 전송합니다. `confidence`는 영상 분류기의 확신도이며 미래 관찰 확률이 아닙니다.

## 3. 웹사이트 결과 입력 API

```http
POST /api/visibility
Authorization: Bearer <AI_WRITE_TOKEN>
Content-Type: application/json

{
  "animal_id": "rock_hyrax",
  "visibility": "VISIBLE",
  "confidence": 0.91,
  "observed_at": "<현재 프레임의 ISO 8601 시각, 시간대 포함>"
}
```

가능한 상태는 `VISIBLE`, `INVISIBLE`, `UNKNOWN`입니다. ID·확신도 범위·시각·인증을 검사합니다. 같은 시각 또는 순서가 뒤집힌 프레임은 409로 거부합니다. 실제 AI 상태는 데모 패널이 덮어쓰지 못합니다. 90초 이상 오래된 관측은 `GET /api/animals`에서 `UNKNOWN`으로 반환합니다. 웹의 마커, 목록 카드, 상세 상태와 마지막 업데이트 시각이 3초 이내 함께 바뀝니다.

배포된 사이트가 계정 전용이면 PC의 일반 requests 클라이언트는 로그인 게이트를 통과하지 못할 수 있습니다. 현재 브라우저 웹앱의 동일 출처 API는 동작하지만, **외부 Python의 배포 API 접속은 아직 검증하지 않았습니다.** 팀의 실제 배포 단계에서 서버 간 인증 경로를 마련하거나, 전용 Python API를 HTTPS로 배포하고 Worker가 그 서비스를 호출하도록 구성해야 합니다. 외부 접속을 위해 사이트 공개 범위를 자동으로 변경하지 않습니다. 현재 바로 실행 가능한 경로는 로컬 Worker(8787) 또는 Python(8000)입니다.

## 4. 현재 배포한 규칙 전망

관측 이력이 없는 현재는 `backend/prediction_pipeline.py`로 가정 조건 분석과 결과 표를 생성하고, Worker의 `shared/python-outlook.mjs`가 현재 조건에 맞는 표의 행을 조회합니다. Python이 생성한 표의 SHA-256 ID와 생성 시각을 응답에 포함합니다. 새 표는 인증된 `POST /api/prediction/model`로 공유 D1에 저장할 수 있습니다. D1의 현재 상태와 기상청 날씨, 경로 ETA로 `/api/predict`가 `RULE_BASED_ESTIMATE` 결과를 반환합니다. `/prediction.html`은 별도 저장 없이 조건을 비교하고 CSV로 받는 화면입니다. 10분·30분은 팀의 초기 유지 가설, 겨울철 포큐파인 0°C는 공식 야외 관람 기준입니다. 습도 계수는 0이며 실내 기온을 외부 날씨로 대체하지 않습니다.

아래 학습 모델 경로는 장기 관측 이력을 확보한 이후의 선택 사항입니다. 현재 기능을 사용하기 위해 학습 데이터나 Python 예측 서버가 필요하지 않습니다.

## 4-1. 이후 미래 예측 모델 준비

`metadata.csv`, `visibility.csv`, `weather.csv`, `species.csv`, `zoo_rules.csv`, `training.csv`를 팀 데이터로 구성합니다. 관측 시각과 장소가 일치하는 데이터만 결합합니다. `SIMULATED` 관측은 학습·평가·실제 예측 특징 계산에서 제외합니다.

기본 특징 순서:

`animal_id, visible_now, ratio_5m, ratio_10m, state_duration_min, transitions_10m, hour, eta_min`

`animal_id`는 범주형 문자열, 나머지는 수치입니다. `hour`는 한국 시간입니다. 예측 모델은 이 입력을 받는 scikit-learn Pipeline으로 저장해야 합니다. 환경 특징을 추가할 경우 계약 파일, Python 특징 생성 코드, 모델 manifest의 특징을 함께 확장해야 하며 기온·습도를 임의 생성하지 않습니다.

라벨은 **관측 시점 + eta_min 뒤의 실제 가시성**입니다. 원본 영상/날짜별로 학습·검증·시험을 분리하고 Brier Score, Accuracy, Precision/Recall 및 현재 상태 유지·과거 가시율 기준 모델과 비교합니다. 지금은 데이터·학습 모델이 없으며 성능 수치를 제공하지 않습니다.

## 5. 저장 위치와 모델 manifest

파일:

```text
backend/models/visibility.joblib
backend/models/manifest.json
```

manifest 예시(실제 시험 결과로 채워야 함):

```json
{
  "validated": true,
  "version": "team-validated-version",
  "features": ["animal_id","visible_now","ratio_5m","ratio_10m","state_duration_min","transitions_10m","hour","eta_min"],
  "visible_class": 1,
  "eta_min": 0,
  "eta_max": 15,
  "metrics": {"evaluation_report": "independent-test-report-path"}
}
```

`validated: true`는 모델 성능을 자동 보증하는 장치가 아닙니다. 팀이 독립 시험을 완료하고 시험 보고서를 준비한 뒤 설정합니다. 모델은 서버 시작 시 한 번 로드하며, 요청마다 재학습하지 않습니다. Python·scikit-learn 버전은 학습 환경과 맞추고 팀이 만든 모델 파일을 사용합니다.

## 6. 사용자별 ETA와 예측 반환

웹사이트가 경로 거리/도보속도로 ETA를 계산합니다. 선택 동물이나 현재 위치가 달라져 ETA가 바뀌면 다음 요청이 다시 발생합니다.

```text
GET /api/predict?animal_id=african_porcupine&eta_minutes=8
```

Worker의 `PREDICTION_API_URL`을 외부 Python 서버 origin으로 설정하고, 필요한 경우 양쪽에 같은 `PREDICTION_API_TOKEN`을 설정합니다. Worker가 서버 간 요청을 보내며, 모델 서비스 URL/토큰은 브라우저에 노출하지 않습니다.

Python은 최근 10분의 **실제 AI 기록**을 SQLite에서 읽어 특징을 만듭니다. 최소 20개 이상, 관측 사이 간격 15초 이하, 최근 관측 15초 이내, 알려지지 않은 상태가 없어야 합니다. 현재 코드는 표본 평균을 사용하므로 일정한 간격으로 수집하고, 불규칙 수집 데이터에는 시간가중 특징 생성으로 개선하세요. 모델의 학습 시간 범위 밖 ETA는 `INSUFFICIENT_DATA`로 처리합니다.

모델 출력의 `classes_`에서 manifest의 `visible_class` 위치를 찾아 `predict_proba()` 결과를 가져옵니다. `probability`는 0~1 사이 값입니다. Worker는 ID·ETA·유효 범위·모델 버전을 검사하고 웹사이트에서 백분율로 표시합니다. 모델 미연결/데이터 부족/오류 때는 `null`과 상태를 반환합니다. 임의 확률로 대체하지 않습니다.

현재 Worker의 D1 이력과 Python SQLite 이력은 서로 다른 저장소입니다. 예측을 사용하려면 영상 분석기의 `LOCAL_AI_API`를 Python 주소로 설정해 같은 **실제** 결과를 양쪽에 기록하거나, Python이 팀의 인증된 상태 서버에서 이력을 동기화하는 수집기를 추가해야 합니다. 이 동기화 없이 배포 변수만 설정해도 예측 데이터가 생기는 것은 아닙니다.

## 7. Arduino

```sh
python -m backend.serial_bridge --port /dev/ttyACM0 --api http://localhost:8000
```

동물 ID와 상태가 JSON 한 줄씩 115200 baud로 전송됩니다. Uno 스케치에서 줄 단위 JSON을 파싱해 상태 LED를 켜거나 끄세요. 버튼·토글·WS2812B 경로 프로토콜은 팀의 실제 배선/노드 매핑을 받은 뒤 추가해야 합니다. 이번 산출물에 동작 검증된 Uno 펌웨어는 포함하지 않습니다.

## 팀이 다음에 전달할 자료

1. 동물별 원본 영상과 동물명/촬영 일시/영상 길이. 고정 카메라 구도, 보임/안 보임의 예시 장면을 함께 주면 라벨 기준을 정하기 쉽습니다.
2. 이미 학습했다면 현재 가시성 분류 best.pt와 클래스 이름, 미래 예측 visibility.joblib와 manifest.json 및 학습 특징 목록. 모델이 없으면 영상 라벨링과 학습/검증을 먼저 진행합니다.
3. 계속 분석할 PC 또는 Python 서버. 파일 재생 분석과 라이브 카메라 입력은 구분해서 설정합니다.

진행 순서: 자료 확인 → 라벨/모델 검증 → PC/서버의 video_worker 실행 → 인증된 /api/visibility 입력 → 사이트 자동 갱신. 미래 예측은 별도 학습 모델을 로드한 Python 서비스의 /api/predict를 PREDICTION_API_URL로 연결합니다. 웹 화면은 사용자가 고른 경로의 ETA를 전달합니다.

사이트 화면에서 모델 적용 종을 구분하는 배지는 제거했습니다. 이는 모델의 실제 연결 상태나 API의 데이터 출처를 변경하지 않습니다. 실제 연결 전에는 미래 확률을 생성하지 않습니다.

## 외부 테스트 프로그램

직접 실행 가능한 표준 라이브러리 클라이언트는 `backend/visibility_test.py`이며, 사이트 `/visibility_test.py`에서도 다운로드합니다. 명령과 인증 키 복사 절차는 `PYTHON_CONNECTION.md`에 정리했습니다. 실제 분석 없이 전송할 때는 `mode=test`를 사용하고, 외부 분석기에서 `mode=live`로 새 프레임의 판정을 계속 보내면 됩니다. EXTERNAL_TEST 이력을 실제 관측 학습에 포함하지 않습니다. 웹 자동 조회 주기는 현재 2초입니다.
