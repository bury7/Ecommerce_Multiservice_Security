import os
import subprocess
import sys

import pytest
from axes.models import AccessAttempt
from django.contrib.auth.models import Group, User
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.core.management import call_command

from shop.models import Product
from shop.throttle import LOGINS_PER_ADDRESS

pytestmark = pytest.mark.django_db


def start_app(command="check", **env):
    return subprocess.run(  # noqa: S603
        [sys.executable, "src/manage.py", command],
        env={"PATH": os.environ["PATH"], **env},
        capture_output=True,
        text=True,
    )


def test_customer_cannot_open_admin(customer):
    assert customer.get("/admin/").status_code == 302


def test_shop_admin_manages_products_but_not_users(shopadmin):
    assert shopadmin.get("/admin/shop/product/").status_code == 200
    assert shopadmin.get("/admin/auth/user/").status_code == 403


def test_shop_admin_cannot_edit_orders(shopadmin):
    assert shopadmin.get("/admin/shop/order/").status_code == 200
    assert shopadmin.get("/admin/shop/order/add/").status_code == 403


def test_registration_creates_a_plain_customer(client):
    data = {"username": "olena", "password1": "long-enough-7x", "password2": "long-enough-7x"}
    response = client.post("/accounts/register/", data | {"is_staff": "1", "is_superuser": "1"})
    assert response.status_code == 302
    user = User.objects.get(username="olena")
    assert not user.is_staff and not user.is_superuser
    assert client.get("/").context["user"] == user


def test_registration_rejects_common_password(client):
    data = {"username": "olena", "password1": "12345678", "password2": "12345678"}
    assert client.post("/accounts/register/", data).status_code == 200
    assert not User.objects.filter(username="olena").exists()


@pytest.mark.parametrize("url", ["/accounts/login/", "/admin/login/"])
def test_login_is_blocked_after_five_failures(seeded, client, url):
    for _ in range(5):
        client.post(url, {"username": "shopadmin", "password": "wrong"})
    response = client.post(url, {"username": "shopadmin", "password": "admin-pass-9!"})
    assert response.status_code == 429
    assert "_auth_user_id" not in client.session


def test_forged_address_does_not_reset_the_lockout(seeded, client):
    wrong = {"username": "customer", "password": "wrong"}
    codes = [
        client.post(
            "/accounts/login/", wrong, headers={"x-forwarded-for": f"10.0.0.{n}"}
        ).status_code
        for n in range(5)
    ]
    assert codes == [200, 200, 200, 200, 429]


@pytest.mark.parametrize("url", ["/accounts/login/", "/admin/login/"])
def test_one_address_cannot_try_many_accounts(seeded, client, url):
    for n in range(LOGINS_PER_ADDRESS):
        assert client.post(url, {"username": f"user{n}", "password": "x"}).status_code == 200
    good = {"username": "shopadmin", "password": "admin-pass-9!"}
    assert client.post(url, good).status_code == 429
    assert "_auth_user_id" not in client.session
    assert client.post(url, good, REMOTE_ADDR="203.0.113.9").status_code == 302
    # Being blocked is not a wrong password, so it must not count against the account.
    assert not AccessAttempt.objects.filter(username="shopadmin").exists()


def test_login_does_not_redirect_off_site(seeded, client):
    response = client.post(
        "/accounts/login/?next=https://evil.example/",
        {"username": "customer", "password": "customer-pass-9!", "next": "https://evil.example/"},
    )
    assert response.status_code == 302
    assert response["Location"] == "/"


def test_logout_needs_post(customer):
    assert customer.get("/accounts/logout/").status_code == 405


def test_seed_twice_creates_no_duplicates(seeded):
    before = (Product.objects.count(), User.objects.count(), Group.objects.count())
    call_command("seed")
    assert (Product.objects.count(), User.objects.count(), Group.objects.count()) == before
    assert before[0] > 0 and before[1:] == (2, 1)


def test_seed_keeps_admin_edits(seeded):
    Product.objects.update(price="999.00")
    call_command("seed")
    assert not Product.objects.exclude(price="999.00").exists()


def test_demo_names_are_taken_even_without_a_password(db, monkeypatch, client):
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD")
    call_command("seed")
    assert register(client, "shopadmin") == 200
    assert not User.objects.get(username="shopadmin").has_usable_password()


def test_switching_a_demo_account_off_ends_its_sessions_for_good(shopadmin, monkeypatch):
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD")
    call_command("seed")
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "admin-pass-9!")
    call_command("seed")
    assert shopadmin.get("/admin/").status_code == 302


