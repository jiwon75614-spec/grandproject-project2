# 기상청 날씨 연결

운영 사이트의 서버 비밀값 `KMA_SERVICE_KEY`에 공공데이터포털 **기상청_단기예보 조회서비스**의 인증키를 등록한다.
발급 페이지: https://www.data.go.kr/data/15084084/openapi.do
인증키는 Decoding 또는 Encoding 형식 모두 지원한다. 브라우저 코드, Git, hosting.json에 넣지 않는다.
기존 환경변수와 카메라 기기 인증키는 유지한다. 비밀값 등록/변경 뒤 운영 런타임에 적용하여 `/api/weather`를 확인한다.
이 변경은 노트북의 Python 실행 명령이나 모델을 변경하지 않는다.

## 수집 및 예측 입력

- API: `https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0`
- 지점: nx=62, ny=126 (광진구)
- `getUltraSrtNcst`: T1H(기온), REH(습도), PTY(강수형태)
- `getUltraSrtFcst`: SKY, PTY, T1H를 예보 날짜·시각별로 결합, 최대 6개 시간별 예보
- 현재 날씨: 현재 관측 PTY가 0보다 크면 비. PTY=0일 때 가장 가까운 초단기예보의 SKY를 사용(1=맑음, 3·4=흐림). 실황에는 SKY가 없으므로 하늘 상태를 직접 관측했다고 표시하지 않는다.
- 도착 날씨: `forecasts` 중 도착 시각과 가장 가까운 예보 사용(기존 허용 오차 1시간). 동일 거리면 앞선 시각을 사용.
- API 발표 시각은 한국 시각으로 계산하며 자정/연말도 처리한다. 최신 회차 자료 없음(03)이면 한 회차 이전을 한 번 조회한다.
- 정상 결과 5분 캐시, 오류/부분 성공은 1분 뒤 재시도. 동시 요청을 합쳐 API 사용량을 줄인다.

## 실패 처리

키가 없으면 외부 요청 없이 `/api/weather`에 `status: UNAVAILABLE`, `weather: null`, `forecasts: []`, `fallback_reason: KEY_NOT_CONFIGURED`를 반환한다.
API 실패는 `API_FAILED`, 부분 실패는 `PARTIAL_API_FAILURE`로 구분한다. 인증키와 원본 오류 본문/요청 URL은 공개하지 않는다.
이전 관측값은 STALE로 표시하며 예측에 최신 관측처럼 넣지 않는다.
현재 상태·온습도·도착 예보는 개별적으로 출처를 구분한다. 예측에 실제로 쓴 예비값은 `input_meta`와 기존 설명 영역의 ‘예측에 쓴 입력’에서 표시한다.
기존 예비값(흐림, 9°C, 60%)·조도·혼잡도 가정은 변경하지 않았다.
예보 수신 실패 시 신뢰할 수 있는 현재 날씨가 있으면 ‘현재 날씨 유지 가정’, 그렇지 않으면 ‘예비값’이다.

## 검증

`npm test`는 기상청 형식의 테스트 응답으로 맑음/흐림/비, 시간대, 누락/오류, 캐시, API 경로 및 ETA별 예보 선택을 검증한다.
테스트 응답은 실제 운영 기상청 수신 증거가 아니다. 실제 수신은 키 등록 후 운영 `/api/weather`의 `status`, `weather`, `forecasts`, `observed_at`, `forecast_issued_at`로 확인해야 한다.
