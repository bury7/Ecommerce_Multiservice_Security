"""The two Flitt calls the shop needs: open a payment page and ask what happened to it."""

import hashlib

import httpx

from shop.models import Order

# Flitt publishes this test merchant and its key for everyone: https://docs.flitt.com/api/testing/
# It takes only dummy cards. The key protects nothing, so the shop never trusts a signature or a
# message from the browser. It always asks Flitt over HTTPS.
MERCHANT_ID = "1549901"
PUBLIC_TEST_KEY = "test"
API = "https://pay.flitt.com/api"
CURRENCY = "USD"  # The test merchant refuses UAH.
LIFETIME_MINUTES = 15


class PaymentError(Exception):
    """Flitt could not be reached or refused the request."""


def create_page(order: Order, return_url: str) -> str:
    """Return the address of a page where this order can be paid for the next 15 minutes."""
    answer = _call(
        "checkout/url/",
        order_id=str(order.payment_ref),
        order_desc=f"Keyhole order {order.pk}",
        amount=cents(order),
        currency=CURRENCY,
        lifetime=str(LIFETIME_MINUTES * 60),
        response_url=return_url,
    )
    try:
        return answer["checkout_url"]
    except KeyError:
        raise PaymentError("Flitt returned no payment page") from None


def get_status(order: Order) -> dict:
    return _call("status/order_id", order_id=str(order.payment_ref))


def cents(order: Order) -> str:
    return str(int(order.total * 100))


def _call(path: str, **data: str) -> dict:
    data["merchant_id"] = MERCHANT_ID
    text = "|".join([PUBLIC_TEST_KEY] + [data[key] for key in sorted(data)])
    # Flitt's protocol fixes the algorithm.
    # nosemgrep: python.lang.security.insecure-hash-algorithms.insecure-hash-algorithm-sha1
    data["signature"] = hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest()
    try:
        response = httpx.post(f"{API}/{path}", json={"request": data}, timeout=10)
        response.raise_for_status()
        answer = response.json()["response"]
        if answer["response_status"] != "success":
            raise PaymentError(f"Flitt refused the request, code {answer.get('error_code')}")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise PaymentError(f"Flitt call failed: {type(error).__name__}") from None
    return answer
