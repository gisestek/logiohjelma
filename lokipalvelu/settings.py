"""Yhteyslokipalvelun asetukset. Ympäristömuuttujat: katso .env.example."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(nimi, oletus=False):
    return os.environ.get(nimi, str(oletus)).lower() in ("1", "true", "yes", "kylla")


DEBUG = env_bool("DEBUG", False)
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "kehitys-ei-tuotantoon"
    else:
        raise RuntimeError("SECRET_KEY puuttuu ympäristömuuttujista")

# HTTPS=1: palvelu on HTTPS-välityspalvelimen (NGINX) takana. HTTPS=0 vain sisäverkkotestaukseen
# suoraan osoitteella http://<ip>:8000, jolloin evästeet ja uudelleenohjaukset toimivat ilman TLS:ää.
HTTPS = env_bool("HTTPS", True)
_PROTOKOLLA = "https" if HTTPS else "http"

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
# Kontin oma terveystarkistus käyttää localhostia.
ALLOWED_HOSTS += [h for h in ("localhost", "127.0.0.1") if h not in ALLOWED_HOSTS]
CSRF_TRUSTED_ORIGINS = [
    f"{_PROTOKOLLA}://{h}" for h in ALLOWED_HOSTS if h not in ("localhost", "127.0.0.1")
] + [f"{_PROTOKOLLA}://{h}:8000" for h in ALLOWED_HOSTS if h not in ("localhost", "127.0.0.1")]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    "tili",
    "harjoitukset",
    "loki",
    "tiedotteet",
    "ohjeet",
    "lomakkeet",
    "suunnittelu",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "lokipalvelu.middleware.TurvaOtsakkeet",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "tili.middleware.VaadiKirjautuminen",
    "harjoitukset.valinta.ValittuHarjoitus",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "lokipalvelu.urls"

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
                "harjoitukset.valinta.konteksti",
                "tiedotteet.konteksti.tiedotteet",
            ],
        },
    },
]

WSGI_APPLICATION = "lokipalvelu.wsgi.application"

DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "lokipalvelu.sqlite3",
        "OPTIONS": {
            "transaction_mode": "IMMEDIATE",
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000;",
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fi"
TIME_ZONE = "UTC"  # kaikki ajat UTC:nä, kuten lokeissa on tapana
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        if DEBUG
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
MEDIA_ROOT = DATA_DIR / "media"
MEDIA_URL = "/media/"

# Karttatiedosto (PMTiles). Tarjoillaan sovelluksen kautta vain kirjautuneille.
KARTTA_DIR = Path(os.environ.get("KARTTA_DIR", DATA_DIR / "kartta"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "tili:kirjaudu"
LOGIN_REDIRECT_URL = "loki:etusivu"
LOGOUT_REDIRECT_URL = "tili:kirjaudu"

# Kaksivaiheinen tunnistautuminen pakollinen kaikille, ellei erikseen kytketä pois.
OTP_PAKOLLINEN = env_bool("OTP_PAKOLLINEN", True)
OTP_TOTP_ISSUER = os.environ.get("OTP_ISSUER", "Yhteysloki")

# Kirjautumisyritysten rajoitus
KIRJAUTUMINEN_MAX_YRITYKSET = int(os.environ.get("KIRJAUTUMINEN_MAX_YRITYKSET", "5"))
KIRJAUTUMINEN_LUKITUS_MIN = int(os.environ.get("KIRJAUTUMINEN_LUKITUS_MIN", "15"))

# Yhteyksien automaattisen parituksen aikaikkuna minuutteina
VAHVISTUS_AIKAIKKUNA_MIN = int(os.environ.get("VAHVISTUS_AIKAIKKUNA_MIN", "10"))

SESSION_COOKIE_AGE = 60 * 60 * 12
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG and HTTPS:
    # NGINX hoitaa TLS:n ja välittää X-Forwarded-Proto-otsakkeen.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_REDIRECT_EXEMPT = [r"^terveys/$"]
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))

DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
