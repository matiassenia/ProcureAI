FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LOCAL_STORAGE_PATH=/data/documents QUALITY_RESULTS_PATH=/data/quality
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng postgresql-client && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .
COPY alembic.ini ./
COPY migrations ./migrations
COPY fixtures ./fixtures
COPY datasets ./datasets
COPY scripts ./scripts
RUN useradd --create-home appuser && mkdir -p /data/documents /data/quality /data/demo && chown -R appuser:appuser /data
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]

FROM runtime AS verification
ENV LOCAL_STORAGE_PATH=/data/documents PYTEST_ADDOPTS="-o cache_dir=/tmp/pytest-cache"
USER root
RUN pip install --no-cache-dir pytest==9.0.3
COPY tests ./tests
USER appuser
CMD ["python", "-m", "pytest"]

FROM runtime AS production
