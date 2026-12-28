# Claude skills by Cervia

Reusable [Claude](https://claude.ai) skills from [Cervia](https://cervia.ai), shared for anyone to use.
A skill is a folder of instructions, scripts and templates that Claude loads when a task needs it, so it does the job the same proven way every time.

## Skills

| Skill | What it does |
|---|---|
| [`static-site-to-godaddy`](static-site-to-godaddy/) | Puts a plain HTML/CSS/JS website on **GoDaddy Node.js Hosting**: wraps it in a tiny Express app, checks it with GoDaddy's own validator, tests every page locally, adds an optional working contact form, and walks you through connecting your domain and fixing email delivery. |

## Installing a skill

**Claude Code:** copy the skill's folder into `~/.claude/skills/` (for all your projects) or into `.claude/skills/` inside a project.

```bash
git clone https://github.com/mailsunil123/cervia-claude-skills.git
cp -r cervia-claude-skills/static-site-to-godaddy ~/.claude/skills/
```

**Claude apps (web, desktop):** zip the skill's folder (the zip should contain the folder, with `SKILL.md` inside it) and add it in the skills section of your Claude settings, where your plan allows custom skills.

## How to use `static-site-to-godaddy`

Once the skill is installed, you don't run anything yourself. You describe what you want and Claude follows the skill's steps.

**Before you start, have ready:**
- your website folder, with `index.html` at the top (or a zip of it),
- a GoDaddy account with **Node.js Hosting** (part of an eligible GoDaddy Web Hosting plan),
- optionally, an empty GitHub repository for the site and the domain you want to use.

**Step 1: Ask Claude.** Point it at your site and say what you want. For example:

> Put the website in `./my-site` on GoDaddy Node.js Hosting.

> Deploy my site to GoDaddy with a working contact form that emails `hello@example.com`, and connect it to `example.com`.

> My GoDaddy site shows the old page after I pushed an update. Can you check what's wrong?

> My website's contact form says "sent" but I never get the emails. Why?

**Step 2: Claude prepares the site.** It copies your site into a new folder (your original is never changed), adds the small server and settings GoDaddy needs, runs GoDaddy's own validator, and tests every page and link locally. It tells you about anything broken, such as a missing image, before going further.

**Step 3: Claude pushes it to GitHub** (if you gave it a repository), or makes a zip you can upload.

**Step 4: You click through GoDaddy, with Claude guiding you.** GoDaddy doesn't allow automated sign-in, so Claude gives you click-by-click instructions to:
1. open your Node.js Hosting app and connect the GitHub repository (or upload the zip),
2. preview it and click **Publish**,
3. add your domain under **Domain**, including the verification record GoDaddy asks for,
4. with a contact form: add the secret `CONTACT_FORM_RECIPIENT_EMAIL` in **Settings**, then publish again.

**Step 5: Claude checks the live site.** It confirms your domain shows the new site and, with a contact form, can send a test message. If emails don't arrive, it checks your domain's email records and explains the fix in plain English.

**Updating the site later:** ask Claude to make the change, for example *"Add a pricing section and redeploy"*. It updates the files, re-runs the checks and pushes. You click **Publish** in GoDaddy.

**Tip:** if your GoDaddy plan is classic cPanel hosting or Websites + Marketing (the template builder), say so. The skill tells you what works for those instead.

## Using the scripts without Claude

Every script also runs on its own:

```bash
python3 static-site-to-godaddy/scripts/convert.py ./my-site --out ./my-site-godaddy --contact
node    static-site-to-godaddy/scripts/third_party/validate-paas.mjs ./my-site-godaddy
python3 static-site-to-godaddy/scripts/check_site.py ./my-site-godaddy --screenshots ./shots
python3 static-site-to-godaddy/scripts/dns_check.py example.com
```

Requirements: Python 3.9+, Node.js 18+ and npm. Screenshots optionally use Python Playwright.

## Contributing

Issues and pull requests are welcome. Please keep each skill focused on one job, test scripts on a real example, and note anything platform-specific that may change.

## License

MIT, see [LICENSE](LICENSE). `static-site-to-godaddy/scripts/third_party/` contains GoDaddy's MIT-licensed validator; see its README.
