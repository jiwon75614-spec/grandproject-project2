# Python 분석 결과를 사이트에 반영하는 방법

현재 사이트에 적용된 기본 결과 표는 이미 Python을 실행해 만든 파일입니다. 사이트 이용을 위해 별도로 Python을 설치할 필요는 없습니다. 지도·GPS·현재 가시성 연결은 유지됩니다.

## 무엇이 어디서 계산되나요?

1. Python `prediction_pipeline.py`가 현재 상태·기온·이동 시간 가설을 조합해 결과 표를 계산합니다.
2. 2,187개의 가정 조건을 비교하고 `scenario_analysis.csv`, `analysis_summary.json`, `analysis_report.md`, 사이트용 `prediction_model.json`을 만듭니다.
3. 사이트는 현재 상태와 기상청 날씨, 경로 ETA에 해당하는 결과 표의 행을 찾습니다. 사이트에서 조건을 바꾸는 동작은 Python 코드를 바꾸거나 학습을 수행하는 것이 아닙니다.

기본 기준을 바꿨을 때 결과가 얼마나 민감하게 변하는지도 Python으로 비교했습니다. 실제 관측으로 학습한 모델은 아니며 정확도 수치는 없습니다.

## 팀 컴퓨터에서 직접 실행

`/prediction` 페이지의 **Python 코드·분석 결과 받기**를 눌러 압축을 풀고, 그 폴더에서 터미널을 엽니다. Python 3.9 이상이 필요하며 추가 패키지는 없습니다.

```bash
python3 prediction_pipeline.py
```

Windows에서 python3를 찾을 수 없으면 `py prediction_pipeline.py`를 실행합니다.

생성 파일은 `prediction_output` 폴더에 들어갑니다. 기본 실행의 시간 유지 가설은 10분·30분입니다. 다른 경계를 비교하려면:

```bash
python3 prediction_pipeline.py --short-minutes 5 --medium-minutes 20
```

`prediction_output/prediction_model.json`을 사이트 `/prediction`의 **직접 다시 계산하고 반영하기**에서 선택한 뒤 **이 결과를 지도에 반영**을 누릅니다. 이 사이트를 만든 계정으로 로그인해야 반영할 수 있습니다. 반영된 표는 공유 D1에 저장되어 다른 휴대전화에서도 같은 조건이면 같은 전망을 반환합니다. 지도는 10초마다 새 표를 확인합니다. 파일을 선택만 하면 저장되지 않고 반영 버튼을 눌러야 합니다.

## Python에서 바로 전송

```bash
python3 prediction_pipeline.py --publish
```

프로그램이 요청하면 `/connect`에서 소유자 계정으로 복사한 전송 키를 붙여 넣습니다. 키 입력은 화면에 표시되지 않습니다. 파일 생성 → 서버 전송 → 독립 GET의 결과 ID 일치 확인까지 실행합니다.

시간 기준 변경과 전송을 한 번에 하려면:

```bash
python3 prediction_pipeline.py --short-minutes 5 --medium-minutes 20 --publish
```

연결 키는 주소·소스 코드에 넣지 않습니다. 환경변수 `WANDER_API_TOKEN` 또는 `AI_WRITE_TOKEN`도 지원합니다.

## 계산의 근거와 한계

- 공식 10:00–17:00 관람시간과 아프리카포큐파인 겨울철 0°C 이상 야외 관람 기준을 반영합니다.
- 10분·30분은 실제 관측에서 학습한 경계가 아니라 현재 상태의 유지 가설입니다.
- 겨울철 적용 월 11~3월은 팀이 설정한 계절 구분입니다.
- 현재 지역 날씨가 유지된다고 가정하며 미래 기상예보가 아닙니다.
- 습도는 CSV에 기록하지만 검증된 계수가 없어 등급에 영향을 주지 않습니다.
- 일본원숭이에 임의의 기온 계수를 주지 않고, 바위너구리의 실내 환경을 외부 관측으로 대신하지 않습니다.
- 조건 분석 CSV는 `HYPOTHETICAL_SCENARIO`로 표시된 가정 데이터입니다. 실제 관찰 자료로 제출하거나 가시성 예측 정확도로 해석하지 않습니다.

공식 출처: https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/guide.jsp

## API

- `GET /api/predict?animal_id=african_porcupine&eta_minutes=5`: 현재 공유 상태와 Python 결과 표 조회.
- `GET /api/prediction/model`: 활성 Python 결과 표와 SHA-256 model_id.
- `POST /api/prediction/model`: 인증된 Python 결과 표 반영. Bearer 전송 키 또는 같은 origin에서 플랫폼이 검증한 소유자 로그인 필요.
- `GET /api/prediction/rules`: 현재 활성 표의 기준.
- `GET /api/prediction/scenario?...`: 가정 조건으로 같은 표를 조회. 현재 상태는 바꾸지 않습니다.

응답 `implementation: PYTHON_PRECOMPUTED_LOOKUP`, `model_id`, `model_generated_at`, `lookup_key`를 통해 어느 Python 계산 결과를 조회했는지 확인할 수 있습니다. 이는 Python이 요청마다 웹 서버 안에서 실행된다는 뜻이 아닙니다. 외부 Python 계산을 다시 실행하고 결과를 전송하면 공유 표가 바뀝니다.
