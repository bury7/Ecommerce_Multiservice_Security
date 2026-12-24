"""A10 PoC: a failed payment-page creation leaks reserved stock.

Simulates a payment-provider outage during checkout (fault injection), then
checks whether the reserved stock is returned. On the vulnerable build it is
not (open_payment drops release() on PaymentError); on the fixed build it is.
"""

from unittest.mock import patch

from django.contrib.auth.models import User

from shop.models import Product
from shop.services import cart, orders, payments

prod = Product.objects.filter(stock__gte=1, is_active=True).first()
start = prod.stock
user = User.objects.get(username="customer")

# Release any leftover pending orders so place() proceeds (keeps the PoC re-runnable).
for leftover in Order.objects.filter(user=user, status=Order.Status.PENDING):
    orders.release(leftover)
prod.refresh_from_db()
start = prod.stock

# Reserve one unit by placing an order (status PENDING).
session = {"cart": {str(prod.pk): 1}}
lines = cart.lines(session)
order = orders.place(user.pk, session, str(cart.total(lines)))
prod.refresh_from_db()
reserved = prod.stock

# The payment provider is down: create_page raises during open_payment.
with patch("shop.services.payments.create_page", side_effect=payments.PaymentError("provider down")):
    try:
        orders.open_payment(order, "http://127.0.0.1:8001/x/")
    except payments.PaymentError:
        pass

prod.refresh_from_db()
after = prod.stock
print(f"PRODUCT={prod.name!r}")
print(f"stock_start={start}  after_reserve={reserved}  after_FAILED_payment={after}")
print("RESULT:", "STOCK LEAKED - reserved unit not released" if after < start else "stock released OK")
