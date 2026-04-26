# Deployment Guide — DevOps Team

This document is written for the DevOps engineer who will deploy and operate
the Stark Quotation System on a VPS. No application-code changes are required.

## 1. Prerequisites

On the target VPS:

- Linux (Ubuntu 22.04 / 24.04 or Debian 12 recommended)
- Docker Engine ≥ 24 and Docker Compose plugin
- Outbound HTTPS access to `login.microsoftonline.com` and `graph.microsoft.com`
- Open port 80 (and 443 if using TLS)
- Minimum hardware: 2 vCPU, 2 GB RAM, 20 GB disk

Install Docker (Ubuntu example):

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # re-login
```

## 2. Get the source

Copy the `stark-quotation-system` folder to the VPS (scp, git, or upload the zip):

```bash
cd /opt
unzip stark-quotation-system.zip            # or: git clone ...
cd stark-quotation-system
```

## 3. Configure environment

```bash
cp .env.example .env
nano .env
```

Set at minimum:

| Variable                     | Purpose                                           |
| ---------------------------- | ------------------------------------------------- |
| `POSTGRES_PASSWORD`          | Strong DB password                                |
| `JWT_SECRET`                 | `openssl rand -hex 64`                            |
| `ADMIN_BOOTSTRAP_PASSWORD`   | First admin user password                         |
| `ADMIN_BOOTSTRAP_EMAIL`      | First admin email                                 |
| `FRONTEND_ORIGIN`            | The public URL users will hit (e.g. `https://quotes.starktech.net`) |
| `PUBLIC_HTTP_PORT`           | Port exposed (default `80`)                       |

Leave M365/Graph variables blank for now — you can fill them in later without
redeploying the DB.

## 4. Bring up the stack

```bash
docker compose up -d --build
docker compose logs -f backend        # watch migrations + bootstrap
```

Expected log output:

```
[entrypoint] Database is reachable
[entrypoint] Running migrations...
[entrypoint] Bootstrapping admin user...
[bootstrap] admin user created: admin@starktechnology.net
[bootstrap] default settings seeded
[bootstrap] quotation counter initialized at 1001
[entrypoint] Starting application...
```

Open `http://<vps>:${PUBLIC_HTTP_PORT}` and sign in with
`ADMIN_BOOTSTRAP_EMAIL` / `ADMIN_BOOTSTRAP_PASSWORD`.

## 5. Enable HTTPS with Let's Encrypt (built-in)

Starting with **v1.4** the stack ships an nginx reverse proxy and a certbot
sidecar that automatically obtains and renews a free Let's Encrypt certificate
for your hostname — no external tooling required.

### 5.1  Point DNS and open ports

Create an A record that points your hostname (e.g. `portal.starktechnology.net`)
at the VPS public IP, and make sure inbound **TCP 80 and 443** are open on both
the VPS firewall and any cloud security group.

```bash
dig +short portal.starktechnology.net     # must return the VPS IP
```

### 5.2  Set HOSTNAME and FRONTEND_ORIGIN

In `.env`:

```bash
HOSTNAME=portal.starktechnology.net
FRONTEND_ORIGIN=https://portal.starktechnology.net
```

### 5.3  First-time bootstrap (HTTP only) to issue the cert

The default `nginx/nginx.conf` expects the certificate to already exist. Before
the first issuance, temporarily mount the HTTP-only bootstrap config so nginx
can start and serve the ACME challenge on port 80.

In `docker-compose.yml`, under the `proxy` service's `volumes:` block, change:

```yaml
  - ./nginx/nginx.conf:/etc/nginx/templates/default.conf.template:ro
```

to:

```yaml
  - ./nginx/nginx-bootstrap.conf:/etc/nginx/templates/default.conf.template:ro
```

Then bring up the stack:

```bash
docker compose up -d
docker compose logs -f proxy      # nginx should start cleanly on :80
```

### 5.4  Issue the certificate (one-shot)

```bash
docker compose run --rm --entrypoint "" certbot \
    certbot certonly --webroot -w /var/www/certbot \
    -d portal.starktechnology.net \
    --email admin@starktechnology.net \
    --agree-tos --no-eff-email
```

On success you'll see:

```
Successfully received certificate.
Certificate is saved at: /etc/letsencrypt/live/portal.starktechnology.net/fullchain.pem
```

### 5.5  Switch nginx to the TLS config

Revert the proxy `volumes:` line back to `./nginx/nginx.conf:/etc/nginx/…`,
then:

```bash
docker compose up -d proxy
```

Your site is now reachable on `https://portal.starktechnology.net`. HTTP
requests are redirected to HTTPS automatically. HSTS is enabled.

### 5.6  Auto-renewal

The `certbot` sidecar loops every 12h and runs `certbot renew`, which is a
no-op until a certificate is within 30 days of expiry. After a successful
renewal, reload nginx to pick up the new cert:

