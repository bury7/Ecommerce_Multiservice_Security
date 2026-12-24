# Keyhole — hardened shop

**Keyhole** is a small online shop (catalogue, cart, reviews, orders, a local
payment simulator) with two authenticated roles. This `main` branch is the
**secure, hardened build**: every flaw from the
[`main-vuln`](../../tree/main-vuln) training lab is patched, plus extra
defence-in-depth hardening on top.

The story in two branches:

| Branch | What it is |
|---|---|
| [`main-vuln`](../../tree/main-vuln) | the same app with the OWASP Top 10:2025 flaws planted and exploited |
| **`main`** | this build — all flaws fixed and hardened |

## Run locally

Served over HTTPS (self-signed certificate generated at startup):

```sh
docker compose --env-file /dev/null up --build     # https://127.0.0.1:8001
```

| Account | Password | Role |
|---|---|---|
| `customer` | `local-customer-1` | buy, review, see own orders |
| `shopadmin` | `local-admin-1` | + manage products, see all orders, delete reviews |

Binds to `127.0.0.1` only and refuses to start when `RAILWAY_ENVIRONMENT` is set.
Stop with `docker compose --env-file /dev/null down`.

## What was fixed

Each OWASP Top 10:2025 finding from the lab, and how it's resolved here:

| OWASP 2025 | Fix |
|---|---|
| **A01** Broken Access Control | order views filter by `user=request.user` (others → 404) |
| **A02** Security Misconfiguration | `DEBUG=False`; generic error pages |
| **A03** Supply Chain | `gunicorn>=27.0.1` (CVE-2024-1135 patched) |
| **A04** Cryptographic Failures | PBKDF2 password hashing (Django default) |
| **A05** Injection — SQLi | product search uses the ORM (parametrized queries) |
| **A05** Injection — XSS | review output is escaped |
| **A05** Injection — CSP | `script-src` without `unsafe-inline` |
| **A06** Insecure Design | prices come from the catalogue, never the client |
| **A07** Authentication Failures | lockout keys on real `REMOTE_ADDR`, not `X-Forwarded-For` |
| **A09** Logging Failures | login success/failure/lockout are logged |
| **A10** Mishandling Exceptions | reserved stock is released when a payment fails |

## Extra hardening (beyond the fixes)

- **HTTPS + HSTS**, `Secure` / `HttpOnly` / `SameSite=Strict` cookies
- **Security headers** middleware: Content-Security-Policy, Permissions-Policy,
  Cross-Origin-Embedder-Policy, Cross-Origin-Resource-Policy,
  X-Permitted-Cross-Domain-Policies, X-Content-Type-Options, X-Frame-Options
- Uncommon HTTP methods rejected (`405`)
- RSA-3072 signing key for the payment simulator
- `django-axes` lockout after 5 failures per account/IP

## Evidence

- [`evidence/vuln/`](evidence/vuln) — the original findings against the lab
  (automated scans + manual PoCs).
- [`evidence/fix/`](evidence/fix) — re-tests against this hardened build showing
  each flaw is closed.

## Roles

| | Customer | Shop admin |
|---|---|---|
| Buy, review, see own orders | yes | yes |
| Add and change products | no | yes |
| See all orders, delete reviews | no | yes |
| Manage users | no | no |

## Dev checks

```sh
uv run --no-env-file pytest
uv run --no-env-file ruff check .
uv run --no-env-file ruff format --check .
uv run --no-env-file ty check
```
