FROM python:3.12-alpine AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-editable --no-install-project

COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable

ARG YTDLP_VERSION=
RUN if [ -n "$YTDLP_VERSION" ]; then \
      uv pip install --pre "yt-dlp[default]==${YTDLP_VERSION}"; \
    else \
      uv pip install --pre -U "yt-dlp[default]"; \
    fi


FROM python:3.12-alpine AS runtime

ARG YTDLP_VERSION=
LABEL yt-dlp.version=${YTDLP_VERSION}
RUN apk add --no-cache nodejs tzdata ffmpeg && apk upgrade --no-cache && \
    pip uninstall pip -y

ENV TZ=Europe/Kyiv \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN addgroup -g 10001 -S botuser && \
    adduser -u 10001 -S -G botuser -D botuser

WORKDIR /app
RUN chown 10001:10001 /app

COPY --from=builder --chown=10001:10001 /app/.venv /app/.venv

USER 10001

ENV PATH="/app/.venv/bin:$PATH"

ENTRYPOINT ["syren"]
