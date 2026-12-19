# ProjetoCredito

A simple project to manage credit card purchases.

## Setup
1. **Clone the repository**
```bash
git clone https://github.com/your-repo/ProjetoCredito.git
cd ProjetoCredito
``` 
2. **Install dependencies**
```bash
pip install -r requirements-production.txt
``` 
3. **Set environment variables** (create a .env file)
```bash
echo "DATABASE_URL=postgres://postgres:CVNAigPJKTEnx1k@upg-summer-snowflake-634.flycast:5432" > .env
echo "USE_GUNICORN=False" >> .env
``` 
4. **Run migrations**
```bash
python manage.py migrate
``` 
5. **Start the server**
```bash
python manage.py runserver 0.0.0.0:8000
``` 

## Notes
- The `DATABASE_URL` is set to a Managed Postgres instance created on Fly.io.
- The application uses **gunicorn** for production deployments and **runserver** for development.
- Always keep your `SECRET_KEY` and database credentials secure.