#!/bin/sh
# Railway mounts the volume as root and only at run time, so fix its owner and migrate here.
set -e
mkdir -p /data
chown -R app /data
export HOME=/tmp
exec setpriv --reuid=app --regid=app --init-groups sh -ec '
  python manage.py migrate --noinput
  python manage.py seed
  exec gunicorn config.wsgi --workers 1 --threads 8 --bind "0.0.0.0:${PORT:-8000}" --access-logfile -
'
