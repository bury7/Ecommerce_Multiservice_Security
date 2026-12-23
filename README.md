# Keyhole local lab

This branch runs a local copy of the shop for security regression tests. Use only fake data.
The payment screen simulates approval or decline for 1% of the order total. It uses no cards,
external services or merchant keys. Payment requests stay in the application and the simulator
stores its state in the lab database.

## Run locally

```sh
docker compose --env-file /dev/null up --build
```

Open http://127.0.0.1:8001. Sign in as `customer` with `local-customer-1` or as
`shopadmin` with `local-admin-1`. Register another test customer from the login screen if needed.
Choose a result at checkout and return to the order to see its status.

The Compose project is `keyhole-lab`. Only the host loopback address publishes port 8001.
The volume `keyhole-lab-data` stores `lab.sqlite3`. The app uses separate session and CSRF
cookies. Startup fails whenever `RAILWAY_ENVIRONMENT` is set, including an empty value.

```sh
docker compose --env-file /dev/null down
```

## Roles

| | Customer | Shop admin |
|---|---|---|
| Buy, review, see own orders | yes | yes |
| Add and change products | no | yes |
| See all orders, delete reviews | no | yes |
| Manage users, change orders | no | no |

## Checks

```sh
uv run --no-env-file pytest
uv run --no-env-file ruff check .
uv run --no-env-file ruff format --check .
uv run --no-env-file ty check
```
