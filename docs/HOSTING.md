# Hosting introtoai.mikyss.ru

**Status: the CI/CD pipeline is Tailscale-ready. The domain already resolves to the server, but
the nginx site, solver API and TLS still need the one-time checklist below. The deploy job stays
off until `DEPLOY_ENABLED=true`.**

Production has two parts:

- the static React build in `web/dist/`, served by nginx;
- a small Python solver API on `127.0.0.1:8000`, proxied by nginx under `/api/`.

Public traffic uses nginx on ports 80/443. Deployment SSH runs over Tailscale, so port 22 does
not need to be exposed to the internet.

Node 22+ builds the frontend. The API uses Python 3.10+ and only the standard library.

## 1. DNS

Add an `A` record for `introtoai` pointing at the server's public IPv4 address.
Add `AAAA` only if the server has a working IPv6 address. Verify:

```bash
dig +short introtoai.mikyss.ru
```

Tailscale is only used for the deployment connection, not for public traffic.

## 2. Server setup (Ubuntu/Debian)

Run as a sudo user on the server:

```bash
sudo apt update && sudo apt install -y nginx rsync certbot python3-certbot-nginx
sudo adduser --disabled-password --shell /bin/bash --gecos "" deploy
sudo mkdir -p /var/www/introtoai /opt/scooter-rebalancing/src /home/deploy/.ssh
sudo chown -R deploy:deploy /var/www/introtoai /opt/scooter-rebalancing /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh
sudo ufw allow 'Nginx Full'
```

Generate the CI key on your laptop and install the public half for `deploy`:

```bash
ssh-keygen -t ed25519 -C "github-actions" -f gh_deploy -N ""
scp gh_deploy.pub you@SERVER:/tmp/gh_deploy.pub
# on the server
sudo -u deploy tee /home/deploy/.ssh/authorized_keys < /tmp/gh_deploy.pub
sudo chmod 600 /home/deploy/.ssh/authorized_keys
rm /tmp/gh_deploy.pub
```

Install the nginx site. The config includes the `/api/` proxy:

```bash
scp deploy/nginx.introtoai.mikyss.ru.conf you@SERVER:/tmp/
# on the server
sudo cp /tmp/nginx.introtoai.mikyss.ru.conf /etc/nginx/sites-available/introtoai.mikyss.ru
sudo ln -sf /etc/nginx/sites-available/introtoai.mikyss.ru /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

## 3. Solver API

Copy the current solver code once, then install the systemd unit:

```bash
rsync -az --delete -e "ssh -i gh_deploy" src/scooter_rebalance/ \
  deploy@SERVER:/opt/scooter-rebalancing/src/scooter_rebalance/

scp deploy/scooter-api.service you@SERVER:/tmp/
# on the server
sudo cp /tmp/scooter-api.service /etc/systemd/system/scooter-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now scooter-api
curl -fsS http://127.0.0.1:8000/api/health
```

The deploy user must be able to restart the service without a password:

```bash
echo 'deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart scooter-api' \
  | sudo tee /etc/sudoers.d/scooter-api
sudo chmod 440 /etc/sudoers.d/scooter-api
sudo visudo -c
```

If the service does not start: `sudo journalctl -u scooter-api -n 50 --no-pager`.

## 4. Tailscale

The server must be on your tailnet. Install Tailscale on the server if needed, join the tailnet,
tag the machine `tag:server`, and note its private address:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
# tag the machine tag:server in the admin console
tailscale ip -4
# allow deployment SSH over the tailnet
sudo ufw allow in on tailscale0 to any port 22 proto tcp
```

Create an OAuth client in the Tailscale admin console:

- scope: `auth_keys`;
- tag: `tag:ci`;
- copy the client ID and secret into GitHub secrets.

The GitHub runner joins the tailnet as `tag:ci`. Allow it to reach SSH on the server:

```json
{
  "tagOwners": {
    "tag:ci": ["autogroup:admin"],
    "tag:server": ["autogroup:admin"]
  },
  "acls": [
    {"action": "accept", "src": ["tag:ci"], "dst": ["tag:server:22"]}
  ]
}
```

