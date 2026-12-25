<div align="center">

# Keyhole

**A small Django shop, attacked and then fixed: an OWASP Top 10:2025 security lab.**

[![CI](https://github.com/bury7/Ecommerce_Multiservice_Security/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/bury7/Ecommerce_Multiservice_Security/actions/workflows/ci.yml)
[![Live demo](https://img.shields.io/badge/live_demo-Railway-0B0D0E?logo=railway&logoColor=white)](https://ecommercemultiservicesecurity.up.railway.app)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Django 6.1](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Live demo](https://ecommercemultiservicesecurity.up.railway.app) ·
[Quick start](#quick-start) ·
[Vulnerabilities](#the-eleven-vulnerabilities) ·
[Before and after](#before-and-after) ·
[Deployment](#deployment) ·
[Evidence](evidence/README.md)

<img src="docs/images/home.png" width="860" alt="Keyhole home page with search, categories and products">

</div>

## About

Keyhole sells security hardware: products, reviews, a cart, orders and a checkout through
NovaPay's test environment. The shop is the subject of a full security exercise. Eleven
vulnerabilities were planted in it, found and exploited in a penetration test, fixed, and
then attacked again to prove that the fixes hold.

The repository keeps both sides of that exercise as two branches:

| Branch | What it is | Runs at |
|---|---|---|
| [`main`](https://github.com/bury7/Ecommerce_Multiservice_Security/tree/main) | The hardened shop. This is the version that is deployed. | [Railway](https://ecommercemultiservicesecurity.up.railway.app), or `https://127.0.0.1:8001` |
| [`main-vuln`](https://github.com/bury7/Ecommerce_Multiservice_Security/tree/main-vuln) | The same shop with the eleven flaws in it. | `http://127.0.0.1:8001` only |

**[See every fix in one diff](https://github.com/bury7/Ecommerce_Multiservice_Security/compare/main-vuln...main).** Everything else, including
this README and the evidence, is the same on both branches.

> [!WARNING]
> `main-vuln` is exploitable on purpose. Run it only on your own machine and never put it
> online. It refuses to start on Railway.

## Live demo

The `main` branch is deployed to [Railway](https://railway.app):
**[ecommercemultiservicesecurity.up.railway.app](https://ecommercemultiservicesecurity.up.railway.app)**

Register an account and buy something. Checkout uses NovaPay's test environment, so no real
money moves; the cart shows the test card to pay with. Please don't enter a real card or a
password you use elsewhere.

The live site is for looking around. To practise attacks, run `main-vuln` locally.

## Features

- Catalogue with search, categories and stock levels; one review per customer
- Cart, orders and payment through NovaPay
- Two roles: customers, and a shop admin with a separate dashboard
- Login lockout, limits per address, and a log of security events
- Light and dark theme, no JavaScript framework
- One Docker image that runs both locally and on Railway

<table>
<tr><th>Product page</th><th>Admin dashboard</th></tr>
<tr>
<td valign="top"><img src="docs/images/product.png" width="430" alt="Product page with price, stock and Add to cart"></td>
<td valign="top"><img src="docs/images/admin.png" width="430" alt="Admin dashboard with revenue, unpaid orders and low stock"></td>
</tr>
</table>

| | Customer | Shop admin |
|---|:---:|:---:|
| Buy, review, see own orders | ✓ | ✓ |
| Add and change products | | ✓ |
| See all orders, delete reviews | | ✓ |

## Quick start

You need Docker with Compose.

```sh
git clone https://github.com/bury7/Ecommerce_Multiservice_Security.git
cd Ecommerce_Multiservice_Security
docker compose --env-file /dev/null up --build
```

Open <https://127.0.0.1:8001>. The certificate is self-signed, so the browser warns once.

| Account | Password | Role |
|---|---|---|
| `customer` | `local-customer-1` | customer |
| `shopadmin` | `local-admin-1` | shop admin, dashboard at `/admin/` |

These passwords exist only in the local setup. Stop the shop with
`docker compose --env-file /dev/null down`.

**To try the checkout**, save the private key of NovaPay's public test merchant, which NovaPay
[publishes in its documentation](https://novapay.readme.io/reference/authentication), as
`novapay_test_key.pem` and pass it in when you start the shop. Without it everything else
works, and an attempt to pay is cancelled cleanly.

```sh
NOVAPAY_PRIVATE_KEY="$(cat novapay_test_key.pem)" docker compose --env-file /dev/null up --build
```

**To run the vulnerable version**, switch branches and start it the same way. It uses plain
HTTP: <http://127.0.0.1:8001>.

```sh
git switch main-vuln
```

## How payment works

```mermaid
sequenceDiagram
    actor C as Customer
    participant S as Keyhole
    participant N as NovaPay (test)
    C->>S: Pay
    S->>S: Create the order at catalogue prices, reserve stock
    S->>N: Open a payment (signed with RSA-SHA256)
    N-->>S: Address of the payment page
    S-->>C: Redirect to NovaPay
    C->>N: Enter the card
    N-->>C: Return to the shop
    S->>N: What is the status of this payment?
    N-->>S: Paid, with session, amount and order number
    S-->>C: Order is Paid
```

- Card details are typed on NovaPay's page and never reach the shop.
- The shop does not trust the browser's return. It asks NovaPay, and the order becomes
  **Paid** only if the session, the amount and the order number all match.
- If the payment page cannot be opened, or nobody pays within 15 minutes, the order is
  cancelled and its stock goes back on sale.
- The test merchant charges 1% of the total.

The code is in [`payments.py`](src/shop/services/payments.py) and
[`orders.py`](src/shop/services/orders.py).

<details>
<summary><b>Screenshots of the whole flow</b></summary>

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

</details>

## The eleven vulnerabilities

Exploited on `main-vuln`, fixed on `main`. Severity follows CVSS v3.1.

| ID | Vulnerability | OWASP 2025 | Severity | Where | Fix |
|---|---|---|---|---|---|
| V1 | SQL injection in product search | A05 Injection | **Critical** 9.8 | [`catalogue.py`](src/shop/views/catalogue.py) | Django ORM, parametrized query |
| V2 | gunicorn 21.2.0, CVE-2024-1135 | A03 Supply Chain | **High** 7.5 | [`pyproject.toml`](pyproject.toml) | gunicorn 27.0.1 or newer |
| V3 | Any customer can open any order (IDOR) | A01 Access Control | **High** 7.1 | [`views/orders.py`](src/shop/views/orders.py) | Orders filtered by owner, others get 404 |
| V4 | Cart trusts the price sent by the browser | A06 Insecure Design | Medium 6.5 | [`cart.py`](src/shop/services/cart.py) | Catalogue price only |
| V5 | A failed payment never returns the stock | A10 Exceptions | Medium 6.5 | [`services/orders.py`](src/shop/services/orders.py) | Stock released on failure |
| V6 | Passwords hashed with MD5 | A04 Cryptography | Medium 5.9 | [`settings.py`](src/config/settings.py) | PBKDF2, 1,500,000 rounds |
| V7 | Stored XSS in reviews | A05 Injection | Medium 5.4 | [`product.html`](src/shop/templates/shop/product.html) | Output escaped |
| V8 | `DEBUG` left on | A02 Misconfiguration | Medium 5.3 | [`settings.py`](src/config/settings.py) | Off, generic error page |
| V9 | Lockout bypass with `X-Forwarded-For` | A07 Authentication | Medium 5.3 | [`ip.py`](src/config/ip.py) | Forged header ignored |
| V10 | CSP allows `unsafe-inline` | A05 Injection | Medium 4.3 | [`settings.py`](src/config/settings.py) | Only the shop's own files |
| V11 | Logins and lockouts are not logged | A09 Logging | Low | [`apps.py`](src/shop/apps.py) | Every event logged |

A08 (Software and Data Integrity Failures) is not planted.

`main` also adds protection that none of the eleven flaws required: HTTPS with HSTS,
`Secure`, `HttpOnly` and `SameSite=Strict` cookies, Permissions-Policy and cross-origin
headers, and a `405` for unusual HTTP methods.

## Before and after

The same attack against both versions. Open an item to see the screenshots.

<details>
<summary><b>V1: SQL injection in product search</b></summary>

The search text was pasted into raw SQL, so a `UNION` payload lists every password hash. On `main`, `sqlmap` finds nothing to inject.

<table>
<tr><th><code>main-vuln</code>: UNION dumps password hashes</th><th><code>main</code>: sqlmap: not injectable</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/29-sqli-burp-union-dump.png" width="430" alt="V1 on main-vuln: UNION dumps password hashes"></td>
<td valign="top"><img src="evidence/fix/images/30-sqli-sqlmap-dump.png" width="430" alt="V1 on main: sqlmap: not injectable"></td>
</tr>
</table>

</details>

<details>
<summary><b>V3: Opening another customer's order</b></summary>

Order pages did not check who owns the order. On `main` the same request returns 404.

<table>
<tr><th><code>main-vuln</code>: Another customer's order</th><th><code>main</code>: 404</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/35-idor-order.png" width="430" alt="V3 on main-vuln: Another customer's order"></td>
<td valign="top"><img src="evidence/fix/images/35-idor-order.png" width="430" alt="V3 on main: 404"></td>
</tr>
</table>

</details>

<details>
<summary><b>V4: Changing the price in the cart</b></summary>

Adding `price=1.00` to the request set the price that the shop charged. On `main` the value is ignored.

<table>
<tr><th><code>main-vuln</code>: Price changed to 1.00</th><th><code>main</code>: Catalogue price</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/37-cart-price-tamper.png" width="430" alt="V4 on main-vuln: Price changed to 1.00"></td>
<td valign="top"><img src="evidence/fix/images/37-cart-price-tamper.png" width="430" alt="V4 on main: Catalogue price"></td>
</tr>
</table>

</details>

<details>
<summary><b>V5: Stock lost on a failed payment</b></summary>

When NovaPay failed during checkout, the reserved stock was never returned, so failed orders could empty the shop.

<table>
<tr><th><code>main-vuln</code>: Stock not returned</th><th><code>main</code>: Stock returned</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/43-a10-stock-leak.png" width="430" alt="V5 on main-vuln: Stock not returned"></td>
<td valign="top"><img src="evidence/fix/images/43-a10-stock-leak.png" width="430" alt="V5 on main: Stock returned"></td>
</tr>
</table>

</details>

<details>
<summary><b>V6: Cracking the passwords</b></summary>

The hashes dumped through V1 were MD5, and John the Ripper cracked them at once. On `main` every guess costs 1,500,000 rounds.

<table>
<tr><th><code>main-vuln</code>: MD5 cracked</th><th><code>main</code>: Stored as PBKDF2</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/41-a04-john-crack.png" width="430" alt="V6 on main-vuln: MD5 cracked"></td>
<td valign="top"><img src="evidence/fix/images/41-a04-john-crack.png" width="430" alt="V6 on main: Stored as PBKDF2"></td>
</tr>
</table>

</details>

<details>
<summary><b>V7: Stored XSS in a review</b></summary>

A `<script>` in a review ran for every visitor of the page. On `main` it is shown as text.

<table>
<tr><th><code>main-vuln</code>: The script runs</th><th><code>main</code>: The script is text</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/31-xss-stored-alert.png" width="430" alt="V7 on main-vuln: The script runs"></td>
<td valign="top"><img src="evidence/fix/images/31-xss-escaped-dom.png" width="430" alt="V7 on main: The script is text"></td>
</tr>
</table>

</details>

<details>
<summary><b>V8: Internals on the error page</b></summary>

Any error returned a full traceback with source code, paths and settings.

<table>
<tr><th><code>main-vuln</code>: Full traceback</th><th><code>main</code>: Generic page</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/32-debug-traceback.png" width="430" alt="V8 on main-vuln: Full traceback"></td>
<td valign="top"><img src="evidence/fix/images/45-debug-generic-error.png" width="430" alt="V8 on main: Generic page"></td>
</tr>
</table>

</details>

<details>
<summary><b>V9: Getting around the login lockout</b></summary>

A new `X-Forwarded-For` value reset the counter, so passwords could be guessed without limit.

<table>
<tr><th><code>main-vuln</code>: The counter resets</th><th><code>main</code>: The lockout holds</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/39-a07-xff-bypass.png" width="430" alt="V9 on main-vuln: The counter resets"></td>
<td valign="top"><img src="evidence/fix/images/46-a07-xff-lockout.png" width="430" alt="V9 on main: The lockout holds"></td>
</tr>
</table>

</details>

<details>
<summary><b>V10: Content Security Policy</b></summary>

`script-src 'unsafe-inline'` let the injected script from V7 run.

<table>
<tr><th><code>main-vuln</code>: unsafe-inline</th><th><code>main</code>: Strict policy</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/33-csp-unsafe-inline.png" width="430" alt="V10 on main-vuln: unsafe-inline"></td>
<td valign="top"><img src="evidence/fix/images/33-csp-unsafe-inline.png" width="430" alt="V10 on main: Strict policy"></td>
</tr>
</table>

</details>

<details>
<summary><b>V11: Security log</b></summary>

Login attempts left no trace, so an attack could not be noticed.

<table>
<tr><th><code>main-vuln</code>: Nothing logged</th><th><code>main</code>: Every event logged</th></tr>
<tr>
<td valign="top"><img src="evidence/vuln/images/42-a09-no-logs.png" width="430" alt="V11 on main-vuln: Nothing logged"></td>
<td valign="top"><img src="evidence/fix/images/42-a09-no-logs.png" width="430" alt="V11 on main: Every event logged"></td>
</tr>
</table>

</details>

V2 has no screenshot of its own: `pip-audit` and Trivy report it on `main-vuln` and report
nothing on `main`, as the next table shows.

## How it was tested

- **Recon:** nmap, Nikto, WhatWeb, ffuf
- **Scanners:** OWASP ZAP, Nuclei, Bandit, Semgrep, pip-audit, Trivy
- **By hand:** Burp Suite, sqlmap, John the Ripper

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

Raw reports and all screenshots are listed in [`evidence/README.md`](evidence/README.md).

## Deployment

The [live demo](https://ecommercemultiservicesecurity.up.railway.app) runs on Railway, which
builds the [`Dockerfile`](Dockerfile) from `main` after every push and provides HTTPS. To
deploy your own copy:

1. Create a Railway project from this repository, branch `main`.
2. Set the health check path to `/health`.
3. Attach a volume at `/data`. The SQLite database lives there; without a volume every deploy
   erases it. Keep the service at one replica.
4. Set the variables:

   | Variable | Value |
   |---|---|
   | `SECRET_KEY` | output of `openssl rand -hex 40` |
   | `DEMO_CUSTOMER_PASSWORD` | output of `openssl rand -base64 18` |
   | `DEMO_ADMIN_PASSWORD` | the same command, run again |
   | `NOVAPAY_PRIVATE_KEY` | the whole test key, with its BEGIN and END lines |

5. Generate a domain, then redeploy: the app reads its own address when it starts.

Never use a password that is written in this repository. Only the generated
`*.up.railway.app` domain works without a change in [`settings.py`](src/config/settings.py).

## Development

You need [uv](https://docs.astral.sh/uv/); it installs the right Python by itself.

```sh
uv run --no-env-file pytest
uv run --no-env-file ruff check .
uv run --no-env-file ruff format --check .
uv run --no-env-file ty check
```

The 191 tests cover roles, login limits, the admin, the catalogue and cart, the payment flow
against a fake NovaPay, and the Railway configuration. CI runs all of this on every push to
`main`, adds Bandit, pip-audit and Semgrep, and starts the Docker image in its local and its
Railway mode.

On `main-vuln` 16 tests fail. That is expected: they are the ones that check for the
planted flaws.

```
src/config/      settings, security headers, client address
src/shop/        models, views, templates, admin
  services/      cart, orders, NovaPay payments
tests/           test suite and the fake NovaPay
docker/          container entrypoint
docs/images/     screenshots for this README
evidence/        scan reports and attack screenshots, before and after
```

## License

[MIT](LICENSE)
