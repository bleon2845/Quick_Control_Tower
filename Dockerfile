# Quick Control Tower — imagen de aplicación Streamlit
FROM python:3.11-slim-bookworm

WORKDIR /app

# libpq5: psycopg2 runtime. chromium: motor de render de Kaleido v1 (export PNG del informe PowerPoint).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 chromium \
    && rm -rf /var/lib/apt/lists/*

ENV BROWSER_PATH=/usr/bin/chromium

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=15s --start-period=45s --retries=3 \
    CMD ["python", "scripts/healthcheck.py"]

CMD ["streamlit", "run", "Home.py", "--server.headless=true", "--server.address=0.0.0.0", "--server.port=8501"]
