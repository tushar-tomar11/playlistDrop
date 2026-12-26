# PlaylistDrop FastAPI backend (single worker: job state is in-memory).
FROM brainicism/bgutil-ytdlp-pot-provider:2.0.2-deno AS bgutil

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

# ffmpeg provides both ffmpeg and ffprobe; curl/unzip fetch the Deno release.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Deno lets yt-dlp solve YouTube JS signature / n-challenges and runs bgutil PO-token server.
ARG TARGETARCH=amd64
ARG DENO_VERSION=v2.9.10
RUN set -eux; \
    case "$TARGETARCH" in \
      amd64) deno_arch="x86_64-unknown-linux-gnu" ;; \
      arm64) deno_arch="aarch64-unknown-linux-gnu" ;; \
      *) echo "Unsupported TARGETARCH: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/deno.zip "https://github.com/denoland/deno/releases/download/${DENO_VERSION}/deno-${deno_arch}.zip"; \
    unzip -o /tmp/deno.zip -d /usr/local/bin; \
    rm -f /tmp/deno.zip; \
    chmod 0755 /usr/local/bin/deno; \
    deno --version; \
    ffmpeg -version | head -n 1; \
    ffprobe -version | head -n 1

COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /uvx /usr/local/bin/
COPY --from=bgutil /app /opt/bgutil

WORKDIR /app

# Install locked runtime dependencies first for better layer caching.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app
COPY start.sh ./start.sh
RUN uv sync --frozen --no-dev && chmod 0755 /app/start.sh

# Render mounts Secret Files under /etc/secrets readable by group 1000.
RUN groupadd -f --gid 1000 appgroup \
    && useradd --create-home --uid 10001 --gid 1000 --shell /usr/sbin/nologin appuser \
    && mkdir -p /tmp/playlistdrop-storage /tmp/deno-cache \
    && chown -R appuser:appgroup /app /opt/bgutil /tmp/playlistdrop-storage /tmp/deno-cache

ENV HOME=/home/appuser \
    DENO_DIR=/tmp/deno-cache \
    STORAGE_PATH=/tmp/playlistdrop-storage

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT:-8000}/health/live" || exit 1

CMD ["/app/start.sh"]
