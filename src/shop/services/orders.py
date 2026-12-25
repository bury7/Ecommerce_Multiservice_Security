"""Every change of an order's status happens here, and only while the order is still pending."""

import logging
from datetime import datetime, timedelta

from django.contrib.sessions.backends.base import SessionBase
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from shop.models import Order, OrderItem, Product
from shop.services import cart, payments

logger = logging.getLogger(__name__)
Status = Order.Status


class EmptyCart(Exception):
    pass


class TotalChanged(Exception):
    pass


class OutOfStock(Exception):
    pass


class UnpaidOrderExists(Exception):
    pass


def place(user_id: int | None, session: SessionBase, seen_total: str) -> Order:
    """Create a pending order from the cart and reserve its stock.

    The customer agreed to seen_total. If a price has changed since, they have to agree again.
    """
    try:
        with transaction.atomic():
            lines = cart.lines(session)
            if not lines:
                raise EmptyCart
            total = cart.total(lines)
            if str(total) != seen_total:
                raise TotalChanged(f"The total is now {total:,} UAH. Check it before you pay.")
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
        if Order.objects.filter(user_id=user_id, status=Status.PENDING).exists():
            raise UnpaidOrderExists from None
        raise
    logger.info("order %s placed by user %s, total %s", order.pk, user_id, total)
    return order


def open_payment(order: Order, return_url: str) -> None:
    """Give the order a payment page. If that fails, the order is cancelled."""
    try:
        order.payment_ref, order.payment_url = payments.create_page(order, return_url)
    except payments.PaymentError:
        release(order)
        raise
    page = {"payment_ref": order.payment_ref, "payment_url": order.payment_url}
    if not Order.objects.filter(pk=order.pk, status=Status.PENDING).update(**page):
        # Cancelled in another tab while NovaPay was answering. Nobody has the page's address yet.
        payments.close_page(order)
        raise payments.PaymentError("the order was cancelled in the meantime")


def refresh(order: Order) -> str | None:
    """Ask NovaPay what happened to a pending order. On any error it stays pending.

    Returns NovaPay's own word for it, or "unreachable".
    """
    if order.status != Status.PENDING:
        return None
    state, abandoned = None, order.created_at < _cutoff()
    # Without a reference the customer never got a payment page, so nobody can have paid.
    if order.payment_ref:
        try:
            payment = payments.get_status(order)
        except payments.PaymentError as error:
            logger.warning("order %s: payment check failed: %s", order.pk, error)
            return "unreachable"
        if payment.get("id") != order.payment_ref:
            logger.error("order %s: payment mismatch, answer is about another one", order.pk)
            return "unreachable"
        state = payment.get("status")
        if state == "paid":
            if _matches(order, payment):
                if _move(order, Status.PAID):
                    logger.info("order %s paid", order.pk)
            else:
                logger.error("order %s: payment mismatch, got %r", order.pk, payment.get("amount"))
                # NovaPay cannot close a paid page, so free the stock without asking it.
                # An answer without operations is only incomplete, so wait for a full one.
                if abandoned and payment.get("operations"):
                    release(order)
            return state
    if state in ("expired", "voided"):
        release(order)
    elif abandoned:
        _close(order)
    return state


def cancel(order: Order) -> None:
    """Cancel a pending order, unless it turns out to be paid already."""
    if order.status == Status.PENDING and not _close(order):
        refresh(order)


def _close(order: Order) -> bool:
    """Close the payment page first, so that a cancelled order can no longer be paid."""
    if order.payment_ref:
        try:
            payments.close_page(order)
        except payments.PaymentError as error:
            logger.warning("order %s: payment page not closed: %s", order.pk, error)
            return False
    release(order)
    # Still pending: its payment page was opened just now, so close that one too.
    return order.status != Status.PENDING or _close(order)


def _matches(order: Order, payment: dict) -> bool:
    """The test merchant's key is public, so anyone could alter a payment. Check all of it."""
    amount = f"{payments.charge(order.total):.2f}"
    match payment:
        case {"amount": paid, "operations": [{"external_id": number, "amount": part}]}:
            return (paid, number, part) == (amount, payments.external_id(order), amount)
    return False


def release(order: Order) -> None:
    """Cancel a pending order and return its stock, exactly once.

    Does nothing if the order got a payment page that this copy of it does not know about.
    """
    with transaction.atomic():
        if _move(order, Status.CANCELLED):
            for item in OrderItem.objects.filter(order=order):
                Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
            logger.info("order %s cancelled", order.pk)


def _move(order: Order, status: Order.Status) -> bool:
    unchanged = Order.objects.filter(
        pk=order.pk, status=Status.PENDING, payment_ref=order.payment_ref
    )
    changed = unchanged.update(status=status)
    order.refresh_from_db()
    return bool(changed)


def _cutoff() -> datetime:
    return timezone.now() - timedelta(minutes=payments.LIFETIME_MINUTES)


def release_abandoned() -> None:
    """Return the stock of orders that nobody paid for in time. The tidy command runs this."""
    for order in Order.objects.filter(status=Status.PENDING, created_at__lt=_cutoff()):
        refresh(order)
