# 발표 시연 상황 검증

원본 모델의 높은 확률 조건82% 및 기본 상태로 바꾼74%, 시연 상태 선택과 일반 입력에 대한 수동 상태 거부, 발표용 상태·일반 영상 상태의 격리와 무 DB 쓰기, 예시 날짜·주말 입력의 안정성, 대기추천44%→83%, 잘못된 시연ID 거부를 확인했습니다. 모델은 재학습·가중치 변경하지 않았습니다.

# 도착 후 대기 안내 검증

도착 후 가장 이른 기준 통과 시점, 비단조 확률, 누적 확률 합성 금지, 이미 높은 도착 확률, 가까운 보임 규칙, 추가 대기15분·출발후30분 한계, 초 단위 관람 종료 경계, 도착 후 관람 종료, 실제 제공 모델의 시점별 일치와 API 노출을 검증했습니다. 도착 후 약7분·83% 안내 예시를 원본 모델로 재현했습니다. 상세 기준은 SPOT_PYTHON_API.md에 기록했습니다.

# 안 보임·예측 이유 표시

원본 모델의 2,048개 입력에서 설명 기여도의 합이 실제 모델 점수를 재구성하는지 확인했습니다. 확률은 이전과 동일하며 재학습하지 않았습니다. 예시·영상 출처 구분, 은신 가능성·검출 불가 설명, 구역·체류시간 비공개, 관람 시간 밖 이유 생성 중지, API 74% 및 구체적인 시간·온습도 설명을 검증했습니다. 지도·GPS·일본원숭이/바위너구리 일반 상태는 유지합니다.

# 2026-11-21 상시 예측 연결 수정

- 원인: 기존 배포가 임시 Python 프로세스의 heartbeat에 의존해 프로세스 종료 후 503을 반환했습니다.
- 수정: 제공 HGB의 300개 학습 트리를 사이트 서버에서 직접 실행합니다. 재학습·확률 근사표·임의 확률을 사용하지 않습니다. 원본 joblib 및 Python 판단 파일은 변경하지 않았습니다.
- 원본 Python과 2,048개 조건의 확률을 비교했습니다. 표시 확률 전부 일치, 최대 원시 확률 차이 2.220446049250313e-16.
- 별도 Python 프로세스 없이 API 200 응답·74% 예시, 실제 카메라 상태 인증·두 기기 조회·2분 만료·시연 분리, 일본원숭이/바위너구리 AI 데이터 차단을 검증했습니다.
- JavaScript/Worker 시험 51개 통과. 기존 내부 길·관별 출발지·관람로 목적지·GPS 판정 관련 회귀 시험 포함.
- 기존 지도 스타일·회전·보행 그래프·GPS·실사 사진·정보창 드래그 동작은 유지했습니다.
- 실제 현장 GPS·카메라·LED, 실제 동물 로그로 학습한 정확도, 미래 날씨 예보 및 아두이노 센서는 별도로 검증/연결해야 합니다.

# 제공된 포큐파인 Python 서비스 연결 검증

2026-11-21 KST. 기존 지도/GPS 보행 그래프·마커·실사 이미지는 변경하지 않았습니다.

- JavaScript/Worker: 45개 시험 통과. 신규 연결 대기열, 인증, 중복 처리, 잘못된 ETA 거부, 다른 클라이언트 조회, 시연/실시간 분리, 연결 만료 및 확률 표시 경계를 포함합니다.
- 원본 Python 서비스: 4개 통합 시험 통과. 원본 SHA-256, 74% 기준 결과, 모델 캐시, 관람 시간, live_state 수신/2분 만료, HTTP 인증 및 시연 분리를 확인했습니다.
- 제공 모델을 scikit-learn 1.9.1에서 로드했습니다. 재학습·모델 변환·판단 로직 수정은 없습니다.
- TypeScript 검사 및 프로덕션 빌드 통과.
- 실제 배포 사이트에서 원본 함수의 74% 결과, 관람 시간 밖 null 확률, 보임→안 보임 자동 갱신, 카메라 파일 제거 후 미연결 표시, 독립 API 클라이언트 두 개의 공유 상태, 무인증 요청 거부, 모델 패키지 소유자 접근 보호를 확인했습니다. 갱신 중에도 마지막으로 완료된 안내를 유지합니다.
- 실제 휴대전화의 현장 GPS 검증, 실제 카메라·LED 하드웨어 검증, 실측 로그 기반 예측 성능 평가는 포함하지 않습니다.
- Python 연결 프로그램은 계속 실행해야 합니다. 현재 대화의 실행 환경은 상시 운영 서버가 아닙니다.

