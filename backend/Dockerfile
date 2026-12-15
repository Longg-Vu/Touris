FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system tourism \
    && useradd --system --gid tourism tourism \
    && install -d -o tourism -g tourism /app/staticfiles /app/media

COPY . .
USER tourism

CMD ["gunicorn", "tourism_backend.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "2"]
