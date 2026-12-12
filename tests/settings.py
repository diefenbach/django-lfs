"""Settings for django-lfs's tests: LFS with the default theme and no optional add-ons, SQLite in memory.

With PGHOST set (and PGPORT, PGUSER, PGPASSWORD as needed) they use PostgreSQL instead, which tests that need row
locks require (they skip themselves on SQLite). psycopg is not a dependency of django-lfs; add it for the run, e.g.
``PGHOST=127.0.0.1 PGPASSWORD=postgres uv run --with "psycopg[binary]>=3.2,<4" pytest src/lfs/order_numbers``.

Tests that need an optional add-on (lfs_paypal, lfs_bulk_prices, ...) skip themselves when it is not installed.
"""

import os
from pathlib import Path

from lfs.settings import (
    LFS_APPS,
    LFS_AUTHENTICATION_BACKENDS,
    LFS_CONTEXT_PROCESSORS,
    LFS_CRISPY_ALLOWED_TEMPLATE_PACKS,
    LFS_CRISPY_TEMPLATE_PACK,
    LFS_DEFAULT_AUTO_FIELD,
    LFS_REVIEWS_IS_REVIEWABLE,
    LFS_REVIEWS_MODELS,
    LFS_STATICFILES_FINDERS,
)

BASE_DIR = Path(__file__).resolve().parent

DEBUG = False
SECRET_KEY = "django-lfs-tests-only"
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]

if os.environ.get("PGHOST"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("PGDATABASE", "django_lfs"),
            "HOST": os.environ["PGHOST"],
            "PORT": os.environ.get("PGPORT", "5432"),
            "USER": os.environ.get("PGUSER", "postgres"),
            "PASSWORD": os.environ.get("PGPASSWORD", ""),
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
DEFAULT_AUTO_FIELD = LFS_DEFAULT_AUTO_FIELD

INSTALLED_APPS = [*LFS_APPS]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "tests.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": LFS_CONTEXT_PROCESSORS,
        },
    },
]

AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/manage/"

LANGUAGE_CODE = "en"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True
SITE_ID = 1

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "static"
STATICFILES_FINDERS = LFS_STATICFILES_FINDERS
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

CRISPY_ALLOWED_TEMPLATE_PACKS = LFS_CRISPY_ALLOWED_TEMPLATE_PACKS
CRISPY_TEMPLATE_PACK = LFS_CRISPY_TEMPLATE_PACK

# django-reviews reads these without defaults; the theme's review pages need them.
REVIEWS_SHOW_PREVIEW = False
REVIEWS_IS_NAME_REQUIRED = False
REVIEWS_IS_EMAIL_REQUIRED = False
REVIEWS_IS_MODERATED = False
REVIEWS_MODELS = LFS_REVIEWS_MODELS
REVIEWS_IS_REVIEWABLE = LFS_REVIEWS_IS_REVIEWABLE
