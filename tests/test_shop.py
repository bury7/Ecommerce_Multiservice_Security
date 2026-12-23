import pytest
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.test import Client
from django.urls import reverse

from shop.models import Product, Review
from shop.services import cart

pytestmark = pytest.mark.django_db
XSS = "<script>alert(1)</script>"


@pytest.fixture
def product(seeded):
    return Product.objects.get(slug="security-key")


def add(client, product, **data):
    return client.post(reverse("cart-add", args=[product.pk]), {"quantity": 1} | data)


def test_catalogue_lists_active_products(client, product):
    Product.objects.filter(slug="port-locks").update(is_active=False)
    page = client.get("/").text
    assert "Security key" in page and "USB port locks" not in page


def test_search_filters_by_name_or_description(client, product):
    page = client.get("/", {"q": "PHISHING"}).text
    assert "Security key" in page and "Faraday pouch" not in page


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


def test_customer_has_one_review_per_product(customer, product):
    url = reverse("review", args=[product.slug])
    customer.post(url, {"text": "Good"})
    customer.post(url, {"text": "Broke after a week"})
    assert [review.text for review in Review.objects.all()] == ["Broke after a week"]
    page = customer.get(reverse("product", args=[product.slug])).text
    assert page.count("Broke after a week") == 2  # the review and the form to change it


def test_product_page_shows_the_newest_reviews_only(customer, product):
    customer.post(reverse("review", args=[product.slug]), {"text": "My own old review"})
    users = User.objects.bulk_create(User(username=f"user{n}") for n in range(60))
    Review.objects.bulk_create(
        Review(product=product, user=user, text=f"Opinion {user.username}.") for user in users
    )
    page = customer.get(reverse("product", args=[product.slug]))
    assert page.text.count("Opinion user") == 50
    assert "Opinion user59." in page.text and "Opinion user0." not in page.text
    assert "My own old review" in page.text  # still in the form, ready to change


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
    assert cart.total(cart.lines(client.session)) == product.price * 3
    assert "4,470.00" in client.get("/cart/").text


@pytest.mark.parametrize("quantity", ["0", "-1", "abc", "", "1.5", str(10**9), "9" * 5000])
def test_cart_rejects_bad_quantity(client, product, quantity):
    add(client, product, quantity=1)
    assert add(client, product, quantity=quantity).status_code == 400
    assert cart.lines(client.session) == [(product, 1)]


def test_cart_never_exceeds_the_limit_of_one_product(client, product):
    add(client, product, quantity=cart.MAX_QUANTITY)
    add(client, product, quantity=cart.MAX_QUANTITY)
    assert cart.lines(client.session) == [(product, cart.MAX_QUANTITY)]


def test_cart_ignores_posted_price(client, product):
    add(client, product, price="1")
    assert cart.total(cart.lines(client.session)) == product.price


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
    page = client.get("/", {"category": "workshop"})
    slugs = {p.slug for p in page.context["products"]}
    assert slugs == {"board-computer", "power-meter", "repair-kit"}
    page = client.get("/", {"category": "workshop", "q": "linux"})
    assert [p.slug for p in page.context["products"]] == ["board-computer"]


def test_unknown_category_shows_nothing(client, product):
    response = client.get("/", {"category": "' OR 1=1 --"})
    assert response.status_code == 200
    assert not response.context["products"]


def test_home_page_sells_everything_and_links_to_each_category(client, product):
    page = client.get("/").text
    for item in Product.objects.all():
        assert reverse("product", args=[item.slug]) in page
        assert reverse("cart-add", args=[item.pk]) in page
    for category in Product.Category.values:
        assert f'href="?category={category}"' in page


def test_sold_out_product_has_no_buy_button(client, product):
    Product.objects.filter(pk=product.pk).update(stock=0)
    page = client.get("/").text
    assert "Sold out" in page and reverse("cart-add", args=[product.pk]) not in page


def test_shop_shows_products_in_the_order_the_admin_chose(client, product):
    Product.objects.filter(slug="repair-kit").update(position=0)
    assert client.get("/").context["products"][0].slug == "repair-kit"


@pytest.mark.parametrize("name", [*Product.Art.values, *Product.Category.values])
def test_every_picture_exists(name):
    assert finders.find(f"shop/products/{name}.webp")


@pytest.mark.parametrize(
    ("query", "heading"),
    [
        ({"q": "  "}, "Keyhole."),
        ({"category": "network"}, "<h1>Networking</h1>"),
        ({"category": "bogus"}, "<h1>No results</h1>"),
    ],
)
def test_heading_matches_the_products_below_it(client, product, query, heading):
    assert heading in client.get("/", query).text


def test_cart_forgets_products_that_are_no_longer_on_sale(client, product):
    add(client, product)
    Product.objects.update(is_active=False)
    client.get("/cart/")
    assert client.session["cart"] == {}
