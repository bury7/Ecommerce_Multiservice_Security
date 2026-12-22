import logging
from datetime import timedelta

import httpx
import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from shop import cart, orders, payments
from shop.models import Order, Product
from tests.fake_stripe import FakeStripe

pytestmark = pytest.mark.django_db
PAID, PENDING, CANCELLED = Order.Status.PAID, Order.Status.PENDING, Order.Status.CANCELLED


@pytest.fixture(autouse=True)
def stripe(monkeypatch):
    fake = FakeStripe()
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: fake.handle(request)
    )
    return fake


@pytest.fixture
def product(seeded):
    return Product.objects.get(slug="padlock")  # 3 in stock, 350 UAH


@pytest.fixture
def order(customer, product):
    return checkout(customer, product, quantity=2)


def checkout(client, product, quantity=1):
    client.post(reverse("cart-add", args=[product.pk]), {"quantity": quantity})
    client.post("/checkout/")
    return Order.objects.first()


def stock(product):
    product.refresh_from_db()
    return product.stock


def status(order):
    order.refresh_from_db()
    return order.status


def other_customer():
    user = User.objects.create_user("bob", password="bob-pass-77!")
    client = Client(headers={"x-forwarded-proto": "https"})
    client.force_login(user, "django.contrib.auth.backends.ModelBackend")
    return client


def view(client, order):
    return client.get(reverse("order", args=[order.pk]))


def test_checkout_reserves_stock_and_sends_customer_to_stripe(customer, product, stripe):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2})
    response = customer.post("/checkout/")
    order = Order.objects.get()
    assert response["Location"] == stripe.sessions[order.session_id]["url"]
    assert (order.status, order.total) == (PENDING, product.price * 2)
    assert stripe.sessions[order.session_id]["amount_total"] == 70000
    assert stripe.sessions[order.session_id]["success_url"].startswith("https://testserver/orders/")
    assert stock(product) == 1
    assert cart.lines(customer.session) == []


def test_checkout_needs_login(client, product):
    client.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    assert "/accounts/login/" in client.post("/checkout/")["Location"]
    assert not Order.objects.exists()


def test_checkout_with_empty_cart_creates_nothing(customer):
    assert customer.post("/checkout/")["Location"] == "/cart/"
    assert not Order.objects.exists()


def test_paid_session_marks_order_paid_without_the_return_redirect(customer, order, stripe):
    stripe.pay(order.session_id)
    assert "Paid" in customer.get("/orders/").text
    assert status(order) == PAID


def test_return_from_stripe_without_paying_leaves_order_unpaid(customer, order):
    page = customer.get(reverse("order", args=[order.pk]), {"payment_status": "paid"}).text
    assert "Waiting for payment" in page
    assert status(order) == PENDING


@pytest.mark.parametrize(
    "changes",
    [{"amount_total": 1}, {"currency": "usd"}, {"client_reference_id": "999"}],
)
def test_mismatched_payment_is_not_accepted(customer, order, stripe, caplog, changes):
    stripe.pay(order.session_id, **changes)
    view(customer, order)
    assert status(order) == PENDING
    assert any(r.levelno >= logging.WARNING and "mismatch" in r.message for r in caplog.records)


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectTimeout("slow"),
        httpx.Response(500, text="oops"),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
    ],
)
def test_stripe_failure_never_marks_order_paid(customer, order, stripe, failure):
    stripe.pay(order.session_id)
    stripe.failure = failure
    assert view(customer, order).status_code == 200
    assert status(order) == PENDING


def test_expired_session_cancels_order_and_returns_stock_once(customer, order, product, stripe):
    stripe.sessions[order.session_id]["status"] = "expired"
    view(customer, order)
    stale = Order.objects.get(pk=order.pk)
    stale.status = PENDING
    orders.release(stale)
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_last_item_is_sold_once(customer, product):
    Product.objects.filter(pk=product.pk).update(stock=1)
    bob = other_customer()
    bob.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    checkout(customer, product)
    response = bob.post("/checkout/", follow=True)
    assert "Practice padlock" in response.text and "in stock" in response.text
    assert Order.objects.count() == 1
    assert stock(product) == 0


def test_stripe_down_at_checkout_returns_stock_and_keeps_cart(customer, product, stripe):
    stripe.failure = httpx.ConnectError("down")
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2})
    response = customer.post("/checkout/", follow=True)
    assert "try again" in response.text
    assert Order.objects.get().status == CANCELLED
    assert stock(product) == 3
    assert cart.lines(customer.session) == [(product, 2)]


def test_second_checkout_points_to_the_unpaid_order(customer, order, product):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    response = customer.post("/checkout/")
    assert response["Location"] == reverse("order", args=[order.pk])
    assert Order.objects.count() == 1
    assert stock(product) == 1


def test_abandoned_order_gives_stock_back_to_other_customers(customer, order, product, stripe):
    Order.objects.update(created_at=order.created_at - timedelta(minutes=32))
    stripe.sessions[order.session_id]["status"] = "expired"
    checkout(other_customer(), product, quantity=3)
    assert status(order) == CANCELLED
    assert stock(product) == 0


def test_pay_button_reopens_the_same_stripe_page(customer, order, stripe):
    response = customer.post(reverse("order-pay", args=[order.pk]))
    assert response["Location"] == stripe.sessions[order.session_id]["url"]


def test_customer_cancels_unpaid_order(customer, order, product, stripe):
    customer.post(reverse("order-cancel", args=[order.pk]))
    assert status(order) == CANCELLED
    assert stripe.sessions[order.session_id]["status"] == "expired"
    assert stock(product) == 3


def test_cancelling_a_paid_order_marks_it_paid(customer, order, product, stripe):
    stripe.pay(order.session_id)
    customer.post(reverse("order-cancel", args=[order.pk]))
    assert status(order) == PAID
    assert stock(product) == 1


def test_cancel_with_stripe_down_keeps_order(customer, order, stripe):
    stripe.failure = httpx.ConnectError("down")
    customer.post(reverse("order-cancel", args=[order.pk]))
    assert status(order) == PENDING


def test_other_customers_cannot_touch_an_order(order):
    bob = other_customer()
    assert view(bob, order).status_code == 404
    assert bob.post(reverse("order-pay", args=[order.pk])).status_code == 404
    assert bob.post(reverse("order-cancel", args=[order.pk])).status_code == 404
    assert f"/orders/{order.pk}/" not in bob.get("/orders/").text
    assert status(order) == PENDING


def test_orders_need_login(order):
    anonymous = Client()
    assert "/accounts/login/" in anonymous.get("/orders/")["Location"]
    assert "/accounts/login/" in view(anonymous, order)["Location"]


def test_later_price_change_does_not_change_the_order(customer, order, product):
    Product.objects.update(price="999.00")
    assert "700.00" in view(customer, order).text


def test_secret_key_is_sent_only_in_the_header(order, stripe):
    for request in stripe.requests:
        assert request.url.host == "api.stripe.com" and request.url.scheme == "https"
        assert request.headers["Authorization"] == "Bearer sk_test_unit"
        assert "sk_test_unit" not in str(request.url) + request.content.decode()


def test_stripe_error_details_stay_out_of_logs_and_pages(customer, order, stripe, caplog):
    stripe.failure = httpx.Response(401, json={"error": {"message": "Invalid key sk_test_unit"}})
    assert "sk_test_unit" not in view(customer, order).text + caplog.text


def test_payment_error_is_raised_for_http_errors(stripe):
    stripe.failure = httpx.Response(402, json={})
    with pytest.raises(payments.PaymentError):
        payments.get_session("cs_test_1")
