from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models


class Product(models.Model):
    class Category(models.TextChoices):
        SECURITY = "security", "Security"
        NETWORK = "network", "Networking"
        WORKSHOP = "workshop", "Workshop"

    class Art(models.TextChoices):
        """The renders in static/shop/products, made by tools/render_products.py."""

        KEY = "key", "Security key"
        DRIVE = "drive", "Encrypted drive"
        BLOCKER = "blocker", "Data blocker"
        PORT_LOCK = "port-lock", "Port locks"
        POUCH = "pouch", "Faraday pouch"
        SCREEN = "screen", "Privacy screen"
        LABELS = "labels", "Labels"
        ROUTER = "router", "Router"
        SWITCH = "switch", "Switch"
        FIREWALL = "firewall", "Firewall"
        TESTER = "tester", "Cable tester"
        CRIMPER = "crimper", "Crimping tool"
        BOARD = "board", "Single-board computer"
        METER = "meter", "Power meter"
        TOOLS = "tools", "Repair kit"
        BOX = "box", "Plain box"

    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    price = models.DecimalField(
        "price, UAH",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1"))],
    )
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField("on sale", default=True)
    category = models.CharField(max_length=10, choices=Category.choices)
    art = models.CharField("picture", max_length=10, choices=Art.choices, default=Art.BOX)
    position = models.PositiveSmallIntegerField(
        default=100, help_text="Lower numbers come first. The first product gets the big tile."
    )

    class Meta:
        ordering = ("position", "name")

    def __str__(self) -> str:
        return self.name


class Review(models.Model):
    product = models.ForeignKey(Product, models.CASCADE, related_name="reviews")
    user = models.ForeignKey(User, models.CASCADE)
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = (
            models.UniqueConstraint(
                fields=["product", "user"], name="one_review_per_customer_and_product"
            ),
        )

    def __str__(self) -> str:
        return f"{self.user} on {self.product}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for payment"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(User, models.PROTECT, related_name="orders")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    total = models.DecimalField("total, UAH", max_digits=15, decimal_places=2)
    payment_ref = models.CharField(max_length=100, blank=True, editable=False)
    payment_url = models.URLField(max_length=500, blank=True, editable=False)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = (
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status="pending"),
                name="one_unpaid_order_per_user",
            ),
        )

    def __str__(self) -> str:
        return f"Order {self.pk}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, models.PROTECT)
    name = models.CharField(max_length=100)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveIntegerField()

    def __str__(self) -> str:
        return f"{self.quantity} x {self.name}"


class DemoPayment(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        FAILED = "failed", "Declined"
        PAID = "paid", "Paid"
        EXPIRED = "expired", "Expired"

    reference = models.UUIDField(primary_key=True)
    external_id = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CREATED)

    def __str__(self) -> str:
        return self.external_id