실행:

```bash
npm test
PYTHONPATH=.sites-runtime/porcupine-python OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 tests/test_spot_service.py
npm run build
```

일반 사용자 환경은 `backend/spot_porcupine/requirements.txt` 설치 후 `python tests/test_spot_service.py`를 실행합니다. `.sites-runtime` 경로는 개발 환경의 격리 설치 경로이며 배포에 포함하지 않습니다.

## 이전 구현 검증 기록

# 기능 구현 및 시험 결과

검증일: 2026-11-20. Node 24, Python 3.12 실행 환경, Chrome 브라우저.

## 자동 시험

`npm test`: **40/40 통과**.

`python -m unittest discover -s tests -p 'test_python_api.py' -v`: **4/4 통과**.

TypeScript 타입 검사와 Vite 프로덕션 빌드 통과. Worker의 정적 파일 임베딩 빌드 통과.

| 항목 | 결과 |
|---|---|
| 등록 목록 37종과 고정된 일반 동물 상태 | 연속 API 호출에서 동일, 미확인 운영 상태 UNKNOWN 유지 |
| 모든 수동 출발지 → 7개 관 | 표시된 OSM·보완 관람로 간선으로 연결됨, 도착 좌표 일치 |
| 최단 경로 | 가중 Dijkstra의 짧은 경로 선택과 도달 불가 처리 확인 |
| 외부 GPS | 정확한 외부 좌표의 시작 차단 로직 통과 |
| 낮은 GPS 정확도 | 외부로 단정하지 않고 LOW_ACCURACY 처리 |
| 공원 경계 GPS | 오차 원이 경계와 겹치면 BOUNDARY_UNCERTAIN 처리 |
| 도착 판정 | 20m·정확도 25m·3회·10초 기준과 나쁜 GPS에서 초기화 확인 |
| 다음 동물 | 이전 도착 노드를 새 경로의 첫 노드로 사용 |
| 상태 갱신 | 공유 SQLite/D1 호환 어댑터 읽기·쓰기 및 일반 동물 상태 보호 확인 |
| 실제 결과 수신 인증 | 무인증 거부, 정상 인증 수신, 데모가 실제 상태를 덮어쓰지 못함 |
| 입력 검증 | 잘못된 ID·상태·확신도·시각 거부 |
| 오래된 실제 관측 | 90초 초과는 UNKNOWN |
| 외부 모델 없음 | probability=null, RULE_BASED_ESTIMATE; 내장 규칙으로 정성 전망 반환 |
| 잘못된 ETA | 누락/음수 거부 |
| 관람 중단 | 데모 CLOSED 상태 기록 및 UI 길안내 제한 |

## 브라우저에서 직접 시험

