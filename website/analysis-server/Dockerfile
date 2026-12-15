FROM python:3.13-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY camera/requirements.txt /app/camera/requirements.txt
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
RUN sed -n -E '/^torch(vision)?==/p' camera/requirements.txt > /tmp/torch-requirements.txt \
 && python -m pip install --no-cache-dir --index-url "$TORCH_INDEX" -r /tmp/torch-requirements.txt \
 && python -m pip install --no-cache-dir -r camera/requirements.txt
COPY camera/live_camera.py camera/recorded_video.py camera/tracker.py camera/tracking_monitor.py camera/run_pipeline.py /app/camera/
COPY backend/spot_porcupine/camera_upload.py /app/backend/spot_porcupine/
COPY analysis-server/run.py /app/analysis-server/
RUN useradd --uid 1000 --create-home spot
ENV XDG_CONFIG_HOME=/tmp/spot-config
USER spot
ENTRYPOINT ["python", "/app/analysis-server/run.py"]
