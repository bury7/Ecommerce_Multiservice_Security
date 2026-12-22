FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH=/app/.venv/bin:$PATH DATABASE_PATH=/data/db.sqlite3
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev
COPY config config
COPY shop shop
COPY manage.py entrypoint.sh ./
RUN useradd --system --no-create-home app \
    && SECRET_KEY=build-only python manage.py collectstatic --noinput
# entrypoint.sh starts as root to fix the volume owner, then drops to the app user.
# nosemgrep: dockerfile.security.missing-user.missing-user
CMD ["sh", "entrypoint.sh"]
