FROM python:3.12-slim
WORKDIR /app
COPY app ./app
COPY config ./config
COPY content ./content
COPY tools/bot_webhook.py ./tools/bot_webhook.py
ENV PORT=8080 PYTHONUNBUFFERED=1
CMD ["python", "tools/bot_webhook.py"]
