import base64
import json
import logging
from datetime import timedelta
from decimal import Decimal

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from shop.management.commands import tidy
from shop.models import Order, OrderItem, Product
from shop.services import cart, orders, payments
from tests.fake_novapay import FakeNovaPay

pytestmark = pytest.mark.django_db
PAID, PENDING, CANCELLED = Order.Status.PAID, Order.Status.PENDING, Order.Status.CANCELLED


@pytest.fixture(autouse=True)
def novapay(monkeypatch):
    fake = FakeNovaPay()
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: fake.handle(request)
    )
    return fake


@pytest.fixture
def product(seeded):
    return Product.objects.get(slug="port-locks")  # 3 in stock, 990 UAH


@pytest.fixture
def order(customer, product):
    return checkout(customer, product, quantity=2)


def pay(client, **options):
    """Press the pay button on the cart page, which sends the total it shows."""
    return client.post("/checkout/", {"total": client.get("/cart/").context["total"]}, **options)


def checkout(client, product, quantity=1):
    client.post(reverse("cart-add", args=[product.pk]), {"quantity": quantity})
    pay(client)
    return Order.objects.first()


def place(session, **user):
    user = user or {"user_id": User.objects.get(username="customer").pk}
    return orders.place(session=session, seen_total=str(cart.total(cart.lines(session))), **user)


def stock(product):
    product.refresh_from_db()
    return product.stock


def status(order):
    order.refresh_from_db()
    return order.status


def security_key():
    return Product.objects.get(slug="security-key")  # 12 in stock


def other_customer(name="bob"):
    user = User.objects.create_user(name, password="bob-pass-77!")
    client = Client(headers={"x-forwarded-proto": "https"})
    client.force_login(user, "django.contrib.auth.backends.ModelBackend")
    return client


def view(client, order):
    return client.get(reverse("order", args=[order.pk]))


def test_checkout_needs_login(client, product):
    client.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    assert "/accounts/login/" in pay(client)["Location"]
    assert not Order.objects.exists()


def test_checkout_with_empty_cart_creates_nothing(customer):
    assert pay(customer)["Location"] == "/cart/"
    assert not Order.objects.exists()


def test_paid_session_marks_order_paid_without_the_return_redirect(customer, order, novapay):
    novapay.pay(order)
    assert "Paid" in customer.get("/orders/").text
    assert status(order) == PAID


def test_return_from_novapay_without_paying_leaves_order_unpaid(customer, order):
    page = customer.get(reverse("order", args=[order.pk]), {"payment_status": "paid"}).text
    assert "Waiting for payment" in page
    assert status(order) == PENDING


def test_expired_session_cancels_order_and_returns_stock_once(customer, order, product, novapay):
    novapay.set(order, status="expired")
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
    response = pay(bob, follow=True)
    assert "USB port locks" in response.text and "in stock" in response.text
    assert Order.objects.count() == 1
    assert stock(product) == 0


def test_novapay_down_at_checkout_returns_stock_and_keeps_cart(customer, product, novapay):
    novapay.failure = httpx.ConnectError("down")
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2})
    response = pay(customer, follow=True)
    assert "try again" in response.text
    assert Order.objects.get().status == CANCELLED
    assert stock(product) == 3
    assert cart.lines(customer.session) == [(product, 2)]


def test_second_checkout_points_to_the_unpaid_order(customer, order, product):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    response = pay(customer)
    assert response["Location"] == reverse("order", args=[order.pk])
    assert Order.objects.count() == 1
    assert stock(product) == 1


def make_old(order):
    Order.objects.filter(pk=order.pk).update(created_at=order.created_at - timedelta(minutes=17))


def test_tidy_gives_back_the_stock_of_every_abandoned_order(customer, order, product, novapay):
    abandoned = [order] + [checkout(other_customer(f"bob{n}"), security_key()) for n in range(6)]
    for old in abandoned:
        make_old(old)
    call_command("tidy")
    assert {status(old) for old in abandoned} == {CANCELLED}
    assert (stock(product), security_key().stock) == (3, 12)


def test_tidy_leaves_fresh_orders_alone(customer, order, novapay):
    call_command("tidy")
    assert status(order) == PENDING


def test_tidy_goes_on_after_an_order_it_cannot_close(customer, order, novapay):
    stuck = checkout(other_customer(), security_key())
    novapay.set(stuck, status="processing")
    for old in (order, stuck):
        make_old(old)
    call_command("tidy")
    assert (status(stuck), status(order)) == (PENDING, CANCELLED)


