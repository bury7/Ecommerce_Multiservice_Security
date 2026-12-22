"""An in-memory Stripe that replaces the network, so the real HTTP client code still runs."""

from itertools import count
from urllib.parse import parse_qs

import httpx


class FakeStripe:
    def __init__(self) -> None:
        self.sessions: dict[str, dict] = {}
        self.failure: Exception | httpx.Response | None = None
        self.requests: list[httpx.Request] = []
        self._ids = count(1)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.failure, Exception):
            raise self.failure
        if self.failure:
            return self.failure
        path = request.url.path.removeprefix("/v1/checkout/sessions").strip("/")
        if not path:
            return httpx.Response(200, json=self._create(request))
        session = self.sessions[path.removesuffix("/expire")]
        if path.endswith("/expire"):
            if session["status"] != "open":
                return httpx.Response(400, json={"error": {"message": "not open"}})
            session["status"] = "expired"
        return httpx.Response(200, json=session)

    def _create(self, request: httpx.Request) -> dict:
        form = {key: values[0] for key, values in parse_qs(request.content.decode()).items()}
        amount = 0
        index = 0
        while f"line_items[{index}][quantity]" in form:
            price = int(form[f"line_items[{index}][price_data][unit_amount]"])
            amount += price * int(form[f"line_items[{index}][quantity]"])
            index += 1
        session_id = f"cs_test_{next(self._ids)}"
        self.sessions[session_id] = {
            "id": session_id,
            "url": f"https://checkout.stripe.com/c/pay/{session_id}",
            "status": "open",
            "payment_status": "unpaid",
            "amount_total": amount,
            "currency": form["line_items[0][price_data][currency]"],
            "client_reference_id": form["client_reference_id"],
            "success_url": form["success_url"],
        }
        return self.sessions[session_id]

    def pay(self, session_id: str, **changes) -> None:
        paid = {"status": "complete", "payment_status": "paid"}
        self.sessions[session_id].update(paid | changes)
