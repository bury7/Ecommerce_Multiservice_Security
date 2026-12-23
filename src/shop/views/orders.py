import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from shop.models import Order
from shop.services import cart, orders, payments

logger = logging.getLogger(__name__)


@require_http_methods(["GET", "POST"])
@login_required
def checkout(request: HttpRequest) -> HttpResponse:
    # A GET arrives here only after the login page sends the customer back.
    if request.method == "GET" or not cart.lines(request.session):
        return redirect("cart")
    unpaid = Order.objects.filter(user=request.user, status=Order.Status.PENDING).first()
    if unpaid:
        orders.refresh(unpaid)
    try:
        order = orders.place(request.user.pk, request.session)
    except orders.OutOfStock as error:
        messages.error(request, str(error))
        return redirect("cart")
    except orders.UnpaidOrderExists:
        messages.error(request, "Pay for this order or cancel it before you place a new one.")
        unpaid = get_object_or_404(Order, user=request.user, status=Order.Status.PENDING)
        return redirect("order", order_id=unpaid.pk)
    return_url = settings.SITE_URL + reverse("order", args=[order.pk])
    try:
        order.payment_ref, order.payment_url = payments.create_page(order, return_url)
    except payments.PaymentError as error:
        logger.warning("order %s: no payment page: %s", order.pk, error)
        orders.release(order)
        messages.error(request, "The payment service is not responding. Please try again.")
        return redirect("cart")
    order.save(update_fields=["payment_ref", "payment_url"])
    cart.clear(request.session)
    return redirect(order.payment_url)


@require_safe
@never_cache
@login_required
def order_list(request: HttpRequest) -> HttpResponse:
    mine = Order.objects.filter(user=request.user)
    for order in mine.filter(status=Order.Status.PENDING):
        orders.refresh(order)
    return render(request, "shop/orders.html", {"orders": mine})


@require_safe
@never_cache
@login_required
def order_detail(request: HttpRequest, order_id: int) -> HttpResponse:
    order = _own_order(request, order_id)
    context = {
        "payment": orders.refresh(order),
        "order": order,
        "charge": payments.charge(order.total),
    }
    return render(request, "shop/order.html", context)


@require_POST
@login_required
def order_pay(request: HttpRequest, order_id: int) -> HttpResponse:
    order = _own_order(request, order_id)
    orders.refresh(order)
    if order.status == Order.Status.PENDING and order.payment_url:
        return redirect(order.payment_url)
    return redirect("order", order_id=order.pk)


@require_POST
@login_required
def order_cancel(request: HttpRequest, order_id: int) -> HttpResponse:
    order = _own_order(request, order_id)
    orders.cancel(order)
    if order.status == Order.Status.PENDING:
        messages.error(request, "The order could not be cancelled right now. Please try again.")
    return redirect("order", order_id=order.pk)


def _own_order(request: HttpRequest, order_id: int) -> Order:
    return get_object_or_404(Order, pk=order_id, user=request.user)
