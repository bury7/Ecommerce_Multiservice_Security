import httpx
import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.urls import reverse

from shop.models import DemoPayment, Order, Product
from shop.services import payments, simulator

pytestmark = pytest.mark.django_db


@pytest.fixture
def pending(customer, monkeypatch):
    def no_network(*args, **kwargs):
        pytest.fail("The simulator must never use a network transport")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", no_network)
    product = Product.objects.get(slug="port-locks")
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2})
    response = customer.post("/checkout/", {"total": "1980.00"})
    order = Order.objects.get()
    assert response["Location"] == order.payment_url
    assert order.payment_url.startswith("https://testserver/demo-payment/?sid=")
    return order


def test_decline_then_approve(customer, pending):
    page = customer.get(pending.payment_url)
    assert "19.80 UAH" in page.text and "no-store" in page["Cache-Control"]
    declined = customer.post(pending.payment_url, {"outcome": "failed"}, follow=True)
    assert "declined" in declined.text
    assert Order.objects.get().status == Order.Status.PENDING
    paid = customer.post(pending.payment_url, {"outcome": "paid"}, follow=True)
    assert "Paid" in paid.text
    customer.post(pending.payment_url, {"outcome": "failed"})
    assert DemoPayment.objects.get().status == DemoPayment.Status.PAID
    assert Order.objects.get().status == Order.Status.PAID


def test_only_owner_can_use_the_simulator(pending):
    visitor = Client()
    assert visitor.get(pending.payment_url).status_code == 302
    visitor.force_login(
        User.objects.get(username="shopadmin"), "django.contrib.auth.backends.ModelBackend"
    )
    assert visitor.get(pending.payment_url).status_code == 404
    assert visitor.post(pending.payment_url, {"outcome": "paid"}).status_code == 404
    assert DemoPayment.objects.get().status == DemoPayment.Status.CREATED


def test_cancel_closes_the_simulator(customer, pending):
    customer.post(reverse("order-cancel", args=[pending.pk]))
    customer.post(pending.payment_url, {"outcome": "paid"})
    assert DemoPayment.objects.get().status == DemoPayment.Status.EXPIRED
    assert Order.objects.get().status == Order.Status.CANCELLED
    assert Product.objects.get(slug="port-locks").stock == 3


def test_simulator_validates_input(customer, pending):
    assert customer.get("/demo-payment/?sid=bad").status_code == 404
    assert customer.post(pending.payment_url, {"outcome": "unknown"}).status_code == 400
    assert DemoPayment.objects.get().status == DemoPayment.Status.CREATED


@pytest.mark.parametrize("address", ["0.0.0.0:8001", "127.0.0.1:8000", "[::1]:8001"])
def test_runserver_rejects_other_addresses(address):
    with pytest.raises(CommandError, match=r"127\.0\.0\.1:8001"):
        call_command("runserver", address, use_reloader=False)


def test_simulator_rejects_an_invalid_signature():
    request = httpx.Request("POST", payments.API + "/session", headers={"x-sign": "AAAA"})
    assert simulator.handle(request).status_code == 403
