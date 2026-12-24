"""Impostazioni di Masterchef natalizio. Tutto ciò che cambia sul server sta in .env."""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env(BASE_DIR / ".env")

# Database e chiave segreta: è l'unica cartella da salvare nei backup.
DATA_DIR = Path(os.environ.get("MASTERCHEF_DATA", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _secret_key():
    if os.environ.get("MASTERCHEF_SECRET_KEY"):
        return os.environ["MASTERCHEF_SECRET_KEY"]
    path = DATA_DIR / "secret_key"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return path.read_text().strip()
    with os.fdopen(fd, "w") as f:
        key = get_random_secret_key()
        f.write(key)
    return key


SECRET_KEY = _secret_key()
DEBUG = os.environ.get("MASTERCHEF_DEBUG", "0") == "1"
TESTING = "test" in sys.argv

# Dominio pubblico, senza https:// (più domini separati da virgola).
HOSTS = [h.strip() for h in os.environ.get("MASTERCHEF_HOST", "").split(",") if h.strip()]
ALLOWED_HOSTS = ["*"] if DEBUG else ["localhost", "127.0.0.1", *HOSTS]
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in HOSTS]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# PIN unico per entrare, al posto degli account. Sul server è obbligatorio.
MASTERCHEF_PIN = "" if TESTING else os.environ.get("MASTERCHEF_PIN", "").strip()
if not (MASTERCHEF_PIN or DEBUG or TESTING):
    raise ImproperlyConfigured("Manca il PIN: scrivi MASTERCHEF_PIN=... nel file .env")

INSTALLED_APPS = [
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "voti",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "voti.pin.PinMiddleware",
]

ROOT_URLCONF = "masterchef.urls"
WSGI_APPLICATION = "masterchef.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "masterchef.sqlite3",
        # Chi scrive prende subito il lock: due voti insieme non si accavallano.
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 10},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "it"
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        if DEBUG or TESTING
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}

SESSION_COOKIE_AGE = 60 * 60 * 24 * 60
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = bool(HOSTS) and not DEBUG
