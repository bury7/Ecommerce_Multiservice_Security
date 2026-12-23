"""The simulator calls the shop needs: open a payment page, ask what happened to it, close it."""

import base64
import json
from decimal import ROUND_HALF_UP, Decimal
from threading import BoundedSemaphore

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

from shop.models import Order
from shop.services import simulator

API = "https://payments.invalid/v1"
MERCHANT_ID = "2"
LIFETIME_MINUTES = 15
# From 500 UAH up The simulator asks for 3-D Secure, which its dummy cards cannot pass.
TEST_SHARE = Decimal("0.01")
# Half of the server's threads, so that a slow The simulator never stops the rest of the shop.
MAX_CALLS = 8
_slots = BoundedSemaphore(MAX_CALLS)


class PaymentError(Exception):
    """The simulator could not be reached or refused the request."""


def charge(total: Decimal) -> Decimal:
    """What the test merchant asks for an order with this total."""
    return (total * TEST_SHARE).quantize(Decimal("0.01"), ROUND_HALF_UP)


def create_page(order: Order, return_url: str) -> tuple[str, str]:
    """Return the payment reference and the address of the page where the order can be paid."""
    session = _call(
        "session",
        client_phone="+380000000000",  # Required, but customers' numbers are none of its business.
        success_url=return_url,
        fail_url=return_url,
        success_redirect_timeout=3,
    )
    amount = float(charge(order.total))
    try:
        payment = _call(
            "payment",
            session_id=session["id"],
            external_id=external_id(order),
            amount=amount,
            products=[{"description": f"Keyhole, {order}", "count": 1, "price": amount}],
        )
        ref, url = session["id"], payment["url"]
    except KeyError:
        raise PaymentError("The simulator returned no payment page") from None
    if url != simulator.page_url(ref):
        raise PaymentError("The simulator returned a page on another site")
    return ref, url


def get_status(order: Order) -> dict:
    return _call("get-status", session_id=order.payment_ref)


def close_page(order: Order) -> None:
    """Make the order impossible to pay. The simulator refuses if it is already paid."""
    _call("expire", session_id=order.payment_ref)


def external_id(order: Order) -> str:
    return f"keyhole-{order.pk}"


def _call(path: str, **data) -> dict:
    body = json.dumps({"merchant_id": MERCHANT_ID} | data).encode()
    key = simulator.SIGNING_KEY
    signature = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
    headers = {
        "Content-Type": "application/json",
        "x-sign": base64.b64encode(signature).decode(),
    }
    if not _slots.acquire(blocking=False):
        raise PaymentError("too many calls to the simulator at once, busy")
    try:
        transport = httpx.MockTransport(simulator.handle)
        with httpx.Client(transport=transport, trust_env=False) as client:
            response = client.post(f"{API}/{path}", content=body, headers=headers)
        response.raise_for_status()
        answer = response.json()
    except httpx.HTTPStatusError as error:
        raise PaymentError(f"Simulator returned {error.response.status_code} to {path}") from None
    except (httpx.HTTPError, ValueError) as error:
        raise PaymentError(f"The simulator call {path} failed: {type(error).__name__}") from None
    finally:
        _slots.release()
    return answer if isinstance(answer, dict) else {}
