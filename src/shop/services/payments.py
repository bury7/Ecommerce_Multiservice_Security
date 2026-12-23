"""The NovaPay calls the shop needs: open a payment page, ask what happened to it, close it."""

import base64
import json
from decimal import ROUND_HALF_UP, Decimal
from typing import cast

import httpx
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.conf import settings

from shop.models import Order

# NovaPay's public test merchant takes only dummy cards. Its private key is published at
# https://novapay.readme.io/reference/authentication, so the shop checks every detail of a payment.
API = "https://api-qecom.novapay.ua/v1"
MERCHANT_ID = "2"
LIFETIME_MINUTES = 15
# From 500 UAH up NovaPay asks for 3-D Secure, which its dummy cards cannot pass.
TEST_SHARE = Decimal("0.01")


class PaymentError(Exception):
    """NovaPay could not be reached or refused the request."""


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
        return session["id"], payment["url"]
    except KeyError:
        raise PaymentError("NovaPay returned no payment page") from None


def get_status(order: Order) -> dict:
    return _call("get-status", session_id=order.payment_ref)


def close_page(order: Order) -> None:
    """Make the order impossible to pay. NovaPay refuses if it is already paid."""
    _call("expire", session_id=order.payment_ref)


def external_id(order: Order) -> str:
    return f"keyhole-{order.pk}"


def _call(path: str, **data) -> dict:
    body = json.dumps({"merchant_id": MERCHANT_ID} | data).encode()
    try:
        pem = settings.NOVAPAY_PRIVATE_KEY.encode()
        key = cast(rsa.RSAPrivateKey, serialization.load_pem_private_key(pem, password=None))
    except ValueError, UnsupportedAlgorithm:
        raise PaymentError("NOVAPAY_PRIVATE_KEY is missing or not a valid key") from None
    signature = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
    headers = {
        "Content-Type": "application/json",
        "x-sign": base64.b64encode(signature).decode(),
    }
    try:
        response = httpx.post(f"{API}/{path}", content=body, headers=headers, timeout=10)
        response.raise_for_status()
        answer = response.json()
    except httpx.HTTPStatusError as error:
        raise PaymentError(f"NovaPay answered {error.response.status_code} to {path}") from None
    except (httpx.HTTPError, ValueError) as error:
        raise PaymentError(f"NovaPay call {path} failed: {type(error).__name__}") from None
    return answer if isinstance(answer, dict) else {}
