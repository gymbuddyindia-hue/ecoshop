"""
Django settings for the EcoShop backend.

Configuration is environment-driven (12-factor). Local development defaults to
SQLite; production points DATABASE_URL at managed PostgreSQL. See .env.example.
"""

from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv
import os

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env from the backend root if present (no-op in production where real
# environment variables are set by the host).
load_dotenv(BASE_DIR / ".env")


def env_bool(key: str, default: bool = False) -> bool:
    return os.getenv(key, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(key: str, default: str = "") -> list[str]:
    raw = os.getenv(key, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# --- Core security ---------------------------------------------------------

SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "django-insecure-dev-only-change-me-in-production",
)

DEBUG = env_bool("DJANGO_DEBUG", True)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Some PaaS hosts (e.g. Render) inject the app's public hostname at runtime.
# Trust it automatically so a first deploy works without hand-setting the host.
_PAAS_HOST = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if _PAAS_HOST and _PAAS_HOST not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_PAAS_HOST)


# --- Applications ----------------------------------------------------------

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    # Refresh-token rotation + blacklist: a stolen refresh token becomes
    # single-use, and rotated-out tokens are revoked immediately.
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
]

LOCAL_APPS = [
    "apps.accounts",
    "apps.approvals",
    "apps.catalogue",
    "apps.filestore",
    "apps.listings",
    "apps.orders",
    "apps.ledger",
    "apps.notifications",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serves the admin/DRF static files directly from the app server
    # in production (no separate web server needed). Must sit right after
    # SecurityMiddleware.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    # Content-Security-Policy response header (production only).
    "config.middleware.ContentSecurityPolicyMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

# --- Dashboard (same-origin SPA) --------------------------------------------
# When the React dashboard has been built (`npm run build` in dashboard/),
# Django serves it: index.html at / (and for client-side routes), the hashed
# Vite bundle from /static/ (the build uses base '/static/'). One host, one
# domain, no CORS. Without a build (typical dev), / redirects to /admin/ as
# before and the dashboard runs on the Vite dev server.
DASHBOARD_DIST = BASE_DIR.parent / "dashboard" / "dist"
SERVE_DASHBOARD = (DASHBOARD_DIST / "index.html").exists()

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # backend/templates holds standalone pages (e.g. the privacy policy).
        # The dashboard build dir is added so its index.html is served at /.
        "DIRS": [BASE_DIR / "templates"] + ([DASHBOARD_DIST] if SERVE_DASHBOARD else []),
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


# --- Database --------------------------------------------------------------
# SQLite locally; set DATABASE_URL (e.g. postgres://...) in production.

# A blank DATABASE_URL (present but empty in .env) must fall back to SQLite, so we
# resolve the URL ourselves rather than relying on env presence alone.
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}"

DATABASES = {
    "default": dj_database_url.parse(DATABASE_URL, conn_max_age=600),
}


# --- Cache -------------------------------------------------------------------
# Login throttle and account-lockout counters live in the cache, so it MUST be
# shared across gunicorn workers — otherwise each worker keeps its own counts,
# throttle limits multiply and lockouts don't stick (production runs >1 worker).
# Priority: Redis if configured; else a database-backed cache in production
# (shared across workers, no extra service); else in-memory for dev and tests.

CACHE_TABLE = "ecoshop_cache"
REDIS_URL = os.getenv("REDIS_URL", "")

if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
elif not DEBUG:
    # DatabaseCache is shared across all workers on one Postgres instance. The
    # table is created idempotently on deploy (createcachetable in build.sh).
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": CACHE_TABLE,
        }
    }


# --- Authentication --------------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

# Deliberately light-touch for rural ease of use (§ login UX): mobile number is
# the user id, password may be a simple 6+ char string — including an all-numeric
# PIN like a familiar UPI/ATM PIN. We intentionally do NOT block numeric or
# "common" passwords here, to avoid stressing first-time users. Reset is
# department-assisted from the dashboard (no OTP/email dependency).
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 6},
    },
]


# --- DRF + JWT -------------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        # Session auth lets you log in and click through the browsable API in dev.
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
    # Bound every list response ({count, next, previous, results}) so growing
    # tables (orders, ledger) can't be pulled in one unbounded query.
    "DEFAULT_PAGINATION_CLASS": "config.pagination.DefaultPagination",
    "PAGE_SIZE": 100,
    # Only views that set a throttle_scope are limited (ScopedRateThrottle is a
    # no-op elsewhere). The login endpoint uses the "login" scope below to blunt
    # brute-force against phone + PIN. For multi-worker deploys, point Django's
    # default cache at Redis so the counter is shared across processes.
    # Scoped limits cover the endpoints worth naming (login, signup). The two
    # blanket limits below cover everything else, because "no scope" used to
    # mean "no limit at all": anyone could hammer the catalogue or the orders
    # list as fast as the free Render instance would answer. The ceilings are
    # deliberately high enough that no real shopper will meet one, and low
    # enough that a script cannot sit on the API all night.
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.ScopedRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "login": os.getenv("DJANGO_LOGIN_THROTTLE", "10/min"),
        "signup": os.getenv("DJANGO_SIGNUP_THROTTLE", "5/hour"),
        "anon": os.getenv("DJANGO_ANON_THROTTLE", "60/min"),
        "user": os.getenv("DJANGO_USER_THROTTLE", "300/min"),
    },
    # How many trusted reverse proxies sit in front (prod: usually 1). Without
    # this, DRF trusts the whole X-Forwarded-For header and an attacker can
    # rotate spoofed IPs to dodge throttling. 0 = ignore XFF entirely.
    "NUM_PROXIES": int(os.getenv("DJANGO_NUM_PROXIES", "0")),
}

