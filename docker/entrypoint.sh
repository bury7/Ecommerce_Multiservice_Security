#!/bin/sh
set -eu
if [ "${RAILWAY_ENVIRONMENT+x}" = x ]; then
  echo "The local lab cannot run on Railway." >&2
  exit 1
fi
mkdir -p /data
chown app /data
export HOME=/tmp
exec setpriv --reuid=app --regid=app --init-groups --no-new-privs sh -ec '
  SECRET_KEY=${SECRET_KEY:-$(python -c "import secrets; print(secrets.token_urlsafe(64))")}
  export SECRET_KEY
  python src/manage.py migrate --noinput
  python src/manage.py seed
  while sleep 300; do python src/manage.py tidy || true; done &
  exec gunicorn --chdir src config.wsgi --workers 1 --threads 16 --bind 0.0.0.0:8001 --access-logfile -
'
