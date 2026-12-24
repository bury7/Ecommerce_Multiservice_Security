# Keyhole — OWASP Top 10:2025 vulnerable lab

A deliberately insecure build of the **Keyhole** online shop, used for hands-on
penetration testing. Every OWASP Top 10:2025 category is planted as a real,
exploitable flaw, and each one is proven with screenshots in
[`evidence/vuln/`](evidence/vuln).

> ⚠️ **Never deploy this branch.** It binds to `127.0.0.1` only, uses a local
> payment **simulator** (no real cards, external services or merchant keys), and
> refuses to start when `RAILWAY_ENVIRONMENT` is set. The hardened, flaw-free
> version lives on the **`main`** branch.

## Run locally

```sh
docker compose --env-file /dev/null up --build     # http://127.0.0.1:8001
```

| Account | Password | Role |
|---|---|---|
| `customer` | `local-customer-1` | buy, review, see own orders |
| `shopadmin` | `local-admin-1` | + manage products, see all orders, delete reviews |

Register another test customer from the login screen if needed. Stop with
`docker compose --env-file /dev/null down`.

## The ten planted vulnerabilities

| OWASP 2025 | Flaw | Location | Fixed on `main` |
|---|---|---|---|
| **A01** Broken Access Control | IDOR — order pages don't check ownership | `src/shop/views/orders.py` | ownership filter restored |
| **A02** Security Misconfiguration | `DEBUG=True` leaks tracebacks & settings | `src/config/settings.py` | `DEBUG=False` |
| **A03** Supply Chain | gunicorn `21.2.0` (CVE-2024-1135) | `pyproject.toml` | `gunicorn>=27.0.1` |
| **A04** Cryptographic Failures | passwords hashed with MD5 | `src/config/settings.py` | PBKDF2 |
| **A05** Injection | SQL injection in product search | `src/shop/views/catalogue.py` | ORM (parametrized) |
| **A05** Injection | stored XSS in reviews | `templates/shop/product.html` | output escaped |
| **A05** Injection | CSP allows `unsafe-inline` | `src/config/settings.py` | no `unsafe-inline` |
| **A06** Insecure Design | cart trusts a client-supplied price | `src/shop/services/cart.py` | server price only |
| **A07** Authentication Failures | lockout trusts `X-Forwarded-For` | `src/config/ip.py` | real `REMOTE_ADDR` |
| **A09** Logging Failures | auth events are never logged | `src/shop/apps.py` | logging wired up |
| **A10** Mishandling Exceptions | failed payment doesn't release stock | `src/shop/services/orders.py` | stock released |

> A08 (Software & Data Integrity) is not planted — it doesn't apply to this
> self-contained, dependency-pinned build.

## Proof of exploitation

Full evidence (automated scans + manual PoCs) is in [`evidence/vuln/`](evidence/vuln).
Highlights below.

### A05 — SQL injection → full database read
`GET /?q=` builds raw SQL by string formatting. A balanced-paren payload errors,
and a `UNION` dumps every password hash. `sqlmap` confirms it independently.

![SQLi 500 error](evidence/vuln/images/28-sqli-burp-error.png)
![UNION dumps password hashes](evidence/vuln/images/29-sqli-burp-union-dump.png)

### A05 — Stored XSS in reviews
A review body renders as raw HTML, so `<script>` runs for every visitor.

![Stored XSS alert](evidence/vuln/images/31-xss-stored-alert.png)

### A05 / A03 — Weak CSP & leaked server banner
The CSP allows `script-src 'unsafe-inline'` (why the XSS runs), and the
`Server` header reveals the vulnerable gunicorn (A03).

![CSP unsafe-inline and Server header](evidence/vuln/images/33-csp-unsafe-inline.png)

### A02 — DEBUG exposes internals
Any error returns a full Django traceback with source, paths and settings.

![Django debug traceback](evidence/vuln/images/32-debug-traceback.png)

### A04 — MD5 hashes cracked
The SQLi-dumped hashes are Django salted MD5. John cracks both instantly.

![John cracks the MD5 hashes](evidence/vuln/images/41-a04-john-crack.png)

### A01 — IDOR on orders
Logged in as `shopadmin`, opening `/orders/1/` shows another customer's order.

![IDOR: shopadmin views customer order](evidence/vuln/images/35-idor-order.png)

### A06 — Cart price tampering
Injecting `price=1.00` into the add-to-cart request sets the price the shop charges.

![Cart price tampered to 1.00](evidence/vuln/images/37-cart-price-tamper.png)

### A07 — Brute-force lockout bypass
After the lockout, spoofing `X-Forwarded-For` resets the per-IP counter —
Intruder runs 50 attempts with no lockout.

![Lockout](evidence/vuln/images/38-a07-lockout.png)
![X-Forwarded-For bypass](evidence/vuln/images/39-a07-xff-bypass.png)

### A09 — No security logging
116 login attempts reached the app; zero were recorded.

![No auth logs](evidence/vuln/images/42-a09-no-logs.png)

### A10 — Stock leak on failed payment
A payment-provider failure during checkout never returns the reserved stock.

![Stock leaked](evidence/vuln/images/43-a10-stock-leak.png)

## How it was tested

- **Recon:** `nmap`, `nikto`, `whatweb`, `ffuf` — see `evidence/vuln/manual/`.
- **Automated:** OWASP ZAP (baseline + full), Nuclei, Bandit, Semgrep, pip-audit,
  Trivy — reports in `evidence/vuln/`.
- **Manual:** Burp Suite (Repeater, Intruder, Proxy), `sqlmap`, John the Ripper.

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
