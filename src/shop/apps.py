from django.apps import AppConfig

# Not "import AdminConfig": Django would take it for this app's own configuration.
from django.contrib.admin import apps as admin_apps


class ShopConfig(AppConfig):
    name = "shop"

    def ready(self) -> None:
        from shop import security_log  # noqa: F401


class ShopAdminConfig(admin_apps.AdminConfig):
    default = False
    default_site = "shop.admin_site.ShopAdminSite"
