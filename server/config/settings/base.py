
import os
import sys
from pathlib import Path
import environ
from datetime import timedelta
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# En
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env") 

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS",
    default=["localhost", "127.0.0.1"]
)


DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

LOCAL_APPS =[
    "apps.accounts",  # C2
    "apps.submissions",  # C3
    "apps.inputs",  # C4
    "apps.classification",  # C5
    "apps.evidence",  # C6
    "apps.scoring",  # C7
    "apps.results",  # C8
    "apps.adminpanel",  # C9
    "apps.common",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
]

INSTALLED_APPS = DJANGO_APPS + LOCAL_APPS + THIRD_PARTY_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database: PostgreSQL with the pgvector extension (enabled by a migration later)
DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    
    {"NAME": "apps.accounts.validators.LetterAndNumberValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

if 'docker' in sys.argv:
    INTERNAL_IPS = [
        '127.0.0.1',       # Localhost
        'host.docker.internal',  # Docker's internal network address (works on Mac/Windows)
    ]
else:
    INTERNAL_IPS = [
        '127.0.0.1',
    ]

LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication"
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated"
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
            "apps.sessions_tokens.authentication.JWTSessionAuthentication",
    ],        
    "DEFAULT_AUTHENTICATION_CLASSES": [
            "rest_framework_simplejwt.authentication.JWTAuthentication"
    ],  
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.ActiveJWTAuthentication"
    ],      
    "DEFAULT_RENDERER_CLASSES": [
            "rest_framework.renderers.JSONRenderer",
            "rest_framework.renderers.BrowsableAPIRenderer"
                                     
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "register": "10/hour",
        "resend_verification": "3/hour",
        "login": "10/minute",
        "token": "30/minute",
        "password_reset_ip": "10/hour",
        "password_reset_account": "3/hour",
        "password_change": "5/hour",
        "admin_invite": "20/hour",
    },
    
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    
    "NUM_PROXIES": env.int("NUM_PROXIES", default=None),
}

# Rate limits are counted in Redis, so they hold across several worker processes
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_URL", default="redis://localhost:6379/0"),
    }
}

# Lifetimes of the one-time tokens
VERIFICATION_TOKEN_LIFETIME = timedelta(hours=24)
PASSWORD_RESET_TOKEN_LIFETIME = timedelta(hours=1)
ADMIN_INVITE_TOKEN_LIFETIME = timedelta(hours=72)
TOKEN_RETENTION = timedelta(days=7)

# Session length (idle time) per role
REFRESH_TOKEN_LIFETIME_BY_ROLE = {
    "user": timedelta(minutes=30),
    "admin": timedelta(minutes=15),
    "super_admin": timedelta(minutes=15),
}

# Sign-in lock rule
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_DURATION = timedelta(minutes=15)
SIGN_IN_LOG_RETENTION = timedelta(days=365)

# The refresh token travels in an HttpOnly cookie that scripts cannot read
REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/auth/"

# Client (Vercel) and API (Render) are on different domains
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# Celery
CELERY_BROKER_URL = env("REDIS_URL", default="")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="")
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_TIME_LIMIT = 190  

CELERY_BEAT_SCHEDULE = {
    "purge-old-sign-in-logs": {
        "task": "apps.accounts.tasks.purge_old_sign_in_logs",
        "schedule": crontab(hour=3, minute=10),
    }
}

# Model service (runs separately, on Contabo)
MODEL_SERVICE_URL = env("MODEL_SERVICE_URL", default="")
MODEL_SERVICE_KEY = env("MODEL_SERVICE_KEY", default="")

# Spectacular configuration
SPECTACULAR_SETTINGS = {
    "TITLE": "Auth Service API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Tokens and cookies
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ALGORITHM": "HS256",
    "SIGNING_KEY": env("SIGNING_KEY"),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# Email configuration
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": env('EMAIL_HOST', default='localhost'),
            "port": env.int('EMAIL_PORT', default=587),
            "username": env('EMAIL_HOST_USER', default=''),
            "password": env('EMAIL_HOST_PASSWORD', default=''),
            "use_tls": env.bool('EMAIL_USE_TLS', default=False),
            "use_ssl": env.bool('EMAIL_USE_SSL', default=False),
        },
    },
    "console": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}

EMAIL_DEFAULT_FROM_EMAIL = env('EMAIL_DEFAULT_FROM_EMAIL', default="Auth Service <no-reply@localhost>")

# Social login configuration
GOOGLE_OAUTH_CLIENT_ID = env("GOOGLE_OAUTH_CLIENT_ID", default="")
GOOGLE_OAUTH_CLIENT_SECRET = env("GOOGLE_OAUTH_CLIENT_SECRET", default="")
GOOGLE_NONCE_COOKIE_NAME = "google_nonce"
GOOGLE_NONCE_COOKIE_PATH = "/api/auth/google/"
GOOGLE_NONCE_LIFETIME = 300  # seconds




# Logging configuration
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}