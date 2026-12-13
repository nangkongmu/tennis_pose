# 서버(API)와 분석 워커가 같이 쓰는 이미지.
# 빌드 위치는 저장소 루트 (docker-compose.yml 이 알아서 한다): analysis/, models/ 를 함께 넣기 위해.
FROM python:3.12-slim

# libegl1 libgles2: 리눅스에서 MediaPipe 실행에 필요 / libgl1 libglib2.0-0 libxcb1 libsm6 libxext6: OpenCV / ffmpeg: 결과 영상 H.264 변환
RUN apt-get update && apt-get install -y --no-install-recommends \
        libegl1 libgles2 libgl1 libglib2.0-0 libxcb1 libsm6 libxext6 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/code \
    GLOG_minloglevel=2 \
    TF_CPP_MIN_LOG_LEVEL=3

WORKDIR /code
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY analysis analysis
COPY models models
# MediaPipe 포즈 모델(약 9MB)을 이미지에 미리 넣어 둔다
RUN python -c "from analysis.pose_extractor import ensure_model; ensure_model()"
COPY server server

# root 가 아닌 사용자로 실행 (Celery 경고 방지, 보안)
RUN useradd --create-home --uid 1000 app
USER app

WORKDIR /code/server
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
