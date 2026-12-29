# Gastos Cartão — Controle de Crédito

Aplicação web em **Django** para controlar gastos no cartão de crédito: cadastro de cartões, compras à vista e parceladas e visão mensal dos gastos.

## Funcionalidades

- Autenticação de usuários (login e registro)
- Cadastro de cartões de crédito (bandeira, últimos 4 dígitos)
- Registro de compras à vista e parceladas, com controle de parcelas
- Painel mensal de gastos por cartão
- Interface responsiva com suporte a PWA

## Stack

- **Backend:** Python 3, Django 5.2, django-environ
- **Banco:** PostgreSQL 16 (Docker/produção) e SQLite (desenvolvimento e testes)
- **Infra:** Docker, Docker Compose, Gunicorn, WhiteNoise, deploy no Fly.io
- **Testes:** pytest + pytest-django

## Como rodar com Docker

```bash
git clone https://github.com/igormcr/Project-ControleCr-dito.git
cd Project-ControleCr-dito
cp .env.example .env   # preencha SECRET_KEY, POSTGRES_PASSWORD e demais variáveis
docker compose up --build
```

A aplicação fica disponível em `http://localhost:8000`.

## Como rodar localmente

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Testes

```bash
pytest
```

## Segurança

- Todas as credenciais (banco, `SECRET_KEY`, `DATABASE_URL`) são lidas de variáveis de ambiente via arquivo `.env`, que não é versionado.
- O `docker-compose.yml` exige `POSTGRES_PASSWORD` definido no `.env` e monta a `DATABASE_URL` do serviço web a partir das variáveis do banco.
