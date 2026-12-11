#!/usr/bin/env python3
"""Runs every HeimvuTV test: TV app (Samsung/LG/Android simulations), legal
country rules, video guide, website, channel checker bot and server code.

    pip install playwright && python -m playwright install chromium
    python3 tests/run_all.py            # needs ffmpeg for the test videos

Writes tests/output/report.md and tests/output/results.json.
Exit code 1 if anything failed."""
import asyncio, json, os, sys, time, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import harness, suite_app, suite_features, suite_updates, suite_selfrepair, suite_website, suite_bot  # noqa: E402

WORK = os.environ.get("STREAMTV_TEST_WORK", "/tmp/streamtv-tests")
OUT = os.path.join(HERE, "output")

API_CHANNELS = [
    {"id": "fo1.fo", "name": "Faroe One", "country": "FO", "categories": ["general"], "is_nsfw": False, "closed": None, "website": "https://example.fo/", "network": None},
    {"id": "fo2.fo", "name": "Faroe News", "country": "FO", "categories": ["news"], "is_nsfw": False, "closed": None, "website": None, "network": None},
    {"id": "fox.fo", "name": "Hidden Adult", "country": "FO", "categories": ["xxx"], "is_nsfw": True, "closed": None, "website": None, "network": None},
    {"id": "foc.fo", "name": "Closed Channel", "country": "FO", "categories": [], "is_nsfw": False, "closed": "2020-01-01", "website": None, "network": None}]


async def browser_suites(R, server):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        for name, coro in [("app", lambda: suite_app.run(b, R, server.base)),
                           ("features", lambda: suite_features.run(b, R, server.base, server)),
                           ("updates+review", lambda: suite_updates.run(b, R, server.base, server, WORK)),
                           ("self-repair", lambda: suite_selfrepair.run(b, R, server.base, server)),
                           ("website", lambda: suite_website.run(b, R, server.base, server, API_CHANNELS, []))]:
            R.suite = name
            try:
                await coro()
            except Exception as e:  # a crash in a suite is a failure, not a stop
                R.check("suite finished without crashing", False, repr(e))
        await b.close()


def main():
    t0 = time.time()
    R = harness.Results()
    harness.build(WORK, "http://127.0.0.1:8765")
    server = harness.Server(WORK, 8765)
    try:
        asyncio.run(browser_suites(R, server))
        R.suite = "website watchdog"
        suite_bot.site_check(R, server.base + "/site/", WORK)
    finally:
        server.close()
    R.suite = "bot+server"
    suite_bot.run(R, WORK)

    os.makedirs(OUT, exist_ok=True)
    passed = sum(1 for i in R.items if i[2])
    total = len(R.items)
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    md = [f"# HeimvuTV test report – {now}", "", f"**{passed} of {total} checks passed** in {time.time() - t0:.0f} s.", ""]
    if R.failed:
        md += ["## Problems found", "", "| Area | Check | Details |", "|---|---|---|"]
        md += [f"| {s} | {n} | {i.replace('|', '/')} |" for s, n, ok, i in R.failed]
        md.append("")
    md += ["## All checks", ""]
    md += [f"- {'✅' if ok else '❌'} **{s}** – {n}" for s, n, ok, i in R.items]
    open(os.path.join(OUT, "report.md"), "w").write("\n".join(md) + "\n")
    json.dump({"time": now, "passed": passed, "total": total,
               "failed": [{"area": s, "check": n, "details": i} for s, n, ok, i in R.failed]},
              open(os.path.join(OUT, "results.json"), "w"), indent=1)
    print(f"\n{passed}/{total} passed")
    return 0 if not R.failed else 1


if __name__ == "__main__":
    sys.exit(main())