```bash
docker compose exec proxy nginx -s reload
```

You can wire this into a cron/systemd timer if you want it fully hands-off:

```cron
0 4 * * * cd /opt/stark-quotation-system && /usr/bin/docker compose exec proxy nginx -s reload
```

### 5.7  Troubleshooting

| Symptom                                 | Cause / Fix                                                                              |
| --------------------------------------- | ---------------------------------------------------------------------------------------- |
| `Connection refused` during issuance    | Port 80 not reachable from the internet — check firewall / cloud SG / DNS propagation    |
| `Fetching … challenges … Timeout`       | nginx isn't running with the **bootstrap** config yet, so `/.well-known/acme-challenge/` 404s |
| `ssl_certificate … No such file`        | Cert hasn't been issued yet — complete step 5.4 before switching to `nginx.conf`         |
| Browser says "Not secure" on first load | You're still on the bootstrap config; complete step 5.5 and hard-reload                  |

---

**Terminating TLS upstream instead?** If you already front the VPS with
Cloudflare / a load-balancer that does TLS, skip sections 5.3–5.6. Keep the
proxy on its bootstrap HTTP-only config and point the upstream at port 80.

## 6. (Optional) Enable Microsoft 365 SSO

1. Go to Microsoft Entra Admin Center → **App registrations** → **New registration**.
2. Name: `Stark Quotations`. Supported account types: single tenant.
3. Redirect URI (Web): `https://<your-domain>/api/auth/m365/callback`
4. After registration, copy:
   - **Application (client) ID** → `M365_CLIENT_ID`
   - **Directory (tenant) ID** → `M365_TENANT_ID`
5. Under **Certificates & secrets** → **New client secret**, copy the
   generated value → `M365_CLIENT_SECRET`.
6. Under **API permissions** add (type = **Application**):
   - `User.Read.All` (to read user profiles — optional but recommended)
   - `Mail.Send`     (required to send quotation emails)
   Then click **Grant admin consent**.
7. Set `GRAPH_SENDER_UPN` to the mailbox you want emails to come from
   (e.g. `sales@starktechnology.net`). The app will send as that user; emails
   appear in their **Sent Items**.
8. Edit `.env` with the four M365 values + `GRAPH_SENDER_UPN`, then:

```bash
docker compose up -d
```

Users will now see a **Sign in with Microsoft 365** button on the login page.
First-time M365 sign-in automatically creates a user with the default role
**sales**; the admin can change roles in Admin → Users.

## 7. Backup & restore

Data lives in two Docker volumes: `pgdata` (DB) and `storage` (generated .docx files).

**Daily DB backup:**

```bash
docker exec stark-db pg_dump -U stark stark_quotations \
    | gzip > /var/backups/stark-db-$(date +%F).sql.gz
```

**Backup generated quotations:**

```bash
docker run --rm -v stark-quotation-system_storage:/src -v /var/backups:/dst alpine \
    tar czf /dst/stark-storage-$(date +%F).tgz -C /src .
```

**Restore DB:**

```bash
gunzip < stark-db-YYYY-MM-DD.sql.gz | docker exec -i stark-db psql -U stark stark_quotations
```

Schedule both via cron or systemd timer. Rotate older files after ~30 days.

## 8. Upgrading to a new version

```bash
cd /opt/stark-quotation-system
# replace files (git pull / unzip new release)
docker compose up -d --build
```

Migrations run automatically; no manual step required.

## 9. Common operations

| Task                            | Command                                                 |
| ------------------------------- | ------------------------------------------------------- |
| Tail backend logs               | `docker compose logs -f backend`                        |
| Restart a single service        | `docker compose restart backend`                        |
| Run DB shell                    | `docker exec -it stark-db psql -U stark stark_quotations` |
| Drop + recreate the whole stack | `docker compose down -v && docker compose up -d --build` (⚠️ deletes all data) |
| Change admin password           | Log in as admin → Admin → Users → edit row              |
| Upload a new Word template      | Admin → Quotation Template → upload `.docx`             |

## 10. Troubleshooting

- **Backend container keeps restarting** — check `docker compose logs backend`.
  Most common cause: missing `POSTGRES_PASSWORD` / `JWT_SECRET` /
  `ADMIN_BOOTSTRAP_PASSWORD` in `.env`.
- **"Email sending is not configured"** — set the four M365 env vars
  _and_ `GRAPH_SENDER_UPN`, then run `docker compose up -d` to pick up changes.
- **M365 callback error** — the redirect URI in Entra must exactly match
  `<FRONTEND_ORIGIN>/api/auth/m365/callback` (no trailing slash).
- **Cannot upload Excel > 50 MB** — raise `client_max_body_size` in
  `nginx/nginx.conf`.

---

For questions on application behaviour (workflow, roles, fields) see the
in-app **Admin** panel or the top-level `README.md`.
