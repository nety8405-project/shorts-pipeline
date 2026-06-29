FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# ffmpeg + ffprobe
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY main.py step3_stt.py step3_highlight.py step3_pipeline.py step4_edit.py step5_deliver.py ./

RUN mkdir -p /data/input /data/output

VOLUME ["/data/input", "/data/output"]

ENTRYPOINT ["python"]
CMD ["main.py", "--help"]
