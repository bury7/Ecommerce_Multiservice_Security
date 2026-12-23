"""Production settings with test values, so tests see the real security configuration."""

import os

os.environ.update(
    SECRET_KEY="test-only-key-that-is-long-enough-to-pass-the-deploy-check-0123456789",
    DEBUG="0",
    DEMO_CUSTOMER_PASSWORD="customer-pass-9!",
    DEMO_ADMIN_PASSWORD="admin-pass-9!",
)

from config.settings import *  # noqa: F403
from config.settings import DATABASES

STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
WHITENOISE_AUTOREFRESH = True
PASSWORD_HASHERS = ["tests.hashers.FastHasher"]

SITE_URL = "https://testserver"
ALLOWED_HOSTS = ["testserver"]
CSRF_TRUSTED_ORIGINS = [SITE_URL]
DATABASES["default"]["NAME"] = ":memory:"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
