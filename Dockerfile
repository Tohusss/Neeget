# Neeget needs only the Python standard library, so there is no pip install step.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    NEEGET_DB=/app/data/neeget.sqlite3

WORKDIR /app

# Run as a normal user, not root. Only /app/data is writable by it.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin neeget \
    && mkdir /app/data \
    && chown neeget /app/data

COPY *.py seed.json ./
COPY public ./public

USER neeget
EXPOSE 8000

# Python stops cleanly on SIGINT (same as Ctrl+C).
STOPSIGNAL SIGINT

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/', timeout=4)"]

# NEEGET_PASSWORD (12+ characters) must be given when the container starts.
CMD ["python", "server.py"]
