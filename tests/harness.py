"""Shared test harness: builds a test copy of the app and website with demo
channels and videos, serves it locally (with Range support, like GitHub Pages)
and collects results."""
import functools, http.server, json, os, re, shutil, subprocess, threading, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


class Results:
    def __init__(self):
        self.items = []          # (suite, name, ok, info)
        self.suite = ""

    def check(self, name, ok, info=""):
        ok = bool(ok)
        self.items.append((self.suite, name, ok, "" if ok else str(info)[:300]))
        print(("PASS " if ok else "FAIL ") + f"[{self.suite}] {name}" + ("" if ok else "  -> " + str(info)[:300]), flush=True)
        return ok

    @property
    def failed(self):
        return [i for i in self.items if not i[2]]


# ------------------------------------------------------------------ fixtures
def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def make_video(path, seconds, color):
    if os.path.exists(path):
        return
    ffmpeg("-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=25:d={seconds}",
           "-f", "lavfi", "-i", f"testsrc2=s=160x90:r=25:d={seconds}",
           "-filter_complex", "[0][1]overlay=x=80:y=45", "-c:v", "libvpx", "-deadline", "realtime",
           "-cpu-used", "8", "-b:v", "200k", path)


def logo_svg(text, color):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="300" height="160"><rect width="300" height="160" rx="28" fill="{color}"/>'
            f'<text x="150" y="100" font-family="Arial" font-weight="700" font-size="56" fill="#fff" text-anchor="middle">{text}</text></svg>')


def set_config(js, key, value):
    """Replace one CONFIG value in countries.js (value is a JS literal)."""
    new, n = re.subn(r"(\n  %s:[ \t]*)([^\n]*?)(,?[ \t]*(//[^\n]*)?\n)" % re.escape(key), lambda m: m.group(1) + value + ",\n", js, count=1)
    if n == 0:
        new = js.replace("var CONFIG = {", "var CONFIG = {\n  %s: %s," % (key, value), 1)
    return new


