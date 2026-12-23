FROM python:3.14-slim@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76 AS base
ENV PYTHONUNBUFFERED=1 PATH=/app/.venv/bin:$PATH DATABASE_PATH=/data/db.sqlite3
WORKDIR /app

FROM base AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev

# The final image has no uv or pip: the shop does not need them to run.
FROM base
RUN pip uninstall --yes --root-user-action=ignore pip
COPY --from=build /app/.venv .venv
COPY src src
COPY docker/entrypoint.sh ./
RUN useradd --system --no-create-home app \
    && SECRET_KEY=build-only python src/manage.py collectstatic --noinput
# entrypoint.sh starts as root to fix the volume owner, then drops to the app user.
# nosemgrep: dockerfile.security.missing-user.missing-user
CMD ["sh", "entrypoint.sh"]
