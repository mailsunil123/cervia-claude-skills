---
name: static-site-to-godaddy
description: Deploy a plain static website (HTML, CSS, JS, images) to GoDaddy Node.js Hosting (Airo), optionally with a working contact form and custom domain. Use when someone wants to put a hand-built, exported or AI-generated static site on GoDaddy, connect it to their GoDaddy domain, fix a GoDaddy deploy that shows the wrong page, or debug contact-form emails that never arrive.
---

# Static site to GoDaddy Node.js Hosting

GoDaddy's Node.js Hosting (also shown as Airo AI Builder apps) does not accept a bare folder of HTML. It runs `npm install`, `npm run build`, then `npm start`, so a static site must be wrapped in a tiny Node.js app. This skill does that wrapping, validates it with GoDaddy's own checker, tests it locally, and guides the user through the GoDaddy dashboard steps that cannot be automated.

## When NOT to use this skill

- The user has classic **GoDaddy Web Hosting with cPanel** and only wants to upload files: tell them to upload the site's files to `public_html` in cPanel File Manager. No wrapping is needed.
- The user has **Websites + Marketing** (GoDaddy's template builder): it cannot host custom HTML. Offer Node.js Hosting (needs an eligible Web Hosting plan) or a free static host instead.
- The project is already a Node.js app (has its own `package.json` with a server or framework): adapt that app instead of wrapping it.

Ask which GoDaddy product they have if it is unclear. They can check under **My Products** in their GoDaddy account.

## Workflow

Work through these steps in order. `SKILL_DIR` is the folder containing this file.

### 1. Find the site

Locate the folder whose top level holds `index.html`. If the site is zipped, unzip it into a new empty folder first. If there is no `index.html` at the top level, ask the user which file is the home page.

### 2. Convert

```bash
python3 SKILL_DIR/scripts/convert.py PATH/TO/SITE --out PATH/TO/OUTPUT --name my-site
```

Options:
- `--contact`: add a server-side contact form endpoint (`POST /api/contact`) that sends through GoDaddy's built-in email gateway. See step 6.
- `--spa`: send unknown paths to `index.html` (single-page apps with client-side routing). Without it, unknown paths get a real 404, which is correct for multi-page sites.
- `--force`: overwrite an existing output folder.

The script copies the site into `OUTPUT/public/`, adds `server.js`, `package.json`, `.npmrc` and `.gitignore`, and runs `npm install` to create the lockfile GoDaddy prefers. It never modifies the original site folder.

### 3. Validate with GoDaddy's checker

```bash
node SKILL_DIR/scripts/third_party/validate-paas.mjs PATH/TO/OUTPUT
```

It must print `OK`. Run it on a clean copy when possible (for example a fresh `git clone`), because a local `node_modules` folder triggers a harmless warning. Fix every error it reports before moving on.

### 4. Test locally

```bash
python3 SKILL_DIR/scripts/check_site.py PATH/TO/OUTPUT
```

It starts the server, requests every HTML page and every local file they link to, and reports anything that does not load. Add `--screenshots DIR` to save desktop and phone screenshots (needs Python Playwright). Fix broken links in the site, then convert again. Look at the screenshots before telling the user it works.

### 5. Deploy

Two ways, both in the user's GoDaddy dashboard (the user must do these clicks; GoDaddy blocks automated sign-in):

- **Git sync (recommended):** commit `OUTPUT` as its own repository, push it to GitHub, then in the Node.js Hosting app connect the repository and branch. Each later push updates the site after **Publish**.
- **Zip upload:** zip the contents of `OUTPUT` without `node_modules` (`git archive --format=zip -o site.zip HEAD` inside a git repo does this) and upload it.

Then: preview, then **Publish**. Publishing needs an eligible GoDaddy Web Hosting plan with a free app slot.

Custom domain: follow [docs/domain-setup.md](docs/domain-setup.md). Read it before advising on DNS.

### 6. Contact form (only with `--contact`)

Read [docs/contact-form.md](docs/contact-form.md). In short:
1. Paste the front-end snippet from `templates/contact-form-snippet.html` into the site's form (or adapt the site's existing form to post JSON to `/api/contact`).
2. The user adds the secret `CONTACT_FORM_RECIPIENT_EMAIL` in the app's Settings, then publishes again.
3. Submit a test message. If the form says "sent" but nothing arrives, run the email check below and follow [docs/email-troubleshooting.md](docs/email-troubleshooting.md).

### 7. Email and DNS health check

```bash
python3 SKILL_DIR/scripts/dns_check.py example.com
```

Shows the domain's website, mail and security records (A/CNAME, MX, SPF, DMARC, certificate verification) in plain English and flags common problems. It needs internet access to `dns.google`; if the environment blocks it, open `https://dns.google/resolve?name=example.com&type=TXT` in a browser instead.

## Rules

- Never edit the user's original site folder; work on the output folder.
- Never ask for or type GoDaddy passwords. The user signs in and clicks in their own browser; you give exact click-by-click steps.
- Never change or delete existing **MX** or email-related **TXT** records when advising on DNS. Only one SPF record may exist: merge new senders into it instead of adding a second.
- If the live site shows an old page after a push, the usual cause is that GoDaddy has not been told to deploy: tell the user to look for a pending update, **Sync** or **Redeploy**, then **Publish**.
- After each change that should be live, check the real URL (for example request `/` and one inner page) instead of assuming.
