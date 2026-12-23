from typing import cast

from django.contrib.admin import AdminSite
from django.contrib.auth.models import User
from django.db.models import Sum
from django.http import HttpRequest
from django.template.response import TemplateResponse

from shop.models import Order, Product

LOW_STOCK = 5


class ShopAdminSite(AdminSite):
    site_header = site_title = "Keyhole admin"
    index_title = "Overview"

    def index(self, request: HttpRequest, extra_context: dict | None = None) -> TemplateResponse:
        context, user = extra_context or {}, cast(User, request.user)
        if user.has_perm("shop.view_order"):
            paid = Order.objects.filter(status=Order.Status.PAID)
            context |= {
                "paid": paid.count(),
                "income": paid.aggregate(sum=Sum("total"))["sum"] or 0,
                "waiting": Order.objects.filter(status=Order.Status.PENDING).count(),
            }
        if user.has_perm("shop.view_product"):
            context["low_stock"] = Product.objects.filter(is_active=True, stock__lt=LOW_STOCK)
        return super().index(request, context)
