import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.db.models import F
from django.urls import reverse

from shop.forms import ProductForm
from shop.models import Order, Product

pytestmark = pytest.mark.django_db
PRODUCTS = reverse("admin:shop_product_changelist")


@pytest.fixture
def sales(customer):
    user = User.objects.get(username="customer")
    Order.objects.create(user=user, status=Order.Status.PAID, total="1490.00")
    Order.objects.create(user=user, status=Order.Status.PAID, total="290.00")
    Order.objects.create(user=user, status=Order.Status.CANCELLED, total="8990.00")
    Order.objects.create(user=user, status=Order.Status.PENDING, total="590.00")


def test_admin_home_sums_up_sales_and_low_stock(sales, shopadmin):
    page = shopadmin.get("/admin/")
    assert "1,780.00 UAH" in page.text
    assert (page.context["paid"], page.context["waiting"]) == (2, 1)
    assert [p.slug for p in page.context["low_stock"]] == ["port-locks"]


def test_staff_without_permissions_see_no_figures(sales, client):
    user = User.objects.create_user("helper", password="helper-pass-77", is_staff=True)
    client.force_login(user, "django.contrib.auth.backends.ModelBackend")
    page = client.get("/admin/")
    assert page.status_code == 200
    assert "1,780.00" not in page.text and "USB port locks" not in page.text


def edit(client, before_saving=lambda: None, **data):
    form = client.get(PRODUCTS).context["cl"].formset
    fields = {"form-TOTAL_FORMS": len(form), "form-INITIAL_FORMS": len(form), "_save": "Save"}
    for row in form:
        fields |= {f"{row.prefix}-{name}": row[name].value() for name in row.fields}
        fields |= {row[name].html_initial_name: row[name].value() for name in row.fields}
        if row.instance.slug == "security-key":
            fields |= {f"{row.prefix}-{name}": value for name, value in data.items()}
    before_saving()
    client.post(PRODUCTS, fields)
    return Product.objects.get(slug="security-key")


def sell_one():
    Product.objects.filter(slug="security-key").update(stock=F("stock") - 1)


def test_price_and_stock_can_be_edited_in_the_list(shopadmin):
    product = edit(shopadmin, price="1600.00", stock=5)
    assert (str(product.price), product.stock) == ("1600.00", 5)


def test_saving_the_list_keeps_stock_sold_in_the_meantime(shopadmin):
    product = edit(shopadmin, sell_one, price="1600.00")
    assert (str(product.price), product.stock) == ("1600.00", 11)


def test_saving_the_list_keeps_another_admins_changes(shopadmin):
    def another_admin_saves():
        Product.objects.filter(slug="security-key").update(price="1200.00", is_active=False)

    product = edit(shopadmin, another_admin_saves, position=9)
    assert (str(product.price), product.is_active, product.position) == ("1200.00", False, 9)


@pytest.mark.django_db(transaction=True)
def test_list_is_checked_and_saved_in_one_transaction(shopadmin, monkeypatch):
    seen, clean_stock = [], ProductForm.clean_stock

    def spy(form):
        seen.append(connection.in_atomic_block)
        return clean_stock(form)

    monkeypatch.setattr(ProductForm, "clean_stock", spy)
    assert edit(shopadmin, stock=5).stock == 5
    assert seen and all(seen)


def test_new_stock_is_refused_when_it_was_based_on_an_old_number(shopadmin):
    product = edit(shopadmin, sell_one, stock=20, price="1600.00")
    assert (str(product.price), product.stock) == ("1490.00", 11)


def test_product_page_keeps_stock_sold_in_the_meantime(shopadmin):
    product = Product.objects.get(slug="security-key")
    url = reverse("admin:shop_product_change", args=[product.pk])
    form = shopadmin.get(url).context["adminform"].form
    fields = {name: form[name].value() for name in form.fields}
    fields |= {form[name].html_initial_name: value for name, value in fields.items()}
    sell_one()
    assert shopadmin.post(url, fields | {"price": "1600.00"}).status_code == 302
    product.refresh_from_db()
    assert (str(product.price), product.stock) == ("1600.00", 11)
    page = shopadmin.post(url, fields | {"stock": 20})
    assert "Reload the page" in page.text


def test_products_can_be_added(shopadmin):
    fields = {
        "name": "Hub",
        "slug": "hub",
        "description": "Four ports.",
        "price": "100",
        "stock": 4,
    }
    fields |= {"category": "network", "art": "box", "position": 50, "is_active": "on"}
    url = reverse("admin:shop_product_add")
    assert shopadmin.post(url, fields | {"initial-stock": 0}).status_code == 302
    assert Product.objects.get(slug="hub").stock == 4


def test_list_rejects_a_free_product(shopadmin):
    assert str(edit(shopadmin, price="0").price) == "1490.00"


@pytest.mark.parametrize("model", ["product", "order", "review"])
def test_lists_open(sales, shopadmin, model):
    assert shopadmin.get(reverse(f"admin:shop_{model}_changelist")).status_code == 200
