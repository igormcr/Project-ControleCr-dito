# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Flag de build (Opção B -> Opção A):
#   False (padrão): instala requirements-postgres.txt (sem gunicorn)
#   True:           instala requirements-production.txt (com gunicorn)
ARG INSTALL_GUNICORN=False

COPY requirements.txt requirements-postgres.txt requirements-production.txt ./
RUN if [ "$INSTALL_GUNICORN" = "True" ] || [ "$INSTALL_GUNICORN" = "true" ] || [ "$INSTALL_GUNICORN" = "1" ]; then \
        pip install -r requirements-production.txt; \
    else \
        pip install -r requirements-postgres.txt; \
    fi

RUN addgroup --system app && adduser --system --ingroup app app

COPY . .

# collectstatic roda no build; o valor de SECRET_KEY é descartável e só existe aqui.
RUN sed -i 's/\r$//' docker-entrypoint.sh \
    && chmod +x docker-entrypoint.sh \
    && mkdir -p staticfiles \
    && SECRET_KEY=collectstatic-build-only DEBUG=False ALLOWED_HOSTS=localhost python manage.py collectstatic --noinput \
    && chown -R app:app /app

USER app
EXPOSE 8000

ENTRYPOINT ["./docker-entrypoint.sh"]