| 항목 | 결과 |
|---|---|
| 첫 방문·지도 로딩 | 외부 타일 없이 OSM 지역 데이터로 지도 정상 표시 |
| 동물 선택 | 목록에서 핵심 종 상세 패널 열림, 불빛·상태·거리·ETA 표시 |
| 현재 안 보이는 종 | 일본원숭이 선택과 경로 계산 가능 |
| 도착 시점 정보 | ETA 기반 예상 도착 시각 및 규칙 전망 구현. 최신 변경의 브라우저 조작 시험은 미수행 |
| 가상 도착 | 실제 도착과 구분된 완료 화면 표시 |
| 연속 방문 | 포큐파인 도착 후 일본원숭이 선택 시 새 출발지가 포큐파인 데모 도착 지점, 새 거리 152m |
| 데모 상태 입력 | 개발자 패널의 상태 변경이 서버 저장 후 카드·마커에 반영됨 |
| 연결 끊김 | 개발자 연결 중단 시험 시 핵심 3종 UNKNOWN·연결 중단 표시, 일반 고정 상태 유지 |
| 모바일 레이아웃 | 390px·320px iframe viewport로 지도·목록·하단 메뉴 확인. 320px 헤더 넘침 수정 |
| 모바일 검색 | 390px에서 '바위' 검색 시 바위너구리 1종 표시, 선택 후 지도/상세로 전환 |
| 모바일 상세 | 스크롤 가능한 하단 패널, 지도와 분리된 메뉴, 펼치기/드래그 컨트롤 구현 |

브라우저 시험의 모바일 크기는 실제 CSS viewport를 사용한 iframe 검사이며 실제 iPhone/Android 하드웨어 시험은 아닙니다. GPS 기능 버튼은 구현되어 있지만 브라우저 위치 권한 허용·거부의 모든 조합과 현장 이동은 검증하지 못했습니다. 이를 통과했다고 주장하지 않습니다.

## 실제 구현·데모·외부 자료 필요 구분

| 구분 | 기능 |
|---|---|
| 실제 구현 | React UI, 지리 좌표 지도, 검색/필터, 실제 브라우저 geolocation.watchPosition, 경계/오차 검사, 최단경로 계산, ETA 재계산, 상태 API, D1 영속 저장, 결과 수신 인증, Python API, 모델 로딩 인터페이스 |
| 데모 데이터/안내 | 모든 기본 가시성, 기존 구역 대표 마커, 현장 미검증 OSM 보행 경로, 수동 가상 출발지, 가상 이동/도착, 운영 중단 시험 |
| 아직 제공되지 않음 | 세 동물의 영상/라벨, 학습된 영상 분류기, 검증된 미래 예측 모델과 평가자료, 현재 전시 확인, 공식 측량 경계, 실제 관람 입구 좌표, 현장 도로 통행 확인, 실제 Arduino 연결 시험 |

## 추가 자료가 있어야 완료되는 부분

1. **현장 길찾기 확정:** 세 동물사의 관람 입구 위·경도, 출입 방향, 실제 연결 보행로·통행 제한·계단 여부를 확인해 `src/data/park.json`의 구역과 그래프를 업데이트해야 합니다. 현재 출발지 중 일부는 정문/서문과 떨어져 있어 간격을 표기했습니다. 후문·구의문은 검증된 연결 좌표가 필요합니다.
2. **실제 AI 판단:** 날짜별 원본 영상, 프레임 라벨, 독립 시험 영상과 추가 학습한 YOLO11 이진 분류 `best.pt`가 필요합니다. 연결 코드는 `backend/video_worker.py`에 있습니다.
3. **미래 가시성:** 실제 시간별 관측 이력, ETA별 미래 라벨, 검증 보고서, scikit-learn Pipeline 모델과 manifest가 필요합니다. `backend/app.py`는 모델을 한 번 로드해 호출합니다.
4. **배포 서버 간 연결:** 별도 Python 예측 서버의 HTTPS 주소와 인증값이 필요합니다. 계정 전용 배포 사이트에 외부 Python이 직접 접속하는 경로는 별도 인증 검증이 필요합니다. 현재 로컬 경로는 동작합니다.
5. **현장 GPS:** 두 운영체제의 휴대전화에서 경계 근처, 수목/건물 주변, 실내 구간, 정지와 이동 상황을 시험해 정확도/도착 반경 기준을 조정해야 합니다.
6. **물리 지도:** 실제 Uno 핀 배선, LED 노드 순서와 버튼/토글 프로토콜이 필요합니다. 상태 전송용 Python 시리얼 브리지만 포함했고 하드웨어 동작은 미검증입니다.

