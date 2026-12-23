#!/bin/sh
# Railway mounts the volume as root and only at run time, so fix its owner and migrate here.
set -e
mkdir -p /data
chown -R app /data
export HOME=/tmp
exec setpriv --reuid=app --regid=app --init-groups --no-new-privs sh -ec '
  python src/manage.py migrate --noinput
  python src/manage.py seed
  while sleep 300; do python src/manage.py tidy || true; done &
  exec gunicorn --chdir src config.wsgi --workers 1 --threads 16 --bind "0.0.0.0:${PORT:-8000}" --access-logfile -
'
