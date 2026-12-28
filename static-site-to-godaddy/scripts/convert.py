#!/usr/bin/env python3
"""Wrap a static website so it runs on GoDaddy Node.js Hosting.

Usage:
  python3 convert.py SITE_DIR [--out OUT_DIR] [--name NAME] [--contact] [--spa] [--force]

SITE_DIR must contain index.html at its top level. The original folder is never changed.
OUT_DIR gets:
  public/          a copy of the site
  server.js        small Express server (serves public/, honours PORT)
  package.json     name, version, main, build and start scripts, engines
  .npmrc           public npm registry (a GoDaddy requirement)
  .gitignore
  package-lock.json  created by `npm install` when npm is available
  src/server/email.js  (--contact only) GoDaddy email gateway helper
"""
import argparse, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(os.path.dirname(HERE), "templates")
SKIP = {".git", "node_modules", ".DS_Store", "Thumbs.db", "__MACOSX", ".vscode", ".idea"}


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s or "static-site")[:60]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("site")
    ap.add_argument("--out")
    ap.add_argument("--name")
    ap.add_argument("--contact", action="store_true", help="add POST /api/contact using GoDaddy's email gateway")
    ap.add_argument("--spa", action="store_true", help="send unknown paths to index.html")
    ap.add_argument("--force", action="store_true", help="replace OUT_DIR if it exists")
    ap.add_argument("--no-install", action="store_true", help="skip npm install")
    a = ap.parse_args()

    site = os.path.abspath(a.site)
    if not os.path.isdir(site):
        fail(f"{site} is not a folder")
    if not os.path.isfile(os.path.join(site, "index.html")):
        htmls = [f for f in os.listdir(site) if f.lower().endswith((".html", ".htm"))]
        hint = f" HTML files found: {', '.join(sorted(htmls))}." if htmls else ""
        fail(f"no index.html at the top of {site}. Rename the home page to index.html or point at the right folder.{hint}")
    if os.path.isfile(os.path.join(site, "package.json")):
        fail(f"{site} already has a package.json, so it is a Node.js project, not a plain static site. "
             "Adapt that app for GoDaddy instead of wrapping it.")

    out = os.path.abspath(a.out or site.rstrip(os.sep) + "-godaddy")
    if out == site or out.startswith(site + os.sep):
        fail("--out must be outside the site folder")
    if os.path.exists(out):
        if not a.force:
            fail(f"{out} already exists (use --force to replace it)")
        shutil.rmtree(out)
    name = slug(a.name or os.path.basename(site))

    # 1. Copy the site into public/
    public = os.path.join(out, "public")
    shutil.copytree(site, public, ignore=lambda d, names: [n for n in names if n in SKIP])
    files = sum(len(fs) for _, _, fs in os.walk(public))

    # 2. server.js
    server = open(os.path.join(TEMPLATES, "server.js"), encoding="utf-8").read()
    server = server.replace("__SPA__", "true" if a.spa else "false")
    if a.contact:
        route = open(os.path.join(TEMPLATES, "contact-route.js"), encoding="utf-8").read()
        server = server.replace("/*__CONTACT_ROUTE__*/", route)
        os.makedirs(os.path.join(out, "src", "server"))
        shutil.copy(os.path.join(TEMPLATES, "src", "server", "email.js"), os.path.join(out, "src", "server", "email.js"))
    else:
        server = server.replace("/*__CONTACT_ROUTE__*/\n", "")
    open(os.path.join(out, "server.js"), "w", encoding="utf-8").write(server)

    # 3. package.json, .npmrc, .gitignore
    pkg = {
        "name": name,
        "version": "1.0.0",
        "private": True,
        "description": "Static website served for GoDaddy Node.js Hosting",
        "main": "server.js",
        "scripts": {"build": "echo \"static site: nothing to build\"", "start": "node server.js"},
        "engines": {"node": ">=18"},
        "dependencies": {"express": "^4.21.0"},
    }
    with open(os.path.join(out, "package.json"), "w") as f:
        json.dump(pkg, f, indent=2)
        f.write("\n")
    open(os.path.join(out, ".npmrc"), "w").write("registry=https://registry.npmjs.org/\n")
    open(os.path.join(out, ".gitignore"), "w").write("node_modules/\n.DS_Store\n*.zip\n.env\n")

    # 4. Lockfile
    installed = False
    if not a.no_install:
        npm = shutil.which("npm")
        if not npm:
            print("warning: npm not found, so no package-lock.json was created. Run `npm install` in the output folder.")
        else:
            r = subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=out, capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stdout[-2000:], r.stderr[-2000:], sep="\n")
                fail("npm install failed (see output above)")
            installed = True
            lock = open(os.path.join(out, "package-lock.json")).read()
            private = [u for u in re.findall(r'"resolved":\s*"([^"]+)"', lock) if not u.startswith("https://registry.npmjs.org/")]
            if private:
                fail("package-lock.json points at a private registry; GoDaddy cannot install from it. "
                     "Delete it and run `npm install` again with the public registry.")

    print(f"Converted {files} site files -> {out}")
    print(f"  name: {name}   contact form: {'yes' if a.contact else 'no'}   single-page app: {'yes' if a.spa else 'no'}")
    print(f"  lockfile: {'created' if installed else 'not created'}")
    skill = os.path.dirname(HERE)
    print("\nNext:")
    print(f"  node {os.path.join(skill, 'scripts', 'third_party', 'validate-paas.mjs')} {out}")
    print(f"  python3 {os.path.join(skill, 'scripts', 'check_site.py')} {out}")
    if a.contact:
        print("  Add the form from templates/contact-form-snippet.html to the site, and set the secret")
        print("  CONTACT_FORM_RECIPIENT_EMAIL in the GoDaddy app's Settings before publishing.")


if __name__ == "__main__":
    main()
