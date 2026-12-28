// ---- Contact form: POST /api/contact (sends via GoDaddy's email gateway) ----
// Set the secret CONTACT_FORM_RECIPIENT_EMAIL in the app's Settings, then publish.
const { sendEmail } = require('./src/server/email');
app.set('trust proxy', true);
app.use('/api', express.json({ limit: '20kb' }));

const CONTACT_WINDOW_MS = 10 * 60 * 1000; // 5 messages per visitor per 10 minutes
const CONTACT_MAX = 5;
const contactHits = new Map();
function contactLimited(ip) {
  const now = Date.now();
  const recent = (contactHits.get(ip) || []).filter((t) => now - t < CONTACT_WINDOW_MS);
  recent.push(now);
  contactHits.set(ip, recent);
  if (contactHits.size > 5000) contactHits.clear();
  return recent.length > CONTACT_MAX;
}
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const clean = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');

app.post('/api/contact', async (req, res) => {
  const recipient = process.env.CONTACT_FORM_RECIPIENT_EMAIL;
  if (!recipient) {
    console.error('email.contact_form.recipient_unset');
    return res.status(500).json({ error: 'Email recipient not configured' });
  }
  const body = req.body || {};
  if (clean(body.website, 200)) return res.json({ success: true }); // honeypot: bots fill it
  if (contactLimited(req.ip || 'unknown')) {
    return res.status(429).json({ error: 'Too many messages. Please try again later.' });
  }
  const name = clean(body.name, 200);
  const email = clean(body.email, 200);
  const company = clean(body.company, 200);
  const message = clean(body.message, 5000);
  if (!name || !email || !message) {
    return res.status(400).json({ error: 'Please fill in your name, email and message.' });
  }
  if (!EMAIL_RE.test(email)) {
    return res.status(400).json({ error: 'Please enter a valid email address.' });
  }
  try {
    const { messageId } = await sendEmail({
      to: recipient,
      replyTo: email, // replies go straight to the visitor
      subject: `Website enquiry: ${name}${company ? ` (${company})` : ''}`.replace(/[\r\n]+/g, ' '),
      text: `New message from the website contact form\n\nName: ${name}\nEmail: ${email}\nCompany: ${company || '-'}\n\n${message}`,
      // No html field: visitor input is never put into HTML.
    });
    console.log('email.contact_form.sent', { messageId, recipientDomain: recipient.split('@')[1] });
    res.json({ success: true });
  } catch (error) {
    console.error('email.send.failed', error);
    res.status(500).json({ error: 'Failed to send message' });
  }
});
// ---- end contact form ----
