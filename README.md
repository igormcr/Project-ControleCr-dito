# Gastos Cartão

Aplicativo web pessoal para controlar gastos em cartão de crédito. Cada pessoa
cadastrada gerencia apenas os próprios cartões e compras, com controle de
parcelamento mês a mês. Cada usuário só enxerga os próprios dados.

O projeto prioriza simplicidade: Django 5, templates com Bootstrap 5, SQLite no
desenvolvimento e PostgreSQL em produção via `DATABASE_URL`.

## Funcionalidades

- Cadastro público, login e logout com o sistema nativo do Django.
- Dashboard com total do mês atual, total por cartão e as próximas três faturas.
- CRUD de cartões (nome, bandeira, 4 últimos dígitos, limite, fechamento,
  vencimento e status ativo/inativo).
- CRUD de compras com parcelamento; o cronograma de parcelas é calculado, não
  persistido.
- Lista de compras com filtros por cartão, mês de competência e categoria.
- Relatório mensal com total do mês por cartão e categoria e os 12 meses do ano.
- Isolamento por usuário em todas as views (inclusive contra IDOR).
- Mensagens flash, formulários com CSRF e layout responsivo básico.

## Stack

| Camada | Escolha |
|---|---|
| Linguagem | Python 3.12+ (testado com 3.12 e Django 5.2) |
| Framework | Django 5.2.x |
| Banco (dev) | SQLite |
| Banco (prod) | PostgreSQL via `DATABASE_URL` |
| Frontend | Templates Django + Bootstrap 5.3 via CDN |
| Estáticos | WhiteNoise (`CompressedStaticFilesStorage`) |
| Configuração | `django-environ` |
| Testes | pytest + pytest-django |

Dependências diretas do núcleo (`requirements.txt`): apenas Django,
django-environ, whitenoise, pytest e pytest-django. Para PostgreSQL é necessário
o driver `psycopg` e, para produção real, o servidor `gunicorn`. Esses dois
ficam isolados em arquivos opcionais e **não** são instalados no fluxo padrão
de desenvolvimento:

| Arquivo | Conteúdo | Quando usar |
|---|---|---|
| `requirements.txt` | lista permitida, sem extras | desenvolvimento local com SQLite e testes |
| `requirements-postgres.txt` | `requirements.txt` + `psycopg[binary]` | qualquer banco PostgreSQL (inclusive Docker na Opção B) |
| `requirements-production.txt` | `requirements-postgres.txt` + `gunicorn` | produção real (Opção A) |

## Estrutura

```text
.
├── manage.py
├── requirements.txt
├── requirements-postgres.txt
├── requirements-production.txt
├── .env.example
├── pytest.ini
├── conftest.py
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh
├── config/                 # settings, urls, wsgi, asgi
├── apps/
│   ├── core/               # dashboard, relatório, auth, mixin, utils, filtro brl
│   └── cards/              # Card, Purchase, services de parcelas, forms, views, admin
├── templates/
│   ├── base.html
│   ├── includes/_form_fields.html
│   ├── accounts/           # login.html, signup.html
│   ├── core/               # dashboard.html, monthly_report.html
│   └── cards/              # lista/form/confirmação de cartões e compras + detalhe
├── static/
│   ├── css/main.css
│   └── js/main.js
└── staticfiles/.gitkeep    # gerado no collectstatic (ignorado pelo git, exceto .gitkeep)
```

## Rodando localmente

Pré-requisitos: Python 3.12 ou superior e, opcionalmente, Git.

### Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
# edite .env e troque SECRET_KEY (veja abaixo como gerar)
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Se o PowerShell bloquear a ativação do venv, rode uma vez na sessão:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

### Linux / macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
# edite .env e troque SECRET_KEY (veja abaixo como gerar)
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Acesse **http://127.0.0.1:8000/**. O admin fica em
**http://127.0.0.1:8000/admin/**.

