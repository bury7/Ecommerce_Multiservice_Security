# Secure Shop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A hosted Django shop plus documented before/after pentest evidence for all OWASP Top 10:2025 categories.

**Architecture:** One Django project (`config`) with one app (`shop`), SQLite, server-rendered templates. Payment calls live in `shop/payments.py`; order state changes live in `shop/orders.py`. The flaws live only in the `vulnerable` branch.

**Tech Stack:** Python 3.14, Django 6.1, httpx, django-axes, WhiteNoise, Gunicorn, uv, ruff, ty, pytest, Docker, GitHub Actions, Railway, OWASP ZAP.

**Spec:** `docs/superpowers/specs/2026-12-23-secure-shop-design.md`

## Global Constraints

- SQLite only. One container, one Gunicorn worker.
- English everywhere except `docs/report/`, which is in Ukrainian.
- The repository is public: no secrets, tokens or demo passwords in git.
- The `vulnerable` branch binds to 127.0.0.1 and is never deployed.
- Environment variables: `SECRET_KEY`, `DEBUG`, `SITE_URL`, `DATABASE_PATH`, `STRIPE_SECRET_KEY`, `DEMO_CUSTOMER_PASSWORD`, `DEMO_ADMIN_PASSWORD`. Documented in `README.md`.
- Money is `Decimal` UAH in the database and integer kopiykas in Stripe calls.
- Only Stripe test keys: startup fails if `STRIPE_SECRET_KEY` is set and does not contain `_test_`.

## Review Focus

- Customer pays, then closes the tab before returning: the order still becomes paid when next viewed (Task 3).
- Two customers buy the last item at once: one succeeds, the other gets a clear message (Task 3).
- Stripe is down or slow at checkout: stock is returned, the cart is kept, a message is shown (Task 3).
- Quantity is zero, negative, huge or not a number: rejected with 400 or a message, never a 500 (Task 2).
- The container restarts or redeploys: accounts and orders survive, seeding creates no duplicates (Task 4).

---

### Task 1: Project, roles and login

**Files:** Create `pyproject.toml`, `uv.lock`, `.python-version`, `manage.py`, `config/{settings,urls,wsgi}.py`, `shop/{models,admin,views,urls,forms}.py`, `shop/management/commands/seed.py`, `shop/templates/`, `shop/static/shop/style.css`, `tests/test_accounts.py`

**Interfaces:**
- Produces models: `Product(name, slug, description, price, stock, is_active)`; `Order(user, status, total, session_id, created_at)` with `Order.Status` = `PENDING | PAID | CANCELLED`; `OrderItem(order, product, name, unit_price, quantity)`; `Review(product, user, text, created_at)`.
- Produces URL names: `catalogue`, `product`, `review`, `cart`, `cart-add`, `cart-remove`, `checkout`, `orders`, `order`, `order-pay`, `order-cancel`, `login`, `logout`, `register`, `healthz`.
- Produces command `seed`: products, the "Shop admin" group, users `customer` and `shopadmin`. Safe to run repeatedly.

- [ ] **Step 1: Write failing tests** in `tests/test_accounts.py`: `customer` gets a 302 from `/admin/`; `shopadmin` can open the product list in admin but gets 403 for users; registering with password `12345678` is rejected; the sixth login after five failures is blocked, at both `/accounts/login/` and `/admin/login/`; `?next=https://evil.example` does not redirect off-site; running `seed` twice leaves the same row counts; `/healthz` returns 200.
- [ ] **Step 2: Run** `uv run pytest`. Expected: FAIL.
- [ ] **Step 3: Implement.** Use Django's auth views and `UserCreationForm`, django-axes locking on username plus IP, and Django's built-in CSP middleware with `default-src 'self'` and no inline code. Startup fails if `SECRET_KEY` is missing while `DEBUG` is off. Allowed hosts come from `SITE_URL` plus `healthcheck.railway.app`. The client IP comes from `X-Real-IP` only when running on Railway. Leave `SECURE_SSL_REDIRECT` off, since Railway's edge redirects; set HSTS and secure cookies when `DEBUG` is off.
- [ ] **Step 4: Run** `uv run pytest && uv run ruff check . && uv run ty check`. Expected: all pass.
- [ ] **Step 5: Commit** `feat: project, roles and login`.

### Task 2: Catalogue, reviews and cart

**Files:** Create `shop/cart.py`, `tests/test_shop.py`; modify `shop/views.py`, templates

