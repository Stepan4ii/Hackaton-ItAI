# Hosting introtoai.mikyss.ru

**Status: the deploy pipeline targets the public VPS at `185.204.0.12`. The server still answers
with the default nginx page and a certificate for another domain, so the one-time nginx, API
service and Certbot steps below must be applied before enabling deployment.**

Production layout:

- static React build: `/srv/introtoai/site`
- Python solver API: `/srv/introtoai/api`, listening on `127.0.0.1:8080`
- nginx proxies `/api/` to the API and serves the static build
- deployment: key-only SSH from the GitHub runner to `185.204.0.12`; Tailscale is not required

The VPS is Ubuntu 20.04 with nginx 1.18 and Python 3.8+. The API uses only the standard library.
Node 22+ is only needed to build the frontend.

## 1. DNS

`introtoai.mikyss.ru` already points at `185.204.0.12`. Verify:

```bash
dig +short introtoai.mikyss.ru
```

## 2. Server setup

Run as a sudo user on the VPS:

```bash
sudo apt update && sudo apt install -y nginx rsync certbot python3-certbot-nginx
sudo adduser --disabled-password --shell /bin/bash --gecos "" deploy
sudo mkdir -p /srv/introtoai/site /srv/introtoai/api /home/deploy/.ssh
sudo chown -R deploy:deploy /srv/introtoai /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh
sudo ufw allow 'Nginx Full'
```

Generate the CI key on your laptop and install the public half for `deploy`:

```bash
ssh-keygen -t ed25519 -C "github-actions" -f gh_deploy -N ""
scp gh_deploy.pub you@185.204.0.12:/tmp/gh_deploy.pub
# on the VPS
sudo -u deploy tee /home/deploy/.ssh/authorized_keys < /tmp/gh_deploy.pub
sudo chmod 600 /home/deploy/.ssh/authorized_keys
rm /tmp/gh_deploy.pub
```

Install the nginx site:

```bash
scp deploy/nginx.introtoai.mikyss.ru.conf you@185.204.0.12:/tmp/
# on the VPS
sudo cp /tmp/nginx.introtoai.mikyss.ru.conf /etc/nginx/sites-available/introtoai.mikyss.ru
sudo ln -sf /etc/nginx/sites-available/introtoai.mikyss.ru /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

The config uses `/srv/introtoai/site`, proxies `/api/` to `127.0.0.1:8080`, caches `/assets/`
and falls back to `index.html`.

## 3. Solver API

Copy the package once, then install the systemd unit:

```bash
rsync -az --delete -e "ssh -i gh_deploy" src/scooter_rebalance/ \
  deploy@185.204.0.12:/srv/introtoai/api/scooter_rebalance/

scp deploy/scooter-api.service you@185.204.0.12:/tmp/
# on the VPS
sudo cp /tmp/scooter-api.service /etc/systemd/system/scooter-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now scooter-api
curl -fsS http://127.0.0.1:8080/api/health
```

The service runs:

```text
PYTHONPATH=/srv/introtoai/api python3 -m scooter_rebalance.api --host 127.0.0.1 --port 8080
```

The deploy user must be able to restart it without a password:

```bash
echo 'deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart scooter-api' \
  | sudo tee /etc/sudoers.d/scooter-api
sudo chmod 440 /etc/sudoers.d/scooter-api
sudo visudo -c
```

If it does not start: `sudo journalctl -u scooter-api -n 50 --no-pager`.

## 4. TLS

DNS and the nginx site must be live over HTTP first. Certbot edits the nginx config, adds the
HTTPS listener and preserves the `/api/` proxy:

```bash
sudo certbot --nginx -d introtoai.mikyss.ru --redirect
sudo certbot renew --dry-run
```

Run Certbot before enabling deployment; the CI smoke test expects a valid certificate for
`https://introtoai.mikyss.ru/`.

## 5. GitHub Actions secrets

Repository → Settings → Secrets and variables → Actions:

| Kind | Name | Value |
| --- | --- | --- |
| Secret | `DEPLOY_HOST` | `185.204.0.12` |
| Secret | `DEPLOY_USER` | `deploy` |
| Secret | `DEPLOY_SSH_KEY` | full contents of `gh_deploy` (private key) |
| Secret | `DEPLOY_PORT` | optional, defaults to `22` |
| Secret | `DEPLOY_PATH` | optional, defaults to `/srv/introtoai/site` |
| Secret | `API_PATH` | optional, defaults to `/srv/introtoai/api` |
| Variable | `SITE_URL` | optional; defaults to `https://introtoai.mikyss.ru` |
| Variable | `DEPLOY_ENABLED` | `true` — turns the deploy job on |

CLI equivalent:

```bash
gh secret set DEPLOY_HOST --body 185.204.0.12
gh secret set DEPLOY_USER --body deploy
gh secret set DEPLOY_SSH_KEY < gh_deploy
gh variable set SITE_URL --body https://introtoai.mikyss.ru
gh variable set DEPLOY_ENABLED --body true
```

While `DEPLOY_ENABLED` is unset, the deploy job in `.github/workflows/ci.yml` is skipped
and CI stays green.

## 6. Deploy

Before enabling deployment, verify on the VPS:

```bash
sudo nginx -t
sudo systemctl status scooter-api --no-pager
curl -fsS http://127.0.0.1:8080/api/health
```

Then push to `main`, or run Actions → CI → Run workflow. The workflow:

1. runs the Python tests, including the solver API tests;
2. checks that `web/src/demoPresets.js` is current;
3. builds `web/dist/` and uploads it as an artifact;
4. rsyncs `web/dist/` to `/srv/introtoai/site` (with `--delete`);
5. rsyncs `src/scooter_rebalance/` to `/srv/introtoai/api/scooter_rebalance/`;
6. restarts `scooter-api` through the sudo rule;
7. checks the page title and `/api/health` at `SITE_URL`.

Concurrent deploys are queued, not cancelled.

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

Vite proxies `/api` to `127.0.0.1:8000` in dev and preview.
Bundled scenarios work without the API; uploading a custom scenario needs it.

Only rebuild the bundled demo data when `web/demo/case.json` or the solver changes:

```bash
PYTHONPATH=src python3 web/demo/build_bundle.py
```