### Gerando uma `SECRET_KEY`

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Cole o resultado em `SECRET_KEY=` no `.env`. O `.env` é ignorado pelo Git; sem
ele (ou sem a variável no ambiente) a aplicação se recusa a subir com uma
mensagem clara.

### Ambiente já preparado nesta máquina

Este diretório já contém `.venv` (Python 3.12), `.env` com chave local gerada,
`db.sqlite3` migrado e um superusuário **de exemplo, apenas para
desenvolvimento**:

| Usuário | Senha | Observação |
|---|---|---|
| `admin` | `admin123` | local, banco SQLite ignorado pelo Git. Troque com `python manage.py changepassword admin` |

Em qualquer clone novo, siga o passo a passo acima e crie o seu próprio
superusuário. Nunca use essas credenciais de exemplo em produção.

## Testes

Com o venv ativo e o `.env` presente (os testes leem as configurações dele):

```bash
pytest
```

A suíte cobre:

- cálculo de parcelas (centavos na última, soma exata, 1x, divisão exata,
  virada de ano, mês sem parcela);
- totais por mês, por cartão e por categoria;
- validações de `installments`, `total_amount`, `closing_day`, `due_day`,
  `last4` e limite, nas camadas de modelo, banco e formulário;
- isolamento entre usuários: compras e cartões de outro usuário retornam 404
  em detalhe/edição/exclusão, não aparecem em listas, dashboard ou relatório, e
  não é possível usar cartão alheio ao criar/editar compra;
- autenticação: cadastro público, validadores de senha, login, logout só via
  POST e rotas protegidas;
- filtros da lista de compras e fluxos CRUD com mensagens flash.

## Como as regras funcionam

### Parcelas sem tabela de parcelas

`Purchase` guarda apenas `total_amount`, `installments` e
`first_installment_date`. O cronograma é derivado em `apps/cards/services.py`:

- `base = (total / parcelas)` truncado em centavos (`ROUND_DOWN`);
- as `N-1` primeiras parcelas valem `base`;
- a última vale `total - base × (N-1)` e absorve a diferença.

Exemplo: `R$ 100,00` em 3x → `R$ 33,33`, `R$ 33,33`, `R$ 33,34`. A soma das
parcelas é sempre igual ao total. Por proteção, o formulário e o modelo aceitam
de 1 a 360 parcelas.

### Competência mensal

O domínio trabalha com o **mês da parcela**, não com o dia da compra:

- `first_installment_date` representa o mês da 1ª parcela e é normalizada para o
  dia 1º ao salvar;
- a parcela `k` cai no mês `first_installment_date + (k-1)` meses;
- `closing_day` e `due_day` são cadastrais. O `due_day` é usado para mostrar o
  vencimento nas próximas faturas (limitado ao último dia do mês, ex.: dia 31
  em fevereiro vira 28/29). O fechamento **não** desloca compras entre faturas.

Assim, “quanto paguei no cartão X no mês Y” é a soma das parcelas que caem em
Y para as compras do cartão X. Não há campo de data da compra nem status de
pagamento.

### Telas

- **Dashboard (`/`)**: total das parcelas do mês atual, total por cartão nesse
  mês e as próximas 3 faturas (meses seguintes), por cartão, com vencimento.
- **Relatório mensal (`/reports/monthly/?month=YYYY-MM`)**: mês selecionado
  (padrão: atual) com total, quebra por cartão e por categoria; tabela dos 12
  meses do ano selecionado e total do ano. Mês inválido na URL exibe aviso e
  volta ao mês atual.
- **Compras (`/purchases/`)**: filtros `card` (id), `month` (`YYYY-MM`) e
  `category`. Com mês selecionado, entram compras com parcela naquele mês e cada
  linha mostra o valor e o número da parcela; o total do topo soma essas
  parcelas. Sem mês, o total soma o valor total das compras filtradas. IDs de
  cartão de outro usuário ou inválidos são ignorados.
