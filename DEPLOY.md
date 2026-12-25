# Deploying to Railway

The live shop, <https://ecommercemultiservicesecurity.up.railway.app>, was set up with these
steps.

Deploy only the hardened **`main`** branch. `main-vuln` is deliberately vulnerable; its
entrypoint and settings both stop as soon as they detect Railway.

Railway builds the `Dockerfile`, terminates TLS at its edge and sends plain HTTP to the
container on `$PORT`. The app recognises Railway by the `RAILWAY_ENVIRONMENT` variable,
which Railway sets itself.

## 1. Create the service

1. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**.
2. Pick this repository and check that the branch is **`main`**. If the branches do not
   load, [install the Railway app](https://github.com/apps/railway-app/installations/new)
   on the GitHub account that owns the repository.
3. Service → **Settings → Deploy → Healthcheck**: set the path to `/health`. Railway no
   longer reads `railway.json` for new services.

The first build starts right away. It works without any variables, but the demo accounts
stay switched off and checkout cannot reach NovaPay until step 2.

## 2. Set the variables

Service → **Variables**:

| Variable | Value |
|---|---|
| `SECRET_KEY` | Output of `openssl rand -hex 40` |
| `DEMO_CUSTOMER_PASSWORD` | Output of `openssl rand -base64 18` |
| `DEMO_ADMIN_PASSWORD` | Output of `openssl rand -base64 18`, run again |
| `NOVAPAY_PRIVATE_KEY` | The whole `novapay_test_key.pem`, including the BEGIN and END lines |

Generate the passwords. Never use one that is written in this repository, such as the
local ones in the README: the repository is public, and `shopadmin` can change prices.

Do not set `PORT` or any `RAILWAY_*` variable.

| Username | Password | Can do |
|---|---|---|
| `customer` | `DEMO_CUSTOMER_PASSWORD` | buy, review, see own orders |
| `shopadmin` | `DEMO_ADMIN_PASSWORD` | the same, plus `/admin/`: products, all orders, reviews |

Anyone can register another customer at `/accounts/register/`. To change a demo password,
change its variable and redeploy.

## 3. Add a volume

Attach a volume to the service with the mount path **`/data`**. The SQLite database lives
there. Without a volume, every redeploy deletes the orders and registered accounts.

Keep the service at **one replica**: SQLite and the login limits are not shared between
containers.

## 4. Generate the domain, then redeploy

1. Service → **Settings → Networking → Generate Domain**.
2. **Redeploy** the service. The app reads its own address at start-up, and NovaPay sends
   customers back to that address after they pay.

Only the generated `*.up.railway.app` domain works. A custom domain also needs a change in
`src/config/settings.py`.

## 5. Check it

- `https://<domain>/health` answers `ok`.
- `customer` and `shopadmin` can log in, and the README's local passwords do not work.
- A checkout opens NovaPay. Pay with the test card shown in the cart, then check that the
  order says **Paid**.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Health check fails | Read the deploy logs. A crash at start-up prints its reason there. |
| `400 Bad Request` | The site is opened through a custom domain (see step 4). |
| `Please enter a correct username and password` for a demo account | Its password variable is missing. Set it and redeploy. |
| "The payment service is not responding" | `NOVAPAY_PRIVATE_KEY` is missing or incomplete. The logs name the reason. |
| After paying, the browser goes to `https://localhost` | The service was not redeployed after the domain was generated. |
| Orders disappear after a deploy | There is no volume at `/data`. |
