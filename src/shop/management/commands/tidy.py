from django.core.management import call_command
from django.core.management.base import BaseCommand

from shop.services import orders


class Command(BaseCommand):
    help = "Return the stock of abandoned orders and delete old sessions and login records."

    def handle(self, *args, **options) -> None:
        orders.release_abandoned()
        call_command("clearsessions")
        call_command("axes_reset_logs", age=30, stdout=self.stdout)