# --- JWT ---------------------------------------------------------------------
# Access tokens stay short-lived (5 min default). Refresh tokens rotate on every
# use and the old one is blacklisted, so a stolen refresh token is single-use at
# worst and can be revoked instantly by deactivating the user.
SIMPLE_JWT = {
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    # How long a phone stays signed in between uses. The library's default is
    # one day, which would sign out every farmer who did not open the app
    # yesterday and every customer who shops once a week. The app tells people
    # "you stay signed in", and there is no email or OTP to get back in with:
    # a forgotten password is a trip to the office. So the session is long.
    #
    # What makes that safe is not the clock: rotation retires the token on every
    # use, a password change or reset signs every device out, and deactivating
    # an account does the same. Shorten it here if the department ever hands
    # phones around.
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.getenv("DJANGO_REFRESH_TOKEN_DAYS", "30"))
    ),
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.getenv("DJANGO_ACCESS_TOKEN_MINUTES", "15"))
    ),
}

# In development, also expose DRF's clickable browsable API for manual testing.
if DEBUG:
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = (
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    )


# --- CORS (dashboard / app clients) ---------------------------------------

CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:3000"
)


# --- Internationalization (Malayalam first, English layer in Phase 8) ------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True


# --- Static & media --------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# The dashboard build ships its assets through Django's static pipeline
# (collectstatic in prod; served directly from the dist dir in DEBUG).
STATICFILES_DIRS = [DASHBOARD_DIST] if SERVE_DASHBOARD else []

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Where uploaded media (listing photos) live, in priority order:
#   1. STORAGE_BUCKET set        -> S3-compatible object storage (S3/R2/...).
#   2. USE_DB_FILE_STORAGE=True   -> stored as rows in the database. Survives
#      redeploys/restarts with no external service or card — good for small
#      scale (a panchayat marketplace) on hosts with ephemeral disks.
#   3. otherwise                 -> local filesystem (fine for local dev only;
#      lost on redeploy in production).
STORAGE_BUCKET = os.getenv("STORAGE_BUCKET", "")
USE_DB_FILE_STORAGE = env_bool("USE_DB_FILE_STORAGE", False)

if STORAGE_BUCKET:
    _media_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": STORAGE_BUCKET,
            "access_key": os.getenv("STORAGE_ACCESS_KEY", ""),
            "secret_key": os.getenv("STORAGE_SECRET_KEY", ""),
            # Endpoint is required for non-AWS providers (R2/Supabase); leave
            # unset for real AWS S3.
            "endpoint_url": os.getenv("STORAGE_ENDPOINT") or None,
            "region_name": os.getenv("STORAGE_REGION") or None,
            # Bucket stays private; photo URLs are signed and expire. Flip
            # STORAGE_QUERYSTRING_AUTH=False + default_acl for a public bucket.
            "querystring_auth": env_bool("STORAGE_QUERYSTRING_AUTH", True),
            "file_overwrite": False,
        },
    }
elif USE_DB_FILE_STORAGE:
    _media_storage = {"BACKEND": "apps.filestore.storage.DatabaseStorage"}
else:
    _media_storage = {"BACKEND": "django.core.files.storage.FileSystemStorage"}

# WhiteNoise's compressed + hashed static storage in production (run
# `collectstatic` on deploy). Plain storage in dev so nothing needs building.
STORAGES = {
    "default": _media_storage,
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        ),
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --- Production hardening ---------------------------------------------------
# Applied only outside DEBUG so local dev over http keeps working. The host
# terminates TLS and forwards X-Forwarded-Proto, which is why we trust it here.
if not DEBUG:
    if SECRET_KEY.startswith("django-insecure"):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set to a strong, unique value in production."
        )

    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    # Trusted origins for CSRF on the dashboard (scheme + host), e.g.
    # https://dashboard.example.org — comma-separated in the env.
    CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
    if _PAAS_HOST:
        CSRF_TRUSTED_ORIGINS.append(f"https://{_PAAS_HOST}")


# --- Domain settings -------------------------------------------------------
# Commission defaults (overridable per-version in the database). See §7.
DEFAULT_DEPARTMENT_PCT = 10
DEFAULT_FARMER_PCT = 90

# Prepaid (Razorpay) rollout switch. Off at launch — the checkout API rejects
# prepaid orders while this is False. Flip via env once Razorpay is live; the
# COD modes (cash / UPI at delivery) are unaffected.
PREPAID_ENABLED = env_bool("PREPAID_ENABLED", False)


# --- Play Store app (Trusted Web Activity) ---
# The Android app on the Play Store is this same site wrapped in a thin native
# shell. Android only hides the browser toolbar if the site vouches for the app,
# which it does through /.well-known/assetlinks.json. Both values come from the
# Play Console after the first upload (App integrity > App signing), and live in
# the environment so a new signing certificate never needs a code change.
TWA_PACKAGE_NAME = os.getenv("TWA_PACKAGE_NAME", "")
# Comma-separated. Usually two: the upload certificate and the one Play re-signs
# with. Colon-separated uppercase hex, exactly as the Play Console prints them.
TWA_SHA256_FINGERPRINTS = [
    fingerprint.strip()
    for fingerprint in os.getenv("TWA_SHA256_FINGERPRINTS", "").split(",")
    if fingerprint.strip()
]

# Largest accepted listing photo (bytes). Guards disk / object-storage costs
# against oversized uploads; phone camera JPEGs sit comfortably under this.
MAX_LISTING_PHOTO_BYTES = int(os.getenv("MAX_LISTING_PHOTO_BYTES", str(5 * 1024 * 1024)))
