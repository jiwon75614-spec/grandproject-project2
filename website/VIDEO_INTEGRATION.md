# 영상 AI 운영 연결
현재 배포 원본 v18과 첨부 ZIP을 파일 해시로 비교하여 변경분만 병합. 기존 지도/GPS/관람로/출발지/원본 HGB와 D1 manifest 보존.
실제 영상/가중치/USB 장치는 포함되지 않음. 제공 보고서의 성능은 임시 기준이며 현장 검증 결과가 아님.

## 노트북 설치
Python 3.12 이상 설치 후 이 패키지 루트에서:
Windows: `python -m venv .venv-camera`, `.venv-camera\Scripts\Activate.ps1`
macOS: `python3 -m venv .venv-camera`, `source .venv-camera/bin/activate`
`python -m pip install -r camera/requirements.txt`

`videos/porcupine.mp4`로 영상을 넣으세요. MegaDetector 가중치는 첫 실행에 자동 다운로드. 직접 받은 가중치는 `--extra --weights /경로/MDV6-yolov10-e-1280.pt`로 지정.
기존 /connect에서 소유자 로그인 후 '카메라 전송 키 복사'. 공개 채팅에 붙여넣지 마세요.
권장 실행(키는 숨김 입력):
`python run_production_video.py`

이 실행기는 key를 숨김 입력받아 자식 프로세스 환경으로 전달하며 파일로 저장하지 않습니다.
녹화: RECORDED_VIDEO, 진짜 카메라: LIVE_CAMERA. 끝나거나 오류/중지 시 UNKNOWN, 무응답은 120초 후 UNKNOWN. 연결되지 않으면 확률은 명시된 예시 상태로 계산하며 관람시간 밖에는 확률 대신 관람 안내.

## Arduino Uno
Arduino IDE에 `camera/porcupine_led_watchdog.ino` 업로드. 보드 Uno, 해당 USB 포트를 선택.
배선: D6 → 220~330Ω 저항 → LED 긴 다리(+), 짧은 다리(-) → GND.
전원 인가 전 배선. 여러 LED/고전력 조명은 Uno 핀에 직접 연결하지 마세요.
IDE 시리얼 모니터 9600에서 1 전송 ON, 0 전송 OFF를 확인하고 모니터를 닫으세요.
`python -m serial.tools.list_ports`로 포트 확인.
`python run_production_video.py --serial COM3` (Mac: `/dev/cu.usbmodem...` 실제 포트).
영상 분석은 9600 baud로 매 분석마다 1/0 전송, 종료/오류 시 0. 스케치는 120초 통신 무응답 시 OFF. Unknown도 OFF.
실물 USB 장치 테스트는 이 환경에서 수행하지 않았습니다.

상세 원본 안내/한계는 video-docs/실행안내서.md와 video-docs/SPOT_최종보고서.md. 원본 안내의 website/ 접두 경로는 이 통합 패키지에서는 루트 경로입니다.

## 이번 통합에서 확인한 범위 (2026-11-22)
- 웹/Worker 73개, Python 영상 파이프라인 11개 자동 테스트 통과. 영상 파이프라인 테스트는 생성한 프레임/캐시를 사용하며 실제 MegaDetector 탐지 성능 검증이 아님.
- 운영 v19에 Python uploader로 합성 VISIBLE/INVISIBLE/STOPPED 전송, D1 및 공통 조회 확인. 브라우저 탭 두 개에서 새로고침 없이 같은 상태 표시. 임시 합성 전송키는 종료 후 삭제.
- 관람 종료 후라 LIVE 예측은 OUTSIDE_VIEWING_HOURS/null로 정상 제한. 운영 SCENARIO API의 HGB는 82%, 대기 예시는 44%→추가6.8분 시점83% 반환.
- 지도 상세/목적지/경로 573m·약9분 및 안내 시작 시 패널 접힘 확인. GPS 현장 이동 테스트·별도 물리 휴대전화·서로 다른 브라우저 엔진 테스트는 하지 않음.
- 120초 무응답 및 녹화 종료/오류/연결 상실 처리는 자동 테스트 검증. 운영 STOPPED를 전송하여 UNKNOWN 전환 검증. 실제 MP4/검출 가중치는 미제공으로 이번 환경에서 실제 영상 탐지를 재실행하지 못함.
- 실물 Arduino USB 테스트 미수행. 종료 시0 전송 및 무응답 시LED OFF 스케치 준비.

## 영상 없이 연결만 시험
Python 기본 라이브러리만 사용합니다. 매번 /connect 키 숨김 입력.
`python test_site_connection.py --state VISIBLE`
`python test_site_connection.py --state HIDDEN`
`python test_site_connection.py --state UNKNOWN`
실제 공통 상태를 바꾸며 '연결 시험용 가상 프레임'으로 표시합니다. 시험 후 UNKNOWN으로 마무리하세요. 실제 영상 분석은 위 run_production_video.py를 실행하세요.