**Interfaces:**
- Produces `cart.add(session, product_id: int, quantity: int) -> None`, `cart.remove(session, product_id: int) -> None`, `cart.lines(session) -> list[tuple[Product, int]]`, `cart.total(session) -> Decimal`. The session stores only IDs and quantities.

- [ ] **Step 1: Write failing tests**: search `q="' OR 1=1 --"` returns 200 and no products; a review containing `<script>` is rendered escaped; reviewing needs login; quantities `0`, `-1`, `abc` and `10**9` never change the cart or return 500; a posted `price=1` is ignored; an inactive product returns 404 and drops out of carts; `cart-add` by GET returns 405, and without a CSRF token returns 403.
- [ ] **Step 2: Run** `uv run pytest tests/test_shop.py`. Expected: FAIL.
- [ ] **Step 3: Implement** with ORM queries and a Django form for quantity (1 to 99).
- [ ] **Step 4: Run** `uv run pytest`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: catalogue, reviews and cart`.

### Task 3: Checkout and Stripe payment

**Files:** Create `shop/payments.py`, `shop/orders.py`, `tests/test_payment.py`; modify `shop/views.py`, templates

**Interfaces:**
- `payments.create_session(order: Order, return_url: str) -> tuple[str, str]` returns `(session_id, page_url)`: `POST /v1/checkout/sessions` with `mode=payment`, `payment_method_types[0]=card`, one `price_data` line per item in `uah`, `client_reference_id=str(order.pk)`, `success_url` and `cancel_url` set to `return_url`, `adaptive_pricing[enabled]=false`, `expires_at` 31 minutes ahead (the minimum is 30).
- `payments.get_session(session_id: str) -> dict` and `payments.expire_session(session_id: str) -> dict`. All three use a 10-second timeout and raise `PaymentError` on any HTTP, network or JSON failure.
- `orders.place(user, session) -> Order` raises `OutOfStock` or `UnpaidOrderExists`.
- `orders.refresh(order) -> None` asks Stripe and updates a `PENDING` order.
- `orders.release(order) -> None` marks the order `CANCELLED` and returns stock exactly once.
- `orders.cancel(order) -> None` expires the Stripe session first, then releases. If Stripe refuses, it calls `refresh` instead, so a paid order is never cancelled.

- [ ] **Step 1: Write failing tests** with httpx's `MockTransport`: `payment_status=paid` with matching data marks the order `PAID`; a wrong amount, currency or reference leaves it `PENDING` and logs a warning; `PaymentError` leaves it `PENDING`; `status=expired` cancels it and returns stock once, even when called twice; the last item cannot be sold twice; a failed `create_session` cancels the order and keeps the cart; cancelling an already paid order marks it `PAID`; a customer cannot cancel another user's order; viewing a paid-but-not-returned order marks it `PAID`; another user's order returns 404; a second checkout with an unpaid order points to that order.
- [ ] **Step 2: Run** `uv run pytest tests/test_payment.py`. Expected: FAIL.
- [ ] **Step 3: Implement.** Reserve stock with a conditional `filter(stock__gte=n).update(stock=F("stock") - n)` inside `transaction.atomic()`. Change status with `filter(pk=..., status=PENDING).update(...)` so each change happens once. Make HTTP calls outside transactions. `place` first refreshes `PENDING` orders older than 31 minutes. Log logins, failed logins, order changes and payment mismatches to stdout, without passwords or tokens.
- [ ] **Step 4: Run** `uv run pytest`. Expected: PASS.
- [ ] **Step 5: Pay one order by hand** in the browser with card `4242 4242 4242 4242`, and try the declined card `4000 0000 0000 0002`. Expected: the first order shows as paid, the second stays unpaid.
- [ ] **Step 6: Commit** `feat: checkout with Stripe`.

### Task 4: Docker, CI and Railway

**Files:** Create `Dockerfile`, `.dockerignore`, `entrypoint.sh`, `compose.yaml`, `.github/workflows/ci.yml`; modify `README.md`

- [ ] **Step 1: Write** `entrypoint.sh`: as root, `chown` `/data`; then as user `app` through `setpriv`, run `migrate`, `seed` and `gunicorn --workers 1 --threads 8 --bind 0.0.0.0:$PORT`.
- [ ] **Step 2: Run** `docker compose up --build`, place an order, then `docker compose restart`. Expected: `/healthz` returns 200, the order survives, no duplicate products, and the Gunicorn process does not run as root.
- [ ] **Step 3: Write** `ci.yml` for `pull_request` and pushes to `main`: `uv sync --locked`, `ruff check`, `ruff format --check`, `ty check`, `pytest`, `manage.py check --deploy --fail-level WARNING`, `bandit -r config shop`, `semgrep --metrics=off --error`, `pip-audit`. Permissions `contents: read`; actions pinned to commit SHAs.
- [ ] **Step 4: Push the branch and open a pull request.** Expected: CI is green. Merge after the student agrees.
- [ ] **Step 5: Student sets up Railway**: service from the GitHub repo, volume at `/data`, variables, public domain, healthcheck path `/healthz`, "Wait for CI" on.
- [ ] **Step 6: Check the live site**: both demo logins work, a test payment succeeds, data survives a redeploy.

### Task 5: Audit the clean shop

**Files:** Create `pentest/run_tools.sh`, `docs/audit.md`; modify whatever the findings need

**Interfaces:**
- Produces `pentest/run_tools.sh <label> <base-url>`: runs a ZAP full scan, bandit, semgrep and pip-audit into `pentest/results/<label>/`. It refuses any host except localhost.

- [ ] **Step 1: Run** `pentest/run_tools.sh clean http://localhost:8000`.
- [ ] **Step 2: Review by hand**: access control on every URL, order state changes, payment, sessions, admin, file and log contents.
- [ ] **Step 3: Fix each real finding**, with a failing test first. Record finding, severity, fix commit and accepted risks in `docs/audit.md`.
- [ ] **Step 4: Rerun Step 1.** Expected: no unexplained medium or high findings. Commit and merge to `main`.

