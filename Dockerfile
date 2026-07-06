# Quick Control Tower — imagen Python / ETL (scheduler y jobs)
FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1

HEALTHCHECK --interval=30s --timeout=15s --start-period=45s --retries=3 \
    CMD ["python", "scripts/healthcheck.py"]

CMD ["python", "-m", "services.etl.scheduler.scheduler"]
