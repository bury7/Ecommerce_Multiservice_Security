import base64
import json
from uuid import uuid4

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.conf import settings
from django.urls import reverse

from shop.models import DemoPayment

Status = DemoPayment.Status
OPEN = (Status.CREATED, Status.FAILED)
SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=3072)


def page_url(reference: str) -> str:
    return settings.SITE_URL + reverse("demo-payment", query={"sid": reference})


def handle(request: httpx.Request) -> httpx.Response:
    try:
        signature = base64.b64decode(request.headers["x-sign"], validate=True)
        SIGNING_KEY.public_key().verify(
            signature, request.content, padding.PKCS1v15(), hashes.SHA256()
        )
    except InvalidSignature, KeyError, ValueError:
        return httpx.Response(403)

    data = json.loads(request.content)
    if request.url.path == "/v1/session":
        return httpx.Response(200, json={"id": str(uuid4())})

    reference = data["session_id"]
    if request.url.path == "/v1/payment":
        DemoPayment.objects.create(
            reference=reference, external_id=data["external_id"], amount=data["amount"]
        )
        return httpx.Response(200, json={"url": page_url(reference)})

    payments = DemoPayment.objects.filter(reference=reference)
    if request.url.path == "/v1/expire":
        if not payments.filter(status__in=OPEN).update(status=Status.EXPIRED):
            return httpx.Response(409)
        return httpx.Response(200, json={})

    payment = payments.first()
    if not payment or request.url.path != "/v1/get-status":
        return httpx.Response(404)
    amount = str(payment.amount)
    return httpx.Response(
        200,
        json={
            "id": str(payment.reference),
            "status": payment.status,
            "amount": amount,
            "operations": [{"external_id": payment.external_id, "amount": amount}],
        },
    )
