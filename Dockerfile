# DARK-TISP core image
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install runtime deps first (better layer caching)
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# App source
COPY pyproject.toml README.md ./
COPY dark_tisp ./dark_tisp
RUN pip install -e .

# Non-root runtime user
RUN useradd --create-home --uid 10001 darktisp && chown -R darktisp /app
USER darktisp

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8080/healthz'); " || exit 1

# Seed on first boot (idempotent) then serve
CMD ["sh", "-c", "python -m dark_tisp.cli seed && python -m dark_tisp.cli run --host 0.0.0.0 --port 8080"]