### Task 6: Vulnerable branch and exploits

**Files:** On `main`: create `pentest/exploits.py`, `pentest/lab_seed.py`, `compose.lab.yaml`. On `vulnerable`: modify `config/settings.py`, `shop/*`, `pyproject.toml`, `README.md`

**Interfaces:**
- `pentest/exploits.py <base-url> --db PATH --log PATH` prints one line per flaw (`A01-idor VULNERABLE` or `SAFE`) and refuses any host except localhost.
- `pentest/lab_seed.py` creates users `alice` and `bob` with one pending order each.

- [ ] **Step 1: Write the exploits** for `A01-idor`, `A01-redirect`, `A01-csrf`, `A02-debug`, `A02-headers`, `A03-jquery`, `A03-urllib3`, `A04-md5`, `A04-secret-key`, `A05-sqli`, `A05-xss`, `A06-price`, `A06-quantity`, `A07-bruteforce`, `A07-weak-password`, `A07-enumeration`, `A08-webhook`, `A09-no-log`, `A09-password-in-log`, `A10-fail-open`. An exploit that cannot run reports `ERROR`, never `SAFE`.
- [ ] **Step 2: Run them against `main`** locally. Expected: every line is `SAFE`. Commit to `main`.
- [ ] **Step 3: Create `vulnerable`.** The first commit adds a README warning, a 127.0.0.1-only port, and a startup failure when `RAILWAY_ENVIRONMENT` is set.
- [ ] **Step 4: Plant the flaws** from the spec table, one commit per category, named `vuln(A05): ...`.
- [ ] **Step 5: Run the exploits and** `pentest/run_tools.sh before http://localhost:8000`. Expected: every line is `VULNERABLE`.
- [ ] **Step 6: Take screenshots** of the main exploits for the report. Commit the evidence.

### Task 7: Patch and retest

- [ ] **Step 1: Create `patched` from `vulnerable`** and fix one category per commit, named `fix(A05): ...`.
- [ ] **Step 2: Run** `git diff main patched -- config shop pyproject.toml uv.lock`. Expected: no output.
- [ ] **Step 3: Run the exploits and** `pentest/run_tools.sh after http://localhost:8000`. Expected: every line is `SAFE`.
- [ ] **Step 4: Run a passive ZAP baseline scan** of the live site and save it to `pentest/results/live/`.

### Task 8: Report

**Files:** Create `docs/report/zvit.md`, `docs/report/zvit.docx`

- [ ] **Step 1: Write the report in Ukrainian**: site link and architecture; roles; payment; method and tools; first pentest (per flaw: description, evidence, risk); how each was patched, with commit links; second pentest; a before/after table; the real findings from Task 5. State that the flaws in the first pentest were planted on purpose.
- [ ] **Step 2: Check every number and claim** against `pentest/results/`.
- [ ] **Step 3: Export to DOCX** and check that it renders properly. Demo passwords go to the teacher separately, not into the repository.