- **Cartões inativos**: continuam no histórico, nos totais e nos filtros, mas
  não aparecem para novas compras. Ao editar uma compra, o cartão atual continua
  disponível mesmo inativo.
- **Exclusão**: cartão e compra têm tela de confirmação; a exclusão real só
  acontece por POST. Excluir cartão apaga em cascata as compras dele.

### Moeda

Campos monetários aceitam `1.234,56`, `1234,56`, `1234.56` e `R$ 1.234,56`; na
edição exibem `1.234,56`. A exibição usa o filtro `brl` (`R$ 1.234,56`).

## Rotas

| Método | URL | Nome | Descrição |
|---|---|---|---|
| GET | `/` | `core:dashboard` | dashboard |
| GET | `/reports/monthly/` | `core:monthly_report` | relatório mensal (`?month=YYYY-MM`) |
| GET/POST | `/accounts/login/` | `core:login` | login (redireciona para `/`) |
| POST | `/accounts/logout/` | `core:logout` | logout (GET retorna 405) |
| GET/POST | `/accounts/signup/` | `core:signup` | cadastro público |
| GET | `/cards/` | `cards:card_list` | lista de cartões |
| GET/POST | `/cards/new/` | `cards:card_create` | novo cartão |
| GET/POST | `/cards/<pk>/edit/` | `cards:card_update` | editar cartão |
| GET/POST | `/cards/<pk>/delete/` | `cards:card_delete` | confirmar/excluir cartão |
| GET | `/purchases/` | `cards:purchase_list` | compras com filtros |
| GET/POST | `/purchases/new/` | `cards:purchase_create` | nova compra |
| GET | `/purchases/<pk>/` | `cards:purchase_detail` | detalhe + cronograma |
| GET/POST | `/purchases/<pk>/edit/` | `cards:purchase_update` | editar compra |
| GET/POST | `/purchases/<pk>/delete/` | `cards:purchase_delete` | confirmar/excluir compra |
| — | `/admin/` | — | admin do Django (staff) |

Todas as rotas, exceto login, logout, cadastro e admin, exigem autenticação e
redirecionam para `/accounts/login/?next=...` quando necessário.

## Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | — (obrigatória) | chave secreta do Django |
| `DEBUG` | `False` | modo de depuração; use `True` só localmente |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | hosts permitidos, separados por vírgula |
| `DATABASE_URL` | vazio → SQLite | URL do banco; ex.: `postgres://user:pass@host:5432/db` |
| `DB_CONN_MAX_AGE` | `0` | persistência de conexões (ex.: `600` em produção) |
| `CSRF_TRUSTED_ORIGINS` | vazio | origens confiáveis com esquema, separadas por vírgula |
| `SECURE_SSL_REDIRECT` | `False` | redireciona HTTP para HTTPS (ative atrás de proxy com TLS) |
| `SESSION_COOKIE_SECURE` | `False` | cookie de sessão só via HTTPS |
| `CSRF_COOKIE_SECURE` | `False` | cookie CSRF só via HTTPS |
| `SECURE_HSTS_SECONDS` | `0` | HSTS (ex.: `31536000` depois de validar HTTPS) |
| `USE_GUNICORN` | `False` | flag do fluxo Docker: `False` = Opção B, `True` = Opção A |
| `PORT` | `8000` | porta ouvida pelo container |
| `WEB_CONCURRENCY` | `2` | workers do gunicorn (Opção A) |

`SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` já está ativo
para proxies reversos de plataformas gerenciadas.

## Segurança e isolamento

- Todas as views de cartões/compras herdam de `OwnerQuerysetMixin`:
  `LoginRequiredMixin` + `get_queryset().filter(user=request.user)`. Um `pk` de
  outro usuário gera 404 em detalhe, edição, exclusão e POSTs.
- `PurchaseForm` sempre recebe `user=` da view e limita as opções de cartão aos
  cartões do usuário (na criação, só ativos; na edição, ativos + o cartão atual).
