FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN SECRET_KEY=build DEBUG=0 python manage.py collectstatic --noinput \
    && useradd --system --uid 1000 --home /app loki \
    && mkdir -p /data && chown loki /data

USER loki
VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn lokipalvelu.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 120 --forwarded-allow-ips='*' --access-logfile -"]
