# Backend image: FastAPI with the four agents.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini .
COPY alembic alembic
COPY app app

# Not root, so a break-in could not change the system.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# Updates the tables first. One process, because the login limits and the cache live in memory.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
