import os

from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str:
    # Behind Railway's edge the real client address is in X-Real-IP. Trusting that
    # header anywhere else would let a client forge it and dodge the login lockout.
    if os.environ.get("RAILWAY_ENVIRONMENT"):
        return request.headers.get("X-Real-IP", request.META.get("REMOTE_ADDR", ""))
    return request.META.get("REMOTE_ADDR", "")
