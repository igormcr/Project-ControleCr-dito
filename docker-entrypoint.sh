#!/bin/sh
set -eu

echo "Aplicando migrations..."
python manage.py migrate --noinput

case "${USE_GUNICORN:-False}" in
  True|true|TRUE|1|yes|YES)
    if ! command -v gunicorn >/dev/null 2>&1; then
      echo "ERRO: USE_GUNICORN está ativo, mas o gunicorn não foi instalado neste build." >&2
      echo "Refaça o build com INSTALL_GUNICORN=True (no compose, use USE_GUNICORN=True no .env e rode: docker compose up --build --force-recreate)." >&2
      exit 1
    fi
    echo "Iniciando com gunicorn (Opção A) na porta ${PORT:-8000}..."
    exec gunicorn config.wsgi:application \
      --bind "0.0.0.0:${PORT:-8000}" \
      --workers "${WEB_CONCURRENCY:-2}" \
      --access-logfile -
    ;;
  *)
    echo "AVISO: USE_GUNICORN desativado. Iniciando com runserver (Opção B: apenas desenvolvimento/demonstração)."
    exec python manage.py runserver "0.0.0.0:${PORT:-8000}" --noreload
    ;;
esac
