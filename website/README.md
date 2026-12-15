# 현재 운영: 포큐파인 서버 예측

포큐파인 예측은 사이트 서버에서 제공된 HGB 모델로 직접 계산하며 별도 Python 실행이 필요하지 않습니다. 원본 Python과 2,048개 조건의 확률 일치를 검증했습니다. 일본원숭이·바위너구리는 일반 동물의 저장된 보임/안 보임 상태로 전환했습니다. 아래의 이전 Python 상시 연결 설명보다 [SPOT_PYTHON_API.md](SPOT_PYTHON_API.md)가 우선합니다.

# Wander to Wonder

현재 포큐파인 연동은 제공된 **3단계 AI + 원본 get_porcupine_status()** 방식입니다. 실행·카메라 연결은 [SPOT_PYTHON_API.md](SPOT_PYTHON_API.md)를 우선 참고하세요. `backend/spot_porcupine/1_web`의 판단 코드·모델은 원본 그대로이며, `worker/porcupine-service.mjs`가 Python 결과 전달과 팝업 표시를 맡습니다. 기존 RF·위치 미사용 모델 파일은 이전 구현 기록으로 보관하지만 배포 설정 `PORCUPINE_SERVICE_ENABLED=1`에서는 포큐파인 요청에 사용하지 않습니다.

서울어린이대공원 동물 지도 및 가시성·GPS 안내 프로토타입. 한양대학교 STDT × ACDT, Track A Group 3.

## 빠른 체험

1. 지도에 표시된 7개 구역 아이콘을 누르면 해당 구역의 동물 목록이 열립니다. 목록에는 등록 동물 37종이 모두 포함됩니다. 대표 3종을 선택하면 추가 경로 정보를 제공합니다.
2. 왼쪽 위 출발지에서 공원 안 가상 출발지 또는 실제 GPS를 고릅니다.
3. 거리·ETA·도착 시점 관찰 전망을 확인하고 **길안내 받기**를 누릅니다.
4. **경로 미리보기** 또는 **도착 화면 미리보기**를 누릅니다.
5. 다음 동물은 도착한 지점에서 이어서 안내합니다.
6. 포큐파인은 별도 Python 연결 프로그램이 보낸 원본 함수 결과를 읽습니다. `/connect`에서 프로그램·설치 안내를 받을 수 있습니다. 일본원숭이·바위너구리의 기존 상태 연결은 유지됩니다.

## 실행

Node.js 22.13 이상(권장 24), Python 3.11 이상. 프론트엔드와 배포용 API는 Python 없이 실행됩니다.

```sh
npm ci
npm run dev
```

개발 앱은 기본 `http://localhost:3000`, Worker API는 `http://127.0.0.1:8787`입니다. 개발 스크립트가 로컬 D1 마이그레이션을 적용하고 두 서버를 함께 시작합니다. `.wrangler/state`에 데모 상태가 저장됩니다.

```sh
npm test
python -m unittest discover -s tests -p 'test_python_api.py' -v
npm run build
```

Python 시험은 FastAPI·httpx가 설치되어 있어야 합니다. 전체 Python 환경은 아래와 같이 설치합니다.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Windows에서는 `.venv\Scripts\activate`를 사용합니다. Python AI 서비스의 OpenAPI 문서는 `http://localhost:8000/docs`입니다.

## 구현 구조

| 경로 | 역할 |
|---|---|
| `src/main.tsx`, `src/style.css` | React·TypeScript 모바일 지도 UI |
| `src/data/park.json` | 실제 OSM 공원 폴리곤·건물·보행로·연결 그래프 |
| `shared/catalog.json` | 공식 공개 동물 목록 37종과 고정 데모 상태의 유일한 원본 |
| `shared/contracts.json` | 공통 동물 ID·상태·예측 특징 순서·유효 시간 계약 |
| `shared/navigation.mjs` | Dijkstra·지오펜싱·스냅·도착 판정 |
| `worker/api.mjs` | 배포 API·D1 공유 상태·인증된 영상 결과 수신·예측 프록시 |
| `drizzle/` | 배포/로컬 데이터베이스 마이그레이션 |
| `backend/app.py` | 선택 설치하는 FastAPI·SQLite·joblib 예측 서비스 |
| `backend/video_worker.py` | 학습된 YOLO 분류 결과를 API로 전송 |
| `backend/serial_bridge.py` | 같은 상태를 Arduino에 115200 baud로 전송 |
| `scripts/build-worker.mjs` | Vite 산출물과 정적 파일을 Worker에 포함 |
| `public/paths.geojson`, `path_nodes.json`, `enclosures.json` | 지도 데이터 교환용 내보내기 |
| `AI_INTEGRATION.md` | 영상·미래 예측 모델 연결 방법 |
| `TEST_REPORT.md`, `SOURCES.md` | 검증 결과·자료 출처·남은 확인 항목 |

