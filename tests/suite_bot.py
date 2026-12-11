"""Channel checker bot against a simulated stream server; server code (worker) in Node."""
import functools, http.server, json, os, shutil, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def run(R, work):
    auto_patch(R, work)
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


def site_check(R, url, work):
    """The website watchdog against a working copy, then a broken one."""
    tool = [sys.executable, os.path.join(ROOT, "tools", "site_check.py"), url]
    r = subprocess.run(tool, capture_output=True, text=True)
    R.check("watchdog: a working website passes", r.returncode == 0, r.stdout[-400:])
    vf = os.path.join(work, "site", "updates", "version.json")
    keep = open(vf).read()
    json.dump({"version": "0.0.1"}, open(vf, "w"))
    r = subprocess.run(tool, capture_output=True, text=True)
    R.check("watchdog: an out-of-date website is caught", r.returncode == 1 and "should be" in r.stdout, r.stdout[-400:])
    open(vf, "w").write(keep)
    cl = os.path.join(work, "site", "channels", "nl.m3u")
    os.rename(cl, cl + ".off")
    r = subprocess.run(tool, capture_output=True, text=True)
    R.check("watchdog: a missing channel list is caught", r.returncode == 1 and "Channel list NL" in r.stdout, r.stdout[-400:])
    os.rename(cl + ".off", cl)


def auto_patch(R, work):
    """Daily auto patch: hide/restore by reports + bot, safety limit, outage notice, manual entries kept."""
    d = os.path.join(work, "autopatch")
    shutil.rmtree(d, ignore_errors=True)
    for sub in ("src", "status", "updates"):
        os.makedirs(os.path.join(d, sub))
    names = [f"ch{i}" for i in range(10)]
    open(os.path.join(d, "src", "nl.m3u"), "w").write("#EXTM3U\n" + "".join(f'#EXTINF:-1 tvg-id="{n}.nl",Channel {n}\nhttps://x/{n}.m3u8\n' for n in names))

    def status(states, inside=True):
        json.dump({"country": "nl", "checked_inside_country": inside,
                   "channels": {f"{n}.nl": {"name": f"Channel {n}", "state": states.get(n, "working")} for n in names}},
                  open(os.path.join(d, "status", "nl.json"), "w"))

    def run_patch(reports):
        json.dump({"nl": reports}, open(os.path.join(d, "reports.json"), "w"))
        env = dict(os.environ, STREAMTV_SRC=os.path.join(d, "src"), STREAMTV_STATUS=os.path.join(d, "status"),
                   STREAMTV_UPDATES=os.path.join(d, "updates"), STREAMTV_REPORTS_FILE=os.path.join(d, "reports.json"))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "auto_patch.py")], env=env, capture_output=True, text=True)
        p = os.path.join(d, "updates", "patch.json")
        return r.stdout.strip().splitlines()[-1], (json.load(open(p)) if os.path.exists(p) else {})

    json.dump({"hide_channels_manual": ["Old Channel"], "settings": {"PLAY_TIMEOUT_SECONDS": 25}}, open(os.path.join(d, "updates", "patch.json"), "w"))
    status({"ch1": "hidden"})
    res, p = run_patch({"ch1.nl": 7, "ch2.nl": 9})
    R.check("auto patch hides a channel viewers report and the bot can't confirm", res == "CHANGED" and "ch1.nl" in p["hide_channels"])
    R.check("auto patch does NOT hide a channel the bot sees working", "ch2.nl" not in p["hide_channels"])
    R.check("auto patch keeps hand-made entries", "Old Channel" in p["hide_channels"] and p["settings"] == {"PLAY_TIMEOUT_SECONDS": 25})
    res, p = run_patch({"ch1.nl": 7, "ch2.nl": 9})
    R.check("auto patch: nothing new = no change", res == "UNCHANGED")
    status({n: "hidden" for n in names[:7]})
    res, p = run_patch({f"{n}.nl": 10 for n in names[:7]})
    auto = [h for h in p["hide_channels"] if h != "Old Channel"]
    R.check("auto patch never hides more than 30% of a country", len(auto) == 3, auto)
    R.check("auto patch shows a notice when most channels are down", p.get("message", {}).get("id", "").startswith("outage-nl"))
    status({})
    res, p = run_patch({})
    R.check("auto patch shows channels again once they work", [h for h in p["hide_channels"]] == ["Old Channel"] and "message" not in p, p)
