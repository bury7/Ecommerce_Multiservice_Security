from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from shop.views import accounts, cart, catalogue, health, orders, simulator

urlpatterns = [
    path("", catalogue.catalogue, name="catalogue"),
    path("product/<slug:slug>/", catalogue.product, name="product"),
    path("product/<slug:slug>/review/", catalogue.review, name="review"),
    path("cart/", cart.show_cart, name="cart"),
    path("cart/add/<int:product_id>/", cart.cart_add, name="cart-add"),
    path("cart/remove/<int:product_id>/", cart.cart_remove, name="cart-remove"),
    path("demo-payment/", simulator.demo_payment, name="demo-payment"),
    path("checkout/", orders.checkout, name="checkout"),
    path("orders/", orders.order_list, name="orders"),
    path("orders/<int:order_id>/", orders.order_detail, name="order"),
    path("orders/<int:order_id>/pay/", orders.order_pay, name="order-pay"),
    path("orders/<int:order_id>/cancel/", orders.order_cancel, name="order-cancel"),
    path("accounts/login/", LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/register/", accounts.register, name="register"),
    path("healthz", health.healthz, name="healthz"),
]
