#!/usr/bin/env python3
"""Checks that the live website (GitHub Pages) works, the way the TV app and
visitors use it. Exit code 1 if anything is wrong.

    python3 tools/site_check.py https://m01329.github.io/Stresm-tv/"""
import glob, json, os, sys, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def get(url, limit=400000, rng=False):
    req = urllib.request.Request(url, headers={"User-Agent": "StreamTV-site-check", "Cache-Control": "no-cache"})
    if rng:
        req.add_header("Range", "bytes=0-1023")
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status, r.read(limit)


def main():
    base = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SITE_URL", "")).rstrip("/") + "/"
    want = json.load(open(os.path.join(ROOT, "www", "version.json")))["version"]
    problems, ok = [], []

    def check(name, fn):
        try:
            res = fn()
            if res is True:
                ok.append(name)
            else:
                problems.append(f"{name}: {res}")
        except Exception as e:
            problems.append(f"{name}: {type(e).__name__} {getattr(e, 'code', '')} {getattr(e, 'reason', '')}".strip())

    def home():
        s, b = get(base)
        t = b.decode("utf-8", "ignore")
        return True if "StreamTV" in t and 'id="channels"' in t else "page loads but looks wrong"
    check("Home page", home)

    def version():
        s, b = get(base + "updates/version.json?nocache=1")
        v = json.loads(b).get("version")
        return True if v == want else f"shows {v}, should be {want}"
    check("Version the apps check", version)
    check("Monthly patch file", lambda: isinstance(json.loads(get(base + "updates/patch.json")[1]), dict) or "not valid")

    for p in sorted(glob.glob(os.path.join(ROOT, "www", "channels", "*.m3u"))):
        code = os.path.basename(p)[:-4]
        if code.startswith("_"):
            continue
        check(f"Channel list {code.upper()} (read by the TV apps)",
              lambda code=code: get(base + f"channels/{code}.m3u")[1].lstrip().startswith(b"#EXTM3U") or "not a playlist")
    if os.path.exists(os.path.join(ROOT, "website", "directory", "index.json")):
        check("Channel directory", lambda: (len(json.loads(get(base + "directory/index.json", 2000000)[1])) > 0) or "empty")
    if os.path.exists(os.path.join(ROOT, "website", "guide", "StreamTV-guide.mp4")):
        check("Video guide", lambda: get(base + "guide/StreamTV-guide.mp4", 2048, rng=True)[0] in (200, 206) or "missing")

    for n in ok:
        print("OK     ", n)
    for p in problems:
        print("PROBLEM", p)
    print(f"{len(ok)} OK, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
