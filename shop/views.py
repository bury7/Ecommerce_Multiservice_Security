from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from shop import cart
from shop.forms import QuantityForm, ReviewForm, SearchForm
from shop.models import Product, Review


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
        q = form.cleaned_data["q"]
        products = Product.objects.filter(
            Q(name__icontains=q) | Q(description__icontains=q), is_active=True
        )
    return render(
        request, "shop/catalogue.html", {"products": products, "q": request.GET.get("q", "")}
    )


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
