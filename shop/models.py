from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models


class Product(models.Model):
    class Category(models.TextChoices):
        SIGN_IN = "sign-in", "Sign-in"
        PRIVACY = "privacy", "Privacy"
        LOCKS = "locks", "Locks"

    class Art(models.TextChoices):
        KEY = "key", "Security key"
        SPARE = "spare", "Spare key"
        COVER = "cover", "Webcam cover"
        BLOCKER = "blocker", "Data blocker"
        CABLE = "cable", "Cable lock"
        WALLET = "wallet", "Wallet"
        NOTEBOOK = "notebook", "Notebook"
        PADLOCK = "padlock", "Padlock"
        TAG = "tag", "Price tag"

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
    is_active = models.BooleanField(default=True)
    category = models.CharField(max_length=10, choices=Category.choices)
    art = models.CharField(max_length=10, choices=Art.choices, default=Art.TAG)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Review(models.Model):
    product = models.ForeignKey(Product, models.CASCADE, related_name="reviews")
    user = models.ForeignKey(User, models.CASCADE)
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.user} on {self.product}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for payment"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(User, models.PROTECT, related_name="orders")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    payment_ref = models.CharField(max_length=100, blank=True, editable=False)
    payment_url = models.URLField(max_length=500, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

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
