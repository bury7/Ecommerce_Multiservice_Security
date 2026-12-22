import os

from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand

from shop.models import Product

PRODUCTS = [
    ("security-key", "Security key", "1450.00", 12, "sign-in", "key",
     "A USB-C key that signs you in with one touch. Phishing sites can't copy it."),
    ("backup-key", "Backup key", "990.00", 8, "sign-in", "spare",
     "The one you keep in a drawer, for the day you lose the first one."),
    ("webcam-cover", "Webcam cover", "120.00", 60, "privacy", "cover",
     "A sliding cover 0.7 mm thick. Your laptop still closes."),
    ("data-blocker", "USB data blocker", "260.00", 35, "privacy", "blocker",
     "Charges your phone from a public port and leaves the data pins unconnected."),
    ("cable-lock", "Laptop cable lock", "780.00", 15, "locks", "cable",
     "Two metres of steel cable for libraries, cafes and open offices."),
    ("card-wallet", "RFID-blocking wallet", "640.00", 20, "privacy", "wallet",
     "Holds six cards. The lining stops contactless readers."),
    ("password-notebook", "Password notebook", "180.00", 40, "sign-in", "notebook",
     "Paper can't be hacked remotely. Keep it at home."),
    ("padlock", "Practice padlock", "350.00", 3, "locks", "padlock",
     "A clear body, so you can watch the pins move while you learn."),
]  # fmt: skip
ADMIN_PERMISSIONS = [
    "add_product",
    "change_product",
    "view_product",
    "view_order",
    "view_orderitem",
    "view_review",
    "delete_review",
]


class Command(BaseCommand):
    help = "Create the demo products, the shop admin role and the two demo accounts."

    def handle(self, *args, **options) -> None:
        for slug, name, price, stock, category, art, description in PRODUCTS:
            Product.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "price": price,
                    "stock": stock,
                    "category": category,
                    "art": art,
                    "description": description,
                },
            )
        group, _ = Group.objects.get_or_create(name="Shop admin")
        group.permissions.set(
            Permission.objects.filter(
                content_type__app_label="shop", codename__in=ADMIN_PERMISSIONS
            )
        )
        self.account("customer", "DEMO_CUSTOMER_PASSWORD")
        admin = self.account("shopadmin", "DEMO_ADMIN_PASSWORD", is_staff=True)
        if admin:
            admin.groups.set([group])

    def account(self, username: str, variable: str, is_staff: bool = False) -> User | None:
        password = os.environ.get(variable)
        if not password:
            self.stdout.write(f"{variable} is not set, skipping the {username} account")
            return None
        user, _ = User.objects.get_or_create(username=username)
        user.is_staff = is_staff
        if not user.check_password(password):
            user.set_password(password)
        user.save()
        return user