def test_checkout_does_not_wait_for_other_customers_orders(customer, order, novapay):
    make_old(order)
    novapay.requests.clear()
    checkout(other_customer(), security_key())
    assert [r.url.path for r in novapay.requests] == ["/v1/session", "/v1/payment"]


def test_other_customers_cannot_touch_an_order(order):
    bob = other_customer()
    assert view(bob, order).status_code == 404
    assert bob.post(reverse("order-cancel", args=[order.pk])).status_code == 404
    assert bob.post(reverse("order-pay", args=[order.pk])).status_code == 404
    assert f"/orders/{order.pk}/" not in bob.get("/orders/").text
    assert status(order) == PENDING


def test_browsers_do_not_store_order_pages(customer, order):
    for response in (customer.get("/orders/"), view(customer, order)):
        assert "no-store" in response["Cache-Control"]


def test_orders_need_login(order):
    anonymous = Client()
    assert "/accounts/login/" in anonymous.get("/orders/")["Location"]
    assert "/accounts/login/" in view(anonymous, order)["Location"]


def test_later_price_change_does_not_change_the_order(customer, order, product):
    Product.objects.update(price="999.00")
    assert "1,980.00" in view(customer, order).text


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectTimeout("slow"),
        httpx.Response(500, text="oops"),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
        httpx.Response(200, text="null"),
    ],
)
def test_novapay_failure_never_marks_order_paid(customer, order, novapay, failure):
    novapay.pay(order)
    novapay.failure = failure
    assert view(customer, order).status_code == 200
    assert status(order) == PENDING


def test_order_page_says_that_the_card_was_declined(customer, order, novapay):
    assert "declined" not in view(customer, order).text.split("<details")[0]
    novapay.set(order, status="failed")
    assert "declined" in view(customer, order).text.split("<details")[0]


def test_order_page_says_that_novapay_is_not_answering(customer, order, novapay):
    assert "not answering" not in view(customer, order).text
    novapay.failure = httpx.Response(502)
    assert "not answering" in view(customer, order).text


@pytest.mark.parametrize(
    ("total", "charge"),
    [("1490.00", "14.90"), ("44950.00", "449.50"), ("1.00", "0.01"), ("12.50", "0.13")],
)
def test_test_mode_charges_one_percent(total, charge):
    assert payments.charge(Decimal(total)) == Decimal(charge)


def test_customer_sees_the_test_charge_before_paying(customer, order, product):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    assert "9.90 UAH" in customer.get("/cart/").text
    assert "19.80 UAH" in view(customer, order).text


def test_pay_button_reopens_the_same_payment_page(customer, order):
    response = customer.post(reverse("order-pay", args=[order.pk]))
    assert response["Location"] == order.payment_url


def test_paid_order_cannot_be_paid_again(customer, order, novapay):
    novapay.pay(order)
    response = customer.post(reverse("order-pay", args=[order.pk]))
    assert response["Location"] == reverse("order", args=[order.pk])


def test_order_without_a_payment_page_is_released_once_old(customer, order, product):
    Order.objects.update(payment_url="", payment_ref="")
    view(customer, order)
    assert status(order) == PENDING
    Order.objects.update(created_at=order.created_at - timedelta(minutes=17))
    view(customer, order)
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_checkout_reserves_stock_and_sends_customer_to_novapay(customer, product, novapay):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2})
    response = pay(customer)
    order = Order.objects.get()
    assert response["Location"] == order.payment_url
    assert order.payment_url.endswith(f"?sid={order.payment_ref}")
    assert (order.status, order.total) == (PENDING, product.price * 2)
    assert novapay.sessions[order.payment_ref]["amount"] == "19.80"
    assert stock(product) == 1
    assert cart.lines(customer.session) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "1.00"},
        {"amount": "1980.00"},
        {"id": "someone-else"},
        {"operations": []},
        {"operations": [{"external_id": "keyhole-999", "amount": "19.80"}]},
        {"operations": [{"external_id": "keyhole-1", "amount": "1.00"}] * 2},
        {"amount": "not a number"},
        {"operations": None},
        {"operations": ["keyhole-1"]},
        {"operations": {"external_id": "keyhole-1"}},
    ],
)
def test_mismatched_payment_is_not_accepted(customer, order, novapay, caplog, changes):
    novapay.pay(order, **changes)
    view(customer, order)
    assert status(order) == PENDING
    assert any(r.levelno >= logging.WARNING and "mismatch" in r.message for r in caplog.records)


