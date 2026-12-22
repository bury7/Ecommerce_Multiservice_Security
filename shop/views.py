import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from shop import cart, orders, payments
from shop.forms import QuantityForm, ReviewForm, SearchForm
from shop.models import Order, Product, Review

logger = logging.getLogger(__name__)


@require_safe
def healthz(request: HttpRequest) -> HttpResponse:
    return HttpResponse("ok", content_type="text/plain")


@require_http_methods(["GET", "POST"])
def register(request: HttpRequest) -> HttpResponse:
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save(), backend="django.contrib.auth.backends.ModelBackend")
        return redirect("catalogue")
    return render(request, "registration/register.html", {"form": form})


@require_safe
def catalogue(request: HttpRequest) -> HttpResponse:
    form = SearchForm(request.GET)
    products = Product.objects.none()
    if form.is_valid():
        q, category = form.cleaned_data["q"], form.cleaned_data["category"]
        products = Product.objects.filter(
            Q(name__icontains=q) | Q(description__icontains=q), is_active=True
        )
        if category:
            products = products.filter(category=category)
    context = {
        "products": products,
        "q": request.GET.get("q", ""),
        "category": request.GET.get("category", ""),
        "categories": Product.Category.choices,
    }
    return render(request, "shop/catalogue.html", context)


@require_safe
def product(request: HttpRequest, slug: str) -> HttpResponse:
    return _product_page(request, slug, ReviewForm())


@require_POST
@login_required
def review(request: HttpRequest, slug: str) -> HttpResponse:
    item = get_object_or_404(Product, slug=slug, is_active=True)
    form = ReviewForm(request.POST, instance=Review(product=item, user=request.user))
    if not form.is_valid():
        return _product_page(request, slug, form, status=400)
    form.save()
    return redirect("product", slug=slug)


def _product_page(
    request: HttpRequest, slug: str, review_form: ReviewForm, status: int = 200
) -> HttpResponse:
    item = get_object_or_404(Product, slug=slug, is_active=True)
    context = {
        "product": item,
        "reviews": Review.objects.filter(product=item).select_related("user"),
        "quantity_form": QuantityForm(),
        "review_form": review_form,
    }
    return render(request, "shop/product.html", context, status=status)


@require_safe
def show_cart(request: HttpRequest) -> HttpResponse:
    context = {
        "lines": [(item, n, item.price * n) for item, n in cart.lines(request.session)],
        "total": cart.total(request.session),
    }
    return render(request, "shop/cart.html", context)


@require_POST
def cart_add(request: HttpRequest, product_id: int) -> HttpResponse:
    item = get_object_or_404(Product, pk=product_id, is_active=True)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest("Quantity must be a whole number from 1 to 99.")
    cart.add(request.session, item.pk, form.cleaned_data["quantity"])
    messages.success(request, f"{item.name} is in your cart.")
    return redirect("cart")


@require_POST
def cart_remove(request: HttpRequest, product_id: int) -> HttpResponse:
    cart.remove(request.session, product_id)
    return redirect("cart")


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
@login_required
def order_list(request: HttpRequest) -> HttpResponse:
    mine = Order.objects.filter(user=request.user)
    for order in mine.filter(status=Order.Status.PENDING):
        orders.refresh(order)
    return render(request, "shop/orders.html", {"orders": mine})


@require_safe
@login_required
def order_detail(request: HttpRequest, order_id: int) -> HttpResponse:
    order = _own_order(request, order_id)
    orders.refresh(order)
    return render(request, "shop/order.html", {"order": order})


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
