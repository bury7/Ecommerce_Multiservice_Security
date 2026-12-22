"""Production settings with test values, so tests see the real security configuration."""

import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

# A throwaway key: the tests never talk to the real NovaPay.
_key = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
)
os.environ.update(
    NOVAPAY_PRIVATE_KEY=_key.decode().replace("\n", "\\n"),
    SECRET_KEY="test-only-key-that-is-long-enough-to-pass-the-deploy-check-0123456789",
    DEBUG="0",
    SITE_URL="https://testserver",
    DATABASE_PATH=":memory:",
    DEMO_CUSTOMER_PASSWORD="customer-pass-9!",
    DEMO_ADMIN_PASSWORD="admin-pass-9!",
)

from config.settings import *  # noqa: E402, F403

STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
WHITENOISE_AUTOREFRESH = True
PASSWORD_HASHERS = ["tests.hashers.FastHasher"]
