# HeimvuTV – rules for automated maintenance

HeimvuTV is a live-TV app for Samsung (Tizen), LG (webOS) and Android TV / Fire TV, plus a website
(GitHub Pages). It must only ever show channels that are legal in the viewer's own country.

## Never change (legal and privacy rules)
- `www/channels/*.m3u` – approved channel lists. Only the owner adds or removes channels.
- `LAUNCH_COUNTRIES`, `REMOTE_LIST_BASE`, `BLOCKED_GROUPS` in `www/js/countries.js`. (Exception: `tools/set_domain.py` moves the addresses to the owner's own domain, heimvutv.com, when the owner's DNS is ready – the owner's decision.)
- The country check (`www/js/region.js`), the adult-channel block, the per-country channel lock.
- Anything that would collect personal data, add tracking, accounts or advertising IDs.
- Never add stream links found on the internet; never weaken or delete a test to make it pass.

## Who decides what
- **Code changes and review-driven improvements are Claude's job** (the owner's decision, 11 Dec 2026):
  fix bugs, improve speed and reliability, and build what the in-app reviews ask for (for example easier
  channel finding, fewer failures, better remote control), each with tests.
- **Anything that changes how the app or website looks needs the owner's approval first.** That means
  colours, fonts, text sizes, spacing, layout, the order or arrangement of things on a screen, icons,
  pictures, animations, new or removed screens, and rewritten headings or labels that viewers see.
  - Do not push such a change. Instead, describe it in plain words, render before/after screenshots
    (`tests/harness.py` builds a local copy you can screenshot with Playwright), send them to the owner,
    and add it to `DESIGN_PROPOSALS.md` with status `waiting for approval`.
  - Only build it after the owner says yes in the conversation; then set its status to `approved` and
    later `done (version x.y.z)`. If the owner says no, set `declined` and don't propose it again unless asked.
  - Exceptions that don't need approval: fixing something that is visibly broken back to how it was
    designed (cut-off text, overlapping items, a button off the screen), typo fixes, and changes viewers
    can't see. Mention these in the run's summary.

## How to work
1. Run every test: `python3 tests/run_all.py` (needs Playwright with Chromium, and ffmpeg).
2. Read the newest maintenance report (GitHub issue labelled `maintenance`, or run `python3 tools/maintenance_report.py`).
3. Fix failed checks first, then the most-reported viewer problems and app errors, then the improvements the reviews ask for most (functional changes only; design changes are proposals, see above).
4. Add or update a test in `tests/` for every fix.
5. Keep code ES5-compatible in `www/js/` (older TVs): no arrow functions, `let/const`, template strings or `async` there.
6. Only when **all** tests pass: add one plain-language line per change to `NEXT_RELEASE.md` (format: `- Fixed: …`, `- Improved: …`, `- New: …`), commit with a clear message, push to `main`.
7. If tests can't be made to pass, push nothing and report what's broken.

The monthly release (1st of the month) turns `NEXT_RELEASE.md` into the version notes shown in the app and on the website.
