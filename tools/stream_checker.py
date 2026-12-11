#!/usr/bin/env python3
"""StreamTV channel checker bot.

Tests every approved channel link the way a TV would, from inside each launch
country, and publishes the lists that the app and website use.

  Input  (you edit):   www/channels/<code>.m3u      your approved channels
  Output (bot writes): website/channels/<code>.m3u  only channels that work right now
                       website/status/<code>.json   health of every channel
                       website/status/report.md     a readable summary

Rules
- The bot never adds channels. It only hides, restores and switches between links
  you approved, so everything viewers see stays on your approved list.
- A channel is hidden after FAILS_TO_HIDE failed checks in a row and comes
  back as soon as it works again.
- Backup links: add streamtv-backup="https://…|https://…" to a channel's #EXTINF line.
  If the main link fails, the first working backup is published instead.
- Check from inside each country. Set STREAMTV_PROXY_<CODE> (e.g. STREAMTV_PROXY_NL)
  to an HTTP proxy located in that country, or run the bot on a server there.
  Without one, an answer that looks like a regional block (HTTP 403/451) is
  recorded as "unknown" and never hides a channel.

Settings (environment variables, all optional)
  STREAMTV_TIMEOUT        seconds per request (default 12)
  STREAMTV_FAILS_TO_HIDE  failed checks in a row before hiding (default 2)
  STREAMTV_COUNTRIES      e.g. "nl,be" (default: every list in www/channels)
  STREAMTV_REPORTS_URL    your server's viewer-reports address (see server/worker.js)
  STREAMTV_REPORTS_KEY    key for reading those reports

Only uses Python's standard library.
"""
import json, os, re, sys, time, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.environ.get("STREAMTV_SRC", os.path.join(ROOT, "www", "channels"))
OUT = os.environ.get("STREAMTV_OUT", os.path.join(ROOT, "website", "channels"))
STATUS = os.environ.get("STREAMTV_STATUS", os.path.join(ROOT, "website", "status"))
TIMEOUT = float(os.environ.get("STREAMTV_TIMEOUT", "12"))
FAILS_TO_HIDE = int(os.environ.get("STREAMTV_FAILS_TO_HIDE", "2"))
DEFAULT_UA = "Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 (KHTML, like Gecko) StreamTV/1.0 TV Safari/537.36"
GEO_CODES = (403, 451)
ATTR_RE = re.compile(r'([a-zA-Z0-9_-]+)="([^"]*)"')


# ---------------------------------------------------------------- playlist I/O
def read_m3u(path):
    """Returns (header_lines, channels). Each channel keeps its original lines."""
    header, chans, cur = [], [], None
    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip("\r\n") for l in f]
    for line in lines:
        s = line.strip()
        if s.startswith("#EXTINF"):
            attrs = {k.lower(): v for k, v in ATTR_RE.findall(s)}
            name = s.split(",", 1)[1].strip() if "," in s else ""
            # the title starts after the first comma outside quotes
            q = False
            for i, c in enumerate(s):
                if c == '"': q = not q
                elif c == "," and not q:
                    name = s[i + 1:].strip(); break
            cur = {"extinf": line, "opts": [], "attrs": attrs, "name": name}
        elif cur is not None and s.startswith("#") and s:
            cur["opts"].append(line)
        elif cur is not None and s and not s.startswith("#"):
            cur["url"] = s
            ua = cur["attrs"].get("user-agent", "")
            for o in cur["opts"]:
                if o.strip().lower().startswith("#extvlcopt:http-user-agent="):
                    ua = o.split("=", 1)[1]
            cur["ua"] = ua or DEFAULT_UA
            cur["backups"] = [u.strip() for u in cur["attrs"].get("streamtv-backup", "").split("|") if u.strip()]
            cur["key"] = cur["attrs"].get("tvg-id") or cur["name"]
            chans.append(cur)
            cur = None
        elif cur is None and (s.startswith("#") or not s):
            header.append(line)
    return header, chans


def write_m3u(path, header, chans):
    out = [h for h in header if h.strip()] or ["#EXTM3U"]
    if not out[0].startswith("#EXTM3U"):
        out.insert(0, "#EXTM3U")
    for c in chans:
        out.append(c["extinf"])
        out.extend(c["opts"])
        out.append(c["publish_url"])
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------- stream test
class Fetcher:
    def __init__(self, proxy):
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
        self.opener = urllib.request.build_opener(*handlers)

    def get(self, url, ua, limit=512 * 1024, rng=False):
        req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
        if rng:
            req.add_header("Range", "bytes=0-4095")
        with self.opener.open(req, timeout=TIMEOUT) as r:
            return r.status, r.geturl(), r.read(limit)


