> 현재 포큐파인 운영 연결은 [SPOT_PYTHON_API.md](SPOT_PYTHON_API.md)를 참고하세요. 아래는 이전 연결 및 다른 동물용 참고 자료이며, 포큐파인의 현재 상태·예측은 제공된 원본 함수가 우선합니다.

# Python → Wander to Wonder 연결

대상 사이트: https://wander-to-wonder-seoul.gladswift1024.chatgpt.site/

## 바로 실행하기

Python 3.9 이상이면 추가 패키지가 필요 없습니다.

1. https://wander-to-wonder-seoul.gladswift1024.chatgpt.site/connect 를 엽니다.
2. 사이트를 만든 ChatGPT 계정으로 로그인한 뒤 **전송 키 복사**를 누릅니다. 다른 방문자는 키를 받을 수 없습니다.
3. `visibility_test.py`를 다운로드한 폴더에서 실행합니다.

macOS/Linux:

```bash
python3 visibility_test.py
```

Windows PowerShell:

```powershell
py visibility_test.py
```

프로그램에 전송 키를 붙여 넣으면 됩니다. 키 입력 내용은 화면에 표시되지 않습니다. 복사된 연결 키에는 쓰기 인증과 사이트 서버 접속 인증이 함께 들어 있으며 프로그램이 자동 처리합니다. 브라우저의 다운로드 링크로 파일을 받으세요. 이어서 동물 번호(1/2/3 또는 A 전체)와 상태 번호(1 보임 / 2 안 보임 / 3 확인 중)를 선택합니다. 웹 지도를 다시 열거나 새로고침할 필요가 없습니다.

## 명령어로 한 번 변경

```bash
python3 visibility_test.py --animal african_porcupine --state VISIBLE
python3 visibility_test.py --animal japanese_macaque --state HIDDEN
python3 visibility_test.py --animal rock_hyrax --state UNKNOWN
python3 visibility_test.py --all --state VISIBLE
```

매번 키를 입력하기 싫으면 실행 환경의 `WANDER_API_TOKEN` 또는 기존 `AI_WRITE_TOKEN` 변수로 제공할 수 있습니다. 키를 코드/명령행 인자/채팅/공유 저장소에 적지 마세요.

## 자동 순환 시연

```bash
python3 visibility_test.py --cycle --cycles 1 --interval 8
```

세 동물 모두 VISIBLE → HIDDEN → UNKNOWN 순서로 각 8초 간격으로 바뀝니다. 각 전송 직후 독립 GET 요청으로 서버 저장 결과도 재조회합니다. 계속 반복하려면 `--cycles 0` 또는 `--cycles`를 생략하고 Ctrl+C로 종료합니다. 특정 동물만 순환하려면 `--animal rock_hyrax`처럼 추가합니다.

기본값은 `--mode test`입니다. 테스트 상태는 마지막 전송 후에도 유지되며 다른 접속 기기에도 같은 값이 표시됩니다. 다음 전송으로 바꾸면 됩니다. 이 모드는 실제 관측 이력과 `EXTERNAL_TEST`로 분리됩니다.

## API 계약

- 쓰기: `POST /api/visibility`
- 읽기: `GET /api/animals`
- 서버 상태: `GET /api/health`
- 쓰기 인증: `Authorization: Bearer <전송 키 안의 token>`
- 사이트 서버 접속 인증: `OAI-Sites-Authorization: Bearer <전송 키 안의 site_access_token>`
- 복사한 JSON 연결 키는 Python 클라이언트에 통째로 넣습니다. 클라이언트가 각 헤더로 분리하고 site_url과 다른 사이트에는 보내지 않습니다.
- 본문: `Content-Type: application/json`

동물 ID:

| 동물 | animal_id |
|---|---|
| 아프리카포큐파인 | african_porcupine |
| 일본원숭이 | japanese_macaque |
| 바위너구리 | rock_hyrax |

예시 JSON:

```json
{
  "animal_id": "african_porcupine",
  "visibility": "HIDDEN",
  "mode": "test",
  "observed_at": "실제 전송 시각의 ISO 8601 UTC 문자열"
}
```

`observed_at`을 생략하면 서버 수신 시각을 사용합니다. 현재 시각보다 30초 이상 미래이거나 5분 이상 오래된 시각은 거부합니다. 이미 저장된 외부 관측보다 오래되거나 같은 관측 시각도 거부합니다. 예시의 문자열을 그대로 보내지 마세요.

`VISIBLE`, `HIDDEN`, `UNKNOWN`을 받습니다. 기존 영상 코드의 `INVISIBLE`도 호환됩니다. 내부 및 기존 읽기 API의 `visibility`는 `HIDDEN`을 `INVISIBLE`로 저장합니다. 쓰기 응답의 `state`는 `VISIBLE/HIDDEN/UNKNOWN`입니다.

성공 응답에는 `ok`, `animal_id`, `state`, `visibility`, `mode`, `data_source`, `observed_at`, `last_updated`가 포함됩니다. 인증 오류는 401, 잘못된 입력은 400, 구/중복 시각은 409, 저장소/설정 문제는 503입니다.

## 실제 분석 코드에서 호출

다운로드한 파일과 같은 폴더에서 다음 클래스를 가져오면 됩니다.

```python
import os
from visibility_test import WanderVisibilityClient

client = WanderVisibilityClient(os.environ['WANDER_API_TOKEN'])
# 모델이 현재 영상 프레임에서 얻은 판정을 전달합니다.
client.send_visibility(
    'rock_hyrax', 'VISIBLE', mode='live', confidence=0.93
)
```

실제 분석은 `mode='live'`를 사용하고 새 관측을 계속 전송합니다. 최신 관측 시각이 90초를 넘기면 웹은 UNKNOWN으로 바꿉니다. `confidence`는 선택 사항이며 분류 확신도이지 미래 관찰 확률이 아닙니다.

## 공유 상태와 웹 자동 갱신

서버의 Cloudflare D1 `animal_state`에 종별 최신 상태를 저장하고 `visibility_history`에 이력을 추가합니다. 모든 기기가 같은 DB를 읽으며, 웹의 가시성을 localStorage에 저장하지 않습니다. 접속 중인 화면은 약 2초마다 `GET /api/animals`를 실행합니다. 읽기 응답은 `Cache-Control: no-store`이며, 휴대전화가 다시 활성화되거나 인터넷이 복구되면 즉시 재조회합니다. 비활성 탭/절전/네트워크 상태에 따라 표시 지연은 길어질 수 있습니다.

## 운영 설정

서버 환경 변수 `AI_WRITE_TOKEN`, `SITE_SERVICE_ACCESS_TOKEN`, `INTEGRATION_OWNER_EMAIL`은 배포 환경에 secret으로 저장합니다. 현재 사이트에 구성했으며 소스/프론트엔드 번들에는 넣지 않습니다. `/api/integration/access`는 플랫폼이 검증한 소유자 이메일과 동일 출처 요청을 확인한 뒤 소유자만 키를 복사하게 합니다. 기존 지도 지형·관 앞 좌표·GPS 경계/도착 판정·경로 계산은 유지합니다.

플랫폼 앞단의 일반 Python 요청 거부를 실배포에서 확인했고, Sites가 제공하는 기존 사이트 전용 서비스 접속 인증을 함께 사용해 해결합니다. 새로 만든 공개 우회 URL이나 브라우저 쿠키를 쓰지 않습니다. 사이트 audience는 유지합니다.
