# Contact form emails not arriving

Work from the website outwards. Stop at the first step that fails.

## 1. Did the website accept the message?

Submit the form and check the browser's network panel (or ask the user what the page said):

| Answer from `/api/contact` | Meaning | Fix |
|---|---|---|
| 200 `{"success":true}` | The gateway accepted it. Go to step 2. | |
| 500 `Email recipient not configured` | The secret is missing on the live app. | Add `CONTACT_FORM_RECIPIENT_EMAIL` in Settings › Secrets, then **Publish** again. |
| 500 `Failed to send message` | The gateway refused it. | Read the app's logs for `email.send.failed`. |
| 404 or the home page HTML | The live app is an old version without the endpoint. | Sync / redeploy and publish. |

## 2. Does the inbox receive normal email?

Send an ordinary email from another account (for example Gmail) to the recipient address.

- **Doesn't arrive:** the mailbox or forwarding doesn't exist. Set it up under My Products › Email & Office first.
- **Arrives:** the inbox is fine; the problem is mail sent by the website. Continue.

## 3. Check the sending domain's rules

Run `python3 scripts/dns_check.py example.com` and look at SPF and DMARC.

A very common situation: SPF ends in `-all` and lists only the domain's normal mail servers (for example `include:secureserver.net` or Microsoft 365), and DMARC is `p=quarantine` or `p=reject`. Mail from the hosting platform's gateway, sent as an address on that domain, then fails the checks, and receiving servers quarantine or drop it, often silently, even at Gmail.

Fixes, in order of preference:

1. **The app's Settings › Email screen** in Node.js Hosting / Airo. Look for a sender status, a **Verify** button, **Connect DNS automatically**, or DNS records to add. Use the automatic option if offered.
2. **Records it lists:** add DKIM records as given. For SPF, **merge** the new `include:` into the single existing `v=spf1` record; never add a second SPF record.
3. **Quarantine:** in Microsoft 365, admins can release held messages at `security.microsoft.com/quarantine`.

## 4. Still nothing

Contact GoDaddy support with a `messageId` from the app logs (`email.contact_form.sent`):

> My Node.js Hosting app sends contact-form email through the built-in email gateway. The gateway returns success with a messageId, but the email is never delivered (not to my own domain's mailbox and not to Gmail). Can you check the gateway's delivery logs for this messageId?

Meanwhile, keep a visible fallback on the page (the support email address as a `mailto:` link), so no visitor is left without a way to reach you.
