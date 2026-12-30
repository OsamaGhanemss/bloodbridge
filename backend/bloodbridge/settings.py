"""Django settings for BloodBridge (PMP 5 & PMP 12).

Note: django.contrib.auth and django.contrib.admin are intentionally NOT installed
so there is no password column anywhere in the database (FR-01, NFR-03).
"""

import base64
import hashlib
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.db.backends.signals import connection_created
from django.dispatch import receiver

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


DEBUG = _env_bool("DJANGO_DEBUG", default=True)
TESTING = "pytest" in os.environ.get("_", "") or _env_bool("DJANGO_TESTING", default=False)

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or TESTING:
        SECRET_KEY = "dev-only-insecure-secret-key-change-in-production-bloodbridge"
    else:
        raise ImproperlyConfigured("SECRET_KEY environment variable must be set in production.")

# Field-level encryption key (Fernet, URL-safe base64 32 bytes)
FIELD_ENCRYPTION_KEY = os.environ.get("FIELD_ENCRYPTION_KEY", "")
if not FIELD_ENCRYPTION_KEY:
    if DEBUG or TESTING:
        digest = hashlib.sha256(b"bloodbridge-dev-only-field-encryption-key").digest()
        FIELD_ENCRYPTION_KEY = base64.urlsafe_b64encode(digest).decode("ascii")
    else:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY environment variable must be set in production."
        )

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,api,nginx,testserver").split(",")
    if h.strip()
]

# Authentication mode: "mock" (local/dev/tests) or "oidc" (Keycloak JWKS validation)
AUTH_MODE = os.environ.get("AUTH_MODE", "mock").strip().lower()
if AUTH_MODE not in {"mock", "oidc"}:
    raise ImproperlyConfigured("AUTH_MODE must be 'mock' or 'oidc'.")
if AUTH_MODE == "mock" and not DEBUG and not _env_bool("ALLOW_MOCK_AUTH"):
    raise ImproperlyConfigured(
        "AUTH_MODE=mock lets anyone pick a role. Set ALLOW_MOCK_AUTH=1 to confirm that this is "
        "a demo with invented data, or use AUTH_MODE=oidc."
    )
OIDC_ISSUER = os.environ.get("OIDC_ISSUER", "http://keycloak:8080/realms/bloodbridge")
OIDC_JWKS_URL = os.environ.get(
    "OIDC_JWKS_URL",
    f"{OIDC_ISSUER.rstrip('/')}/protocol/openid-connect/certs",
)
OIDC_AUDIENCE = os.environ.get("OIDC_AUDIENCE", "bloodbridge-web")
OIDC_TOKEN_TTL_SECONDS = int(os.environ.get("OIDC_TOKEN_TTL_SECONDS", "3600"))

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "corsheaders",
    "rest_framework",
    "apps.core",
    "apps.accounts",
    "apps.audit",
    "apps.notifications",
    "apps.donors",
    "apps.donations",
    "apps.screening",
    "apps.requests",
    "apps.allocation",
    "apps.jobs",
    "apps.dashboard",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

# Single-container demo only (Dockerfile.render): Django also serves the built web app and sends
# the headers that nginx adds in ops/docker-compose.yml.
FRONTEND_DIST = os.environ.get("FRONTEND_DIST", "")
if FRONTEND_DIST:
    MIDDLEWARE.insert(2, "whitenoise.middleware.WhiteNoiseMiddleware")
    WHITENOISE_ROOT = FRONTEND_DIST
    WHITENOISE_INDEX_FILE = True

    def WHITENOISE_ADD_HEADERS_FUNCTION(headers, path, url):
        headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; "
            "form-action 'self'; frame-ancestors 'none'"
        )
        headers["X-Frame-Options"] = "DENY"

    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = _env_bool("SSL_REDIRECT", default=True)
    SECURE_REDIRECT_EXEMPT = [r"^api/health$"]
    SECURE_HSTS_SECONDS = 31536000

ROOT_URLCONF = "bloodbridge.urls"
WSGI_APPLICATION = "bloodbridge.wsgi.application"

TEMPLATES: list[dict] = []

# Database: PostgreSQL when DB_ENGINE=postgres or POSTGRES_DB is set; SQLite fallback locally.
DB_ENGINE = os.environ.get("DB_ENGINE", "").strip().lower()
POSTGRES_DB = os.environ.get("POSTGRES_DB", "")

if DB_ENGINE == "postgres" or POSTGRES_DB:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": POSTGRES_DB or "bloodbridge",
            "USER": os.environ.get("POSTGRES_USER", "bloodbridge"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "bloodbridge"),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
            "OPTIONS": {
                "timeout": 30,
            },
        }
    }


@receiver(connection_created)
def _configure_sqlite_wal(sender, connection, **kwargs) -> None:
    """Enable WAL mode and foreign keys on SQLite for reliable concurrent tests."""
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=30000;")


LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

REST_FRAMEWORK = {
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.BloodBridgeAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "apps.accounts.permissions.IsAuthenticatedUser",
    ],
    "EXCEPTION_HANDLER": "apps.core.exceptions.custom_exception_handler",
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
}

# Security headers (PMP 12.3)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "loggers": {
        "bloodbridge": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
