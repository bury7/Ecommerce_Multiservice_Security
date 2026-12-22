"""Log who logs in, who fails and who gets locked out. %r stops usernames forging log lines."""

import logging

from axes.signals import user_locked_out
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from config.ip import client_ip

logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def log_login(request, user, **kwargs) -> None:
    logger.info("login succeeded for %r from %s", user.get_username(), client_ip(request))


@receiver(user_login_failed)
def log_failure(credentials, request=None, **kwargs) -> None:
    if request:
        name = credentials.get("username", "")
        logger.warning("login failed for %r from %s", name, client_ip(request))


@receiver(user_locked_out)
def log_lockout(username, ip_address, **kwargs) -> None:
    logger.warning("login locked for %r from %s", username, ip_address)