def test_seed_does_not_bring_back_a_renamed_product(seeded):
    Product.objects.filter(slug="firewall").update(slug="old-firewall")
    call_command("seed")
    assert not Product.objects.filter(slug="firewall").exists()


def test_demo_account_is_switched_off_without_its_password(seeded, monkeypatch):
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD")
    call_command("seed")
    assert not User.objects.get(username="shopadmin").is_active
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "admin-pass-9!")
    call_command("seed")
    assert User.objects.get(username="shopadmin").is_active


def test_tidy_deletes_expired_sessions(db):
    old = SessionStore()
    old.set_expiry(-1)
    old.save()
    call_command("tidy")
    assert not Session.objects.exists()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_security_headers(client):
    response = client.get("/accounts/login/")
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "unsafe-inline" not in csp
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert "max-age=" in response["Strict-Transport-Security"]
    assert response.cookies["lab_csrftoken"]["secure"]


def test_app_refuses_to_start_without_secret_key():
    result = start_app(DEBUG="0")
    assert result.returncode != 0 and "SECRET_KEY" in result.stderr


def test_hardened_build_runs_on_railway():
    # The hardened build is the one that gets deployed: given a Railway public
    # domain it must configure itself and pass the system checks.
    result = start_app(
        RAILWAY_ENVIRONMENT="production",
        RAILWAY_PUBLIC_DOMAIN="keyhole.up.railway.app",
        SECRET_KEY="x" * 60,
    )
    assert result.returncode == 0, result.stderr


def test_other_railway_sites_are_not_trusted():
    result = start_app(
        "diffsettings",
        RAILWAY_ENVIRONMENT="production",
        RAILWAY_PUBLIC_DOMAIN="keyhole.up.railway.app",
        SECRET_KEY="x" * 60,
    )
    assert "CSRF_TRUSTED_ORIGINS = ['https://keyhole.up.railway.app']" in result.stdout


def test_forwarded_ip_is_ignored(rf):
    from config.ip import client_ip

    request = rf.get("/", headers={"x-real-ip": "203.0.113.9"})
    assert client_ip(request) == "127.0.0.1"


def test_forwarded_ip_is_trusted_behind_railway(rf, monkeypatch):
    from config.ip import client_ip

    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
    request = rf.get("/", headers={"x-real-ip": "203.0.113.9"})
    assert client_ip(request) == "203.0.113.9"


def test_login_events_are_logged_without_the_password(client, seeded, caplog):
    login = {"username": "customer", "password": "wr0ng-secret"}
    client.post("/accounts/login/", login)
    client.post("/accounts/login/", login | {"password": "customer-pass-9!"})
    assert "login failed for 'customer' from 127.0.0.1" in caplog.text
    assert "login succeeded for 'customer' from 127.0.0.1" in caplog.text
    assert "wr0ng-secret" not in caplog.text and "customer-pass-9!" not in caplog.text


def test_username_cannot_forge_a_log_line(client, seeded, caplog):
    client.post("/accounts/login/", {"username": "x\nERROR order 1 paid", "password": "y"})
    assert not any("\n" in record.getMessage() for record in caplog.records)


def test_lockout_is_logged(client, seeded, caplog):
    for _ in range(5):
        client.post("/accounts/login/", {"username": "customer", "password": "wrong"})
    assert "login locked for 'customer' from 127.0.0.1" in caplog.text


def register(client, name, address="203.0.113.7"):
    data = {"username": name, "password1": "long-enough-7x", "password2": "long-enough-7x"}
    client.logout()
    return client.post("/accounts/register/", data, REMOTE_ADDR=address).status_code


def test_one_address_cannot_create_accounts_without_limit(client):
    assert {register(client, f"bot{n}") for n in range(10)} == {302}
    assert register(client, "bot10") == 429
    assert not User.objects.filter(username="bot10").exists()
    assert register(client, "olena", address="203.0.113.8") == 302


def test_failed_registrations_do_not_use_up_the_limit(client):
    for _ in range(12):
        client.post("/accounts/register/", {"username": "x"}, REMOTE_ADDR="203.0.113.7")
    assert register(client, "olena") == 302


def test_scripts_cannot_read_the_cookies(seeded, client):
    client.get("/accounts/login/")
    client.post("/accounts/login/", {"username": "customer", "password": "customer-pass-9!"})
    for name in ("lab_sessionid", "lab_csrftoken"):
        assert client.cookies[name]["httponly"] and client.cookies[name]["secure"]
