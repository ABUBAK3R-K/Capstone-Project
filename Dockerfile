FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
ENV PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY recommendation-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY recommendation-service/ ./
COPY supabase/ ./supabase/
USER 10001
CMD ["sh","-c","python initialize_cityguide.py && exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
