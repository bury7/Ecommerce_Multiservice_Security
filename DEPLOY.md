# Deploying the hardened build to Railway

Only the **hardened `main`** branch is meant to be hosted. Never deploy
`main-vuln` to a public host — it is deliberately vulnerable.

Railway builds the image from the `Dockerfile` (pinned in `railway.json`),
terminates TLS at its edge, and runs the container over plain HTTP on `$PORT`.
Django still issues `Secure` / `HttpOnly` / `SameSite=Strict` cookies and HSTS
because it trusts the edge's `X-Forwarded-Proto` header. The app detects Railway
through the `RAILWAY_ENVIRONMENT` variable (which Railway sets automatically).

## 1. Push `main` to GitHub

The deploy pulls from GitHub, so the branch has to be there first:

```sh
git add -A
git commit -m "Make the hardened build deployable on Railway"
git push origin main
```

## 2. Create the Railway service

1. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**.
2. Pick `bury7/Ecommerce_Multiservice_Security`, branch **`main`**.
3. Railway reads `railway.json` and builds the `Dockerfile` — no build config needed.

## 3. Set the environment variables

Project → the service → **Variables** → add:

| Variable | Value |
|---|---|
| `SECRET_KEY` | A long random string. Generate one: `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `NOVAPAY_PRIVATE_KEY` | The contents of `novapay_test_key.pem` (NovaPay's published **test** key). Paste the whole PEM; if the field is single-line, join it with `\n`. |
| `DEMO_CUSTOMER_PASSWORD` | Password for the seeded `customer` account. Pick a real one, e.g. `Keyhole-shopper-2026`. |
| `DEMO_ADMIN_PASSWORD` | Password for the seeded `shopadmin` account. Pick a real one, e.g. `Keyhole-admin-2026`. |

Do **not** set `RAILWAY_ENVIRONMENT`, `RAILWAY_PUBLIC_DOMAIN` or `PORT` — Railway
injects those itself.

The app seeds two accounts on first boot, each switched on only once its password
variable is set (no password → the account stays disabled):

| Role | Username | Password | What it can do |
|---|---|---|---|
| Shopper | `customer` | `DEMO_CUSTOMER_PASSWORD` | Browse, add to cart, pay (NovaPay test), see own orders and reviews. |
| Shop admin | `shopadmin` | `DEMO_ADMIN_PASSWORD` | Everything above, plus the `/admin` dashboard: products, orders, reviews. |

These are the only login accounts. Anyone else can self-register at `/accounts/register/`.
To rotate a password, change the variable in Railway and redeploy.

## 4. Generate the public domain

Service → **Settings → Networking → Generate Domain**. This creates the
`*.up.railway.app` URL and sets `RAILWAY_PUBLIC_DOMAIN`, triggering a redeploy so
Django trusts the domain for CSRF.

## 5. (Optional) Persist the database

The app stores SQLite at `/data/lab.sqlite3`. Without a volume the data (orders,
new accounts) resets on every redeploy, which is fine for a demo. To keep it:
service → **Settings → Volumes → add a volume** mounted at `/data`.

## 6. Verify

- The deploy's **health check** (`/healthz`) must go green.
- Open `https://<your-domain>` and sign in with the demo accounts from step 3.
- A checkout should reach NovaPay's test screen (needs `NOVAPAY_PRIVATE_KEY`).

Put the live URL in the README's branch table when it is up.

## Repository description and topics (optional)

Run these yourself if you want the GitHub metadata set:

```sh
gh repo edit bury7/Ecommerce_Multiservice_Security \
  --description "Django e-commerce shop built as an OWASP Top 10:2025 security lab: planted vulnerabilities, penetration test, fixes and re-test, with full before/after evidence." \
  --add-topic django --add-topic python --add-topic owasp --add-topic owasp-top-10 \
  --add-topic web-security --add-topic penetration-testing --add-topic appsec \
  --add-topic security-hardening --add-topic docker --add-topic e-commerce
```

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `400 Bad Request` | The domain isn't generated yet (step 4), so the host isn't allowed. Generate it and redeploy. |
| `403` / CSRF failure on login | `RAILWAY_PUBLIC_DOMAIN` not present yet — redeploy after generating the domain. |
| Checkout says the payment service is unavailable | `NOVAPAY_PRIVATE_KEY` is missing or malformed. Re-paste the PEM. |
| Health check never passes | Check the deploy logs; usually a missing `SECRET_KEY`. |
