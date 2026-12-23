"""An in-memory NovaPay that replaces the network, so the real HTTP client code still runs."""

import json
from itertools import count

import httpx


class FakeNovaPay:
    def __init__(self) -> None:
        self.sessions: dict[str, dict] = {}
        self.failure: Exception | httpx.Response | None = None
        self.requests: list[httpx.Request] = []
        self.page = "https://qecom.novapay.ua/external/pay"
        self._ids = count(1)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.failure, Exception):
            raise self.failure
        if self.failure:
            return self.failure
        data = json.loads(request.content)
        path = request.url.path
        if path == "/v1/session":
            session_id = f"session-{next(self._ids)}"
            self.sessions[session_id] = {"id": session_id, "status": "created", "operations": []}
            return httpx.Response(200, json={"id": session_id})
        session = self.sessions[data["session_id"]]
        if path == "/v1/payment":
            assert data["amount"] == sum(p["price"] * p["count"] for p in data["products"])
            session["amount"] = f"{data['amount']:.2f}"
            operation = {"external_id": data["external_id"], "amount": session["amount"]}
            session["operations"].append(operation)
            return httpx.Response(200, json={"url": f"{self.page}?sid={session['id']}"})
        if path == "/v1/expire":
            if session["status"] not in ("created", "failed"):
                return httpx.Response(400, json={"code": "SessionNotFoundError"})
            session["status"] = "expired"
            return httpx.Response(200, text="null")
        assert path == "/v1/get-status"
        return httpx.Response(200, json=session)

    def set(self, order, **changes) -> None:
        self.sessions[order.payment_ref].update(changes)

    def pay(self, order, **changes) -> None:
        self.set(order, **({"status": "paid"} | changes))
