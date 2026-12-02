# Hosting introtoai.mikyss.ru

**Status: waiting for the server. Nothing is deployed yet and CI does not try to deploy.**
When the server is active, work through the checklist below.

Production has two parts:

- the static React build in `web/dist/`, served by nginx;
- a small Python solver API on `127.0.0.1:8000`, proxied by nginx under `/api/`.

Node 22+ builds the frontend. The API uses Python 3.10+ and only the standard library.

## 1. DNS

Add an `A` record for `introtoai` pointing at the server IPv4 address.
Add `AAAA` only if the server really has a working IPv6 address.
Wait for propagation: `dig +short introtoai.mikyss.ru`.

## 2. Server setup (Ubuntu/Debian)

```bash
sudo apt update && sudo apt install -y nginx rsync certbot python3-certbot-nginx
sudo adduser --disabled-password --shell /bin/bash --gecos "" deploy
sudo mkdir -p /var/www/introtoai /opt/scooter-rebalancing/src /home/deploy/.ssh
sudo chown -R deploy:deploy /var/www/introtoai /opt/scooter-rebalancing /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh
```

Generate the CI key on your laptop and install the public half on the server:

```bash
ssh-keygen -t ed25519 -C "github-actions" -f gh_deploy -N ""
scp gh_deploy.pub you@SERVER:/tmp/gh_deploy.pub
# on the server
sudo -u deploy tee /home/deploy/.ssh/authorized_keys < /tmp/gh_deploy.pub
sudo chmod 600 /home/deploy/.ssh/authorized_keys
rm /tmp/gh_deploy.pub
```

Install the nginx site from `deploy/nginx.introtoai.mikyss.ru.conf`:

```bash
scp deploy/nginx.introtoai.mikyss.ru.conf you@SERVER:/tmp/
# on the server
sudo cp /tmp/nginx.introtoai.mikyss.ru.conf /etc/nginx/sites-available/introtoai.mikyss.ru
sudo ln -sf /etc/nginx/sites-available/introtoai.mikyss.ru /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Open ports 80 and 443 in the firewall: `sudo ufw allow 'Nginx Full'`.

## 3. Solver API

Copy the current solver code once, then install the systemd unit:

```bash
rsync -az --delete -e "ssh -i gh_deploy" src/scooter_rebalance/ deploy@SERVER:/opt/scooter-rebalancing/src/scooter_rebalance/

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

## 4. TLS

DNS must resolve before this step. Certbot edits the nginx config and adds auto-renewal.

```bash
sudo certbot --nginx -d introtoai.mikyss.ru --redirect
sudo certbot renew --dry-run
```

The config shipped here is HTTP-only on purpose; Certbot adds the 443 listener.
Run Certbot **before** enabling deployment so the first CI smoke test already sees HTTPS.
The `/api/` proxy block is preserved by Certbot.

## 5. GitHub Actions secrets

Repository → Settings → Secrets and variables → Actions:

| Kind | Name | Value |
| --- | --- | --- |
| Secret | `DEPLOY_HOST` | server IP or `introtoai.mikyss.ru` |
| Secret | `DEPLOY_USER` | `deploy` |
| Secret | `DEPLOY_SSH_KEY` | full contents of `gh_deploy` (private key) |
| Secret | `DEPLOY_PORT` | optional, defaults to `22` |
| Secret | `DEPLOY_PATH` | optional, defaults to `/var/www/introtoai` |
| Secret | `API_PATH` | optional, defaults to `/opt/scooter-rebalancing` |
| Variable | `DEPLOY_ENABLED` | `true` — this turns the deploy job on |

CLI equivalent:

```bash
gh secret set DEPLOY_HOST --body SERVER_IP
gh secret set DEPLOY_USER --body deploy
gh secret set DEPLOY_SSH_KEY < gh_deploy
gh variable set DEPLOY_ENABLED --body true
```

While `DEPLOY_ENABLED` is unset, the deploy job in `.github/workflows/ci.yml` is skipped
and CI stays green.

## 6. Deploy

Push to `main`, or run Actions → CI → Run workflow. The workflow:

1. compiles and tests the Python package, including the solver API tests;
2. regenerates `web/src/demoPresets.js` and fails if it is stale;
3. installs frontend dependencies, builds `web/dist/`, and uploads it as an artifact;
4. rsyncs `web/dist/` to `DEPLOY_PATH` (with `--delete`);
5. rsyncs `src/scooter_rebalance/` to `API_PATH/src/` (with `--delete`, excluding `__pycache__`);
6. restarts `scooter-api` through the passwordless sudo rule;
7. checks the page title and `https://introtoai.mikyss.ru/api/health`.

If step 7 fails, check `sudo nginx -t`, `sudo tail -50 /var/log/nginx/error.log`,
`sudo journalctl -u scooter-api -n 50 --no-pager`, and DNS.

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