## 배포 환경 변수

| 이름 | 용도 | 기본 동작 |
|---|---|---|
| `AI_WRITE_TOKEN` | `POST /api/visibility`의 Bearer 토큰, 서버에만 저장 | 미설정 시 실제 AI 쓰기를 503으로 거부 |
| `PREDICTION_API_URL` | 외부 Python 예측 서비스 HTTPS origin | 미설정 시 Python 결과 표 조회(`RULE_BASED_ESTIMATE`, `probability: null`) |
| `PREDICTION_API_TOKEN` | 서버 간 예측 요청 인증 | 선택 사항 |
| `VISIBILITY_DB` | Python 관측 SQLite 파일 경로 | `backend/visibility.sqlite` |
| `MODEL_DIR` | Python 모델/manifest 저장 폴더 | `backend/models/` |
| `LOCAL_AI_API` | 영상 결과를 로컬 Python에도 복제할 origin | 미설정 시 복제 안 함 |

웹 배포는 Cloudflare Worker + D1을 사용합니다. `.openai/hosting.json`은 D1 바인딩 `DB`를 선언합니다. 마이그레이션과 `dist/server/index.js`를 함께 배포해야 합니다. Python 영상/예측은 별도 PC나 Python 서버에서 실행합니다. 비밀값은 프론트엔드 또는 git에 넣지 않습니다.

## 현재 데이터의 의미

- 지도는 실제 OSM 지리 데이터입니다. 외부 타일 없이도 조작할 수 있고, 구역 색상 버튼으로 색상 표시를 켜거나 끕니다. 외부 지역 타일은 표시하지 않습니다.
- 경계는 OSM 공원 폴리곤입니다. 공식 측량 경계와 현장 검증 자료는 아직 없습니다.
- 37종은 공식 홈페이지 **등록 목록**이며, 현재 전시 중인 전체 종 수가 아닙니다. 이전 동물이 현재 관람 가능하다고 표시하지 않습니다. 운영 상태 기본값은 `UNKNOWN`입니다.
- 종별 좌표를 만들지 않았습니다. 구역 마커는 OSM의 기존 구역 대표 위치이고, 경로 끝은 그 주변의 연결된 보행로입니다. 현재 동물사 입구라고 주장하지 않습니다.
- 모든 길안내는 현장 미검증 **데모 경로**입니다. 입구와 연결되지 않은 OSM 구간을 가짜 선으로 잇지 않았습니다. 정문·서문 선택지는 해당 입구에서 떨어진 보행로이며 거리 차이를 이름에 명시합니다. 후문·구의문은 연결된 검증 지점을 확보하기 전 제공하지 않습니다.
- 일반 동물의 불빛은 `shared/catalog.json`에 저장되어 새로고침해도 바뀌지 않습니다. 실제 관찰값이 아닙니다.
- 세 핵심 동물은 API 상태를 읽고, 실제 AI 데이터가 90초 이상 오래되거나 연결이 끊기면 `UNKNOWN`이 됩니다.
- 미래 확률은 실제 관측 데이터와 검증된 모델이 있을 때만 제공됩니다.

## GPS

실제 위치는 브라우저에서만 계산하며 서버로 전송하지 않습니다. HTTPS 또는 localhost와 위치 권한이 필요합니다. 정확도 40m 초과는 위치 반영을 보류하고, 경계 부근에서 오차 원이 경계와 겹치면 외부라고 단정하지 않습니다. 연결된 보행로에서 35m보다 멀면 수동 출발지를 안내합니다. 도착은 정확도 25m 이하·대상 노드 20m 이내·3회 이상·10초 이상 유지 조건을 함께 사용합니다. 현재는 실제 동물사가 아닌 데모 보행로 지점 도달을 표시합니다.