- O dono é definido pela view/form a partir de `request.user`, nunca de um campo
  do formulário.
- `Purchase.clean()` recusa cartão que não pertence ao mesmo usuário de
  `Purchase.user`; constraints no banco garantem faixas de dias, limite,
  `total_amount > 0` e `1 <= installments <= 360`.
- CSRF está ativo em todos os formulários; logout e exclusões são POST.
- Senhas usam `UserCreationForm` e os validadores padrão do Django.
- Não há logging de dados de usuário nem de valores.
- Em produção, ative as flags de segurança da tabela de variáveis e use uma
  `SECRET_KEY` exclusiva e forte.

## Docker e a flag `USE_GUNICORN`

O Compose sobe `web` + `db` (PostgreSQL 16) e aplica as migrations no início do
container. O `.env` da raiz é usado pelo Compose e pelo container; o Compose
sobrescreve `DATABASE_URL` para apontar para o serviço `db`.

### Opção B — padrão (`USE_GUNICORN=False`)

- O build instala `requirements-postgres.txt` (com `psycopg`, **sem gunicorn**).
- O entrypoint roda `python manage.py runserver 0.0.0.0:8000 --noreload`.
- Serve para desenvolvimento/demonstração em container. **Não é recomendado
  para produção real.**

```bash
docker compose up --build
docker compose exec web python manage.py createsuperuser
# http://localhost:8000
```

### Opção A — produção (`USE_GUNICORN=True`)

1. No `.env`, ajuste `USE_GUNICORN=True` (e, para simular produção,
   `DEBUG=False` e as variáveis de segurança).
2. Refaça o build para instalar o gunicorn:

```bash
docker compose up --build --force-recreate
```

O build passa a instalar `requirements-production.txt` e o entrypoint executa:

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} \
  --workers ${WEB_CONCURRENCY:-2} --access-logfile -
```

Se `USE_GUNICORN=True` estiver ativo sem o gunicorn instalado no build, o
entrypoint falha com uma mensagem explicando como corrigir. A flag só vale para
o fluxo Docker; para instalar manualmente use `pip install -r
requirements-production.txt` e o comando do gunicorn acima.

## Deploy com PostgreSQL (Railway, Render, Fly.io)

O projeto já está pronto para essas plataformas; os passos abaixo são um guia
geral, pois os painéis mudam com o tempo.

### 1. Escolha a opção

- **Opção A (recomendada para produção real)**: `requirements-production.txt`
  (Postgres + gunicorn) e o comando de start com gunicorn.
- **Opção B (demonstração)**: `requirements-postgres.txt` (Postgres, sem
  gunicorn) e `python manage.py runserver 0.0.0.0:$PORT --noreload`. Funciona,
  mas não é um servidor de produção.

### 2. Variáveis de ambiente na plataforma

```dotenv
DEBUG=False
SECRET_KEY=<chave forte gerada>
DATABASE_URL=<URL do PostgreSQL da plataforma>
ALLOWED_HOSTS=seu-app.up.railway.app,seudominio.com
CSRF_TRUSTED_ORIGINS=https://seu-app.up.railway.app,https://seudominio.com
DB_CONN_MAX_AGE=600
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
SECURE_HSTS_SECONDS=31536000
```

Ajuste hosts e origens conforme o domínio. Muitas plataformas injetam
`DATABASE_URL` automaticamente ao anexar o PostgreSQL; confirme o nome da
variável.

### 3. Comandos

**Build** (Opção A; na Opção B troque por `requirements-postgres.txt`):

```bash
pip install -r requirements-production.txt && python manage.py collectstatic --noinput
```

**Release / pre-deploy:**

```bash
python manage.py migrate --noinput
```

**Start (Opção A):**

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers ${WEB_CONCURRENCY:-2} --access-logfile -
```

**Start (Opção B, só demo):**

```bash
python manage.py runserver 0.0.0.0:$PORT --noreload
```

