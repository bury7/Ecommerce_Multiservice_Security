import os

from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str:
    """Trust X-Real-IP only behind Railway's proxy: elsewhere a client could forge it."""
    if "RAILWAY_ENVIRONMENT" in os.environ:
        return request.headers.get("X-Real-IP", request.META.get("REMOTE_ADDR", ""))
    return request.META.get("REMOTE_ADDR", "")
