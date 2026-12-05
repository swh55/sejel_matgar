# صورة تشغيل اختيارية لنظام سجل المتجر على Linux
# البناء:  docker build -t sejel-matgar .
# التشغيل: docker run -d -p 5000:5000 -v sejel_data:/app/database sejel-matgar
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SEJEL_HOST=0.0.0.0 \
    SEJEL_PORT=5000

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt waitress

COPY common/ common/
COPY database/ database/
COPY webapp/ webapp/
COPY scripts/ scripts/

RUN mkdir -p database/attachments database/backups

EXPOSE 5000

HEALTHCHECK --interval=60s --timeout=5s --start-period=15s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=4)" || exit 1

CMD ["python", "scripts/run_server.py"]
