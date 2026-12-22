"""An in-memory Flitt that replaces the network, so the real HTTP client code still runs."""

import json

import httpx


class FakeFlitt:
    def __init__(self) -> None:
        self.orders: dict[str, dict] = {}
        self.failure: Exception | httpx.Response | None = None
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.failure, Exception):
            raise self.failure
        if self.failure:
            return self.failure
        data = json.loads(request.content)["request"]
        if request.url.path == "/api/checkout/url/":
            self.orders[data["order_id"]] = {
                "response_status": "success",
                "order_id": data["order_id"],
                "order_status": "created",
                "amount": data["amount"],
                "actual_amount": "",
                "currency": data["currency"],
            }
            url = f"https://pay.flitt.com/page/{data['order_id']}"
            answer = {"response_status": "success", "checkout_url": url}
        else:
            assert request.url.path == "/api/status/order_id"
            answer = self.orders[data["order_id"]]
        return httpx.Response(200, json={"response": answer})

    def set(self, order, **changes) -> None:
        self.orders[str(order.payment_ref)].update(changes)

    def pay(self, order, **changes) -> None:
        amount = self.orders[str(order.payment_ref)]["amount"]
        self.set(order, **({"order_status": "approved", "actual_amount": amount} | changes))
