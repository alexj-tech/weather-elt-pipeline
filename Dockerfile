FROM python:3.12-slim

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
ENV PYTHONPATH=/app/src

# Default: run with sample data. Override the command to call the real API, e.g.
#   docker run weather-elt python -m weather_pipeline.pipeline --start 2026-11-01 --end 2026-11-07
CMD ["python", "-m", "weather_pipeline.pipeline", "--sample"]
