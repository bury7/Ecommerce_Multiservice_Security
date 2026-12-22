# Keyhole

A small online shop for security gadgets, built with Django and SQLite. The project
is about its security: build a shop, attack it, fix it, attack it again.

Payments use NovaPay's public test merchant. No real money moves and nothing is shipped.
[NovaPay's dummy cards](https://novapay.readme.io/reference/testing-data):

| Card | Expiry | CVV | Result |
|---|---|---|---|
| `5269 6190 0100 0233` | 03/31 | 142 | paid |
| `4134 1700 0001 3088` | 11/24 | 045 | declined |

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
uv run python manage.py migrate
uv run python manage.py seed
uv run python manage.py runserver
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

## Checks

`uv run pytest`, `uv run ruff check .`, `uv run ty check`. CI also runs bandit, semgrep, pip-audit,
Django's deploy check and a container start. Railway deploys `main` only when CI passes.
