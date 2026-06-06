FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --retries 5 --timeout 60 .

RUN mkdir -p /tmp/daddy-bot \
    && chown -R app:app /tmp/daddy-bot /app

USER app

CMD ["daddy-bot"]
