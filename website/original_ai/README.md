# SPOT 포큐파인 AI — 웹사이트 반영 요청서

(AI 설명은 대화창에 따로 붙여 넣었어. 이 문서는 파일 구성과 할 일을 정리한 거야.)

## 1. 폴더 구성
1_web/            ← 웹사이트에 붙일 것은 이 폴더만 쓰면 돼
  - porcupine_service.py : 웹에서 부를 함수 get_porcupine_status(...) 하나가 들어 있어
  - predict.py            : 예측 모델 코드 (porcupine_service.py가 import함, 같은 폴더에 둘 것)
  - porcupine_model.joblib: 이미 학습해 둔 모델 파일 (요청마다 학습할 필요 없음)
  - demo_live_state.json  : 카메라가 없을 때 쓰는 데모용 위치 정보
  - example_web_output.json: get_porcupine_status 결과 예시
2_camera/    ← 웹캠이 연결된 컴퓨터에서 따로 돌아가는 프로그램 (웹사이트 코드 아님)
  - live_camera.py : 웹캠 → MegaDetector → tracker → LED 신호 + live_state.json 갱신(1초마다) + real_porcupine_log.csv 기록(1분마다)
  - tracker.py     : 검출 박스 → 보임/안 보임, 구역, 숨은 곳 추정
  - zones.json     : 웹캠 화면 위 구역 좌표 (임시값)
3_arduino/
  - porcupine_led.ino : 시리얼 '1'/'0'으로 피지컬 맵 LED 켜고 끄기
4_training/         ← 웹 반영에는 필요 없음 (모델 다시 학습·시험할 때만)
  - make_fake_data.py, fake_porcupine_log.csv, train_and_save.py, test_tracker.py, predict.py

## 2. 웹에서 부를 함수
from porcupine_service import get_porcupine_status

get_porcupine_status(walk_min, now_weather, forecast, sunset, crowd=0.3)
- walk_min    : 사용자 현재 위치 → 포큐파인 우리까지 도보 시간(분). 3D 지도의 내 위치로 계산해.
- now_weather : {"weather": "맑음|흐림|비", "temp": °C, "humidity": %, "light": lux}
- forecast    : {"weather": "맑음|흐림|비", "temp": °C}  ← (현재 시각 + walk_min) 시점 예보
- sunset      : 오늘 일몰 "HH:MM"
- crowd       : 관람객 혼잡도 0~1 (아직 실시간 값 없음 → 데모값)

반환 예시
{
  "animal": "아프리카 포큐파인",
  "visible_now": false,        ← 지금 보이나 (실시간 표시용)
  "camera_connected": false,   ← false면 데모 위치로 계산한 것
  "feeding_soon": true,        ← 먹이 시간 30분 전부터 true
  "pilot": true,               ← 가짜 데이터로 학습한 시범 예측
  "arrive_in_min": 12,
  "forecast_weather": "흐림",
  "visible_prob": 0.74,        ← 도착했을 때 보일 확률 (관람 시간 밖이면 null)
  "message": null              ← 관람 시간 밖이면 "관람 시간이 아니에요"
}

## 3. 입력값 채우는 법
- 날씨: 우리 웹사이트에 이미 연결된 날씨 API를 그대로 써. 새 날씨 API를 붙이지 마.
  · 날씨 값은 3가지로 바꿔서 넣어: 맑음·구름조금 → "맑음" / 구름많음·흐림 → "흐림" / 비·소나기·눈·진눈깨비 → "비"
  · temp, humidity, forecast.temp: 날씨 API 값 (아두이노 온습도 센서가 연결돼 있으면 now 값은 센서 우선)
  · sunset: 날씨 API에 일몰 시각이 있으면 그 값, 없으면 날짜로 계산
- light(조도): 아두이노 조도 센서값. 연결 안 돼 있으면 데모값 (예: 15000)
- crowd: 데모값. 나중에 바꾸기 쉽게 한 곳에 모아줘.
- 포큐파인 위치와 지금 보이는지: porcupine_service.py가 live_state.json에서 알아서 읽어. 파일이 없거나 2분 넘게 안 바뀌면 demo_live_state.json으로 대체해.
  live_state.json 위치는 환경변수 PORCUPINE_LIVE_STATE로 지정할 수 있어.

## 4. 해줄 일
1) 우리 웹사이트 코드 구조를 먼저 확인하고, 1_web 폴더를 어떻게 붙일지 정해서 이유와 함께 먼저 알려줘.
   - 백엔드가 Python이면: get_porcupine_status를 부르는 API 엔드포인트 하나 추가 (예: GET /api/porcupine?walk_min=12)
   - 백엔드가 Python이 아니면: 1_web 폴더로 작은 Python API 서버(Flask/FastAPI 등)를 따로 띄우고 웹이 그걸 호출
   - 필요 패키지: scikit-learn, pandas, numpy, joblib
   - porcupine_model.joblib은 scikit-learn 1.9.1로 저장했어. 서버의 scikit-learn 버전이 다르면 불러오기가 안 될 수 있으니, 그땐 4_training 폴더에서 train_and_save.py를 그 서버 환경에서 다시 실행해서 모델 파일을 새로 만들어.
2) 동물 팝업 표시
   - 지금 보이는지(visible_now)를 실시간 표시
   - 도보 범위 안이고 지금 보이면: 기존 규칙 그대로 "도착해도 보여요" (예측 안 씀)
   - 도보 범위 밖: "도착(약 N분 후) 시 보일 확률 XX%" + 도착 시점 날씨 아이콘
   - 확률 색: 60% 이상 초록 / 30~60% 노랑 / 30% 미만 빨강
   - feeding_soon이 true면 "곧 먹이 시간이에요"
   - message가 있으면 확률 대신 그 문구
   - pilot이 true면 작은 글씨로 "시범 예측", camera_connected가 false면 작은 글씨로 "카메라 연결 안 됨"
3) live_camera.py는 웹사이트와 별개 프로그램이야. 웹캠 컴퓨터와 웹 서버가 같은 컴퓨터면 경로만 맞추면 되고, 다르면 live_state.json을 웹 서버로 올리는 방법을 제안해줘.

## 5. 지켜줘
- 기존 3D 지도, 내 위치 표시, 디자인은 바꾸지 마. 팝업에 정보만 추가해.
- predict.py, tracker.py, porcupine_service.py의 판단 로직(입력 항목, 구역 이름, 보임/안 보임 구분)은 바꾸지 마. 경로 설정 정도만 손대도 돼.
- 바꾼 파일과 바꾼 내용을 마지막에 목록으로 정리해줘.
