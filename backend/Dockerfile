FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd --gid 10001 pharma && useradd --uid 10001 --gid 10001 --no-create-home pharma
COPY app ./app
USER 10001:10001
EXPOSE 8000
CMD ["sh","-ec","if [ \"$APP_MODE\" != public_demo ]; then python -m app.release migrate --strict-config; fi; exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --workers 1 --no-access-log --limit-concurrency 32"]