def test_old_mismatched_payment_stops_holding_stock(customer, order, product, novapay):
    novapay.pay(order, amount="1.00")
    make_old(order)
    view(customer, order)
    assert (status(order), stock(product)) == (CANCELLED, 3)


@pytest.mark.parametrize("answer", ["created", "processing", "failed", "something-new", None])
def test_unfinished_payment_leaves_order_unpaid(customer, order, novapay, answer):
    novapay.set(order, status=answer)
    view(customer, order)
    assert status(order) == PENDING


@pytest.mark.parametrize("answer", ["expired", "voided"])
def test_closed_payment_cancels_order(customer, order, product, novapay, answer):
    novapay.set(order, status=answer)
    view(customer, order)
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_old_unpaid_order_is_closed_at_novapay_and_cancelled(customer, order, product, novapay):
    novapay.set(order, status="failed")
    Order.objects.update(created_at=order.created_at - timedelta(minutes=17))
    view(customer, order)
    assert novapay.sessions[order.payment_ref]["status"] == "expired"
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_old_order_stays_open_while_novapay_is_processing_it(customer, order, novapay):
    novapay.set(order, status="processing")
    Order.objects.update(created_at=order.created_at - timedelta(minutes=17))
    view(customer, order)
    assert status(order) == PENDING


def test_customer_cancels_unpaid_order(customer, order, product, novapay):
    customer.post(reverse("order-cancel", args=[order.pk]))
    assert novapay.sessions[order.payment_ref]["status"] == "expired"
    assert status(order) == CANCELLED
    assert stock(product) == 3


def test_cancelling_a_paid_order_marks_it_paid(customer, order, product, novapay):
    novapay.pay(order)
    customer.post(reverse("order-cancel", args=[order.pk]))
    assert status(order) == PAID
    assert stock(product) == 1


def test_cancel_with_novapay_down_keeps_order(customer, order, novapay):
    novapay.failure = httpx.ConnectError("down")
    response = customer.post(reverse("order-cancel", args=[order.pk]), follow=True)
    assert "could not be cancelled" in response.text
    assert status(order) == PENDING


def test_requests_are_signed_with_the_merchant_key(order, novapay, settings):
    pem = settings.NOVAPAY_PRIVATE_KEY.encode()
    public_key = serialization.load_pem_private_key(pem, None).public_key()
    assert isinstance(public_key, rsa.RSAPublicKey)
    assert len(novapay.requests) == 2
    for request in novapay.requests:
        signature = base64.b64decode(request.headers["x-sign"])
        public_key.verify(signature, request.content, padding.PKCS1v15(), hashes.SHA256())
        assert (request.url.scheme, request.url.host) == ("https", "api-qecom.novapay.ua")


def test_no_customer_data_is_sent_to_novapay(order, novapay):
    first, second = (json.loads(request.content) for request in novapay.requests)
    assert first["client_phone"] == "+380000000000"
    assert first["success_url"] == f"https://testserver/orders/{order.pk}/"
    assert '"customer"' not in json.dumps([first, second])


def pem(key, encryption=None):
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        encryption or serialization.NoEncryption(),
    ).decode()


EC_KEY = ec.generate_private_key(ec.SECP256R1())
LOCKED_KEY = pem(EC_KEY, serialization.BestAvailableEncryption(b"secret"))


@pytest.mark.parametrize("key", ["", "not a key", pem(EC_KEY), LOCKED_KEY], ids=range(4))
def test_checkout_without_a_valid_key_fails_cleanly(customer, product, settings, key, caplog):
    settings.NOVAPAY_PRIVATE_KEY = key
    checkout(customer, product)
    assert Order.objects.get().status == CANCELLED
    assert stock(product) == 3
    assert "NOVAPAY_PRIVATE_KEY is missing" in caplog.text


def test_order_cancelled_while_its_payment_page_opens_cannot_be_paid(
    customer, product, novapay, monkeypatch
):
    open_page = payments.create_page

    def cancelled_in_another_tab(order, return_url):
        page = open_page(order, return_url)
        orders.cancel(Order.objects.get(pk=order.pk))
        return page

    monkeypatch.setattr(payments, "create_page", cancelled_in_another_tab)
    order = checkout(customer, product)
    assert (order.status, stock(product)) == (CANCELLED, 3)
    assert [session["status"] for session in novapay.sessions.values()] == ["expired"]


