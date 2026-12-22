"""Production settings with test values, so tests see the real security configuration."""

import os

os.environ.update(
    SECRET_KEY="test-only-key-that-is-long-enough-to-pass-the-deploy-check-0123456789",
    DEBUG="0",
    SITE_URL="https://testserver",
    DATABASE_PATH=":memory:",
    STRIPE_SECRET_KEY="sk_test_unit",
    DEMO_CUSTOMER_PASSWORD="customer-pass-9!",
    DEMO_ADMIN_PASSWORD="admin-pass-9!",
)

from config.settings import *  # noqa: F403

STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
WHITENOISE_AUTOREFRESH = True
PASSWORD_HASHERS = ["tests.hashers.FastHasher"]
