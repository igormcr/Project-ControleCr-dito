from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()

# Database configuration
DATABASE_URL = env.str('DATABASE_URL', default='')

# Security settings
DEBUG = env.bool('DEBUG', default=False)
SECRET_KEY = env.str('SECRET_KEY', default='')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

# Install Gunicorn for production
USE_GUNICORN = env.bool('USE_GUNICORN', default=False)

# Whitenoise for static files
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Authentication settings
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True

# Storage settings
DEFAULT_FILE_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

# Autoreload for development
if DEBUG:
    ALLOWED_HOSTS.append('0.0.0.0')
    # Uncomment the line below to enable auto-reloading
    # RUN_SCRIPT = 'python manage.py runserver 0.0.0.0:8000'

# End of settings