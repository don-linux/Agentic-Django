# Images are pinned by tag and digest; Dependabot updates both. Keep uv and Python in
# sync with .github/actions/setup-python-env.
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv
FROM python:3.14.11-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS base

FROM base AS builder

COPY --from=uv /uv /uvx /bin/

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock ./

# Optional extras, space separated: "s3" for DJANGO_STORAGE_BACKEND=s3.
# See docs/files.md#s3-compatible-storage-optional.
ARG UV_EXTRAS=""
RUN --mount=type=cache,target=/root/.cache/uv \
    set -- && for extra in $UV_EXTRAS; do set -- "$@" --extra "$extra"; done \
    && uv sync --locked --no-dev --no-install-project "$@"


# The image that runs. CI builds this stage without its layer cache, so the
# security updates below are the ones Debian publishes that day.
FROM base AS runtime

ARG USER_UID=1000
ARG USER_GID=1000

# Debian security updates, and no pip: nothing installs packages at runtime.
# See docs/deploy.md#image.
RUN apt-get update && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall --yes --no-cache-dir pip \
    && groupadd --non-unique --gid "${USER_GID}" django \
    && useradd --non-unique --uid "${USER_UID}" --gid django --no-create-home --shell /usr/sbin/nologin django

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.production \
    DJANGO_MEDIA_ROOT=/app/uploads/public \
    PORT=8000

COPY --from=builder /app/.venv /app/.venv

# The project, from what changes least to what changes most, so a change to
# application code reruns collectstatic and nothing before it, and a change to
# the container's scripts reruns nothing slow. `COPY . .` would put them in one
# layer. See docs/deploy.md#image-build-cache.
COPY pyproject.toml uv.lock manage.py ./
COPY config/ config/
COPY core/ core/
COPY templates/ templates/
COPY apps/ apps/

# Throwaway values for collectstatic: the variables production requires.
# See docs/deploy.md#image.
RUN DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')" \
    DJANGO_ADMIN_URL=collectstatic-admin/ \
    DJANGO_ALLOWED_HOSTS=api.ci.invalid \
    DJANGO_MAILER_HOST=smtp.ci.invalid \
    DJANGO_DEFAULT_FROM_EMAIL="CI <noreply@ci.invalid>" \
    FRONTEND_URL=https://app.ci.invalid \
    POSTGRES_DB=collectstatic \
    POSTGRES_USER=collectstatic \
    POSTGRES_PASSWORD=collectstatic-db-password \
    VALKEY_URL=redis://valkey:6379 \
    python manage.py collectstatic --noinput \
    && mkdir -p /app/uploads/public \
    && chown -R django:django /app/uploads

# After collectstatic: the start scripts and the Gunicorn config are not an input
# of it.
COPY docker/prod/ docker/prod/

# Release metadata, after collectstatic so a new commit keeps the layers above.
# compose passes PROJECT_NAME as APP_NAME; CI the commit and the repository URL.
ARG APP_RELEASE=dev
ARG APP_NAME=""
ARG APP_SOURCE_URL=""
ENV APP_RELEASE=${APP_RELEASE}
LABEL org.opencontainers.image.revision="${APP_RELEASE}" \
      org.opencontainers.image.title="${APP_NAME}" \
      org.opencontainers.image.source="${APP_SOURCE_URL}"

# Numeric, so Kubernetes' runAsNonRoot can check it without reading /etc/passwd.
USER ${USER_UID}:${USER_GID}

EXPOSE 8000

CMD ["sh", "/app/docker/prod/start.sh"]
