# StreamTV – rules for automated maintenance

StreamTV is a live-TV app for Samsung (Tizen), LG (webOS) and Android TV / Fire TV, plus a website
(GitHub Pages). It must only ever show channels that are legal in the viewer's own country.

## Never change (legal and privacy rules)
- `www/channels/*.m3u` – approved channel lists. Only the owner adds or removes channels.
- `LAUNCH_COUNTRIES`, `REMOTE_LIST_BASE`, `BLOCKED_GROUPS` in `www/js/countries.js`.
- The country check (`www/js/region.js`), the adult-channel block, the per-country channel lock.
- Anything that would collect personal data, add tracking, accounts or advertising IDs.
- Never add stream links found on the internet; never weaken or delete a test to make it pass.

## How to work
1. Run every test: `python3 tests/run_all.py` (needs Playwright with Chromium, and ffmpeg).
2. Read the newest maintenance report (GitHub issue labelled `maintenance`, or run `python3 tools/maintenance_report.py`).
3. Fix failed checks first, then the most-reported viewer problems, then one or two small improvements the reviews ask for.
4. Add or update a test in `tests/` for every fix.
5. Keep code ES5-compatible in `www/js/` (older TVs): no arrow functions, `let/const`, template strings or `async` there.
6. Only when **all** tests pass: add one plain-language line per change to `NEXT_RELEASE.md` (format: `- Fixed: …`, `- Improved: …`, `- New: …`), commit with a clear message, push to `main`.
7. If tests can't be made to pass, push nothing and report what's broken.

The monthly release (1st of the month) turns `NEXT_RELEASE.md` into the version notes shown in the app and on the website.
