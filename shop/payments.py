"""The three Stripe Checkout calls the shop needs."""

import time

import httpx
from django.conf import settings

from shop.models import Order, OrderItem

API = "https://api.stripe.com/v1/checkout/sessions"
CURRENCY = "uah"
SESSION_MINUTES = 31  # Stripe's minimum is 30, counted on its own clock.


class PaymentError(Exception):
    """Stripe could not be reached or refused the request."""


def create_session(order: Order, return_url: str) -> tuple[str, str]:
    data = {
        "mode": "payment",
        "payment_method_types[0]": "card",
        "adaptive_pricing[enabled]": "false",
        "client_reference_id": str(order.pk),
        "success_url": return_url,
        "cancel_url": return_url,
        "expires_at": str(int(time.time()) + SESSION_MINUTES * 60),
    }
    for i, item in enumerate(OrderItem.objects.filter(order=order)):
        line = f"line_items[{i}]"
        data[f"{line}[quantity]"] = str(item.quantity)
        data[f"{line}[price_data][currency]"] = CURRENCY
        data[f"{line}[price_data][unit_amount]"] = str(int(item.unit_price * 100))
        data[f"{line}[price_data][product_data][name]"] = item.name
    session = _call("POST", API, data)
    try:
        return session["id"], session["url"]
    except KeyError:
        raise PaymentError("Stripe returned no payment page") from None


def get_session(session_id: str) -> dict:
    return _call("GET", f"{API}/{session_id}")


def expire_session(session_id: str) -> dict:
    return _call("POST", f"{API}/{session_id}/expire")


def _call(method: str, url: str, data: dict[str, str] | None = None) -> dict:
    headers = {
        "Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}",
        "Stripe-Version": "2026-12-16.endive",
    }
    try:
        response = httpx.request(method, url, data=data, headers=headers, timeout=10)
        response.raise_for_status()
        body = response.json()
    except httpx.HTTPStatusError as error:
        # Stripe's error text can quote the API key, so keep only the status code.
        raise PaymentError(f"Stripe answered {error.response.status_code}") from None
    except (httpx.HTTPError, ValueError) as error:
        raise PaymentError(f"Stripe call failed: {type(error).__name__}") from None
    if not isinstance(body, dict):
        raise PaymentError("Stripe sent an unexpected answer")
    return body
