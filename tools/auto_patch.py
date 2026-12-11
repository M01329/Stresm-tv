#!/usr/bin/env python3
"""Automatic daily patch (no person or AI needed).

Builds website/updates/patch.json, which every StreamTV app reads at start-up,
from the checker bot's results and viewers' problem reports:

- Hides a channel that many viewers report as broken (STREAMTV_HIDE_REPORTS,
  default 5 in 48 hours) when the bot can't confirm it works either.
- Shows it again once the bot sees it working and the reports have dropped.
- Shows a short notice when more than half of a country's channels are down.
- Safety: never hides more than 30% of a country's channels by itself, never
  touches channel lists or launch countries, and keeps everything you put in
  patch.json by hand ("hide_channels_manual", "message", "settings", "min_version").

    python3 tools/auto_patch.py        # prints a summary; last line CHANGED or UNCHANGED
"""
import datetime, glob, json, os, re, sys, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.environ.get("STREAMTV_SRC", os.path.join(ROOT, "www", "channels"))
STATUS = os.environ.get("STREAMTV_STATUS", os.path.join(ROOT, "website", "status"))
UPD = os.environ.get("STREAMTV_UPDATES", os.path.join(ROOT, "website", "updates"))
HIDE_AT = int(os.environ.get("STREAMTV_HIDE_REPORTS", "5"))
MAX_SHARE = 0.30
ATTR = re.compile(r'([a-zA-Z0-9_-]+)="([^"]*)"')


def channels(code):
    out = []
    path = os.path.join(SRC, code + ".m3u")
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        if line.startswith("#EXTINF"):
            a = {k.lower(): v for k, v in ATTR.findall(line)}
            name = line.rsplit(",", 1)[-1].strip()
            out.append({"key": a.get("tvg-id") or name, "name": name})
    return out


def reports():
    if os.environ.get("STREAMTV_REPORTS_FILE"):                      # used by tests
        return json.load(open(os.environ["STREAMTV_REPORTS_FILE"]))
    url = os.environ.get("STREAMTV_REPORTS_URL")
    if not url:
        return {}
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ.get("STREAMTV_REPORTS_KEY", "")})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except Exception as e:
        print("viewer reports unavailable:", e)
        return {}


def main():
    os.makedirs(UPD, exist_ok=True)
    ppath = os.path.join(UPD, "patch.json")
    spath = os.path.join(UPD, "auto_patch_state.json")
    old = json.load(open(ppath)) if os.path.exists(ppath) else {}
    state = json.load(open(spath)) if os.path.exists(spath) else {"hidden": {}}
    rep = reports()
    today = datetime.date.today()
    log = []
    outages = []

    codes = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(SRC, "*.m3u")) if not os.path.basename(p).startswith("_"))
    for code in codes:
        chans = channels(code)
        if not chans:
            continue
        try:
            st = json.load(open(os.path.join(STATUS, code + ".json")))
        except (OSError, ValueError):
            st = {"channels": {}, "checked_inside_country": False}
        health = st.get("channels", {})
        counts = rep.get(code, {})
        auto_here = [k for k, v in state["hidden"].items() if v.get("country") == code]
        limit = max(1, int(len(chans) * MAX_SHARE))

        for ch in chans:
            k = ch["key"]
            n = max(counts.get(k, 0), counts.get(ch["name"], 0))
            working = health.get(k, {}).get("state") == "working"
            if k in state["hidden"]:
                if working and n < max(1, HIDE_AT // 2):
                    del state["hidden"][k]
                    auto_here.remove(k)
                    log.append(f"{code.upper()}: shown again – {ch['name']} works again")
            elif n >= HIDE_AT and not working:
                if len(auto_here) >= limit:
                    log.append(f"{code.upper()}: NOT hiding {ch['name']} ({n} reports) – safety limit of {limit} reached")
                    continue
                state["hidden"][k] = {"country": code, "since": today.isoformat(), "reports": n}
                auto_here.append(k)
                log.append(f"{code.upper()}: hidden – {ch['name']} ({n} viewer reports, bot can't confirm it works)")

        known = [health[c["key"]] for c in chans if c["key"] in health]
        if len(known) >= 4 and st.get("checked_inside_country"):
            ok = sum(1 for h in known if h.get("state") == "working")
            if ok < len(known) / 2:
                outages.append(code)

    patch = {k: v for k, v in old.items() if k not in ("hide_channels", "message", "auto")}
    manual = old.get("hide_channels_manual", [])
    patch["hide_channels"] = sorted(set(manual) | set(state["hidden"]))
    msg = old.get("message")
    if msg and msg.get("id", "").startswith("outage-"):
        msg = None                                   # old automatic notice: rebuild below
    if outages:
        until = (today + datetime.timedelta(days=3)).isoformat()
        msg = {"id": f"outage-{'-'.join(outages)}-{today.isoformat()}",
               "text": "Some channels are having problems right now. We're working on it, and they'll come back by themselves once they're fixed.",
               "until": until}
        log.append("Notice shown: many channels down in " + ", ".join(c.upper() for c in outages))
    if msg:
        patch["message"] = msg
    patch["auto"] = {"updated": today.isoformat(), "hidden": len(state["hidden"])}

    changed = {k: v for k, v in patch.items() if k != "auto"} != {k: v for k, v in old.items() if k != "auto"}
    if changed:
        json.dump(patch, open(ppath, "w"), ensure_ascii=False, indent=1)
        json.dump(state, open(spath, "w"), ensure_ascii=False, indent=1)
    print("\n".join(log) or "No changes needed.")
    print("CHANGED" if changed else "UNCHANGED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