현장 GPS 검증, 공식 관람 지점 측량, 통행 제한 반영 전에는 실서비스 보행 안내로 확정하지 마세요.

## 지도 데이터 재생성

`scripts/extract-osm.py`는 `research_osm.txt`라는 원본 OSM XML을 읽습니다. 이 파일은 다운로드 기록이므로 배포 소스에는 포함하지 않았습니다. 다음의 API에서 같은 범위의 최신 자료를 받은 후 실행할 수 있습니다. 최신 지도는 현재 스냅샷과 다를 수 있습니다.

`https://www.openstreetmap.org/api/0.6/map?bbox=127.074,37.539,127.091,37.553`

```sh
python scripts/extract-osm.py
```

검증된 현장 데이터를 확보하면 `src/data/park.json`의 구역·노드·연결을 교체하고 검증 상태를 갱신해야 합니다. `public/enclosures.json`만 수정해도 프론트엔드 좌표가 바뀌는 구조는 아닙니다.

## 지도 UI 업데이트

전체 화면 지도, 상단 검색/출발지, 하단 접이식 동물 목록을 사용합니다. 열대동물관·꼬마동물마을·원숭이마을·맹수마을·초식동물마을·바다동물관·물새장을 7개 색상과 아이콘으로 구분합니다. 화면에는 버전 안내를 반복하지 않으며 데이터 출처와 연동 상태는 설정에 표시합니다.

`shared/zone-guide.mjs`는 37종의 **탐색용 구역 분류**입니다. 현재 전시 위치의 검증값은 기존 `catalog.json`의 `zone`/`location_verified`에 유지되므로 안내 분류를 실제 위치 데이터로 사용하지 않습니다. 초식동물마을은 OSM 사슴마을 일대를 기준으로 한 안내 표시이며 지도에 위치 확인 중으로 표시합니다. 색상 도형은 OSM 건물/전시 구역 폴리곤에 적용한 안내 표현으로 공식 구역 경계가 아닙니다.

## 사진·지도 조작·날씨 업데이트

- 37종을 실제 사진으로 표시하며 사진별 원저작자·라이선스를 설정의 사진 출처에서 확인할 수 있습니다.
- 한 손가락 이동, 두 손가락 확대·회전, PC Shift+휠/오른쪽 드래그 회전, 좌우 30도 버튼과 북쪽 복귀를 지원합니다. 사진과 구역 이름은 회전 중에도 읽을 수 있게 유지합니다.
- 방문객 화면에 분석 대상 종 수나 종별 모델 연결 여부를 배지로 구분하지 않습니다. 상태 수신 API는 기존 ID와 계약을 유지합니다.
- 지도 위 현재 시각은 한국 시간으로 매초 갱신합니다. 온습도는 GET /api/weather에서 기상청 능동 지역 자료를 조회합니다. 관측 시각과 조회 시각은 구분하며 통신 실패 때 임의 값을 표시하지 않습니다.
- 관심 동물은 상세 정보의 별 버튼으로 저장하고 상단 저장 필터에서 모아봅니다. 기기 브라우저에 저장됩니다.
- 영상 연결을 위해서는 영상/라벨/학습 모델, 분석을 계속 실행할 PC 또는 Python 서버, AI_WRITE_TOKEN 설정이 필요합니다. 영상 파일을 대화에 제공하는 것은 데이터 검토와 연결 작업의 시작이며, 대화창이 계속 분석을 실행하는 서버는 아닙니다.

## 지도 바탕 스타일

공원 내부 OSM 지형은 유지하면서 밝은 바탕, 연두색 녹지, 회색 건물, 청록색 수면과 흰색 산책로로 구분합니다. 산책로는 테두리를 먼저 그리고 내부를 이어 그려 교차 지점의 이음선을 없앴으며, 확대 배율에 맞춰 선 두께도 변합니다. 초기 화면은 동물원 중심 확대 배율을 사용하고 동물원 전체 보기 버튼은 상하 패널 공간을 제외한 영역에 구역들을 맞춥니다. 공원 밖 지형은 계속 가립니다. 지도 표현은 자체 OSM 벡터이며 네이버 지도 API를 사용하지 않습니다.

## 동물원 내부 길찾기와 하단 정보창 수정

