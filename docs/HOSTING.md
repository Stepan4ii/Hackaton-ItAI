# Hosting introtoai.mikyss.ru

**Status: waiting for the server. Nothing is deployed yet and CI does not try to deploy.**
When the server is active, work through the checklist below.

The production site is the static build of the React app in `web/` (Vite outputs `web/dist/`).
No Python runs in production. Hosting = nginx serving static files + Let's Encrypt TLS.
Node 22+ and npm are needed only to build the frontend.

## 1. DNS

Add an `A` record for `introtoai` pointing at the server IPv4 address.
Add `AAAA` only if the server really has a working IPv6 address.
Wait for propagation: `dig +short introtoai.mikyss.ru`.

## 2. Server setup (Ubuntu/Debian)

```bash
sudo apt update && sudo apt install -y nginx rsync certbot python3-certbot-nginx
sudo adduser --disabled-password --shell /bin/bash --gecos "" deploy
sudo mkdir -p /var/www/introtoai /home/deploy/.ssh
sudo chown -R deploy:deploy /var/www/introtoai /home/deploy/.ssh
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

Open ports 80 and 443 in the firewall (`ufw allow 'Nginx Full'`).

## 3. TLS

DNS must resolve before this step. Certbot edits the nginx config and adds auto-renewal.

```bash
sudo certbot --nginx -d introtoai.mikyss.ru --redirect
sudo certbot renew --dry-run
```

The config shipped here is HTTP-only on purpose; Certbot adds the 443 listener.
Run Certbot **before** enabling deployment so the first CI smoke test already sees HTTPS.

## 4. GitHub Actions secrets

Repository → Settings → Secrets and variables → Actions:

| Kind | Name | Value |
| --- | --- | --- |
| Secret | `DEPLOY_HOST` | server IP or `introtoai.mikyss.ru` |
| Secret | `DEPLOY_USER` | `deploy` |
| Secret | `DEPLOY_SSH_KEY` | full contents of `gh_deploy` (private key) |
| Secret | `DEPLOY_PORT` | optional, defaults to `22` |
| Secret | `DEPLOY_PATH` | optional, defaults to `/var/www/introtoai` |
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

## 5. Deploy

Push to `main`, or run Actions → CI → Run workflow. The workflow:

1. compiles and tests the Python package;
2. regenerates `web/src/demoPresets.js` and fails if it is stale;
3. installs frontend dependencies, builds `web/dist/`, and uploads it as an artifact;
4. rsyncs `web/dist/` to `DEPLOY_PATH` (with `--delete`);
5. fetches `https://introtoai.mikyss.ru/` and checks the page title.

If step 5 fails, check `sudo nginx -t`, `sudo tail -50 /var/log/nginx/error.log`, and DNS.

## Local preview (UI work)

```bash
cd web
npm install
npm run dev      # http://localhost:5173
npm run build    # production build in web/dist/
npm run preview  # serve the build locally
```

Only rebuild the bundled demo data when `web/demo/case.json` or the solver changes:

```bash
PYTHONPATH=src python3 web/demo/build_bundle.py
```

Remember: `/` on the domain serves `web/dist/index.html`; all asset paths are absolute,
so the build must live at the domain root.