O `collectstatic` é obrigatório com `DEBUG=False`: o WhiteNoise serve os
arquivos de `staticfiles/` (o `CompressedStaticFilesStorage` não usa manifest).

### Railway

1. Crie o projeto a partir do repositório e adicione um banco PostgreSQL.
2. Configure as variáveis da seção 2 (a URL do Postgres costuma vir do plugin).
3. Build, release e start conforme a Opção A.
4. Gere um domínio público e inclua-o em `ALLOWED_HOSTS` e
   `CSRF_TRUSTED_ORIGINS`.

### Render

1. Crie um PostgreSQL gerenciado e copie a **Internal Database URL** para
   `DATABASE_URL`.
2. Crie um Web Service apontando para o repositório.
3. Build: `pip install -r requirements-production.txt && python manage.py collectstatic --noinput`.
4. Pre-deploy (ou release): `python manage.py migrate --noinput`.
5. Start: comando do gunicorn da seção 3 e as variáveis da seção 2. Serviços
   gratuitos podem “dormir”; o primeiro acesso fica mais lento.

### Fly.io

1. Ajuste o `fly.toml` gerado por `fly launch` para usar o Dockerfile e a
   Opção A:

   ```toml
   [build]
     [build.args]
       INSTALL_GUNICORN = "True"

   [env]
     USE_GUNICORN = "True"
     PORT = "8080"
   ```

2. Crie e anexe o Postgres: `fly postgres create` e
   `fly postgres attach <nome-do-banco> --app <nome-do-app>` (isso define
   `DATABASE_URL`).
3. Defina os segredos: `fly secrets set SECRET_KEY=... DEBUG=False ALLOWED_HOSTS=... CSRF_TRUSTED_ORIGINS=... DB_CONN_MAX_AGE=600 SECURE_SSL_REDIRECT=True SESSION_COOKIE_SECURE=True CSRF_COOKIE_SECURE=True SECURE_HSTS_SECONDS=31536000`.
4. Rode `fly deploy`. O entrypoint aplica as migrations antes de iniciar o
   gunicorn. Em produção real, avalie rodar migrations como um passo separado
   de release em vez de a cada réplica iniciar.

## Decisões e limitações

- Sem API/DRF por enquanto. A lógica de negócio fica em `services.py` e os
  formulários/views são finos, para facilitar uma futura API.
- Não há controle de pagamento da fatura (“pago”/“em aberto”): os valores
  representam parcelas previstas por competência.
- Não há data da compra separada do mês da 1ª parcela nem deslocamento por dia
  de fechamento.
- Não há paginação nas listas, notificações, exportação, i18n ou edição em
  massa.
- Limite de 360 parcelas é uma proteção contra valores absurdos, além do
  mínimo exigido (`installments >= 1`).
- Sem Docker, a Opção A exige instalar `requirements-production.txt`; a Opção B
  com Postgres exige `requirements-postgres.txt` (driver). O fluxo local com
  SQLite continua usando apenas `requirements.txt`.

## Solução de problemas

- **`ImproperlyConfigured: Defina SECRET_KEY`**: falta o `.env` ou a variável
  no ambiente. Copie `.env.example` para `.env` e preencha.
- **`No module named psycopg` / erro ao conectar no Postgres**: instale
  `requirements-postgres.txt` ou `requirements-production.txt` (ou refaça o
  build Docker, que já inclui o driver).
- **`USE_GUNICORN está ativo, mas o gunicorn não foi instalado`**: rode
  `docker compose up --build --force-recreate` com `USE_GUNICORN=True` no
  `.env`.
- **Estáticos sem estilo com `DEBUG=False`**: rode
  `python manage.py collectstatic --noinput` no build/deploy.
- **`DisallowedHost` ou erro de CSRF em produção**: confira `ALLOWED_HOSTS` e
  `CSRF_TRUSTED_ORIGINS` com o domínio público e o esquema `https://`.
- **PowerShell não ativa o venv**: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
