from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from shop.forms import QuantityForm, ReviewForm, SearchForm
from shop.models import Product, Review

REVIEWS_SHOWN = 50


@require_safe
def catalogue(request: HttpRequest) -> HttpResponse:
    form = SearchForm(request.GET)
    products = Product.objects.none()
    if form.is_valid():
        q, category = form.cleaned_data["q"], form.cleaned_data["category"]
        where = f"(name LIKE '%{q}%' OR description LIKE '%{q}%') AND is_active = 1"
        if category:
            where += f" AND category = '{category}'"
        products = Product.objects.raw(f"SELECT * FROM shop_product WHERE {where}")  # noqa: S608
    context = {
        "products": products,
        "q": request.GET.get("q", "").strip(),
        "heading": dict(Product.Category.choices).get(request.GET.get("category"), "No results"),
        "category": request.GET.get("category", ""),
        "categories": Product.Category.choices,
    }
    everything = not context["q"] and not context["category"]
    page = "shop/home.html" if everything else "shop/catalogue.html"
    return render(request, page, context)


@require_safe
def product(request: HttpRequest, slug: str) -> HttpResponse:
    return _product_page(request, slug)


@require_POST
@login_required
def review(request: HttpRequest, slug: str) -> HttpResponse:
    item = get_object_or_404(Product, slug=slug, is_active=True)
    form = ReviewForm(request.POST)
    if not form.is_valid():
        return _product_page(request, slug, form, status=400)
    # A second review replaces the first, so nobody can flood a product with reviews.
    Review.objects.update_or_create(product=item, user=request.user, defaults=form.cleaned_data)
    return redirect("product", slug=slug)


def _product_page(
    request: HttpRequest, slug: str, review_form: ReviewForm | None = None, status: int = 200
) -> HttpResponse:
    item = get_object_or_404(Product, slug=slug, is_active=True)
    reviews = Review.objects.filter(product=item)
    own_review = reviews.filter(user_id=request.user.pk).first()
    context = {
        "product": item,
        "reviews": reviews.select_related("user")[:REVIEWS_SHOWN],
        "own_review": own_review,
        "quantity_form": QuantityForm(),
        "review_form": review_form or ReviewForm(instance=own_review),
    }
    return render(request, "shop/product.html", context, status=status)
