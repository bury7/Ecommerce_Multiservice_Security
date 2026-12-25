# Keyhole — e-commerce security lab (OWASP Top 10:2025)

[![CI](https://github.com/bury7/Ecommerce_Multiservice_Security/actions/workflows/ci.yml/badge.svg)](https://github.com/bury7/Ecommerce_Multiservice_Security/actions/workflows/ci.yml)

![Keyhole home page](docs/images/home.png)

**Keyhole** is a small online shop — catalogue, cart, reviews, orders and a
NovaPay test checkout — with two authenticated roles (customer, shop admin).
This repository is a complete security exercise: build the app, plant the OWASP
Top 10:2025 vulnerabilities, penetration-test them, fix them, and re-test.

It ships as **two branches**. `main` is `main-vuln` plus the fixes:

| Branch | Build | URL |
|---|---|---|
| [`main-vuln`](../../tree/main-vuln) | vulnerable lab — all flaws planted & exploited | `http://127.0.0.1:8001` |
| [`main`](../../tree/main) | hardened — every flaw fixed | `https://127.0.0.1:8001` |

## The shop

- Catalogue with search and category filters, cart, orders, and one review per customer
- Two roles: a customer, and a shop admin with a separate dashboard
- Light and dark theme
- Django 6.1 on Python 3.14, SQLite, gunicorn, one Docker image

<table>
<tr><th>Product page</th><th>Admin dashboard</th></tr>
<tr>
<td valign="top"><img src="docs/images/product.png" width="430" alt="Product page with price, stock and Add to cart"></td>
<td valign="top"><img src="docs/images/admin.png" width="430" alt="Admin dashboard with revenue, unpaid orders and low stock"></td>
</tr>
</table>

### Paying with NovaPay

<table>
<tr><th>1. Cart and test card</th><th>2. NovaPay page</th></tr>
<tr>
<td valign="top"><img src="docs/images/cart.png" width="430" alt="Cart with the Pay button and the test card"></td>
<td valign="top"><img src="docs/images/novapay.png" width="300" alt="NovaPay payment page asking for 14.90 UAH"></td>
</tr>
<tr><th>3. Receipt</th><th>4. Paid order</th></tr>
<tr>
<td valign="top"><img src="docs/images/receipt.png" width="300" alt="NovaPay receipt: payment was successful"></td>
<td valign="top"><img src="docs/images/order.png" width="430" alt="Order 2 marked as Paid"></td>
</tr>
</table>

How the integration works ([`payments.py`](src/shop/services/payments.py),
[`orders.py`](src/shop/services/orders.py)):

1. Checkout creates the order at catalogue prices and reserves its stock.
2. The server opens a NovaPay session and payment. Every request is signed with
   RSA-SHA256. Card details are typed on NovaPay's page and never reach the shop.
3. The shop asks NovaPay for the payment status instead of trusting the browser's
   return. The order becomes **Paid** only if the session, the amount and the order
   number all match.
4. If the payment page cannot be opened, or nobody pays within 15 minutes, the order
   is cancelled and the stock goes back.

## Safety — NovaPay test environment

Both builds pay through NovaPay's public **test** environment: a shared test
merchant that takes only dummy cards, charges 1% of the total, and moves no real
money. Its signing key is NovaPay's published test key, read from
`NOVAPAY_PRIVATE_KEY` at run time and never committed.

Only the **hardened** `main` build is meant to be hosted — see [Deploy](#deploy).
The **vulnerable** `main-vuln` build is for local attack only: keep it bound to
`127.0.0.1` and never deploy it to a public host.

## Run

Vulnerable lab (`main-vuln`, HTTP) / hardened build (`main`, HTTPS, self-signed):

```sh
export NOVAPAY_PRIVATE_KEY="$(cat novapay_test_key.pem)"   # NovaPay's published test key
docker compose --env-file /dev/null up --build             # http(s)://127.0.0.1:8001
```

Browsing works without the key; only checkout needs it (without it, a payment
attempt fails cleanly and the order is cancelled).

| Account | Password | Role |
|---|---|---|
| `customer` | `local-customer-1` | buy, review, see own orders |
| `shopadmin` | `local-admin-1` | + manage products, see all orders, delete reviews |

Register another test customer from the login screen if needed. Stop with
`docker compose --env-file /dev/null down`.

## Deploy

The hardened `main` build runs on Railway, or any Docker host that sets `$PORT`.
Railway terminates TLS at its edge, so the container serves plain HTTP on `$PORT`
while Django still sets `Secure` cookies and HSTS behind the proxy. The full
step-by-step, with every environment variable, is in [`DEPLOY.md`](DEPLOY.md).

## The eleven vulnerabilities

Found and exploited on `main-vuln`, fixed on `main`:

| OWASP 2025 | Flaw | Location | Fix on `main` |
|---|---|---|---|
| **A01** Broken Access Control | IDOR — order pages don't check ownership | `src/shop/views/orders.py` | filter by `user=request.user` (others → 404) |
| **A02** Security Misconfiguration | `DEBUG=True` leaks tracebacks & settings | `src/config/settings.py` | `DEBUG=False`, generic errors |
| **A03** Supply Chain | gunicorn `21.2.0` (CVE-2024-1135) | `pyproject.toml` | `gunicorn>=27.0.1` |
| **A04** Cryptographic Failures | passwords hashed with MD5 | `src/config/settings.py` | PBKDF2 (Django default) |
| **A05** Injection | SQL injection in product search | `src/shop/views/catalogue.py` | ORM (parametrized) |
| **A05** Injection | stored XSS in reviews | `templates/shop/product.html` | output escaped |
| **A05** Injection | CSP allows `unsafe-inline` | `src/config/settings.py` | no `unsafe-inline` |
| **A06** Insecure Design | cart trusts a client-supplied price | `src/shop/services/cart.py` | catalogue price only |
| **A07** Authentication Failures | lockout trusts `X-Forwarded-For` | `src/config/ip.py` | real `REMOTE_ADDR` |
| **A09** Logging Failures | auth events are never logged | `src/shop/apps.py` | logging wired up |
| **A10** Mishandling Exceptions | failed payment doesn't release stock | `src/shop/services/orders.py` | stock released |

> A08 (Software & Data Integrity) is not planted — it doesn't apply to this
> self-contained, dependency-pinned build.

## Proof — before (`main-vuln`) → after (`main`)

Each flaw is exploited on the vulnerable branch (left) and shown closed on the
hardened branch (right). Full evidence — automated scans, manual PoCs and recon —
is in [`evidence/vuln/`](evidence/vuln) and [`evidence/fix/`](evidence/fix).

### A05 — SQL injection in product search
`GET /?q=` builds raw SQL by string formatting, so a `UNION` payload dumps every
password hash. On `main` the search uses the ORM and `sqlmap` reports the `q`
parameter is not injectable.

<table>
<tr><th>Vulnerable — UNION dumps password hashes</th><th>Fixed — sqlmap: not injectable</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/29-sqli-burp-union-dump.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/30-sqli-sqlmap-dump.png" width="430"></td>
</tr>
</table>

### A05 — Stored XSS in reviews
A review body renders as raw HTML, so `<script>` runs for every visitor. On `main`
the same payload is escaped and shows as literal text in the DOM.

<table>
<tr><th>Vulnerable — script executes</th><th>Fixed — payload escaped in DOM</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/31-xss-stored-alert.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/31-xss-escaped-dom.png" width="430"></td>
</tr>
</table>

### A05 / A03 — CSP `unsafe-inline` & server banner
The vulnerable CSP allows `script-src 'unsafe-inline'` (why the XSS runs) and the
`Server` header reveals the vulnerable gunicorn (A03). On `main` the CSP drops
`unsafe-inline` and the banner is gone.

<table>
<tr><th>Vulnerable — unsafe-inline + gunicorn banner</th><th>Fixed — strict CSP, no banner</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/33-csp-unsafe-inline.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/33-csp-unsafe-inline.png" width="430"></td>
</tr>
</table>

### A02 — DEBUG exposes internals
Any error returns a full Django traceback with source, paths and settings. On
`main`, `DEBUG=False` returns a generic error page.

<table>
<tr><th>Vulnerable — full traceback</th><th>Fixed — generic error</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/32-debug-traceback.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/32-debug-traceback.png" width="430"></td>
</tr>
</table>

### A04 — Password hashing
The SQLi-dumped hashes are Django salted MD5 — John cracks them instantly. On
`main` the same accounts are PBKDF2, which John does not crack.

<table>
<tr><th>Vulnerable — MD5 cracked</th><th>Fixed — PBKDF2, not cracked</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/41-a04-john-crack.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/41-a04-john-crack.png" width="430"></td>
</tr>
</table>

### A01 — IDOR on orders
A second customer account requests another customer's `/orders/<id>/` and sees it —
order pages never check ownership. On `main` the same request returns 404.

<table>
<tr><th>Vulnerable — other customer's order shown</th><th>Fixed — 404</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/35-idor-order.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/35-idor-order.png" width="430"></td>
</tr>
</table>

### A06 — Cart price tampering
Injecting `price=1.00` into the add-to-cart request sets the price the shop
charges. On `main` the server ignores the client price and uses the catalogue
price.

<table>
<tr><th>Vulnerable — price tampered to 1.00</th><th>Fixed — catalogue price enforced</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/37-cart-price-tamper.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/37-cart-price-tamper.png" width="430"></td>
</tr>
</table>

### A07 — Brute-force lockout bypass
After the lockout, spoofing `X-Forwarded-For` resets the per-IP counter, so
Intruder runs unlimited attempts. On `main` the lockout uses the real client
address and holds.

<table>
<tr><th>Vulnerable — XFF resets the counter</th><th>Fixed — lockout holds</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/39-a07-xff-bypass.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/39-a07-xff-bypass.png" width="430"></td>
</tr>
</table>

### A09 — Security logging
On the vulnerable build, login attempts reach the app but nothing is recorded.
On `main` every auth event is logged.

<table>
<tr><th>Vulnerable — no auth logs</th><th>Fixed — auth events logged</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/42-a09-no-logs.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/42-a09-no-logs.png" width="430"></td>
</tr>
</table>

### A10 — Stock on failed payment
A payment-provider failure during checkout never returns the reserved stock. On
`main` the stock is released when the payment fails.

<table>
<tr><th>Vulnerable — stock leaked</th><th>Fixed — stock released</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/43-a10-stock-leak.png" width="430"></td>
<td valign="top"><img src="evidence/fix/images/43-a10-stock-leak.png" width="430"></td>
</tr>
</table>

## Extra hardening on `main` (beyond the fixes)

- **HTTPS + HSTS**, `Secure` / `HttpOnly` / `SameSite=Strict` cookies
- **Security-headers middleware**: Content-Security-Policy, Permissions-Policy,
  Cross-Origin-Embedder-Policy, Cross-Origin-Resource-Policy,
  X-Permitted-Cross-Domain-Policies, X-Content-Type-Options, X-Frame-Options
- Uncommon HTTP methods rejected (`405`)
- `django-axes` lockout after 5 failures per account/IP

## Evidence layout

- [`evidence/vuln/`](evidence/vuln) — findings against the vulnerable lab
  (ZAP, Nuclei, Bandit, Semgrep, pip-audit, Trivy + manual PoCs and recon).
- [`evidence/fix/`](evidence/fix) — re-tests against the hardened build showing
  each flaw is closed.

## How it was tested

- **Recon:** `nmap`, `nikto`, `whatweb`, `ffuf` — see `evidence/vuln/manual/`.
- **Automated:** OWASP ZAP (baseline + full), Nuclei, Bandit, Semgrep, pip-audit, Trivy.
- **Manual:** Burp Suite (Repeater, Intruder, Proxy), `sqlmap`, John the Ripper.

| Scanner | `main-vuln` | `main` |
|---|---|---|
| OWASP ZAP full scan | 1 High (SQL injection), 7 Medium | 0 High, 1 Medium (false positive¹) |
| Bandit | 1 Medium (SQL built from strings) | 0 |
| Semgrep | 1 (2048-bit RSA key) | 0 |
| pip-audit | 4 advisories in gunicorn 21.2.0 | 0 |
| Trivy, Python packages | 2 High in gunicorn | 0 |
| Trivy, Debian base image | 53 High | 53 High, no fixed version released² |

¹ "Bypassing 403": ZAP requested `/` with an `X-Original-URL` header and got 200. The app
ignores that header, so the answer was just the public home page.<br>
² As of the scan on 25 December 2026. They are in the system packages of
`python:3.14-slim`; Dependabot checks for a newer base image every month.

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

The test suite covers roles and login limits, the admin, the catalogue and cart, the
whole payment flow against a fake NovaPay, and the Railway configuration. CI runs these
checks on every push to `main`, together with Bandit, pip-audit and Semgrep, and starts
the Docker image in both its local and its Railway mode.
