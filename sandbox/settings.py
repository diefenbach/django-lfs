"""Settings of the sandbox: LFS with its default theme and demo data, SQLite and media in sandbox/, for development only.

Add-ons: the environment variable SANDBOX_APPS adds apps to INSTALLED_APPS, comma-separated, e.g.
``SANDBOX_APPS=lfs_carousel uv run --with-editable . --with-editable ../lfs-carousel bin/run``.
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

# For local development only: debug pages, a public key, and the server listens on this computer only.
DEBUG = True
SECRET_KEY = "django-lfs-sandbox-dev-only-never-use-in-production"  # noqa: S105
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
DEFAULT_AUTO_FIELD = LFS_DEFAULT_AUTO_FIELD

SANDBOX_APPS = [app.strip() for app in os.environ.get("SANDBOX_APPS", "").split(",") if app.strip()]
INSTALLED_APPS = [*LFS_APPS, *SANDBOX_APPS]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "sandbox.urls"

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

# Mails (order confirmations, ...) are printed to the console instead of sent.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

CRISPY_ALLOWED_TEMPLATE_PACKS = LFS_CRISPY_ALLOWED_TEMPLATE_PACKS
CRISPY_TEMPLATE_PACK = LFS_CRISPY_TEMPLATE_PACK

# django-reviews reads these without defaults; the theme's review pages need them.
REVIEWS_SHOW_PREVIEW = False
REVIEWS_IS_NAME_REQUIRED = False
REVIEWS_IS_EMAIL_REQUIRED = False
REVIEWS_IS_MODERATED = False
REVIEWS_MODELS = LFS_REVIEWS_MODELS
REVIEWS_IS_REVIEWABLE = LFS_REVIEWS_IS_REVIEWABLE
