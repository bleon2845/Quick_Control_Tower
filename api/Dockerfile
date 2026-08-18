# Quick Control Tower API
FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY api/requirements.txt /app/api/requirements.txt
COPY api/requirements.lock /app/api/requirements.lock
COPY requirements.txt /app/requirements.txt
COPY requirements.lock /app/requirements.lock
# Prefer hashed locks when present (QCT-2026-15). Regenerate via:
#   python scripts/generate_pip_hashes.py
RUN if [ -s /app/api/requirements.lock ] && [ -s /app/requirements.lock ]; then \
      pip install --no-cache-dir --require-hashes \
        -r /app/api/requirements.lock -r /app/requirements.lock ; \
    else \
      echo "WARNING: hashed locks missing; installing unpinned hashes from requirements.txt" >&2 ; \
      pip install --no-cache-dir -r /app/api/requirements.txt -r /app/requirements.txt ; \
    fi

COPY . /app

# Non-root runtime user (QCT-2026-09)
RUN useradd --system --uid 10001 --create-home --home-dir /home/qct qct \
    && mkdir -p /app/logs /app/data/job-uploads \
    && chown -R qct:qct /app /home/qct

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    HOME=/home/qct

USER qct

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["uvicorn", "api.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
