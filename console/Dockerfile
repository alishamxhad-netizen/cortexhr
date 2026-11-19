# CortexHR Insights Console (CX-19): the web page people use. It holds no model and no data: every answer comes from
# the CortexHR API at CORTEXHR_API_URL (set in render.yaml). Render builds it from the console/ folder on every push
# to main that changes the console. With Docker on your laptop:
#   docker build -t cortexhr-console console   then   docker run -p 10000:10000 -e CORTEXHR_API_URL=... cortexhr-console
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    GRADIO_ANALYTICS_ENABLED=False \
    HF_HUB_DISABLE_TELEMETRY=1 \
    PORT=10000

WORKDIR /app

# libraries first: this layer is reused until requirements.txt changes, so a code-only push builds in seconds
COPY requirements.txt console/requirements.txt
RUN pip install -r console/requirements.txt

COPY . console/

# a normal user, not root: the console only reads its own files
RUN useradd --create-home --uid 10001 cortexhr
USER cortexhr

EXPOSE 10000
CMD ["sh", "-c", "exec python -m console --host 0.0.0.0 --port ${PORT:-10000}"]
