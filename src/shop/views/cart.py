from django.contrib import messages
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from shop.forms import QuantityForm
from shop.models import Product
from shop.services import cart, payments


@require_safe
def show_cart(request: HttpRequest) -> HttpResponse:
    lines = cart.lines(request.session)
    total = cart.total(lines)
    context = {
        "lines": [(item, n, item.price * n) for item, n in lines],
        "total": total,
        "charge": payments.charge(total),
    }
    return render(request, "shop/cart.html", context)


@require_POST
def cart_add(request: HttpRequest, product_id: int) -> HttpResponse:
    item = get_object_or_404(Product, pk=product_id, is_active=True)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest(f"Quantity must be from 1 to {cart.MAX_QUANTITY}.")
    cart.add(request.session, item.pk, form.cleaned_data["quantity"], request.POST.get("price"))
    messages.success(request, f"{item.name} is in your cart.")
    return redirect("cart")


@require_POST
def cart_remove(request: HttpRequest, product_id: int) -> HttpResponse:
    cart.remove(request.session, product_id)
    return redirect("cart")
