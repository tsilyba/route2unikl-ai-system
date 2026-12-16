# backend/Dockerfile — Route2UniKL FastAPI backend for Google Cloud Run (M6-3D). Build context: backend/ only.
# No credential, key, .env, ChromaDB data, cache, emulator export, evidence or test file is copied (.dockerignore is
# an allowlist). The runtime identity is the service account ATTACHED to the Cloud Run service (metadata server);
# configuration comes from Cloud Run environment variables (docs/config-examples/backend-cloud-run-staging.env.example).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only what the application reads at runtime.
COPY main.py ./
COPY core ./core
COPY routes ./routes
COPY services ./services
COPY data ./data

# Non-root user; the application writes nothing to disk.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER 10001

# Cloud Run sets PORT (default 8080). One worker per instance: the registration rate limiter is per process
# (docs/RELEASE_READINESS_RUNBOOK.md section 17). No proxy headers are trusted (X-Forwarded-For is client-controlled).
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8080}\" --workers 1 --no-proxy-headers --timeout-graceful-shutdown 10"]
