import os

from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand

from shop.models import Product

# In the order the home page shows them.
PRODUCTS = [
    ("security-key", "Security key", "1490.00", 12, "security", "key",
     "Sign in with one touch, over USB-C or NFC. Phishing sites can't copy it."),
    ("travel-router", "Travel VPN router", "3490.00", 9, "network", "router",
     "Puts every device you travel with behind your own VPN, even on hotel Wi-Fi."),
    ("encrypted-drive", "Encrypted USB drive", "2990.00", 14, "security", "drive",
     "Type a PIN on the drive to unlock it. Ten wrong tries wipe the data."),
    ("data-blocker", "USB data blocker", "290.00", 60, "security", "blocker",
     "Charge from any public port. The data pins aren't connected."),
    ("cable-tester", "Network cable tester", "590.00", 18, "network", "tester",
     "Checks all eight wires and shows which one is broken."),
    ("faraday-pouch", "Faraday pouch", "890.00", 25, "security", "pouch",
     "No Wi-Fi, mobile, Bluetooth or GPS while your phone is inside."),
    ("firewall", "Hardware firewall", "8990.00", 5, "network", "firewall",
     "Filters everything between your network and the internet. No fan, no noise."),
    ("security-labels", "Tamper-evident labels", "190.00", 80, "security", "labels",
     "A roll of 100. Once peeled off, a label can't be stuck back."),
    ("power-meter", "USB power meter", "690.00", 22, "workshop", "meter",
     "Shows volts, amps and watts while your device charges."),
    ("repair-kit", "Precision repair kit", "1490.00", 16, "workshop", "tools",
     "One driver and 36 bits for phones, laptops and everything small."),
    ("crimping-kit", "RJ45 crimping kit", "890.00", 11, "network", "crimper",
     "Make network cables in exactly the length you need. Connectors included."),
    ("board-computer", "Single-board computer", "3990.00", 10, "workshop", "board",
     "A whole Linux computer the size of a bank card, ready for your next lab."),
    ("privacy-screen", "Privacy screen", "1290.00", 20, "security", "screen",
     "You see your laptop as usual. The person next to you sees black."),
    ("port-locks", "USB port locks", "990.00", 3, "security", "port-lock",
     "Four plugs that close USB ports, and the only tool that takes them out."),
    ("managed-switch", "Managed switch", "2490.00", 7, "network", "switch",
     "Eight gigabit ports, with VLANs that keep guests away from your servers."),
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
        # Only into an empty shop: after that the catalogue belongs to the shop admin.
        if not Product.objects.exists():
            fields = ("slug", "name", "price", "stock", "category", "art", "description")
            Product.objects.bulk_create(
                Product(position=position, **dict(zip(fields, product, strict=True)))
                for position, product in enumerate(PRODUCTS, start=1)
            )
        group, _ = Group.objects.get_or_create(name="Shop admin")
        group.permissions.set(
            Permission.objects.filter(
                content_type__app_label="shop", codename__in=ADMIN_PERMISSIONS
            )
        )
        self.account("customer", "DEMO_CUSTOMER_PASSWORD")
        self.account("shopadmin", "DEMO_ADMIN_PASSWORD", is_staff=True).groups.set([group])

    def account(self, username: str, variable: str, is_staff: bool = False) -> User:
        """Without a password the account stays, switched off, so nobody else can take its name."""
        password = os.environ.get(variable)
        user, _ = User.objects.get_or_create(username=username)
        user.is_staff, user.is_active = is_staff, bool(password)
        if not password:
            self.stdout.write(f"{variable} is not set, the {username} account is switched off")
            user.set_unusable_password()
        elif not user.check_password(password):
            user.set_password(password)
        user.save()
        return user
