from django.contrib import admin
from django.templatetags.static import static
from django.utils.html import format_html

from shop.models import Order, OrderItem, Product, Review


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("picture", "name", "category", "price", "stock", "position", "is_active")
    list_display_links = ("picture", "name")
    list_editable = ("price", "stock", "position", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="")
    def picture(self, product: Product) -> str:
        source = static(f"shop/products/{product.art}.webp")
        return format_html('<img class="thumb" src="{}" alt="Edit">', source)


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
        label = Order.Status(order.status).label
        return format_html('<span class="status {}">{}</span>', order.status, label)