## 알려진 범위

- 등록 목록은 현재 전시 보증이 아닙니다. 정확한 위치를 확보하지 못한 종은 목록에서 정보를 제공하고 동물사 좌표를 생성하지 않았습니다.
- OSM은 공식 측량 경계가 아닙니다. 공식 정보가 확보되면 교체해야 합니다.
- 모델 manifest의 validated 값은 팀의 검증 완료 선언이며 자동 성능 인증이 아닙니다.
- 상태 공유는 3초 polling이며 대규모 운영 시 인증된 관리 UI·변경 기록 보관·호출 제한·이력 정리 정책을 추가할 수 있습니다. 현재 공개 데모 쓰기는 시뮬레이션 상태만 바꿉니다.
- 브라우저 GPS 위치는 서버로 보내지 않습니다.

## 구역 지도 개선 검증

- 기존 보행 안내·상태 API 시험을 유지하면서 지도 UI를 참고 사이트처럼 전면 지도로 변경했습니다.
- 자동 시험으로 7개 구역 아이콘의 목록을 합치면 등록 동물 37종이 정확히 한 번씩 포함됨을 확인했습니다.
- 공원 외부 지형을 마스크로 가리고 지도 이동 범위를 공원 경계로 제한했습니다. 외부 타일은 제거했습니다.
- 브라우저에서 열대동물관 아이콘을 누르면 14종 목록이 열리는 동작을 확인했습니다.
- 반복되는 버전 문구를 방문객 화면에서 제거하고 데이터 출처/현재 연결 상태는 설정에 정리했습니다.

## 사진/조작/관측 정보 개선

- 37종의 실제 사진 파일과 각 사진 출처·촬영자·라이선스 데이터의 대응을 확인했습니다.
- KMA HTML의 기온·습도·관측 시각 파싱, 오래된 관측 판정, 응답 형식 오류, 연말/연초 시각 처리를 자동 시험했습니다.
- 지도 회전, 북쪽 복귀, 현재 시각, 관측 정보 패널, 관심 동물 저장을 구현했습니다.
- 방문객 화면의 종별 AI 배지와 분석 대상 종 수 표시는 제거했습니다.

## 지도 가독성 업데이트 검증

- 18개 기존 자동 시험을 통과했고 상태 API·길찾기 그래프 데이터는 변경하지 않았습니다.
- 브라우저에서 30도 회전, 북쪽 복귀, 동물원 전체 보기와 배율에 따른 도로 두께 변경을 확인했습니다.
- 390×844, 320×700 iframe에서 지도가 렌더링되고 320px 화면에 가로 넘침이 없음을 확인했습니다. 실제 휴대전화 멀티터치 제스처는 별도 시험이 필요합니다.
- 모바일 390px에서 알파카 선택 후 268m/4분 경로와 지도 경로선 표시를 확인했습니다.
- 비교 지도와 같이 밝은 바탕·녹지·건물·굵은 흰 산책로를 구분했습니다. 기존 66개 보행로 형상과 공원 외부 마스크는 유지됩니다.

## 내부 길찾기 수정 회귀 검증

