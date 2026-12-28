# static-site-to-godaddy

A Claude skill that puts a plain HTML/CSS/JS website on **GoDaddy Node.js Hosting**, with an optional working contact form and custom domain.

**How to install and use it:** see [How to use `static-site-to-godaddy`](../README.md#how-to-use-static-site-to-godaddy) in the main README.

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
