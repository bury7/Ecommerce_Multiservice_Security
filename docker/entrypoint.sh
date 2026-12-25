#!/bin/sh
set -eu
mkdir -p /data
chown app /data
export HOME=/tmp
exec setpriv --reuid=app --regid=app --init-groups --no-new-privs sh -ec '
  SECRET_KEY=${SECRET_KEY:-$(python -c "import secrets; print(secrets.token_urlsafe(64))")}
  export SECRET_KEY
  python src/manage.py migrate --noinput
  python src/manage.py seed
  while sleep 300; do python src/manage.py tidy || true; done &
  if [ -n "${RAILWAY_ENVIRONMENT:-}" ]; then
    # Railway terminates TLS at its edge, so serve plain HTTP on the assigned port.
    # One worker: the limits per address and on NovaPay calls are counted per process.
    exec gunicorn --chdir src config.wsgi --workers 1 --threads 16 \
      --bind "0.0.0.0:${PORT:-8001}" --access-logfile -
  fi
  if [ "${HTTPS:-}" = "1" ]; then
    openssl req -x509 -newkey rsa:3072 -nodes -keyout /tmp/key.pem -out /tmp/cert.pem \
      -days 365 -subj "/CN=127.0.0.1" -addext "subjectAltName=IP:127.0.0.1" 2>/dev/null
    exec gunicorn --chdir src config.wsgi --workers 1 --threads 16 --bind 0.0.0.0:8001 \
      --certfile /tmp/cert.pem --keyfile /tmp/key.pem --access-logfile -
  fi
  exec gunicorn --chdir src config.wsgi --workers 1 --threads 16 --bind 0.0.0.0:8001 --access-logfile -
'
