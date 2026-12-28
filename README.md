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

Then just ask, for example: *"Put the website in ./my-site on GoDaddy Node.js Hosting, with a contact form."*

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
