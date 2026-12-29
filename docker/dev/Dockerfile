# Images are pinned by tag and digest; Dependabot updates both. Keep uv and Python in
# sync with .github/actions/setup-python-env.
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv
FROM python:3.14.11-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

COPY --from=uv /uv /uvx /bin/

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
