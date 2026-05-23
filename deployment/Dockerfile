FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8001

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip `
    && pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY schema ./schema

EXPOSE 8001

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
