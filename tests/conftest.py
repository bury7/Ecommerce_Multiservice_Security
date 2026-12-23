import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


@pytest.fixture
def seeded(db):
    call_command("seed")


@pytest.fixture
def client():
    return Client(headers={"x-forwarded-proto": "https"})


@pytest.fixture
def customer(seeded, client):
    return _logged_in(client, "customer")


@pytest.fixture
def shopadmin(seeded, client):
    return _logged_in(client, "shopadmin")


def _logged_in(client, username):
    user = User.objects.get(username=username)
    client.force_login(user, "django.contrib.auth.backends.ModelBackend")
    return client