- 관람로 81개(기존 OSM 66개 + 지도 기반 보완 중심선 15개)를 지도와 길찾기에 동일하게 사용합니다. `python scripts/build-navigation.py`로 그래프를 재생성합니다. 구역 중심을 먼 외부 보행로에 스냅하지 않고 7개 관 앞의 명시된 도착 지점을 사용합니다. 보완 좌표의 출처와 현장 미실측 상태는 SOURCES.md를 확인하세요.
- 출발지에는 모든 7개 관 앞 관람로와 기존 공원 보행 지점을 제공합니다. GPS는 기존 정확도·공원 경계·도착 검사와 함께 사용합니다.
- 목록/상세 창은 상단 손잡이를 드래그해 임의 높이로 조절합니다. 손잡이 클릭으로 접거나 다시 펼치고, 키보드 위/아래/Home/End 키로도 조절할 수 있습니다.
- 길안내를 시작하면 정보창을 64px 요약 표시로 접고 상단 출발지·날씨·필터를 숨깁니다. 펼치기 버튼 또는 위쪽 드래그로 자세한 정보를 다시 볼 수 있습니다.
- 경로를 맞출 때 작은 화면에서도 양수의 지도 가용 영역을 사용하고 진행 중인 지도 애니메이션을 멈춰 연속 선택에 따른 배율 오류를 방지합니다.

## 외부 Python 가시성 입력 (배포 설정 완료)

`PYTHON_CONNECTION.md`의 실행 명령과 API 계약을 사용하세요. `/connect`에서 소유자 로그인 후 전송 키를 복사하고, 다운로드한 `visibility_test.py`를 `python3 visibility_test.py`로 실행합니다. Python 표준 라이브러리만 사용합니다. `--cycle --cycles 1 --interval 8`로 세 상태를 순환합니다. `POST /api/visibility`의 `mode=test`는 지속되는 테스트 상태, `mode=live`는 90초 신선도 검사 대상 실제 관측입니다. HIDDEN 입력은 기존 INVISIBLE과 호환되며 모든 화면은 D1 공통 상태를 약 2초마다 읽습니다. 현재 배포 서버에 쓰기 키와 소유자 설정을 secret으로 구성합니다.

## 관측 이력 없이 시작하는 관찰 전망

`/prediction.html`에서 조건 비교와 CSV 다운로드를 할 수 있습니다. `/api/predict`는 D1 현재 상태와 기상청 지역 관측, 경로 ETA를 읽어 자동 계산합니다. 모델 서버를 따로 실행할 필요가 없습니다. Python 계산은 `backend/prediction_pipeline.py`, 내보낸 결과는 `shared/python-prediction-model.json`, 서버 조회는 `shared/python-outlook.mjs`에 있습니다. `/api/prediction/model`로 새 결과를 저장하면 모든 접속 화면이 10초 안에 갱신합니다. 10분·30분 유지 가설은 검증된 계수가 아닙니다. 습도는 수집만 하며 실내 온도를 외부 기온으로 대체하지 않습니다. 상세 사용 방법은 `PREDICTION_GUIDE.md`에 있습니다.

## 첨부 포큐파인 랜덤포레스트 연결

현재 지도 팝업의 포큐파인은 첨부 `predict.py`로 실제 학습한 합성 데이터 랜덤포레스트를 사용합니다. 기존 정성 규칙 비교와 구별됩니다. `/porcupine-prediction.html`에서 입력별 확률을 확인하고 `/PORCUPINE_ML.md`에서 실행·연결·변경 파일을 확인하세요. 48일 학습/12일 시험, 200개 트리를 웹으로 정확히 내보냈으며 405개 입력을 Python 원본과 대조했습니다. 센서·위치·도착 예보는 현재 가정값이며 시범 예측으로 표시합니다.

## 최신 포큐파인 모델: 현재 위치 미사용

현재 구현은 행동 로그에서 시간·환경과 N분 뒤 가시성을 연결해 학습한 2클래스 모델입니다. 현재 구역·체류 시간은 화면·API·모델 특징에서 모두 제외합니다. 로그를 가상 현재 상태로 재생하지 않습니다. 실제 변경과 검증은 PORCUPINE_ML.md를 확인하세요. 이전 구역 예측 모델 설명은 버전 10의 기록입니다.
