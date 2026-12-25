from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str:
    return request.headers.get("X-Forwarded-For", request.META.get("REMOTE_ADDR", ""))