def check_url(fetcher, url, ua):
    """Follows a stream the way a player does. Returns (state, detail).
    state: "ok", "fail" or "geo" (looks like a regional block)."""
    t0 = time.time()
    try:
        status, final, body = fetcher.get(url, ua)
        text = body[:200000].decode("utf-8", "ignore")
        if "<MPD" in text[:2000]:
            return "ok", "DASH manifest"
        if not text.lstrip().startswith("#EXTM3U"):
            if body:
                return "ok", "direct stream"
            return "fail", "empty answer"
        # master playlist -> first variant
        lines = [l.strip() for l in text.splitlines()]
        if any(l.startswith("#EXT-X-STREAM-INF") for l in lines):
            variant = next((lines[i + 1] for i, l in enumerate(lines[:-1])
                            if l.startswith("#EXT-X-STREAM-INF") and lines[i + 1] and not lines[i + 1].startswith("#")), None)
            if not variant:
                return "fail", "playlist has no variants"
            vurl = urllib.parse.urljoin(final, variant)
            status, final, body = fetcher.get(vurl, ua)
            text = body.decode("utf-8", "ignore")
            lines = [l.strip() for l in text.splitlines()]
        seg = next((l for l in lines if l and not l.startswith("#")), None)
        if not seg:
            return "fail", "playlist has no video segments"
        status, _, body = fetcher.get(urllib.parse.urljoin(final, seg), ua, limit=4096, rng=True)
        if not body:
            return "fail", "video segment is empty"
        return "ok", f"plays ({time.time() - t0:.1f}s)"
    except urllib.error.HTTPError as e:
        return ("geo" if e.code in GEO_CODES else "fail"), f"HTTP {e.code}"
    except urllib.error.URLError as e:
        return "fail", f"can't connect ({getattr(e, 'reason', e)})"
    except TimeoutError:
        return "fail", "no answer (timeout)"
    except Exception as e:  # any other network trouble
        return "fail", type(e).__name__


# ---------------------------------------------------------------- one country
def check_country(code, viewer_reports):
    src = os.path.join(SRC, code + ".m3u")
    header, chans = read_m3u(src)
    proxy = os.environ.get("STREAMTV_PROXY_" + code.upper(), "")
    in_country = bool(proxy) or os.environ.get("STREAMTV_RUNNER_COUNTRY", "").lower() == code
    fetcher = Fetcher(proxy)
    status_path = os.path.join(STATUS, code + ".json")
    try:
        with open(status_path, encoding="utf-8") as f:
            old = json.load(f).get("channels", {})
    except (OSError, ValueError):
        old = {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def test(ch):
        tried = []
        for i, url in enumerate([ch["url"]] + ch["backups"]):
            state, detail = check_url(fetcher, url, ch["ua"])
            tried.append({"link": "main" if i == 0 else f"backup {i}", "state": state, "detail": detail})
            if state == "ok":
                return url, tried
        return None, tried

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(test, chans))

    published, report_rows, new_status = [], [], {}
    for ch, (working, tried) in zip(chans, results):
        prev = old.get(ch["key"], {})
        geo_only = all(t["state"] == "geo" for t in tried)
        if working:
            fails, state = 0, "working"
        elif geo_only and not in_country:
            # Checked from abroad: a regional block here says nothing about viewers in the country
            fails, state = prev.get("fails", 0), "unknown (checked from outside the country)"
        else:
            fails = prev.get("fails", 0) + 1
            state = "hidden" if fails >= FAILS_TO_HIDE else f"failing ({fails} of {FAILS_TO_HIDE})"
        visible = working is not None or fails < FAILS_TO_HIDE
        if visible:
            ch["publish_url"] = working or (prev.get("published_url") if prev.get("published_url") in [ch["url"]] + ch["backups"] else ch["url"])
            published.append(ch)
        reports = viewer_reports.get(code, {}).get(ch["key"], 0)
        new_status[ch["key"]] = {
            "name": ch["name"], "state": state, "fails": fails, "visible": visible,
            "published_url": ch.get("publish_url") if visible else None,
            "using": next((t["link"] for t in tried if t["state"] == "ok"), None),
            "checks": tried, "viewer_reports": reports,
            "last_ok": now if working else prev.get("last_ok"), "last_check": now,
        }
        report_rows.append((ch["name"], state, tried, reports, prev.get("visible", True), visible))

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(STATUS, exist_ok=True)
    write_m3u(os.path.join(OUT, code + ".m3u"), header, published)
    tmp = status_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"country": code, "checked": now, "checked_inside_country": in_country,
                   "channels": new_status}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, status_path)
    return {"code": code, "in_country": in_country, "rows": report_rows,
            "published": len(published), "total": len(chans)}


def fetch_viewer_reports():
    url = os.environ.get("STREAMTV_REPORTS_URL")
    if not url:
        return {}
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ.get("STREAMTV_REPORTS_KEY", "")})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)  # {"nl": {"<channel>": count}}
    except Exception as e:
        print("viewer reports unavailable:", e)
        return {}


def main():
    wanted = [c.strip().lower() for c in os.environ.get("STREAMTV_COUNTRIES", "").split(",") if c.strip()]
    codes = sorted(f[:-4] for f in os.listdir(SRC) if f.endswith(".m3u") and not f.startswith("_"))
    if wanted:
        codes = [c for c in codes if c in wanted]
    reports = fetch_viewer_reports()
    summaries = [check_country(c, reports) for c in codes]

    now = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    md = [f"# Channel check – {now}", ""]
    changed = False
    for s in summaries:
        md.append(f"## {s['code'].upper()} – {s['published']} of {s['total']} channels shown"
                  + ("" if s["in_country"] else "  ⚠ checked from outside the country"))
        md.append("")
        md.append("| Channel | Status | Main link | Backups | Viewer reports |")
        md.append("|---|---|---|---|---|")
        for name, state, tried, reports, was, now_vis in s["rows"]:
            if was != now_vis:
                changed = True
                state += " (newly hidden)" if not now_vis else " (back on)"
            main_t = tried[0]["detail"]
            backups = "; ".join(f"{t['link']}: {t['detail']}" for t in tried[1:]) or "–"
            md.append(f"| {name} | {state} | {main_t} | {backups} | {reports or ''} |")
        md.append("")
    with open(os.path.join(STATUS, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))
    print("CHANGES" if changed else "NO VISIBILITY CHANGES")


if __name__ == "__main__":
    sys.exit(main())
