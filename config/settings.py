"""
Impostazioni del progetto Fauna Selvatica.

Principio: tutto ciò che è segreto o cambia tra il tuo PC e la produzione
si legge da variabili d'ambiente (file .env). I valori di default sono quelli
SICURI: se ti dimentichi qualcosa, l'app parte bloccata, non aperta.
"""
import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(nome, default=False):
    return os.environ.get(nome, str(default)).strip().lower() in {"1", "true", "yes", "si", "sì"}


def env_list(nome, default=""):
    return [v.strip() for v in os.environ.get(nome, default).split(",") if v.strip()]


# --- Segreti e modalità ------------------------------------------------------
DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY or SECRET_KEY.startswith("cambiami"):
    if DEBUG:
        # Solo in sviluppo: chiave temporanea (le sessioni scadono a ogni riavvio).
        SECRET_KEY = "solo-sviluppo-" + "x" * 50
    else:
        raise ImproperlyConfigured("Imposta DJANGO_SECRET_KEY nel file .env (vedi .env.example).")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

ADMIN_URL = os.environ.get("DJANGO_ADMIN_URL", "amministrazione-riservata/")
if not ADMIN_URL.endswith("/"):
    ADMIN_URL += "/"

# --- Applicazioni ------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "axes",
    "core",
    "gestione",
    "pubblico",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.IntestazioniSicurezzaMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",  # deve restare ultimo
]
if DEBUG:
    # In sviluppo i file statici li serve runserver.
    MIDDLEWARE.remove("whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

# --- Database ----------------------------------------------------------------
# Con Docker Compose: PostgreSQL nel container "db" (DB_HOST viene impostato
# da docker-compose.yml). Senza Docker (sviluppo sul PC): SQLite, un semplice file.
DB_HOST = os.environ.get("DB_HOST", "")


def password_database():
    """Con Docker la password è un secret montato come file; altrimenti una variabile."""
    percorso = os.environ.get("POSTGRES_PASSWORD_FILE", "")
    if percorso:
        with open(percorso, encoding="utf-8") as f:
            return f.read().strip()
    return os.environ.get("POSTGRES_PASSWORD", "")


if DB_HOST:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "HOST": DB_HOST,
            "PORT": os.environ.get("DB_PORT", "5432"),
            "NAME": os.environ.get("POSTGRES_DB", "fauna"),
            "USER": os.environ.get("POSTGRES_USER", "fauna"),
            "PASSWORD": password_database(),
            "CONN_MAX_AGE": 60,            # riusa le connessioni per 60 s
            "CONN_HEALTH_CHECKS": True,    # e verifica che siano ancora vive
            "OPTIONS": {"connect_timeout": 5},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Cache nel database: condivisa tra tutti i processi del server.
# Serve a ricordare le risposte di Nominatim e a rispettare il limite di 1 richiesta/secondo.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache_app",
    }
}

# --- API di terze parti: Nominatim (OpenStreetMap) ---------------------------
# Regole d'uso: https://operations.osmfoundation.org/policies/nominatim/
# Obbligatorio identificare l'applicazione con uno User-Agent specifico.
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
NOMINATIM_USER_AGENT = os.environ.get(
    "NOMINATIM_USER_AGENT", "RecuperoFaunaSelvatica/1.0")
NOMINATIM_ATTIVO = env_bool("NOMINATIM_ATTIVO", True)

# --- Autenticazione ----------------------------------------------------------
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # controlla i blocchi prima del login
    "django.contrib.auth.backends.ModelBackend",
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "gestione:login"
LOGIN_REDIRECT_URL = "gestione:dashboard"
LOGOUT_REDIRECT_URL = "pubblico:home"

# Anti brute-force: 5 tentativi falliti per coppia utente+IP -> blocco di 30 minuti.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=30)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "registration/bloccato.html"

# --- Sessioni e cookie -------------------------------------------------------
SESSION_COOKIE_AGE = 60 * 60 * 8          # 8 ore: un turno di lavoro
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

# --- Intestazioni di sicurezza -----------------------------------------------
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

# Attiva solo quando servi l'app in HTTPS (DJANGO_HTTPS=True nel .env).
if env_bool("DJANGO_HTTPS", False):
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False  # attivalo solo quando sei sicuro del dominio
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if h not in {"127.0.0.1", "localhost"}]

# Limiti sugli input: niente richieste giganti.
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024       # 1 MB
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200

# --- Lingua e fuso orario ----------------------------------------------------
LANGUAGE_CODE = "it"
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True

# --- File statici ------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# --- Log ---------------------------------------------------------------------
# Gli eventi di sicurezza (login falliti, richieste sospette) finiscono in sicurezza.log
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"semplice": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "semplice"},
        "file_sicurezza": {
            "class": "logging.FileHandler",
            "filename": os.environ.get("LOG_FILE", str(BASE_DIR / "sicurezza.log")),
            "formatter": "semplice",
            "encoding": "utf-8",
            "delay": True,  # il file si crea solo al primo evento da registrare
        },
    },
    "loggers": {
        "django.security": {"handlers": ["console", "file_sicurezza"], "level": "WARNING"},
        "axes": {"handlers": ["console", "file_sicurezza"], "level": "WARNING"},
        "core.audit": {"handlers": ["console", "file_sicurezza"], "level": "INFO"},
        "core.geocoding": {"handlers": ["console"], "level": "WARNING"},
    },
}
