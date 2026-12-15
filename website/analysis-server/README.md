# SPOT MegaDetector 분석 서버

`/rehearsal`은 기존 원본 영상의 저장된 분석 결과를 재생하는 SPOT 발표 화면입니다. 발표 파일은 브라우저에서 열립니다. 영상 프레임은 업로드하지 않습니다. 정문 방면에서 출발하는 도착 확률은 SPOT의 HGB 모델이 시연 데이터를 가져올 때 계산합니다. 발표 화면을 열어도 공개 지도의 관찰 상태에는 영향을 주지 않습니다.

새 영상이나 카메라 스트림은 아래 분석 서버가 처리합니다. 기존 `live_camera.py`와 추적기가 결과를 만들고 기존 전송기가 SPOT의 `/api/porcupine/live-state`에 보냅니다. 공개 사이트는 같은 데이터베이스에서 관찰 상태를 읽습니다.

## 기존 Linux 서버에 배포

Docker Compose가 설치된 서버에서 저장소를 받습니다. 아래 파일은 서버에 배치합니다.

| 서버 경로 | 파일 |
|---|---|
| `analysis-server/inputs/porcupine.mp4` | 분석할 영상 |
| `analysis-server/inputs/zones.json` | 그 영상 각도에 맞는 구역 설정. 기존 시연 영상은 `camera/zones_video18_proposed.json` |
| `analysis-server/inputs/MDV6-yolov10-e-1280.pt` | 기존 MegaDetector 가중치 |
| `analysis-server/secrets/spot-device.json` | SPOT 담당자에게 받은 연결 파일 |

연결 파일은 저장소에 올리지 않습니다. 서버에서 해당 파일을 소유한 사용자로 실행합니다.

```bash
chmod 600 analysis-server/secrets/spot-device.json
export SPOT_ANALYSIS_UID=$(id -u) SPOT_ANALYSIS_GID=$(id -g)
docker compose -f analysis-server/compose.yaml up -d --build
docker compose -f analysis-server/compose.yaml logs -f analyzer
```

GPU가 있는 서버에서 실시간 속도가 필요하면 NVIDIA Container Toolkit이 Docker에 설정되어 있어야 합니다. 서버의 드라이버와 기존 Torch 버전에 맞는 PyTorch CUDA wheel 인덱스를 `SPOT_TORCH_INDEX`에, `cuda:0`을 `SPOT_ANALYSIS_DEVICE`에 지정하고 `-f analysis-server/compose.gpu.yaml`을 추가합니다. CPU 모드는 분석이 느리면 영상에서 일부 프레임을 건너뜁니다.

네트워크 카메라를 분석할 경우 서버에서 접속할 수 있는 스트림 주소를 `--camera`에, 카메라 각도에 맞춘 구역 파일을 `--zones`에 지정합니다. 공용 SPOT 상태에는 포큐파인 전송기를 한 번에 하나만 실행합니다.

처리 완료 후 `ENDED` 상태를 전송합니다. 서버를 멈출 때는 다음을 실행합니다.

```bash
docker compose -f analysis-server/compose.yaml stop
```

SPOT은 연결이 종료됐거나 일정 시간 동안 새 상태를 받지 못하면 관찰을 확인할 수 없는 상태로 표시합니다. 별도 서버에서 실제 녹화 파일을 분석해 HTTPS로 전송하는 검증은 서버·영상·가중치가 준비된 환경에서 수행합니다.
