# ==============================================================================
# SAI ANALYSIS — Backend Docker Image (FastAPI + Uvicorn + Multi-Agent Stack)
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000 \
    HOST=0.0.0.0

WORKDIR /app

# Install runtime libraries needed by numpy/pandas/xgboost/psycopg[binary]
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source (secrets like .env are excluded via .dockerignore)
COPY app ./app
COPY run.py ./

# Create a non-root runtime user and ensure cache directory ownership
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --create-home appuser \
    && mkdir -p /app/.ml_cache \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

# Health check using Python stdlib so no extra curl package is required
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=3)" || exit 1

# Respect Railway's dynamic PORT environment variable.
# Production security validation runs automatically inside FastAPI lifespan.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
