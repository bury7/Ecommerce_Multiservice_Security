# Keyhole

An online shop for security and network hardware, built with Django and SQLite. The project
is about its security: build a shop, attack it, fix it, attack it again.

Payments go through NovaPay's public test merchant, which takes only
[dummy cards](https://novapay.readme.io/reference/testing-data):

| Card | Expiry | CVV | Result |
|---|---|---|---|
| `5269 6190 0100 0233` | 03/31 | 142 | paid |
| `4134 1700 0001 3088` | 11/24 | 045 | declined |

From 500 UAH up NovaPay asks for 3-D Secure, which these cards cannot pass. So the shop charges
1% of an order's total (`TEST_SHARE` in `src/shop/services/payments.py`) and checks that exact amount.

Payments need NovaPay's test key. Copy the merchant's private key (`Приватний ключ мерчанта`) from
[NovaPay's docs](https://novapay.readme.io/reference/authentication) into `novapay_test_key.pem`, which
git ignores. Without it the shop runs, but checkout says the payment service is not responding.

## Run it

With Docker, using production settings:

```sh
NOVAPAY_PRIVATE_KEY="$(cat novapay_test_key.pem)" docker compose up --build
```

Without Docker, for development:

```sh
uv sync
export DEBUG=1 DEMO_CUSTOMER_PASSWORD=local-customer-1 DEMO_ADMIN_PASSWORD=local-admin-1
export NOVAPAY_PRIVATE_KEY="$(cat novapay_test_key.pem)"
uv run python src/manage.py migrate
uv run python src/manage.py seed
uv run python src/manage.py runserver
```

Open http://localhost:8000. The local accounts are `customer` / `local-customer-1` and
`shopadmin` / `local-admin-1`. The hosted site uses different passwords.

## Settings

| Variable | Meaning |
|---|---|
| `SECRET_KEY` | Django's signing key. Required unless `DEBUG=1`. |
| `NOVAPAY_PRIVATE_KEY` | The merchant key in PEM format. One line with `\n` works too. |
| `SITE_URL` | Public address, for example `https://shop.example.com`. `https` turns on secure cookies and HSTS. |
| `DEMO_CUSTOMER_PASSWORD`, `DEMO_ADMIN_PASSWORD` | Passwords of the demo accounts. Set again at every start. |
| `DATABASE_PATH` | SQLite file. In Docker it is `/data/db.sqlite3`. |
| `DEBUG` | `1` for development only. |

## Roles

| | Customer | Shop admin |
|---|---|---|
| Buy, review, see own orders | yes | yes |
| Add and change products | no | yes |
| See all orders, delete reviews | no | yes |
| Manage users, change orders | no | no |

## Layout

```
src/config/          settings, URLs, WSGI
src/shop/views/      one module per area: catalogue, cart, orders, accounts
src/shop/services/   cart, order and payment logic, with no HTML or forms
src/shop/templates/  pages, and the admin's look
src/shop/static/     styles, font and product pictures
tests/               pytest suite with an in-memory NovaPay
tools/               the Blender script that draws the product pictures
docker/              container start-up
```

The site has no JavaScript of its own. The pictures are renders of our own models. To draw them again:
`uv run --no-project --python 3.13 --with bpy==5.3.1 tools/render_products.py`.

## Checks

`uv run pytest`, `uv run ruff check .`, `uv run ty check`. CI also runs bandit, semgrep, pip-audit,
Django's deploy check and a container start. Railway deploys `main` only when CI passes.
