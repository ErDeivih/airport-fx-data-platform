# Imagen mínima para ejecutar la ingesta de OP-01.
# Las dependencias de desarrollo (pytest, ruff) no entran en la imagen.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock README.md ./
COPY config ./config
COPY datos-ejemplo ./datos-ejemplo
COPY src ./src

RUN uv sync --frozen --no-dev --no-editable

ENV PATH="/app/.venv/bin:${PATH}" \
    FX_DATA_ROOT=/app/data \
    FX_LOG_LEVEL=INFO

VOLUME ["/app/data"]

CMD ["fx", "ingesta", "--ejemplo"]
