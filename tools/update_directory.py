#!/usr/bin/env python3
"""Builds the website's channel directory: every country's TV channels.

Downloads the public iptv-org channel database (https://github.com/iptv-org/database,
released into the public domain) and writes one small file per country:

    website/directory/index.json     countries + channel counts
    website/directory/<code>.json    channels of one country

Only channel *information* is kept (name, logo, categories, network, official website).
No stream links are copied: what can be watched in StreamTV is decided only by your
approved lists in channels/<code>.m3u.

Run it again whenever you want to refresh the directory (e.g. once a week):
    python3 tools/update_directory.py
"""
import json, os, urllib.request

API = "https://iptv-org.github.io/api/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "website", "directory")

def get(name):
    with urllib.request.urlopen(API + name, timeout=120) as r:
        return json.load(r)

def main():
    channels = get("channels.json")
    countries = {c["code"]: c for c in get("countries.json")}
    try:
        logos = get("logos.json")
    except Exception:
        logos = []
    # best logo per channel: prefer channel-level (no feed), then widest
    best = {}
    for l in logos:
        cur = best.get(l["channel"])
        score = (l.get("feed") is None, l.get("width") or 0)
        if not cur or score > cur[0]:
            best[l["channel"]] = (score, l["url"])

    by_country = {}
    for ch in channels:
        if ch.get("is_nsfw") or ch.get("closed"):
            continue  # adult and closed channels are never listed
        code = (ch.get("country") or "").lower()
        if not code:
            continue
        code = "uk" if code == "gb" else code
        by_country.setdefault(code, []).append({
            "id": ch["id"],
            "name": ch["name"],
            "logo": (best.get(ch["id"]) or (None, ch.get("logo") or ""))[1] or "",
            "categories": ch.get("categories") or [],
            "network": ch.get("network") or "",
            "website": ch.get("website") or "",
        })

    os.makedirs(OUT, exist_ok=True)
    index = []
    for code, items in sorted(by_country.items()):
        items.sort(key=lambda c: c["name"].lower())
        with open(os.path.join(OUT, code + ".json"), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, separators=(",", ":"))
        info = countries.get(code.upper()) or countries.get("GB" if code == "uk" else "") or {}
        name = info.get("name") or ("United Kingdom" if code == "uk" else code.upper())
        index.append({"code": code, "name": name, "count": len(items)})
    index.sort(key=lambda c: c["name"])
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=0)
    print("wrote", len(index), "countries,", sum(c["count"] for c in index), "channels to", OUT)

if __name__ == "__main__":
    main()