- 구역 중심과 동떨어진 외부 도로 노드를 쓰던 오류를 재현하고 모든 관 앞 도착 지점을 명시했습니다. 9개 출발지×7개 목적지 63개 조합의 경로 연결을 검사합니다.
- 모든 보완 관람로는 약 1m 간격으로 건물·동물사·녹지·수면 폴리곤 내부를 통과하지 않음을 검사합니다. 모든 경로 그래프 간선이 표시용 보행로 형상 위에 있음을 검사합니다.
- 바다동물관에서 포큐파인 선택 시 약 301m 경로가 꼬마동물마을 앞 관람로로 끝나는 것을 브라우저에서 확인했습니다. 맹수마을에서 같은 목적지로 약 127m, 열대동물관에서 바다동물관으로 약 336m 안내도 확인했습니다.
- 브라우저에서 상세 창 손잡이를 마우스로 위/아래로 드래그해 중간 높이를 유지하고 64px까지 접히는 것을 확인했습니다. 길안내 시작 시 자동 접힘, 작은 화면 320×700에서 가로 넘침 없음과 목적지 표시를 확인했습니다. 실제 휴대전화 GPS·멀티터치 현장 시험은 별도입니다.
- 관 앞 좌표와 보완 길은 지도 자료 기반이며 실제 출입문·현장 통제/폐쇄 확인은 완료하지 않았습니다.

- 추가 브라우저 확인: 390px 목록 창을 드래그해 64px로 접었으며, 320px 길안내에서 전체 경로 선의 화면 좌표가 x=50~270px, y=143~549px 안에 들어오는 것을 확인했습니다.

## 외부 Python 입력 회귀 검증

- JavaScript 24개 통과: 인증, HIDDEN 호환, 세 종×세 상태의 공유 저장/재조회, 테스트 상태 지속, 잘못된 mode·과거 시각 거부, 외부 상태의 익명 테스트 덮어쓰기 차단, 소유자 전송 키 복사 권한/동일 출처 검사를 추가했습니다.
- 표준 라이브러리 Python 클라이언트 4개 시험 통과: 인증 헤더·JSON·시각, live 확신도 전달, 잘못된 값과 교차 출처 리디렉션 차단을 검사했습니다.
- 기존 지도/GPS·63개 출발지/목적지 조합과 경로 장애물 검사도 유지합니다.
- 실배포 Python 전송 및 독립 접속 화면 반영 결과는 이번 배포 후 확인합니다.

## 규칙 전망 업데이트 (2026-11-20)

- 상태 유지 가설의 10분·30분 경계, UNKNOWN/오래된 관측/종자 상태의 보류, 한국 시각 개장·폐장·자정 경계, 겨울철 포큐파인 0°C 경계와 다른 종에 적용하지 않음, 오래된 날씨 배제, 습도 계수 없음, 읽기 전용 조건 비교 API의 입력 검증을 시험했습니다.
- `/prediction.html`은 조건 입력과 비교 CSV 생성을 제공합니다. 시나리오는 `SCENARIO`로 반환하며 D1 현재 상태에 쓰지 않습니다.
- 지도 파일·GPS 경로 알고리즘·현재 상태 수신 API의 기존 동작은 유지했습니다.
- 현재 조건의 5분 후 전망은 10초 간격, 지도 선택 동물 전망은 10초 경계/관측 상태/날씨/ETA 변경 시 갱신합니다.
- 최신 변경은 실제 휴대전화나 브라우저 조작으로 시험하지 못했습니다. API 배포 검증 결과는 별도 전달합니다.

## Python 결과 표 연결 검증 (2026-11-20)

- `python3 backend/prediction_pipeline.py --rules shared/prediction-rules.json --out public/python-analysis`를 실행해 가정 시나리오 2,187행 및 사이트 조회용 표 486행을 생성했습니다.
- 시간 경계를 10/30분에서 5/15분 또는 15/45분으로 바꾸면 729조건 중 각각 120조건, 72조건의 결과가 달라졌습니다. 이 값은 합성 조건 격자에 대한 민감도이며 실제 정확도·가시율이 아닙니다.
- Python 자동 시험 6개 통과: 파일 간 ID 일치, UTF-8 CSV, 시간 경계 변경 효과, 습도 계수 없음, 실내 기온 분리, 전송 키의 다른 origin 전달 차단.
- JavaScript API 시험에서 실제 Python 프로세스가 새 결과 표를 생성하고, 인증된 POST로 D1 호환 SQLite에 저장한 뒤 독립 GET과 조건 조회에 새 ID·새 등급이 반영됨을 확인했습니다. 무인증·변조 파일·이전 시각 결과는 거부됩니다.
- 내장 기본 표는 Python 실행 산출물입니다. 재배포 없이 D1의 활성 결과를 교체할 수 있습니다. 학습된 AI라고 표시하지 않습니다.

