# Secure shop: design

## Intent

Lab work for "Security of e-commerce and multiservice systems". The grade needs: a hosted
site, two roles with different permissions, a payment system, a pentest, fixes, and a second pentest,
all written up in a report. The student must be able to explain every part at the defence.

## Goals

- A small, clean shop running on Railway.
- CI that blocks a bad deploy.
- Every OWASP Top 10:2025 category (https://top10.owasp.org/2025/) shown as: planted, detected,
  exploited, fixed, retested.
- A separate audit of the clean shop, with its real findings fixed and listed apart from planted ones.

## Non-goals

Microservices, Postgres, a separate frontend, email, real money, refunds, delivery.

## Must never happen

- The vulnerable version is reachable from anywhere but the student's own machine.
- The report presents planted flaws as if they were found by accident.
- A secret or demo password is committed. The repository is public.

## Approaches

| Decision | Options | Choice |
|---|---|---|
| Framework | Django has auth, roles, admin, CSRF and an ORM. Flask needs all of these assembled. | Django (proposed, accepted) |
| Database | Postgres, or SQLite on a Railway volume | SQLite (student's decision) |
| Vulnerable version | Public service, runtime flag, or separate branch | Separate branch, local only (student's decision). A flag would ship exploitable code to production. |
| Payment | PayPal, LiqPay, monobank, Stripe, WayForPay, Flitt, NovaPay | NovaPay's public test merchant. It is Ukrainian, takes UAH, needs no account and no real card, and has dummy cards that pay and decline. Stripe does not offer sign-up from Ukraine; monobank's test mode uses a personal bank token; LiqPay needs an account; WayForPay declines dummy cards; Flitt's test merchant refuses UAH. |

## How it works

**Roles.** A *customer* registers, buys, reviews products and sees only their own orders. A *shop
admin* (staff user in the "Shop admin" group) manages products and views orders in Django admin, and
cannot manage users. Two demo accounts are seeded with passwords from environment variables.

**Shop.** Catalogue with search, product page with reviews, session cart, checkout, order history.
Prices are in UAH.

**Payment.** The server computes the total from the database, reserves stock and opens a NovaPay payment
page. The customer pays there. The shop then asks NovaPay for the session and marks the order paid
only if status, amount, session ID and order reference all match. Nothing the browser sends can mark
an order as paid. On any error the order stays unpaid. After 15 minutes, or when the customer cancels,
the shop closes the payment page at NovaPay first, then cancels the order and returns its stock.
One unpaid order per customer.

NovaPay publishes the test merchant's private key, so anyone could alter a test payment. That is why
the shop checks every detail. The key still comes from a variable and stays out of git. A real shop would need its own merchant
account and a secret key. The shop sends NovaPay a placeholder phone number, not the customer's.

**Hosting.** One Docker container, one Gunicorn worker with threads, SQLite on a volume at `/data`.
Migrations run at start, because Railway volumes are not available to build or pre-deploy steps.
Redeploys cause a short downtime, which is acceptable here.

**CI/CD.** GitHub Actions on pull requests and pushes to `main`: uv, ruff, ty, pytest, Django deploy
check, bandit, semgrep, pip-audit. Railway deploys `main` with "Wait for CI" on.

## Security work

1. Audit `main`; fix real findings with a regression test each.
2. Branch `vulnerable` from `main` and plant the flaws below, one commit each. It binds to
   127.0.0.1 only and refuses to start on Railway.
3. Detect with ZAP, bandit, semgrep, pip-audit and manual exploit scripts. Save the evidence.
4. Branch `patched` from `vulnerable`, one fix commit per flaw. Its application code must end up
   identical to `main`.
5. Rerun the same tools and scripts. Run a passive ZAP scan of the live site.

| ID | Planted flaw | Main way to detect it |
|---|---|---|
| A01 | Other users' orders readable by ID; open redirect after login; CSRF off on cart | manual |
| A02 | Debug mode on, security headers missing | ZAP |
| A03 | Outdated jQuery and `urllib3` with known CVEs | ZAP, pip-audit |
| A04 | MD5 password hashes, hardcoded secret key | bandit, manual |
| A05 | SQL injection in search, stored XSS in reviews | ZAP, semgrep, manual |
| A06 | Cart trusts a price sent by the browser and accepts negative quantities | manual |
| A07 | No login throttling, weak passwords allowed, login reveals which users exist | manual |
| A08 | Payment webhook accepted without checking its signature | manual |
| A09 | Failed logins not logged; passwords written to the log | manual |
| A10 | An error while checking a payment marks the order as paid | manual |

## Deliverables

Live link, repository, and the report in Ukrainian (Markdown and DOCX). All else is in English.

## Left to the builder

Visual style, product data, template structure.
