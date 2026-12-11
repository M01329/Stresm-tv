"""Channel checker bot against a simulated stream server; server code (worker) in Node."""
import functools, http.server, json, os, shutil, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def run(R, work):
    check = R.check
    d = os.path.join(work, "bot")
    shutil.rmtree(d, ignore_errors=True)
    www = os.path.join(d, "www")
    os.makedirs(os.path.join(www, "good", "v"))
    os.makedirs(os.path.join(d, "src"))
    open(os.path.join(www, "good", "master.m3u8"), "w").write("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=800000\nv/index.m3u8\n")
    open(os.path.join(www, "good", "v", "index.m3u8"), "w").write("#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nseg0.ts\n")
    open(os.path.join(www, "good", "v", "seg0.ts"), "wb").write(os.urandom(20000))
    open(os.path.join(www, "direct.ts"), "wb").write(os.urandom(3000))
    port = 8799
    u = f"http://127.0.0.1:{port}"
    open(os.path.join(d, "src", "nl.m3u"), "w").write(f"""#EXTM3U
#EXTINF:-1 tvg-id="good.nl",Good Channel
{u}/good/master.m3u8
#EXTINF:-1 tvg-id="direct.nl",Direct TS Channel
{u}/direct.ts
#EXTINF:-1 tvg-id="backup.nl" streamtv-backup="{u}/missing2.m3u8|{u}/good/master.m3u8",Main Down Backup Works
{u}/missing.m3u8
#EXTINF:-1 tvg-id="dead.nl",Dead Channel
{u}/dead.m3u8
#EXTINF:-1 tvg-id="geo.nl",Geo Blocked Channel
{u}/geo/stream.m3u8
""")

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_GET(self):
            if self.path.startswith("/geo/"):
                self.send_error(403); return
            return super().do_GET()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(H, directory=www))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    env = dict(os.environ, STREAMTV_SRC=os.path.join(d, "src"), STREAMTV_OUT=os.path.join(d, "out"),
               STREAMTV_STATUS=os.path.join(d, "status"), STREAMTV_TIMEOUT="3")
    env.pop("STREAMTV_RUNNER_COUNTRY", None)
    bot = [sys.executable, os.path.join(ROOT, "tools", "stream_checker.py")]
    try:
        subprocess.run(bot, env=env, capture_output=True, check=True)
        subprocess.run(bot, env=env, capture_output=True, check=True)
        out = open(os.path.join(d, "out", "nl.m3u")).read()
        st = json.load(open(os.path.join(d, "status", "nl.json")))["channels"]
        check("bot keeps working channels", "Good Channel" in out and "Direct TS Channel" in out)
        check("bot switches to a working backup link", f"{u}/good/master.m3u8" in out.split("Main Down Backup Works")[1].split("\n")[1])
        check("bot hides a dead channel after 2 failed checks", "Dead Channel" not in out and st["dead.nl"]["state"] == "hidden")
        check("bot never hides a regional block seen from abroad", "Geo Blocked Channel" in out and st["geo.nl"]["state"].startswith("unknown"))
        shutil.copy(os.path.join(www, "good", "master.m3u8"), os.path.join(www, "dead.m3u8"))
        os.makedirs(os.path.join(www, "v"), exist_ok=True)
        shutil.copy(os.path.join(www, "good", "v", "index.m3u8"), os.path.join(www, "v"))
        shutil.copy(os.path.join(www, "good", "v", "seg0.ts"), os.path.join(www, "v"))
        subprocess.run(bot, env=env, capture_output=True, check=True)
        check("bot restores a channel once it works again", "Dead Channel" in open(os.path.join(d, "out", "nl.m3u")).read())
    except Exception as e:
        check("channel checker bot runs", False, e)
    finally:
        httpd.shutdown()

    # ---------- server code (Cloudflare Worker) ----------
    if shutil.which("node"):
        test = os.path.join(d, "worker_test.mjs")
        shutil.copy(os.path.join(ROOT, "server", "worker.js"), os.path.join(d, "worker.mjs"))
        open(test, "w").write(open(os.path.join(HERE, "worker_test.mjs")).read().replace("__WORKER__", os.path.join(d, "worker.mjs")))
        r = subprocess.run(["node", test], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.startswith(("PASS ", "FAIL ")):
                check(line[5:], line.startswith("PASS"))
        if r.returncode != 0 and "FAIL" not in r.stdout:
            check("server code test runs", False, r.stderr[-300:])