## 첨부 랜덤포레스트 연결 (2026-11-20)

- 첨부 합성 기록 25,200행을 원본 prepare/make_pairs/train/evaluate/predict_for_web 함수로 처리했습니다. 48일 학습 96,960쌍, 12일 시험 24,240쌍입니다. 날씨 포함/미포함 모델 모두 원본 설정 200트리로 학습했습니다.
- 날씨 포함 합성 시험 정확도: 5분 0.881, 10분 0.805, 15분 0.742, 20분 0.746, 30분 0.735. 실제 동물 가시성 성능이 아닙니다.
- 웹 추론은 440,808노드, 220,504리프를 사용하는 원본 모델을 보존합니다. 모든 구역·현재 날씨·도착 날씨와 예측 간격을 포함한 405개 입력에서 원본 Python 결과와 최종 확률·구역별 확률이 일치했습니다.
- 가까운 현재 보임 규칙은 모델을 호출하지 않으며, 관람시간 밖과 17시 이후 도착도 모델을 호출하지 않습니다. 잘못된 입력·가까운 간격 동률도 시험했습니다.
- 기존 지도 데이터, 지도 컴포넌트, GPS·경로 알고리즘 파일을 수정하지 않았습니다. 기존 보행·GPS 자동 시험을 유지합니다.

- 미리보기 브라우저에서 기존 지도와 포큐파인 상세 팝업이 유지되고, 야간 관람시간 안내가 나타남을 확인했습니다. 입력 확인 화면에서 14:00·15분 거리의 실제 모델 확률, 구역별 확률, 가정 예보 아이콘이 표시되고 예보 선택 변경이 계산에 반영됨을 확인했습니다.

## 최신 수정: 현재 동물 위치 미사용

- 25,200행의 합성 행동 로그를 미래 visible(0/1) 정답으로 다시 학습했습니다. 현재 구역·체류 시간·현재 visible은 12개 특징에 포함되지 않습니다.
- 임의의 구역·체류 값을 추가 전달해도 확률이 변하지 않고 응답에 이 값들이 노출되지 않음을 시험합니다. 로그 재생이나 가정 현재 위치는 사용하지 않습니다.
- Python/웹 324개 입력 대조, 기존 보행/GPS 검사, 관람시간과 가까운 범위 규칙 검사를 유지합니다. Python 시험은 로그에서 미래 정답을 만드는 과정, 날짜 경계·누락 분 처리, 현재 상태 열을 추가해도 특징이 바뀌지 않음을 검증합니다.
- 환경 모델 전체 정확도가 시간 기준 모델보다 높다고 주장하지 않습니다. 현재 합성 시험 수치는 PORCUPINE_ML.md와 최신 synthetic_evaluation.csv에 있습니다. 앞의 구역 모델 수치는 이전 구현의 기록입니다.

## Current observation before arrival planning (2026-11-22)
- Animal detail now shows current porcupine observation independently of prediction.
- Arrival prediction API requests and route actions are gated until the visitor requests an arrival forecast and confirms an origin.
- Origin picker cancellation keeps the detail in observation mode. Manual origins, current selected origin, successful GPS and map picks confirm the forecast origin.
- Browser QA: initial detail has no prediction card or navigation-start button; cancelled picker retains this state; confirmed origin reveals forecast and route; navigation collapses the sheet and retains the destination/route.
- Existing Worker/model/navigation test suite: 74 passing. TypeScript/Vite/Worker build passed. HGB inference, device upload and map/GPS geometry unchanged.

