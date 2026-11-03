# Quick Control Tower — imagen Python / ETL (scheduler y jobs)
FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
COPY requirements.lock .
# Prefer hashed lock when present (QCT-2026-15).
RUN if [ -s /app/requirements.lock ]; then \
      pip install --no-cache-dir --require-hashes -r /app/requirements.lock ; \
    else \
      echo "WARNING: requirements.lock missing; installing without hashes" >&2 ; \
      pip install --no-cache-dir -r /app/requirements.txt ; \
    fi

COPY . .

# Non-root runtime user (QCT-2026-09)
RUN useradd --system --uid 10001 --create-home --home-dir /home/qct qct \
    && mkdir -p /app/logs \
    && chown -R qct:qct /app /home/qct

ENV PYTHONUNBUFFERED=1 \
    HOME=/home/qct

USER qct

HEALTHCHECK --interval=30s --timeout=15s --start-period=45s --retries=3 \
    CMD ["python", "scripts/healthcheck.py"]

CMD ["python", "-m", "services.etl.scheduler.scheduler"]
