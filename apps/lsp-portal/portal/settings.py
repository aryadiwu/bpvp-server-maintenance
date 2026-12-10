"""Portal Sertifikasi LSP P2 BPVP Belitung — pengaturan (rahasia dari variabel lingkungan)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-ganti-di-produksi")
DEBUG = env("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if h not in ("localhost", "127.0.0.1")]

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles", "django.contrib.sites",
    "allauth", "allauth.account", "allauth.socialaccount", "allauth.socialaccount.providers.google", "allauth.mfa",
    "lsp",
]
SITE_ID = 1

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]
ROOT_URLCONF = "portal.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages", "lsp.context.peran"]},
}]
WSGI_APPLICATION = "portal.wsgi.application"

if env("POSTGRES_DB"):
    DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": env("POSTGRES_DB"),
                             "USER": env("POSTGRES_USER"), "PASSWORD": env("POSTGRES_PASSWORD"),
                             "HOST": env("POSTGRES_HOST", "db"), "PORT": "5432"}}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_PASSWORD_VALIDATORS = [{"NAME": f"django.contrib.auth.password_validation.{v}"} for v in (
    "UserAttributeSimilarityValidator", "MinimumLengthValidator", "CommonPasswordValidator", "NumericPasswordValidator")]
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend",
                           "allauth.account.auth_backends.AuthenticationBackend"]

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Berkas unggahan asesi (KTP, foto, sertifikat) PRIVAT: tidak dilayani sebagai media publik, hanya lewat
# view berizin (lsp.views.berkas) yang mencatat setiap akses.
PRIVATE_ROOT = Path(env("PORTAL_PRIVATE_ROOT", BASE_DIR / "media"))
MAX_UPLOAD_MB = 5
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "account_login"
# Halaman pop-up login hanya boleh dibingkai oleh website LSP (dan subdomainnya). Cookie sesi SameSite=Lax tetap
# terkirim karena portal & website satu situs (bpvpbelitung.my.id).
POPUP_FRAME_ANCESTORS = [o for o in env("POPUP_FRAME_ANCESTORS", "https://lsp.bpvpbelitung.my.id").split(",") if o]
LOGIN_REDIRECT_URL = "beranda"
ACCOUNT_LOGOUT_REDIRECT_URL = "account_login"

# allauth: asesi daftar sendiri (email atau Google); asesor/admin dibuat oleh admin.
AUTHENTICATION_BACKENDS = [
    "lsp.auth_backend.NoHPBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

ACCOUNT_LOGIN_METHODS = {"email", "username"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = env("ACCOUNT_EMAIL_VERIFICATION", "none")   # "mandatory" setelah SMTP siap
ACCOUNT_LOGOUT_ON_GET = False
SOCIALACCOUNT_LOGIN_ON_GET = True
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_PROVIDERS = {"google": {
    "SCOPE": ["profile", "email"], "AUTH_PARAMS": {"prompt": "select_account"},
    "APP": {"client_id": env("GOOGLE_CLIENT_ID", ""), "secret": env("GOOGLE_CLIENT_SECRET", ""), "key": ""},
}}
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
MFA_TOTP_ISSUER = "Portal LSP BPVP Belitung"
ACCOUNT_ADAPTER = "lsp.adapters.AkunAdapter"
SOCIALACCOUNT_ADAPTER = "lsp.adapters.SosialAdapter"

EMAIL_BACKEND = ("django.core.mail.backends.smtp.EmailBackend" if env("EMAIL_HOST_PASSWORD")
                 else "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "LSP P2 BPVP Belitung <noreply@lsp.bpvpbelitung.my.id>")

# Notifikasi admin lewat Telegram (Rocky) — opsional.
TELEGRAM_TOKEN = env("PORTAL_TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = env("PORTAL_TELEGRAM_CHAT_ID", "")

# SMS Gateway OTP (Zenziva / Twilio / console dev) — untuk daftar & login No. HP.
SMS_PROVIDER = env("SMS_PROVIDER", "")
WA_GATEWAY_URL = env("WA_GATEWAY_URL", "")
WA_GATEWAY_USER = env("WA_GATEWAY_USER", "")
WA_GATEWAY_PASS = env("WA_GATEWAY_PASS", "")
WA_DEVICE_ID = env("WA_DEVICE_ID", "lsp-otp")
SMS_ZENZIVA_USERKEY = env("SMS_ZENZIVA_USERKEY", "")
SMS_ZENZIVA_PASSKEY = env("SMS_ZENZIVA_PASSKEY", "")
SMS_ZENZIVA_ENDPOINT = env("SMS_ZENZIVA_ENDPOINT", "https://console.zenziva.net/reguler/api/sendsms/")
TWILIO_ACCOUNT_SID = env("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = env("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = env("TWILIO_FROM_NUMBER", "")
OTP_EXPIRY_SECONDS = int(env("OTP_EXPIRY_SECONDS", "300"))
OTP_RESEND_COOLDOWN = int(env("OTP_RESEND_COOLDOWN", "60"))
OTP_MAX_ATTEMPTS = int(env("OTP_MAX_ATTEMPTS", "5"))

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_AGE = 8 * 3600

LOGGING = {"version": 1, "disable_existing_loggers": False, "handlers": {"console": {"class": "logging.StreamHandler"}},
           "root": {"handlers": ["console"], "level": "INFO"}}