def test_cancelling_with_an_outdated_order_still_closes_the_payment_page(order, product, novapay):
    outdated = Order.objects.get(pk=order.pk)
    outdated.payment_ref = outdated.payment_url = ""  # as it was before the page was opened
    orders.cancel(outdated)
    assert novapay.sessions[order.payment_ref]["status"] == "expired"
    assert (status(order), stock(product)) == (CANCELLED, 3)


@pytest.mark.parametrize("answer", ["paid", "expired", "voided"])
def test_answer_about_another_payment_is_ignored(customer, order, product, novapay, answer):
    novapay.set(order, id="someone-else", status=answer)
    make_old(order)
    view(customer, order)
    assert (status(order), stock(product)) == (PENDING, 1)


def test_order_never_exceeds_the_limit_of_an_older_cart(customer, product):
    Product.objects.update(stock=50)
    session = customer.session
    session["cart"] = {str(product.pk): 20}
    order = place(session)
    assert OrderItem.objects.get(order=order).quantity == cart.MAX_QUANTITY


def test_empty_cart_is_never_ordered(customer):
    with pytest.raises(orders.EmptyCart):
        place(customer.session)
    assert not Order.objects.exists()


def test_tidy_cleans_up_even_if_orders_fail(customer, monkeypatch):
    monkeypatch.setattr(orders, "release_abandoned", lambda: 1 / 0)
    Session.objects.update(expire_date=timezone.now() - timedelta(days=1))
    with pytest.raises(ZeroDivisionError):
        call_command("tidy")
    assert not Session.objects.exists()


def test_customer_never_pays_a_price_they_have_not_seen(customer, product):
    customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    seen = customer.get("/cart/").context["total"]
    Product.objects.update(price="1290.00")
    page = customer.post("/checkout/", {"total": seen}, follow=True)
    assert "The total is now 1,290.00 UAH" in page.text
    assert not Order.objects.exists()
    pay(customer)
    assert str(Order.objects.get().total) == "1290.00"


def test_cart_page_sends_the_total_it_shows(customer, product):
    page = customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 2}, follow=True).text
    assert '<input type="hidden" name="total" value="1980.00">' in page


@pytest.mark.parametrize("operations", [[], None])
def test_paid_answer_without_details_is_not_given_up_on(customer, order, novapay, operations):
    complete = novapay.sessions[order.payment_ref]["operations"]
    novapay.pay(order, operations=operations)
    make_old(order)
    view(customer, order)
    assert status(order) == PENDING
    novapay.set(order, operations=complete)
    view(customer, order)
    assert status(order) == PAID


def test_tidy_returns_stock_even_if_the_cleanup_fails(customer, order, product, monkeypatch):
    make_old(order)
    monkeypatch.setattr(tidy, "call_command", lambda *args, **kwargs: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        call_command("tidy")
    assert stock(product) == 3


def test_customer_is_only_sent_to_novapays_own_page(customer, product, novapay):
    novapay.page = "https://qecom.novapay.ua.evil.example/pay"
    response = customer.post(reverse("cart-add", args=[product.pk]), {"quantity": 1})
    response = pay(customer)
    assert response["Location"] == "/cart/"
    assert (Order.objects.get().status, stock(product)) == (CANCELLED, 3)


def test_a_slow_novapay_cannot_take_every_thread(order, novapay):
    for _ in range(payments.MAX_CALLS):
        assert payments._slots.acquire(blocking=False)
    try:
        novapay.requests.clear()
        with pytest.raises(payments.PaymentError, match="busy"):
            payments.get_status(order)
        assert not novapay.requests
    finally:
        payments._slots.release(payments.MAX_CALLS)
    assert payments.get_status(order)["id"] == order.payment_ref


def test_other_database_errors_are_not_taken_for_an_unpaid_order(customer, product):
    session = customer.session
    cart.add(session, product.pk, 1)
    with pytest.raises(IntegrityError):
        place(session, user_id=None)


def test_largest_possible_order_can_be_read_back(customer, product):
    Product.objects.update(price="999999.99", stock=1000)
    session = customer.session
    for item in Product.objects.all():
        cart.add(session, item.pk, cart.MAX_QUANTITY)
    order = place(session)
    order.refresh_from_db()
    assert order.total == Decimal("999999.99") * cart.MAX_QUANTITY * Product.objects.count()
