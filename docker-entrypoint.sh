#!/bin/sh
set -eu

# Run an explicit command (e.g. Fly release_command) instead of the web server
if [ "$#" -gt 0 ]; then
  exec "$@"
fi

# Apply migrations (run only once on startup)
python manage.py migrate --noinput

# Use the database URL from environment variables
DATABASE_URL=${DATABASE_URL:-postgresql://postgres:CVNAigPJKTEnx1k@upg-summer-snowflake-634.flycast:5432}

# Run the application
exec python manage.py runserver 0.0.0.0:8000