If the server is not tagged, replace `tag:server` with its hostname or IP.
`DEPLOY_HOST` should be the Tailscale IPv4 (recommended, for example `100.x.y.z`) or its MagicDNS
name — **not** the public domain. Normal `sshd` on port 22 is enough; Tailscale SSH is optional.

## 5. TLS

DNS must resolve and the nginx site must answer over HTTP before this step. Certbot edits the
nginx config, adds the HTTPS listener and preserves the `/api/` proxy:

```bash
sudo certbot --nginx -d introtoai.mikyss.ru --redirect
sudo certbot renew --dry-run
```

Run Certbot **before** enabling deployment; the first CI smoke test expects a valid
`https://introtoai.mikyss.ru/`.

## 6. GitHub Actions secrets

Repository → Settings → Secrets and variables → Actions:

| Kind | Name | Value |
| --- | --- | --- |
| Secret | `TS_OAUTH_CLIENT_ID` | Tailscale OAuth client ID |
| Secret | `TS_OAUTH_SECRET` | Tailscale OAuth client secret |
| Secret | `DEPLOY_HOST` | Tailscale IPv4 or MagicDNS name |
| Secret | `DEPLOY_USER` | `deploy` |
| Secret | `DEPLOY_SSH_KEY` | full contents of `gh_deploy` (private key) |
| Secret | `DEPLOY_PORT` | optional, defaults to `22` |
| Secret | `DEPLOY_PATH` | optional, defaults to `/var/www/introtoai` |
| Secret | `API_PATH` | optional, defaults to `/opt/scooter-rebalancing` |
| Variable | `SITE_URL` | optional; defaults to `https://introtoai.mikyss.ru` |
| Variable | `DEPLOY_ENABLED` | `true` — this turns the deploy job on |

CLI equivalent:

```bash
gh secret set TS_OAUTH_CLIENT_ID --body CLIENT_ID
gh secret set TS_OAUTH_SECRET --body CLIENT_SECRET
gh secret set DEPLOY_HOST --body 100.x.y.z
gh secret set DEPLOY_USER --body deploy
gh secret set DEPLOY_SSH_KEY < gh_deploy
gh variable set SITE_URL --body https://introtoai.mikyss.ru
gh variable set DEPLOY_ENABLED --body true
```

While `DEPLOY_ENABLED` is unset, the deploy job in `.github/workflows/ci.yml` is skipped
and CI stays green.

## 7. Deploy

Before enabling deployment, verify on the server:

```bash
sudo nginx -t
sudo systemctl status scooter-api --no-pager
curl -fsS http://127.0.0.1:8000/api/health
```

Then push to `main`, or run Actions → CI → Run workflow. The workflow:

1. compiles and tests the Python package, including the solver API;
2. regenerates `web/src/demoPresets.js` and fails if it is stale;
3. installs frontend dependencies, builds `web/dist/`, and uploads it as an artifact;
4. joins the tailnet with the `tag:ci` OAuth client;
5. rsyncs `web/dist/` to `DEPLOY_PATH` (with `--delete`);
6. rsyncs `src/scooter_rebalance/` to `API_PATH/src/` (with `--delete`, excluding `__pycache__`);
7. restarts `scooter-api` through the passwordless sudo rule;
8. checks the page title and `/api/health` at `SITE_URL`.

Concurrent deploys are queued, not cancelled.

If step 8 fails, check `sudo nginx -t`, `sudo tail -50 /var/log/nginx/error.log`,
`sudo journalctl -u scooter-api -n 50 --no-pager`, and the Tailscale ACL.

## Local preview

Terminal 1 — solver API:

```bash
export PYTHONPATH=src
python3 -m scooter_rebalance.api --host 127.0.0.1 --port 8000
```

Terminal 2 — web app:

```bash
cd web
npm install
npm run dev      # http://localhost:5173
npm run build    # production build in web/dist/
npm run preview  # serve the build locally
```

Vite proxies `/api` to `127.0.0.1:8000` in both dev and preview.
Bundled scenarios work without the API; uploading a custom scenario needs it.

Only rebuild the bundled demo data when `web/demo/case.json` or the solver changes:

```bash
PYTHONPATH=src python3 web/demo/build_bundle.py
```

`/` on the domain serves `web/dist/index.html`; all asset paths are absolute,
so the build must live at the domain root.
