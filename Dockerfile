# CortexHR API (CX-17): one image with every model, loaded once when the container starts.
# Render builds it straight from GitHub on every push to main (see render.yaml). With Docker installed you can run
# the same image on your laptop:   docker build -t cortexhr-api .   then   docker run -p 10000:10000 cortexhr-api
FROM python:3.13-slim

# LightGBM needs the OpenMP runtime, which the slim image leaves out
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

# Settings that are part of the image (not secrets). The host can override any of them; see api_skeleton/app/settings.py.
#   one thread per numeric library: the free plan has a tenth of one CPU, so extra threads only fight each other
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    CORTEXHR_ENV=production \
    PORT=10000

WORKDIR /app

# libraries first: this layer is reused until requirements.txt changes, so a code-only push builds in seconds
COPY requirements.txt .
RUN pip install -r requirements.txt

# only what the API reads: code, saved models, the kit's data sheets and the mock HR service it runs inside itself
COPY cortexhr_helpers.py smoke_test.py load_test.py monitor.py ./
COPY cortexhr ./cortexhr
COPY api_skeleton ./api_skeleton
COPY models ./models
COPY mock_services ./mock_services
COPY 03_Data/csv ./03_Data/csv

# a normal user, not root: the API only reads files
RUN useradd --create-home --uid 10001 cortexhr
USER cortexhr

EXPOSE 10000
# One process: the models sit in memory once and every request shares them (see the CX-17 report, "100 at once").
CMD ["sh", "-c", "exec uvicorn api_skeleton.app.main:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log"]
