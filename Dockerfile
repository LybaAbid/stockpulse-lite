FROM python:3.14-slim

WORKDIR /app

# Install packages first, so Docker can reuse this step when only code changes.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy only what the backend needs.
COPY backend backend
COPY knowledge knowledge
COPY data/clean_sales.csv.gz data/clean_sales.csv.gz
COPY revenue_model.joblib revenue_model.joblib

ENV PYTHONUNBUFFERED=1
# Keep memory low: fewer memory pools, and return unused memory sooner.
ENV MALLOC_ARENA_MAX=2
ENV MALLOC_TRIM_THRESHOLD_=131072

# Render supplies PORT. On your Mac it falls back to 8000.
CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]