#FROM python:3.9.21-slim-bookworm
FROM python:3.11-slim-bookworm
WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir "pip==24.3.1" \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY frontend ./frontend

EXPOSE 8000

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
