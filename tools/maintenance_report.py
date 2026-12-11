#!/usr/bin/env python3
"""Collects everything needed to maintain StreamTV into one report
(maintenance/report.md), used for the monthly GitHub issue and by the
monthly patching:

- automatic test results (tests/output/results.json)
- channel health from the checker bot (website/status/*.json)
- viewer problem reports and in-app reviews from your server, if
  STREAMTV_REPORTS_URL / STREAMTV_FEEDBACK_SUMMARY_URL and STREAMTV_REPORTS_KEY are set."""
import datetime, glob, json, os, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
LABELS = {
    "find": ("Finding channels", {"easy": "very easy", "ok": "OK", "hard": "hard"}),
    "failures": ("Channels failing", {"never": "never", "sometimes": "sometimes", "often": "often"}),
    "improve": ("Improve first", {"channels": "more channels", "quality": "picture quality", "speed": "speed", "remote": "remote control", "other": "something else"}),
}


def fetch(url_env):
    url, key = os.environ.get(url_env), os.environ.get("STREAMTV_REPORTS_KEY", "")
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except Exception as e:
        return {"_error": str(e)}


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    version = json.load(open(os.path.join(ROOT, "www", "version.json")))["version"]
    md = [f"# StreamTV maintenance report – {now:%B %Y}", "", f"App version: **{version}** · made {now:%Y-%m-%d %H:%M} UTC", ""]

    # tests
    md += ["## 1. Automatic tests", ""]
    rp = os.path.join(ROOT, "tests", "output", "results.json")
    if os.path.exists(rp):
        r = json.load(open(rp))
        md.append(f"**{r['passed']} of {r['total']} checks passed.**")
        if r["failed"]:
            md += ["", "| Area | Check | Details |", "|---|---|---|"]
            md += [f"| {f['area']} | {f['check']} | {f['details'].replace('|', '/')} |" for f in r["failed"]]
    else:
        md.append("No test results found.")
    md.append("")

    # channel health
    md += ["## 2. Channel health (checker bot)", ""]
    rows = []
    for p in sorted(glob.glob(os.path.join(ROOT, "website", "status", "*.json"))):
        st = json.load(open(p))
        chans = st.get("channels", {})
        bad = [c for c in chans.values() if c.get("state") != "working"]
        rows.append(f"- **{st.get('country', '?').upper()}**: {len(chans) - len(bad)} of {len(chans)} working"
                    + ("" if st.get("checked_inside_country") else " ⚠ checked from outside the country"))
        rows += [f"  - {c['name']}: {c['state']} ({(c.get('checks') or [{}])[0].get('detail', '')})" for c in bad[:15]]
    md += rows or ["No approved channels yet."]
    md.append("")

    # viewer reports
    md += ["## 3. Channels viewers reported as not working (last 48 hours)", ""]
    rep = fetch("STREAMTV_REPORTS_URL")
    if rep is None:
        md.append("Not connected yet (set STREAMTV_REPORTS_URL and STREAMTV_REPORTS_KEY).")
    elif "_error" in rep:
        md.append(f"Couldn't read reports: {rep['_error']}")
    else:
        items = sorted(((n, c, ch) for c, m in rep.items() for ch, n in m.items()), reverse=True)
        md += [f"- {ch} ({c.upper()}): {n} reports" for n, c, ch in items[:20]] or ["No reports. 🎉"]
    md.append("")

    # reviews
    md += ["## 4. In-app reviews", ""]
    fb = fetch("STREAMTV_FEEDBACK_SUMMARY_URL")
    if fb is None:
        md.append("Not connected yet (set STREAMTV_FEEDBACK_SUMMARY_URL and STREAMTV_REPORTS_KEY).")
    elif "_error" in fb:
        md.append(f"Couldn't read reviews: {fb['_error']}")
    elif not fb:
        md.append("No reviews yet.")
    else:
        for v in sorted(fb, key=lambda x: [int(p) for p in x.split(".")], reverse=True)[:3]:
            s = fb[v]
            md.append(f"**Version {v}:** {s['count']} reviews, average **{s['stars']} ★**")
            for q, (label, names) in LABELS.items():
                a = s.get("answers", {}).get(q, {})
                if a:
                    md.append(f"- {label}: " + ", ".join(f"{names.get(k, k)} {n}" for k, n in sorted(a.items(), key=lambda x: -x[1])))
            md.append("")

    if md[-1] != "":
        md.append("")

    # app errors
    md += ["## 5. App errors seen on TVs", ""]
    errs = fetch("STREAMTV_ERRORS_URL")
    if errs is None:
        md.append("Not connected yet (set STREAMTV_ERRORS_URL and STREAMTV_REPORTS_KEY).")
    elif isinstance(errs, dict) and "_error" in errs:
        md.append(f"Couldn't read errors: {errs['_error']}")
    elif not errs:
        md.append("No errors reported. 🎉")
    else:
        md += ["| Times | Version | TV | Where | Error |", "|---|---|---|---|---|"]
        md += [f"| {e['count']} | {e['version']} | {e['platform']} | {e['where']} | {e['message'].replace('|', '/')} |" for e in errs[:15]]
    md.append("")

    # automatic patch
    md += ["## 6. Automatic fixes this month", ""]
    sp = os.path.join(ROOT, "website", "updates", "auto_patch_state.json")
    hidden = json.load(open(sp)).get("hidden", {}) if os.path.exists(sp) else {}
    md += [f"- Hidden by the daily auto patch: {k} ({v['country'].upper()}, since {v['since']}, {v['reports']} reports)" for k, v in hidden.items()] or ["- No channels hidden by the auto patch."]
    md.append("")

    md += ["## 7. What to do", "",
           "Most problems fix themselves: broken channels are hidden and restored automatically, frozen streams restart, "
           "the website is republished if it breaks, and changes that break the tests are undone. "
           "Anything left in this report needs a code change: fix it, run `python3 tests/run_all.py`, and add a line to `NEXT_RELEASE.md`. "
           "The release on the 1st publishes it.", ""]
    os.makedirs(os.path.join(ROOT, "maintenance"), exist_ok=True)
    out = os.path.join(ROOT, "maintenance", "report.md")
    open(out, "w", encoding="utf-8").write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
