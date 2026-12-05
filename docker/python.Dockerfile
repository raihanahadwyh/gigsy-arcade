# One image recipe for the gateway and each game service. Each service keeps its own dependencies.
FROM python:3.12-slim
ARG SERVICE
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app SERVICE_NAME=${SERVICE} \
    CREWAI_DISABLE_TELEMETRY=true OTEL_SDK_DISABLED=true CREWAI_TRACING_ENABLED=false
WORKDIR /app
COPY ${SERVICE}/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && useradd --create-home --uid 10001 app
COPY shared /app/shared
COPY harness /app/harness
COPY ${SERVICE} /app/${SERVICE}
RUN mkdir -p /data && chown -R app /data
USER app
WORKDIR /app/${SERVICE}
EXPOSE 8300
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8300} --no-proxy-headers --no-server-header"]
