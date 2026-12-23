"""Axes locks one account from one address. This stops one address from trying many accounts."""

from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.signals import user_login_failed
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.dispatch import receiver
from django.http import HttpRequest

from config.ip import client_ip

# Higher than the limit per account, because a whole campus can share one address.
# shortcut: counted in this process's memory, use a shared cache with more than one worker.
FAILURES_PER_ADDRESS = 30
PERIOD = 15 * 60


def _counter(request: HttpRequest) -> str:
    return f"login-failures:{client_ip(request)}"


class AddressLimitBackend(BaseBackend):
    """Runs first, so a blocked address does not even cost a password check."""

    def authenticate(self, request: HttpRequest | None, **credentials) -> None:
        if request and cache.get(_counter(request), 0) >= FAILURES_PER_ADDRESS:
            # Axes' middleware then answers with the locked page.
            request.axes_locked_out = True  # ty: ignore[invalid-assignment]
            raise PermissionDenied


@receiver(user_login_failed)
def count_failure(request: HttpRequest | None = None, **kwargs) -> None:
    if request:
        cache.add(_counter(request), 0, timeout=PERIOD)
        cache.incr(_counter(request))
