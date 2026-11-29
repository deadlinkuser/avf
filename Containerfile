FROM docker.io/library/python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AVF_DATA_DIR=/data \
    AVF_MEDIA_DIR=/media \
    AVF_PORT=8489

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY avf/ ./avf/
ARG GIT_SHA=unknown
COPY entrypoint.py .
RUN echo "$GIT_SHA" > /app/BUILD_INFO

RUN mkdir -p /data/config

EXPOSE 8489
ENTRYPOINT ["python3", "/app/entrypoint.py"]
