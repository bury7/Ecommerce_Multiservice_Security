"""Limits per address. Axes locks one account; this stops one address from trying many of them."""

from django.contrib.auth.backends import BaseBackend
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest

from config.ip import client_ip

# Much higher than the limit per account, because a whole campus can share one address.
LOGINS_PER_ADDRESS = 50
LOGIN_PERIOD = 15 * 60


def hit(name: str, request: HttpRequest, period: int) -> int:
    """Count this request and return how many its address has made in this period."""
    # shortcut: counted in this process's memory, use a shared cache with more than one worker.
    key = f"{name}:{client_ip(request)}"
    cache.add(key, 0, timeout=period)
    try:
        return cache.incr(key)
    except ValueError:  # The period ended just now.
        return 1


class AddressLimitBackend(BaseBackend):
    """Runs first, so a blocked address does not even cost a password check."""

    def authenticate(self, request: HttpRequest | None, **credentials) -> None:
        if request and hit("login", request, LOGIN_PERIOD) > LOGINS_PER_ADDRESS:
            # Axes' middleware then answers with the locked page.
            request.axes_locked_out = True  # ty: ignore[invalid-assignment]
            raise PermissionDenied
