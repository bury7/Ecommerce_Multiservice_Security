"""Every change of an order's status happens here, and only while the order is still pending."""

import logging
from datetime import datetime, timedelta

from django.contrib.sessions.backends.base import SessionBase
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from shop import cart, payments
from shop.models import Order, OrderItem, Product

logger = logging.getLogger(__name__)
Status = Order.Status


class OutOfStock(Exception):
    pass


class UnpaidOrderExists(Exception):
    pass


def place(user_id: int | None, session: SessionBase) -> Order:
    """Create a pending order from the cart and reserve its stock."""
    _release_abandoned()
    try:
        with transaction.atomic():
            lines = cart.lines(session)
            total = cart.total(session)
            order = Order.objects.create(user_id=user_id, total=total)
            for product, quantity in lines:
                in_stock = Product.objects.filter(pk=product.pk, stock__gte=quantity)
                if not in_stock.update(stock=F("stock") - quantity):
                    raise OutOfStock(f"Only {product.stock} of {product.name} in stock.")
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    name=product.name,
                    unit_price=product.price,
                    quantity=quantity,
                )
    except IntegrityError:
        raise UnpaidOrderExists from None
    logger.info("order %s placed by user %s, total %s", order.pk, user_id, total)
    return order


def refresh(order: Order) -> None:
    """Ask Flitt what happened to a pending order. On any error it stays pending."""
    if order.status != Status.PENDING:
        return
    if not order.payment_url:
        # Checkout stopped before the customer got a payment page, so nobody can have paid.
        if _is_old(order):
            release(order)
        return
    try:
        payment = payments.get_status(order)
    except payments.PaymentError as error:
        logger.warning("order %s: payment check failed: %s", order.pk, error)
        return
    state = payment.get("order_status")
    if state == "approved":
        expected = (str(order.payment_ref), payments.cents(order), payments.CURRENCY)
        actual = (
            payment.get("order_id"),
            str(payment.get("actual_amount")),
            payment.get("currency"),
        )
        if actual != expected:
            logger.error("order %s: payment mismatch, got %s", order.pk, actual)
        elif _move(order, Status.PAID):
            logger.info("order %s paid", order.pk)
    elif state in ("expired", "reversed") or (state == "declined" and _is_old(order)):
        # A declined customer can try another card until the page expires.
        release(order)


def release(order: Order) -> None:
    """Cancel a pending order and return its stock, exactly once."""
    with transaction.atomic():
        if _move(order, Status.CANCELLED):
            for item in OrderItem.objects.filter(order=order):
                Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
            logger.info("order %s cancelled", order.pk)


def _move(order: Order, status: Order.Status) -> bool:
    changed = Order.objects.filter(pk=order.pk, status=Status.PENDING).update(status=status)
    order.refresh_from_db()
    return bool(changed)


def _cutoff() -> datetime:
    # One spare minute, because Flitt starts counting slightly after we do.
    return timezone.now() - timedelta(minutes=payments.LIFETIME_MINUTES + 1)


def _is_old(order: Order) -> bool:
    return order.created_at < _cutoff()


def _release_abandoned() -> None:
    """Return the stock of orders whose payment page has expired."""
    # shortcut: checks 5 old orders per checkout, use a scheduled job if abandoned orders pile up.
    for order in Order.objects.filter(status=Status.PENDING, created_at__lt=_cutoff())[:5]:
        refresh(order)
