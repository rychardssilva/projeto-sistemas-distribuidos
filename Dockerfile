FROM python:3.12.10-slim-bookworm AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt requirements-base.lock ./
RUN pip install --no-cache-dir -r requirements-base.lock
COPY common common
COPY services services
COPY simulator simulator
COPY integrations integrations
COPY scripts/prepare_model.py scripts/object_backup.py ./scripts/
RUN mkdir -p /data && useradd -u 10001 app && chown app:app /data
USER app
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "--timeout", "60", "services.web.app:create_app()"]

FROM base AS vision
USER root
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por tesseract-ocr-eng libgl1 libglib2.0-0 fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu
COPY requirements-vision.lock ./
RUN pip install --no-cache-dir -r requirements-vision.lock
RUN mkdir -p /models /tmp/ultralytics && chown -R app:app /models /tmp/ultralytics
ENV YOLO_CONFIG_DIR=/tmp/ultralytics OMP_NUM_THREADS=2
USER app
