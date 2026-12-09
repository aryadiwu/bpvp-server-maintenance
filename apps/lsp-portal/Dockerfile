FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN rm -rf .venv db.sqlite3 media && DJANGO_SECRET_KEY=build python manage.py collectstatic --noinput -v0 \
    && useradd -r -m -u 10001 portal && mkdir -p /data/privat && chown -R portal /data
USER portal
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py siapkan_lsp && gunicorn portal.wsgi -b 0.0.0.0:8000 -w 3 --timeout 60 --access-logfile -"]
