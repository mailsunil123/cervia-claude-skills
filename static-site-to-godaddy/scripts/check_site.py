#!/usr/bin/env python3
"""Start a converted site locally and check that every page and linked file loads.

Usage:
  python3 check_site.py OUT_DIR [--port 4600] [--screenshots DIR]

Crawls from "/", following local links (href/src/srcset in HTML, url() in CSS),
and reports anything that does not return 200. Also checks that unknown paths
return 404 (or index.html for --spa builds) and, when present, that the contact
endpoint answers. Exit code 1 if anything is broken.
"""
import argparse, os, re, socket, subprocess, sys, time, urllib.error, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, unquote


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        for key in ("href", "src", "poster", "data-src"):
            if d.get(key):
                self.found.append(d[key])
        if d.get("srcset"):
            self.found += [p.strip().split(" ")[0] for p in d["srcset"].split(",") if p.strip()]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def get(url, method="GET", data=None):
    req = urllib.request.Request(url, method=method, data=data, headers={"content-type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), e.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--port", type=int)
    ap.add_argument("--screenshots", help="folder for desktop and phone screenshots (needs Playwright)")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if not os.path.isfile(os.path.join(out, "server.js")):
        sys.exit(f"error: {out} has no server.js. Run convert.py first.")
    if not os.path.isdir(os.path.join(out, "node_modules")):
        print("Installing dependencies (npm install)...")
        subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=out, check=True, capture_output=True)

    port = a.port or free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, PORT=str(port))
    env.pop("CONTACT_FORM_RECIPIENT_EMAIL", None)
    proc = subprocess.Popen(["node", "server.js"], cwd=out, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(50):
            try:
                get(base + "/")
                break
            except Exception:
                if proc.poll() is not None:
                    sys.exit("error: server.js exited on start:\n" + (proc.stdout.read() or ""))
                time.sleep(0.2)
        else:
            sys.exit("error: server did not start within 10 seconds")

        problems, seen, queue, pages = [], set(), ["/"], 0
        # also visit every HTML file in public/, in case some aren't linked
        pub = os.path.join(out, "public")
        for dp, _, fs in os.walk(pub):
            for f in fs:
                if f.lower().endswith(".html"):
                    rel = "/" + os.path.relpath(os.path.join(dp, f), pub).replace(os.sep, "/")
                    queue.append(rel)
        while queue:
            path = queue.pop(0)
            if path in seen:
                continue
            seen.add(path)
            status, ctype, body = get(base + path)
            if status != 200:
                problems.append(f"{status}  {path}")
                continue
            if "text/html" in ctype:
                pages += 1
                p = Links()
                p.feed(body.decode("utf-8", "replace"))
                links = p.found
            elif "text/css" in ctype:
                links = re.findall(r"url\(\s*['\"]?([^'\")]+)", body.decode("utf-8", "replace"))
            else:
                continue
            for link in links:
                if link.startswith(("http:", "https:", "//", "mailto:", "tel:", "data:", "javascript:", "#", "blob:")):
                    continue
                u = urlparse(urljoin(base + path, link))
                if u.netloc != f"127.0.0.1:{port}" or u.path.startswith("/api/"):
                    continue
                target = unquote(u.path) or "/"
                if target not in seen:
                    queue.append(target)

        spa = "SPA = true" in open(os.path.join(out, "server.js")).read()
        status, ctype, _ = get(base + "/this-page-should-not-exist-12345")
        expected = 200 if spa else 404
        if status != expected:
            problems.append(f"unknown path returned {status}, expected {expected}")

        contact = "/api/contact" in open(os.path.join(out, "server.js")).read()
        if contact:
            status, _, body = get(base + "/api/contact", "POST", b'{"name":"a","email":"a@b.co","message":"hi"}')
            if status == 500 and b"not configured" in body:
                print("contact form: endpoint works (says recipient not configured, as expected locally)")
            else:
                problems.append(f"contact endpoint answered {status}: {body[:120]!r}")

        print(f"Checked {pages} pages and {len(seen) - pages} files.")
        if a.screenshots:
            shots(base, a.screenshots)
        if problems:
            print("\nProblems:")
            for p in problems:
                print("  " + p)
            sys.exit(1)
        print("All good: every page and linked file loads.")
    finally:
        proc.terminate()


def shots(base, folder):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("screenshots skipped: install Python Playwright (pip install playwright && playwright install chromium)")
        return
    os.makedirs(folder, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, w, h in (("desktop", 1366, 900), ("phone", 390, 844)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(base + "/", wait_until="networkidle")
            wide = pg.evaluate("document.documentElement.scrollWidth")
            if wide > w:
                print(f"warning: page is {wide}px wide on a {w}px {name} screen (sideways scrolling)")
            path = os.path.join(folder, f"home-{name}.png")
            pg.screenshot(path=path, full_page=True)
            print(f"screenshot: {path}")
        b.close()


if __name__ == "__main__":
    main()
