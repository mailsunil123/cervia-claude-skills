# static-site-to-godaddy

A Claude skill that puts a plain HTML/CSS/JS website on **GoDaddy Node.js Hosting**, with an optional working contact form and custom domain.

**Use it when** you have a plain website (hand-built, exported or AI-generated) and want it live on GoDaddy Node.js Hosting, need a working contact form, need to connect your GoDaddy domain, or your contact-form emails aren't arriving. **Not for** cPanel uploads, GoDaddy Websites + Marketing, or apps that are already Node.js projects.

**Time saved:** roughly 4–9 hours by hand down to about 30–45 minutes for a first deployment, most of which is GoDaddy's own dashboard clicks. See the [full breakdown](../README.md#how-much-time-static-site-to-godaddy-saves).

**How to install and use it:** see [When to use](../README.md#when-to-use-static-site-to-godaddy) and [How to use](../README.md#how-to-use-static-site-to-godaddy) in the main README.

Quick example, once installed, ask Claude:

> Put the website in `./my-site` on GoDaddy Node.js Hosting, with a contact form that emails `hello@example.com`.

## What's in this folder

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions Claude follows (when to use the skill, and the 7 steps) |
| `scripts/convert.py` | Wraps a static site for GoDaddy (`--contact`, `--spa` options) |
| `scripts/check_site.py` | Tests every page and linked file locally, optional screenshots |
| `scripts/dns_check.py` | Explains a domain's website and email DNS records |
| `scripts/third_party/validate-paas.mjs` | GoDaddy's own deploy checker (MIT) |
| `templates/` | Server, contact form route, email helper, front-end form snippet |
| `docs/` | Domain setup, contact form setup, email troubleshooting |
