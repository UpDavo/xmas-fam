from pathlib import Path

from decouple import Csv, config
from django.contrib.messages import constants as niveles
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config("SECRET_KEY")
DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost", cast=Csv())
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="", cast=Csv())

# Railway publica aqui el dominio del servicio.
DOMINIO = config("RAILWAY_PUBLIC_DOMAIN", default="")
if DOMINIO:
    # Su chequeo de salud llega con ese otro host.
    ALLOWED_HOSTS += [DOMINIO, "healthcheck.railway.app"]
    CSRF_TRUSTED_ORIGINS += [f"https://{DOMINIO}"]
BASE_URL = config(
    "BASE_URL",
    default=f"https://{DOMINIO}" if DOMINIO else "http://localhost:8000",
).rstrip("/")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "web",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "web.middleware.PaginaMetodoNoPermitido",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
                "web.recuerdo.contexto",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("DB_NAME", default="xmas"),
        "USER": config("DB_USER"),
        "PASSWORD": config("DB_PASSWORD"),
        "HOST": config("DB_HOST", default="localhost"),
        "PORT": config("DB_PORT", default="5432"),
        "CONN_MAX_AGE": 60,
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "es"
TIME_ZONE = "America/Guayaquil"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
if not DEBUG:
    # Nombres con huella y comprimidos: necesita collectstatic al arrancar.
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND":
                "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

# "Mis eventos" vive en la sesion: dura toda la temporada.
SESSION_COOKIE_AGE = 60 * 60 * 24 * 180

MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
MESSAGE_TAGS = {niveles.ERROR: "error", niveles.SUCCESS: "exito",
                niveles.WARNING: "ojo"}

# Los enlaces privados viajan en la URL: no deben salir en el Referer.
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# ---------------------------------------------------------------- Envios
ENVIOS_REALES = config("ENVIOS_REALES", default=False, cast=bool)
# Se pide antes de crear un evento. Sin ella, cualquiera que encuentre la
# pagina podria mandar mensajes desde nuestro WhatsApp.
CLAVE_CREAR = config("CLAVE_CREAR", default="").strip()
if ENVIOS_REALES and not DEBUG and not CLAVE_CREAR:
    raise ImproperlyConfigured("Con ENVIOS_REALES=True falta CLAVE_CREAR")
CODIGO_PAIS = config("CODIGO_PAIS", default="593")

WASENDER_URL = config("WASENDER_URL", default="")
WASENDER_KEY = config("WASENDER_KEY", default="")
# Espera entre mensajes para no golpear el limite de WaSender.
WHATSAPP_ESPERA_SEGUNDOS = 6
# Invitaciones y mensajes a todos: pausa al azar entre estos segundos. Un ritmo
# fijo y rapido parece automatico y WhatsApp puede sancionar el numero.
WHATSAPP_ESPERA_MASIVA = (20, 60)

EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if ENVIOS_REALES
    else "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = config("EMAIL_HOST", default="")
EMAIL_PORT = config("EMAIL_PORT", default=465, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_SSL = config("EMAIL_USE_SSL", default=True, cast=bool)
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="arbol@localhost")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "loggers": {
        "core": {"handlers": ["consola"], "level": "INFO"},
        # Sin esto los errores 500 no dejan rastro fuera de DEBUG.
        "django.request": {
            "handlers": ["consola"], "level": "ERROR", "propagate": False},
    },
}
