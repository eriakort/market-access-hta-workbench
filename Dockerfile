FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Alpine base, OS packages refreshed in the final stage so the image scan sees
# current versions. libstdc++ is needed by the musl wheels of numpy/pandas/pyarrow.
RUN echo "os-refresh 2026-12-09" && apk upgrade --no-cache \
    && apk add --no-cache libstdc++

WORKDIR /app

# Dependencies first so the layer caches across source-only changes.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Non-root runtime user; the app only needs to read /app and write its own home.
RUN adduser -D -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

ENV HOME=/home/appuser \
    PORT=8501
EXPOSE 8501

# Bind 0.0.0.0 so the host can reach the container; PORT is supplied by hosting.
CMD ["sh", "-c", "streamlit run app.py --server.port=${PORT} --server.address=0.0.0.0 --server.headless=true --browser.gatherUsageStats=false"]
