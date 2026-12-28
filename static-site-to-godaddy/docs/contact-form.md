# Contact form

Converting with `--contact` adds `POST /api/contact` to `server.js` and copies `src/server/email.js`, a helper for the email gateway that GoDaddy Node.js Hosting runs inside every app (on `127.0.0.1:2525`). No SMTP account, password or third-party service is needed.

## Wire up the page

Use `templates/contact-form-snippet.html`, or adapt the site's existing form so that on submit it:

1. calls `preventDefault()`,
2. POSTs JSON `{name, email, company, message, website}` to `/api/contact` (`website` is a hidden honeypot field that must stay empty),
3. shows a message based on the answer: `{"success": true}` means accepted; 400 and 429 carry a readable `error`; anything else should tell the visitor to email you directly.

Set `SUPPORT_EMAIL` in the snippet to the address visitors can write to if sending fails.

## Settings in GoDaddy

In the app's **Settings › Secrets** (sometimes "Environment variables") add:

| Name | Value |
|---|---|
| `CONTACT_FORM_RECIPIENT_EMAIL` | the inbox that should receive messages |

Then **Publish** again: settings only reach the live app on a new deploy. Without it the endpoint answers `500 Email recipient not configured` on purpose, so messages are never silently dropped.

## What the endpoint does

- Requires name, email and message; checks the email looks valid.
- Ignores submissions where the honeypot is filled (bots), but answers "success" so they move on.
- Allows 5 messages per visitor IP per 10 minutes.
- Sends plain text only, with **Reply-To** set to the visitor, so replying in your inbox answers them.
- Does not set a From address: GoDaddy picks the app's sender address.
- Logs `email.contact_form.sent {messageId}` for each accepted message, useful when asking GoDaddy support about delivery.

## Testing

1. Locally, `scripts/check_site.py` confirms the endpoint answers (it reports "recipient not configured", which is expected without the gateway).
2. Live: submit the form once with obviously test content. The page should say it was sent.
3. If it says sent but nothing arrives within 10 minutes (check spam and quarantine too), see [email-troubleshooting.md](email-troubleshooting.md).
