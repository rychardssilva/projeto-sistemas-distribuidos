FROM python:3.12.10-slim-bookworm AS python-dependencies
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt requirements-base.lock ./
RUN pip install --no-cache-dir -r requirements-base.lock
FROM python-dependencies AS base
COPY common common
COPY services services
COPY simulator simulator
COPY integrations integrations
COPY scripts/prepare_model.py scripts/object_backup.py ./scripts/
RUN mkdir -p /data /models && useradd -u 10001 app && chown app:app /data /models
USER app
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "--timeout", "60", "services.web.app:create_app()"]

FROM python:3.12.10-slim-bookworm AS tesseract-builder
RUN apt-get update && apt-get install -y --no-install-recommends autoconf automake g++ libtool make pkg-config libleptonica-dev ca-certificates curl && rm -rf /var/lib/apt/lists/*
RUN curl -fL https://github.com/tesseract-ocr/tesseract/archive/refs/tags/5.5.4.tar.gz -o /tmp/tesseract.tar.gz \
    && echo 'a8dbf8b8c8ee427ff6ad1d99116502feaf59440af1adb893caf60a6576826cf4  /tmp/tesseract.tar.gz' | sha256sum -c - \
    && tar -xzf /tmp/tesseract.tar.gz -C /tmp \
    && cd /tmp/tesseract-5.5.4 && ./autogen.sh \
    && ./configure --disable-shared --enable-static --disable-openmp --disable-graphics \
    && make -j2 && make install \
    && /usr/local/bin/tesseract --version

FROM python-dependencies AS vision-dependencies
USER root
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por tesseract-ocr-eng libgl1 libglib2.0-0 fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY --from=tesseract-builder /usr/local/bin/tesseract /usr/local/bin/tesseract
RUN pip install --no-cache-dir torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu
COPY requirements-vision.lock ./
RUN pip install --no-cache-dir -r requirements-vision.lock
RUN useradd -u 10001 app && mkdir -p /data /models /tmp/ultralytics && chown -R app:app /data /models /tmp/ultralytics
ENV YOLO_CONFIG_DIR=/tmp/ultralytics OMP_NUM_THREADS=2 TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
USER app
FROM vision-dependencies AS vision
COPY common common
COPY services services
COPY simulator simulator
COPY integrations integrations
COPY scripts/prepare_model.py scripts/object_backup.py ./scripts/
