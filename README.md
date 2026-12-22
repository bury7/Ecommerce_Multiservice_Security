# Keyhole

A small online shop for security gadgets, built with Django and SQLite. It is coursework for
"Security of e-commerce and multiservice systems": build a shop, attack it, fix it, attack it again.

Payments use Stripe's test mode. No real money moves and nothing is shipped.

## Run it

With Docker, using production settings:

```sh
docker compose up --build
```

Without Docker, for development:

```sh
uv sync
export DEBUG=1 DEMO_CUSTOMER_PASSWORD=local-customer-1 DEMO_ADMIN_PASSWORD=local-admin-1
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
| `STRIPE_SECRET_KEY` | A Stripe **test** key. The app refuses to start with a live one. |
| `SITE_URL` | Public address, for example `https://shop.example.com`. `https` turns on secure cookies and HSTS. |
| `DEMO_CUSTOMER_PASSWORD`, `DEMO_ADMIN_PASSWORD` | Passwords of the demo accounts. Set again at every start. |
| `DATABASE_PATH` | SQLite file. In Docker it is `/data/db.sqlite3`. |
| `DEBUG` | `1` for development only. |

For Docker, put `STRIPE_SECRET_KEY=...` in a file named `.env` next to `compose.yaml`. Git ignores it.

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
