"""The cart keeps product IDs and quantities in the session. Prices come from the database."""

from decimal import Decimal

from django.contrib.sessions.backends.base import SessionBase

from shop.models import Product

MAX_QUANTITY = 10  # Low, so that one customer cannot easily reserve all the stock.


def add(session: SessionBase, product_id: int, quantity: int, price: str | None = None) -> None:
    items = session.get("cart", {})
    key = str(product_id)
    items[key] = min(items.get(key, 0) + quantity, MAX_QUANTITY)
    session["cart"] = items
    if price:
        session["cart_prices"] = session.get("cart_prices", {}) | {key: price}


def remove(session: SessionBase, product_id: int) -> None:
    items = session.get("cart", {})
    items.pop(str(product_id), None)
    session["cart"] = items


def lines(session: SessionBase) -> list[tuple[Product, int]]:
    items = session.get("cart", {})
    prices = session.get("cart_prices", {})
    products = Product.objects.filter(pk__in=items, is_active=True)
    for product in products:
        if str(product.pk) in prices:
            product.price = Decimal(prices[str(product.pk)])
    found = [(product, min(items[str(product.pk)], MAX_QUANTITY)) for product in products]
    if len(found) != len(items):  # Forget products that are no longer on sale.
        session["cart"] = {str(product.pk): quantity for product, quantity in found}
    return found


def total(lines: list[tuple[Product, int]]) -> Decimal:
    return sum((product.price * quantity for product, quantity in lines), Decimal(0))


def clear(session: SessionBase) -> None:
    session["cart"] = {}
