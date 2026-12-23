import pytest
from django.contrib.auth.models import User
from django.urls import reverse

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


def edit(client, **data):
    form = client.get(PRODUCTS).context["cl"].formset
    fields = {"form-TOTAL_FORMS": len(form), "form-INITIAL_FORMS": len(form), "_save": "Save"}
    for row in form:
        fields |= {f"{row.prefix}-{name}": row[name].value() for name in row.fields}
        if row.instance.slug == "security-key":
            fields |= {f"{row.prefix}-{name}": value for name, value in data.items()}
    client.post(PRODUCTS, fields)
    return Product.objects.get(slug="security-key")


def test_price_and_stock_can_be_edited_in_the_list(shopadmin):
    product = edit(shopadmin, price="1600.00", stock=5)
    assert (str(product.price), product.stock) == ("1600.00", 5)


def test_list_rejects_a_free_product(shopadmin):
    assert str(edit(shopadmin, price="0").price) == "1490.00"


@pytest.mark.parametrize("model", ["product", "order", "review"])
def test_lists_open(sales, shopadmin, model):
    assert shopadmin.get(reverse(f"admin:shop_{model}_changelist")).status_code == 200
