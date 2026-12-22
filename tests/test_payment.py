import hashlib
import json
import logging
from datetime import timedelta

import httpx
import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from shop import cart, orders
from shop.models import Order, Product
from tests.fake_flitt import FakeFlitt

pytestmark = pytest.mark.django_db
PAID, PENDING, CANCELLED = Order.Status.PAID, Order.Status.PENDING, Order.Status.CANCELLED


@pytest.fixture(autouse=True)
def flitt(monkeypatch):
    fake = FakeFlitt()
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: fake.handle(request)
    )
    return fake


@pytest.fixture
def product(seeded):
    return Product.objects.get(slug="padlock")  # 3 in stock, 9 USD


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


def test_checkout_reserves_stock_and_sends_customer_to_flitt(customer, product, flitt):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2})
    response = customer.post("/checkout/")
    order = Order.objects.get()
    assert (
        response["Location"]
        == order.payment_url
        == f"https://pay.flitt.com/page/{order.payment_ref}"
    )
    assert (order.status, order.total) == (PENDING, product.price * 2)
    assert flitt.orders[str(order.payment_ref)]["amount"] == "1800"
    assert flitt.orders[str(order.payment_ref)]["currency"] == "USD"
    assert stock(product) == 1
    assert cart.lines(customer.session) == []


def test_checkout_needs_login(client, product):
    client.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    assert "/accounts/login/" in client.post("/checkout/")["Location"]
    assert not Order.objects.exists()


def test_checkout_with_empty_cart_creates_nothing(customer):
    assert customer.post("/checkout/")["Location"] == "/cart/"
    assert not Order.objects.exists()


def test_paid_session_marks_order_paid_without_the_return_redirect(customer, order, flitt):
    flitt.pay(order)
    assert "Paid" in customer.get("/orders/").text
    assert status(order) == PAID


def test_return_from_flitt_without_paying_leaves_order_unpaid(customer, order):
    page = customer.get(reverse("order", args=[order.pk]), {"payment_status": "paid"}).text
    assert "Waiting for payment" in page
    assert status(order) == PENDING


def test_expired_session_cancels_order_and_returns_stock_once(customer, order, product, flitt):
    flitt.set(order, order_status="expired")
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


def test_flitt_down_at_checkout_returns_stock_and_keeps_cart(customer, product, flitt):
    flitt.failure = httpx.ConnectError("down")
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


def test_abandoned_order_gives_stock_back_to_other_customers(customer, order, product, flitt):
    Order.objects.update(created_at=order.created_at - timedelta(minutes=17))
    flitt.set(order, order_status="expired")
    checkout(other_customer(), product, quantity=3)
    assert status(order) == CANCELLED
    assert stock(product) == 0


def test_other_customers_cannot_touch_an_order(order):
    bob = other_customer()
    assert view(bob, order).status_code == 404
    assert bob.post(reverse("order-pay", args=[order.pk])).status_code == 404
    assert f"/orders/{order.pk}/" not in bob.get("/orders/").text
    assert status(order) == PENDING


def test_orders_need_login(order):
    anonymous = Client()
    assert "/accounts/login/" in anonymous.get("/orders/")["Location"]
    assert "/accounts/login/" in view(anonymous, order)["Location"]


def test_later_price_change_does_not_change_the_order(customer, order, product):
    Product.objects.update(price="999.00")
    assert "18.00" in view(customer, order).text


@pytest.mark.parametrize(
    "changes",
    [{"actual_amount": "1"}, {"currency": "UZS"}, {"order_id": "someone-else"}],
)
def test_mismatched_payment_is_not_accepted(customer, order, flitt, caplog, changes):
    flitt.pay(order, **changes)
    view(customer, order)
    assert status(order) == PENDING
    assert any(r.levelno >= logging.WARNING and "mismatch" in r.message for r in caplog.records)


@pytest.mark.parametrize("answer", ["created", "processing", "something-new", None])
def test_unfinished_payment_leaves_order_unpaid(customer, order, flitt, answer):
    flitt.set(order, order_status=answer)
    view(customer, order)
    assert status(order) == PENDING


def test_declined_card_can_be_retried_until_the_page_expires(customer, order, product, flitt):
    flitt.set(order, order_status="declined")
    view(customer, order)
    assert status(order) == PENDING
    Order.objects.update(created_at=order.created_at - timedelta(minutes=17))
    view(customer, order)
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_refunded_payment_cancels_order(customer, order, product, flitt):
    flitt.set(order, order_status="reversed")
    view(customer, order)
    assert status(order) == CANCELLED
    assert stock(product) == 3


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectTimeout("slow"),
        httpx.Response(500, text="oops"),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"response": {"response_status": "failure"}}),
    ],
)
def test_flitt_failure_never_marks_order_paid(customer, order, flitt, failure):
    flitt.pay(order)
    flitt.failure = failure
    assert view(customer, order).status_code == 200
    assert status(order) == PENDING


def test_pay_button_reopens_the_same_payment_page(customer, order):
    response = customer.post(reverse("order-pay", args=[order.pk]))
    assert response["Location"] == order.payment_url


def test_paid_order_cannot_be_paid_again(customer, order, flitt):
    flitt.pay(order)
    response = customer.post(reverse("order-pay", args=[order.pk]))
    assert response["Location"] == reverse("order", args=[order.pk])


def test_flitt_returns_the_customer_with_a_cross_site_post(order, flitt):
    """The post carries no session and no CSRF token, and its content is never trusted."""
    browser = Client(enforce_csrf_checks=True)
    url = reverse("order-return", args=[order.pk])
    response = browser.post(url, {"order_status": "approved", "amount": "1800"})
    assert response["Location"] == reverse("order", args=[order.pk])
    assert status(order) == PENDING


def test_order_without_a_payment_page_is_released_once_old(customer, order, product):
    Order.objects.update(payment_url="")
    view(customer, order)
    assert status(order) == PENDING
    Order.objects.update(created_at=order.created_at - timedelta(minutes=17))
    view(customer, order)
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_request_is_signed_as_flitt_documents(order, flitt):
    """The signature is SHA-1 over the key and the sorted values, joined by a pipe."""
    data = json.loads(flitt.requests[0].content)["request"]
    signature = data.pop("signature")
    text = "|".join(["test"] + [str(data[key]) for key in sorted(data)])
    assert signature == hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest()
    assert data["response_url"] == f"https://testserver/orders/{order.pk}/return/"
    assert flitt.requests[0].url.scheme == "https"


def test_no_customer_data_is_sent_to_flitt(order, flitt):
    assert "customer" not in flitt.requests[0].content.decode()
