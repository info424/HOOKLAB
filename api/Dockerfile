# HOOKLAB API image (Railway). Build context: the api/ folder.
# python:3.12-slim currently resolves to Debian 13 "trixie". Its ffmpeg 7.1 links libavfilter10
# against libfreetype6/libfontconfig1/libharfbuzz0b, so the drawtext filter is available.
# Verify after the first deploy: ffmpeg -filters | grep drawtext
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    NUMBA_CACHE_DIR=/tmp/numba_cache

WORKDIR /app

# Runtime deps only (requirements-dev.txt adds pytest; not needed in the image).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code, cache/demo (committed fallback) and assets/ (fonts, b-roll). See .dockerignore.
COPY . .

EXPOSE 8000

# Exec form + sh -c so ${PORT} (set by Railway) expands, and `exec` makes uvicorn PID 1
# so SIGTERM on redeploy reaches it directly.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
