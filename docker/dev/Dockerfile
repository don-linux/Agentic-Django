# Pinned by tag and digest; Dependabot updates both.
FROM python:3.14.11-slim@sha256:4f5e968fa5626f4e8cd05b669f930d985d25643c98017d71e4a013f42c5debe0

# Keep uv in sync with .github/actions/setup-python-env: Dependabot does not
# update images referenced by COPY --from.
COPY --from=ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb /uv /uvx /bin/

RUN apt-get update && apt-get install -y --no-install-recommends \
        git build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# The container runs as django with your host UID and GID (HOST_UID and HOST_GID
# in docker/dev/.env), so the files it writes to the bind-mounted checkout are
# yours. --non-unique: the GID may already exist in the image (20 on macOS).
ARG HOST_UID=1000
ARG HOST_GID=1000
RUN groupadd --non-unique --gid "$HOST_GID" django \
    && useradd --non-unique --uid "$HOST_UID" --gid "$HOST_GID" \
        --create-home --shell /bin/bash django

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    VIRTUAL_ENV=/opt/venv \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml uv.lock ./

# Built as root (the cache mount belongs to root), then handed to django in the
# same layer, so `uv sync --locked` in the container can update it.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project \
    && chown -R django:django /opt/venv

USER django
