import pytest
from django.test import Client
from django.urls import reverse

from shop import cart
from shop.models import Product, Review

pytestmark = pytest.mark.django_db
XSS = "<script>alert(1)</script>"


@pytest.fixture
def product(seeded):
    return Product.objects.get(slug="security-key")


def add(client, product, **data):
    return client.post(reverse("cart-add", args=[product.pk]), {"quantity": 1} | data)


def test_catalogue_lists_active_products(client, product):
    Product.objects.filter(slug="padlock").update(is_active=False)
    page = client.get("/").text
    assert "Security key" in page and "Practice padlock" not in page


def test_search_filters_by_name_or_description(client, product):
    page = client.get("/", {"q": "PHISHING"}).text
    assert "Security key" in page and "Webcam cover" not in page


@pytest.mark.parametrize("q", ["' OR 1=1 --", "%", "\x00", "x" * 5000])
def test_search_treats_input_as_text(client, product, q):
    response = client.get("/", {"q": q})
    assert response.status_code == 200
    assert not response.context["products"]


def test_search_term_is_escaped(client, product):
    assert XSS not in client.get("/", {"q": XSS}).text


def test_review_is_escaped(customer, product):
    response = customer.post(reverse("review", args=[product.slug]), {"text": XSS}, follow=True)
    assert "&lt;script&gt;alert(1)" in response.text and XSS not in response.text


def test_review_needs_login(client, product):
    response = client.post(reverse("review", args=[product.slug]), {"text": "hi"})
    assert response.status_code == 302 and "/accounts/login/" in response["Location"]
    assert not Review.objects.exists()


@pytest.mark.parametrize("text", ["", "   ", "x" * 1001])
def test_review_rejects_bad_text(customer, product, text):
    response = customer.post(reverse("review", args=[product.slug]), {"text": text})
    assert response.status_code == 400
    assert not Review.objects.exists()


def test_cart_adds_up_quantities_and_total(client, product):
    add(client, product, quantity=2)
    add(client, product, quantity=1)
    assert cart.lines(client.session) == [(product, 3)]
    assert cart.total(client.session) == product.price * 3
    assert "4,350.00" in client.get("/cart/").text


@pytest.mark.parametrize("quantity", ["0", "-1", "abc", "", "1.5", str(10**9), "9" * 5000])
def test_cart_rejects_bad_quantity(client, product, quantity):
    add(client, product, quantity=1)
    assert add(client, product, quantity=quantity).status_code == 400
    assert cart.lines(client.session) == [(product, 1)]


def test_cart_never_exceeds_99_of_one_product(client, product):
    add(client, product, quantity=99)
    add(client, product, quantity=99)
    assert cart.lines(client.session) == [(product, 99)]


def test_cart_ignores_posted_price(client, product):
    add(client, product, price="1")
    assert cart.total(client.session) == product.price


def test_remove_from_cart(client, product):
    add(client, product)
    client.post(reverse("cart-remove", args=[product.pk]))
    assert cart.lines(client.session) == []


def test_removing_a_missing_product_is_harmless(client, product):
    assert client.post(reverse("cart-remove", args=[999])).status_code == 302


def test_inactive_product_is_gone_everywhere(client, product):
    add(client, product)
    Product.objects.filter(pk=product.pk).update(is_active=False)
    assert client.get(reverse("product", args=[product.slug])).status_code == 404
    assert add(client, product).status_code == 404
    assert cart.lines(client.session) == []


def test_cart_changes_need_post(client, product):
    assert client.get(reverse("cart-add", args=[product.pk])).status_code == 405
    assert client.get(reverse("cart-remove", args=[product.pk])).status_code == 405


def test_cart_changes_need_csrf_token(product):
    client = Client(enforce_csrf_checks=True)
    assert add(client, product).status_code == 403


def test_empty_cart_page(client, db):
    assert "Your cart is empty" in client.get("/cart/").text


def test_category_filter_works_together_with_search(client, product):
    page = client.get("/", {"category": "locks"})
    assert {p.slug for p in page.context["products"]} == {"padlock", "cable-lock"}
    page = client.get("/", {"category": "locks", "q": "steel"})
    assert [p.slug for p in page.context["products"]] == ["cable-lock"]


def test_unknown_category_shows_nothing(client, product):
    response = client.get("/", {"category": "' OR 1=1 --"})
    assert response.status_code == 200
    assert not response.context["products"]