## Visitor-facing copy simplification (2026-11-22)
Removed camera/source/disconnect/end-of-recording/debug copy from the current observation and arrival forecast cards and list status. Observation remains unknown when a fresh usable state is absent. Forecast math, uploaded source metadata, authentication and management endpoints are unchanged. Current-observation details are now a short status only; forecast keeps probability, waiting guidance, weather and collapsed reasoning. 74 existing tests and TypeScript/Vite/Worker build pass.

## Presentation write lock (2026-11-22)
Added runtime PORCUPINE_PRESENTATION_LOCK=1. Device-key-only porcupine upload stays enabled. Shared demo changes, generic visibility writes, legacy bridge jobs, model uploads and old key issuance are rejected with 423 while the lock is active, even with a legacy key. The delivered device key is unchanged. Visitor read APIs and calculation-only forecast requests remain available. Regression test verifies rejection, accepted private-device upload and shared state/prediction reads. Site access review found owner only, zero other editors.

## All-hours native HGB availability (2026-11-23)
Removed the native viewing-hour gate and the opening/closing cutoff from waiting recommendations. Predictions use the actual input time, including overnight, without replacing or retraining the provided HGB model. The 70% waiting threshold, 15-minute maximum additional wait and supported model horizons are unchanged. Regression checks cover opening/closing boundaries, night-time API calculations, explanations and waits across midnight. This verifies availability, not predictive accuracy outside the model's training hours. Original Python/model files, map/GPS and presentation write lock are unchanged.

## Prediction input reliability (2026-11-23)
Merged the supplied camera patch (configurable hidden priors and default confidence 0.1). Camera cuts/reconnections reset tracking identities, dwell and recent-history continuity. Grace-period detections and never-observed cut segments are UNKNOWN in the visitor state, rather than asserted sightings. LED heartbeat and fail-safe shutdown are prepared; physical hardware remains untested.
The original HGB/joblib and its exact 2048-case parity remain unchanged. Server calculations enumerate plausible locations; explicitly incomplete histories also compare selected dwell/recent-visibility assumptions. Displayed ranges are input-sensitivity ranges, not confidence intervals or empirically calibrated probabilities. Waiting advice uses the lowest compared probability. Native forecasts no longer promise arrival visibility from a nearby current sighting. ETA beyond 30 minutes is outside the model horizon. Night-time calculations and the presentation write lock remain enabled.
Cached-video audit: old tracker 0/13 hidden-location matches; uploaded patch 8/13. With honest cut resets the current tracker cannot reconstruct those hidden events: 0/13 location matches. For current visibility it decides 24/59 reference frames (24 agree), and explicitly withholds 35/59. Do not report 100% accuracy without the low coverage; unknowns are not successes. Legacy internal boolean matching is 45/59. The reference is provisional AI-labelled data from the same edited video, not human-reviewed or independent field validation. Future HGB accuracy was not measured.
The presentation runner now recomputes tracking from saved MegaDetector boxes on launch (no detector download), defaults to verified detections in 0–30 seconds, preserves recorded/cached provenance and the existing private-device uploader. Old presentation_frames.jsonl is no longer used. The original MP4 is not bundled. A local --dry-run performs no network requests.

## Restore 90–120-second presentation (2026-11-23)
Restored a 30-second default presentation starting at video 90s, retaining the uploaded patch's threshold 0.1 and configured hidden priors. Saved detections are processed by the patched tracker using the original continuity/grace policy solely for recorded replay. It yields 31 sampled states over 30 seconds, with the tracker changing from visible at 90s to not-visible at 110s. This is not evidence that the real animal hides at 110s. The public card distinguishes a recent sighting from an unconfirmed current image. Real camera UNKNOWN/cut-reset behavior and model-sensitivity/wait safeguards remain. No manually timed visibility overrides or ground-truth labels enter the presentation runner.
