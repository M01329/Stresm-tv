#!/usr/bin/env python3
"""Moves the app and the website to your own domain (for example heimvutv.com).

    python3 tools/set_domain.py heimvutv.com            # switch now
    python3 tools/set_domain.py heimvutv.com --if-live  # only if the domain already shows this website

--if-live is used by the daily "Switch to own domain" workflow: it does nothing
until the domain's DNS points to GitHub Pages and the site answers there, then
switches once. Old apps keep working, because the GitHub address forwards to
the new domain."""
import json, os, re, sys, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
KEYS = {"REMOTE_LIST_BASE": "channels", "UPDATES_URL": "updates/", "GUIDE_URL": "guide/HeimvuTV-guide.mp4"}


def live(domain):
    want = json.load(open(os.path.join(ROOT, "www", "version.json")))["version"]
    try:
        req = urllib.request.Request(f"https://{domain}/updates/version.json", headers={"User-Agent": "HeimvuTV-domain-check"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r).get("version") == want
    except Exception as e:
        print(f"{domain} is not showing the website yet ({type(e).__name__}).")
        return False


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    domain = sys.argv[1].strip().lower().replace("https://", "").strip("/")
    if not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", domain):
        print("Not a domain:", domain); return 2
    cfg = os.path.join(ROOT, "www", "js", "countries.js")
    js = open(cfg, encoding="utf-8").read()
    if f'"https://{domain}/' in js:
        print(f"Already using {domain}.")
        print("UNCHANGED"); return 0
    if "--if-live" in sys.argv and not live(domain):
        print("UNCHANGED"); return 0
    for key, path in KEYS.items():
        js = re.sub(r'(\n  %s:\s*)"[^"]*"' % key, lambda m: m.group(1) + f'"https://{domain}/{path}"', js, count=1)
    open(cfg, "w", encoding="utf-8").write(js)
    open(os.path.join(ROOT, "website", "CNAME"), "w").write(domain + "\n")
    readme = os.path.join(ROOT, "README.md")
    s = open(readme, encoding="utf-8").read()
    s = re.sub(r"https://m01329\.github\.io/Stresm-tv/", f"https://{domain}/", s)
    open(readme, "w", encoding="utf-8").write(s)
    with open(os.path.join(ROOT, "NEXT_RELEASE.md"), "a", encoding="utf-8") as f:
        f.write(f"- Improved: HeimvuTV now uses its own address, {domain}\n")
    print(f"Switched the app and website to https://{domain}/")
    print("CHANGED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
