from django.contrib import admin
from django.db import transaction
from django.templatetags.static import static
from django.utils.decorators import method_decorator
from django.utils.html import format_html

from shop.forms import ProductForm
from shop.models import Order, OrderItem, Product, Review


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("picture", "name", "category", "price", "stock", "position", "is_active")
    list_display_links = ("name",)
    list_editable = ("price", "stock", "position", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    form = ProductForm

    # The list is checked before Django opens its transaction, so a sale could slip in between.
    changelist_view = method_decorator(transaction.atomic)(admin.ModelAdmin.changelist_view)

    def get_changelist_form(self, request, **kwargs):
        return super().get_changelist_form(request, form=ProductForm, **kwargs)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field:
            field.show_hidden_initial = True  # So "changed" means changed by this admin.
        return field

    def save_model(self, request, obj, form, change) -> None:
        # Write only what the admin changed, so that a sale in the meantime is not undone.
        obj.save(update_fields=form.changed_data if change else None)

    @admin.display(description="")
    def picture(self, product: Product) -> str:
        source = static(f"shop/products/{product.art}.webp")
        return format_html('<img class="thumb" src="{}" alt="">', source)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "text", "created_at")
    list_filter = ("product",)
    search_fields = ("text", "user__username")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "user", "state", "total", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("=id", "user__username", "items__name")
    inlines = (OrderItemInline,)

    @admin.display(description="Order", ordering="id")
    def number(self, order: Order) -> str:
        return str(order)

    @admin.display(description="Status", ordering="status")
    def state(self, order: Order) -> str:
        badge = '<span class="status {}">{}</span>'
        return format_html(badge, order.status, order.get_status_display())
