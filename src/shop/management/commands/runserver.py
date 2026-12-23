from django.contrib.staticfiles.management.commands.runserver import Command as RunServer
from django.core.management.base import CommandError


class Command(RunServer):
    default_port = "8001"

    def handle(self, *args, **options):
        if options["addrport"] not in (None, "8001", "127.0.0.1:8001") or options["use_ipv6"]:
            raise CommandError("The lab requires 127.0.0.1:8001.")
        super().handle(*args, **options)