def build(work, base_url):
    """Creates work/app (TV app) and work/site (website) ready for testing."""
    shutil.rmtree(work, ignore_errors=True)
    media = os.path.join(work, "_media")
    os.makedirs(media, exist_ok=True)
    colors = ["0x1f4e79", "0x2e7d32", "0x8e44ad", "0xb9770e"]
    for i, c in enumerate(colors, 1):
        make_video(os.path.join(media, f"ch{i}.webm"), 12, c)
    make_video(os.path.join(media, "guide.webm"), 40, "0x34495e")

    # --- app
    app = os.path.join(work, "app")
    shutil.copytree(os.path.join(ROOT, "www"), app)
    demo = os.path.join(app, "demo")
    os.makedirs(demo, exist_ok=True)
    for i in range(1, 5):
        shutil.copy(os.path.join(media, f"ch{i}.webm"), demo)
    for i, (t, c) in enumerate([("N24", "#1f4e79"), ("SPORT", "#2e7d32"), ("KIDS", "#8e44ad"), ("NAT", "#b9770e")], 1):
        open(os.path.join(demo, f"logo{i}.svg"), "w").write(logo_svg(t, c))
    os.makedirs(os.path.join(app, "guide"), exist_ok=True)
    shutil.copy(os.path.join(media, "guide.webm"), os.path.join(app, "guide", "test.webm"))
    for f in ("nl.m3u", "be.m3u"):
        shutil.copy(os.path.join(FIX, "app_channels.m3u"), os.path.join(app, "channels", f))
    shutil.copy(os.path.join(FIX, "own.m3u"), os.path.join(app, "own.m3u"))
    p = os.path.join(app, "js", "countries.js")
    js = open(p, encoding="utf-8").read()
    for k, v in {"LAUNCH_COUNTRIES": '["nl", "be"]', "REMOTE_LIST_BASE": '""', "GEO_URL": '""',
                 "REPORT_URL": json.dumps(base_url + "/report"), "FEEDBACK_URL": json.dumps(base_url + "/feedback"), "ERROR_URL": json.dumps(base_url + "/error"),
                 "GUIDE_URL": '"guide/test.webm"', "UPDATES_URL": json.dumps(base_url + "/updates/")}.items():
        js = set_config(js, k, v)
    open(p, "w", encoding="utf-8").write(js)
    upd = os.path.join(work, "updates")
    os.makedirs(upd, exist_ok=True)
    ver = json.load(open(os.path.join(ROOT, "www", "version.json"), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, "www", "version.json")) else {"version": "1.0.0"}
    json.dump(ver, open(os.path.join(upd, "version.json"), "w"))
    json.dump({}, open(os.path.join(upd, "patch.json"), "w"))

    # --- website
    site = os.path.join(work, "site")
    shutil.copytree(os.path.join(ROOT, "website"), site, ignore=shutil.ignore_patterns("*.mp4"))
    os.makedirs(os.path.join(site, "channels"), exist_ok=True)
    shutil.copy(os.path.join(FIX, "site_channels.m3u"), os.path.join(site, "channels", "nl.m3u"))
    shutil.rmtree(os.path.join(site, "directory"), ignore_errors=True)
    os.makedirs(os.path.join(site, "directory"))
    import random
    random.seed(1)
    cats = ["general", "news", "sports", "kids", "music", "movies", "religious", "documentary", "entertainment"]

    def mk(prefix, n, extra=()):
        out = [{"id": f"{prefix}{i}.xx", "name": f"{prefix} Sample {i:03d}", "logo": "", "categories": [random.choice(cats)],
                "network": random.choice(["", "Sample Network"]), "website": random.choice(["", "https://www.example.com/"])} for i in range(n)]
        return sorted(list(extra) + out, key=lambda c: c["name"].lower())
    json.dump(mk("NL", 130, [{"id": "news24.nl", "name": "News 24", "logo": "", "categories": ["news"], "network": "", "website": "https://www.example.org/"}]),
              open(os.path.join(site, "directory", "nl.json"), "w"))
    json.dump(mk("DE", 40), open(os.path.join(site, "directory", "de.json"), "w"))
    json.dump([{"code": "de", "name": "Germany", "count": 40}, {"code": "nl", "name": "Netherlands", "count": 131},
               {"code": "fo", "name": "Faroe Islands", "count": 2}], open(os.path.join(site, "directory", "index.json"), "w"))
    os.makedirs(os.path.join(site, "guide"), exist_ok=True)
    shutil.copy(os.path.join(media, "guide.webm"), os.path.join(site, "guide", "test.webm"))
    open(os.path.join(site, "guide", "StreamTV-guide.mp4"), "wb").write(b"\0" * 4096)   # stand-in for the site check
    html = open(os.path.join(site, "index.html"), encoding="utf-8").read()
    html = html.replace('<source src="guide/StreamTV-guide.mp4" type="video/mp4">', '<source src="guide/test.webm" type="video/webm">')
    open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(html)
    return work


# ------------------------------------------------------------------ server
class Server:
    def __init__(self, root, port=8765):
        self.posts = []
        self.root, self.port = root, port
        posts = self.posts

        class H(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(n)
                try:
                    body = json.loads(body)
                except ValueError:
                    pass
                posts.append((self.path, body))
                self.send_response(204)
                self.end_headers()

            def do_GET(self):  # Range support so videos can skip
                rng = self.headers.get("Range")
                path = self.translate_path(self.path.split("?")[0])
                if not rng or not os.path.isfile(path):
                    return super().do_GET()
                size = os.path.getsize(path)
                m = re.match(r"bytes=(\d*)-(\d*)", rng)
                start = int(m.group(1) or 0)
                end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
                self.send_response(206)
                self.send_header("Content-Type", self.guess_type(path))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.end_headers()
                with open(path, "rb") as f:
                    f.seek(start)
                    self.wfile.write(f.read(end - start + 1))

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(H, directory=root))
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    @property
    def base(self):
        return f"http://127.0.0.1:{self.port}"

    def close(self):
        self.httpd.shutdown()
