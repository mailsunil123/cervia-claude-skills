# Connecting a custom domain

These steps happen in the user's GoDaddy dashboard. Give them one step at a time and ask what they see if the screen differs: GoDaddy changes its menus often.

## 1. Publish first

The app must be published (not only in preview) before a domain can point at it. In the Node.js Hosting / Airo app, click **Publish** and wait for the temporary address (something like `xxxx.c38.airoapp.ai`) to show the site.

## 2. Open the app's Domain settings

1. Sign in to GoDaddy, open **My Products**, find **Airo AI Builder** or **Node.js Hosting**, and open the app.
2. Open **Domain** in the app's toolbar or settings.

## 3. Connect the domain

- **Domain registered at GoDaddy:** choose the domain from the list, then **Connect Domain** and **Yes, Continue**. If offered, choose **Connect DNS automatically** and **Authorize**.
- **Domain elsewhere:** choose **External Domains**, enter the domain and follow the DNS records it shows at your DNS provider.

Add **both** `example.com` and `www.example.com` so either address works.

## 4. Certificate verification record

The dashboard may say it has not detected a verification record and show something like:

```
Name   _acme-challenge
Value  example.com.a1b2c3d4.dcv.cloudflare.com
```

Add it in GoDaddy **DNS** (My Products › the domain › **DNS** / **Manage DNS**):

| Field | Value |
|---|---|
| Type | `CNAME` |
| Name | `_acme-challenge` (only this; GoDaddy adds the domain) |
| Value | the exact value shown, pasted, no `https://` or spaces |
| TTL | default |

If a record named `_acme-challenge` already exists, delete it first: only one record can use that name. Wait 5 to 10 minutes and click **Check again**. It can take up to an hour.

## 5. Check

Open `https://example.com` and `https://www.example.com`. Both should show the site with a padlock. Use `scripts/dns_check.py example.com` to see what the records point at.

## Do not touch

- **MX** records and email-related **TXT** records (SPF `v=spf1 …`, DKIM, DMARC): changing them can break the domain's email.
- If the dashboard warns it will change MX or email records, stop and review before confirming.
