"""What every page shares: the design system, the theme switch and the header."""

import pytest

pytestmark = pytest.mark.django_db
SEARCH = 'role="search"'


@pytest.mark.parametrize("url", ["/", "/accounts/login/", "/admin/login/"])
def test_shop_and_admin_share_the_design_system_and_theme_switch(client, url):
    page = client.get(url).text
    assert "shop/design-system.css" in page
    assert "admin/js/theme.js" in page
    assert page.count('class="theme-toggle"') == 1


@pytest.mark.parametrize("url", ["/", "/product/security-key/", "/cart/"])
def test_search_is_offered_while_shopping(seeded, client, url):
    assert SEARCH in client.get(url).text


@pytest.mark.parametrize("url", ["/accounts/login/", "/accounts/register/"])
def test_account_pages_have_no_search(client, url):
    assert SEARCH not in client.get(url).text


@pytest.mark.parametrize("url", ["/accounts/login/", "/accounts/register/", "/admin/login/"])
def test_password_can_be_shown_on_every_page_that_asks_for_one(client, url):
    page = client.get(url).text
    assert 'type="password"' in page and "shop/password.js" in page
