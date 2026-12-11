# HeimvuTV – live TV that's legal in the viewer's own country

One app for Samsung, LG, Android TV / Google TV and Amazon Fire TV, plus a website for viewers.

## Go live with GitHub (website + channel lists + bots)
Everything runs from this GitHub repository, `M01329/Stresm-tv`:

| What | Where |
|---|---|
| Website, showing every country's TV channels | `https://m01329.github.io/Stresm-tv/` |
| Channel lists the TV app reads | `https://m01329.github.io/Stresm-tv/channels/<country>.m3u` (already set in `www/js/countries.js`) |
| Channel checker bot | Actions › Check channels (every 3 hours, and right after you edit `www/channels/`) |
| Directory of every country's channels | Actions › Update channel directory (weekly, from the public iptv-org GitHub database) |
| Website publishing | Actions › Deploy website (after every change and every bot run) |

One-time setup:
1. Upload this project to the repository's `main` branch.
2. In the repository, open **Settings › Pages** and set **Source** to **GitHub Actions**.
3. Open **Actions** and allow workflows if GitHub asks.

To add or change channels, edit `www/channels/<country>.m3u` on GitHub. The bot checks the channels, publishes them, and every TV app picks them up the next time it starts.

## Your own domain: heimvutv.com
The app and website are named **HeimvuTV**. Until heimvutv.com is set up they keep using `https://m01329.github.io/Stresm-tv/`.
1. Buy **heimvutv.com** at any domain registrar.
2. GitHub › your profile › Settings › Pages › **Add a verified domain** → heimvutv.com, and add the TXT record GitHub shows at your registrar (protects against domain takeover).
3. Repository **Stresm-tv › Settings › Pages › Custom domain** → `heimvutv.com` → Save.
4. At your registrar, add DNS records (right after step 3):
   - `A` records for `@` → `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - `CNAME` record for `www` → `m01329.github.io`
5. When GitHub shows the domain as working (can take up to 24 hours), tick **Enforce HTTPS**.

That's all: the daily workflow **Switch to own domain** notices when heimvutv.com shows the website and moves the app's channel lists, updates and video guide to it by itself (`tools/set_domain.py`). Apps already on TVs keep working, because the GitHub address forwards to the new domain.

## Automatic maintenance – runs by itself, no person or AI needed
| When | What happens | Where |
|---|---|---|
| Every change | All tests run (TV app on Samsung/LG/Android simulations, legal rules, video guide, self-repair, website, bots, server) | Actions › Tests |
| Tests fail twice after a change | The change is **undone automatically** and an issue explains why, so the website, bots and releases keep working | Actions › Auto revert |
| Every 3 hours | Channels checked, broken ones hidden, backups used, fixed ones restored | Actions › Check channels |
| Every 6 hours | Live website checked; if broken it's **republished automatically**; if still broken an issue "Website problem" opens (and closes itself when fixed) | Actions › Website watchdog |
| Daily | **Auto patch**: channels many viewers report as broken (and the bot can't confirm) are hidden; restored when they work; notice when most channels in a country are down. Never more than 30% of a country | Actions › Auto patch |
| Weekly | Directory of every country's channels refreshed | Actions › Update channel directory |
| Monthly | GitHub Actions used by the bots are updated by Dependabot and **merged automatically when all tests pass** | Dependabot |
| 25th | Health check → GitHub issue "Maintenance report": tests, channel health, viewer reports, reviews, app errors, automatic fixes | Actions › Monthly maintenance check |
| 1st | Tests → new version if anything changed → GitHub release with packages → website What's new → apps show What's new | Actions › Monthly release |
| 26th (optional) | Claude can read the report and make code fixes. Everything above works without it; turn it off in Claude's scheduled tasks if you like | Claude scheduled task |

**Inside the app, on every TV:** a frozen picture is restarted by itself (then backups, then a clear message); if the app fails to start twice in a row it clears its cached data and starts clean, keeping the viewer's country and favourites; app errors are sent as anonymous notes (`ERROR_URL`) and listed in the monthly report.

**In the app:** Settings shows the version and **What's new**, opens What's new by itself after an update, and tells viewers when a newer version is out.
**Monthly patches without a store update:** `website/updates/patch.json` can show a message, hide a channel or change safe settings (playback timeout, guide address). Code changes still go through the TV stores, which review every app update. That part is not automatic: upload the packages from each GitHub release to Samsung Seller Office, LG Seller Lounge, Google Play and the Amazon Appstore.
**Reviews:** viewers can rate HeimvuTV (Settings › Rate, and once per version after regular use): stars plus three questions (finding channels, channels failing, what to improve first). Anonymous; summarised in the monthly report. Set `FEEDBACK_URL` to `https://<worker>/feedback` and `ERROR_URL` to `https://<worker>/error`, and add the GitHub secrets `STREAMTV_FEEDBACK_SUMMARY_URL` = `https://<worker>/feedback-summary`, `STREAMTV_ERRORS_URL` = `https://<worker>/errors`, `STREAMTV_REPORTS_URL` = `https://<worker>/reports` and `STREAMTV_REPORTS_KEY`.

## Video guide
A 2½-minute guide showing HeimvuTV on a TV, step by step with the remote: `website/guide/HeimvuTV-guide.mp4`.
- **On the website:** the "Video guide" section, with a list of the 14 steps that jumps to each one.
- **In the app:** **▶ Video guide** in the menu, and **Settings › Video guide › Play**. OK pauses, ◀ ▶ skip 10 seconds, Back closes it. New viewers get a tip about it after the first setup. The app streams it from `GUIDE_URL` in `www/js/countries.js`, which is your website.

## How the app stays legal in each country
| Rule | Where to set it |
|---|---|
| **The app only works in your launch countries.** Everywhere else it shows "HeimvuTV isn't available in your country yet" and plays nothing. | `LAUNCH_COUNTRIES` in `www/js/countries.js` (default: `["nl"]`) |
| **The TV's real country decides.** The app checks where the TV is and locks the channel list to that country, so a viewer in Germany can't open the Dutch list. | Order of checks: your server (`GEO_URL`), then the TV's service country, then the language setting (a weak signal, used only as a suggestion) |
| **Only approved channels.** Each country has its own list that you control. | `www/channels/<code>.m3u`, or on your server via `REMOTE_LIST_BASE` |
| **Channel licensed for certain countries only?** Add `streamtv-countries="nl,be"` to its `#EXTINF` line, and the app hides it everywhere else. | channel lists |
| **Adult groups are always blocked.** | `BLOCKED_GROUPS` |
| **Viewers' own provider playlists** can be switched off. | `OWN_PLAYLIST_ENABLED` |
| **Privacy:** no accounts, no tracking, data stays on the TV. There's a "Privacy & legal" screen in Settings and a Privacy section on the website. | — |

**Publish in the stores only in your launch countries.** Samsung Seller Office, LG Seller Lounge, Google Play Console and the Amazon Appstore all let you choose the countries an app is offered in. Use the same countries as `LAUNCH_COUNTRIES`, and check local rules (for example consumer law, broadcasting licences and EU GDPR) before adding a country.

### Your country-check endpoint (recommended)
`GEO_URL` should return the country of the viewer's internet connection, for example `{"country":"NL"}`. Most hosts can do this in a few lines. For example, Cloudflare gives every request a `CF-IPCountry` header, so a Worker can return `{"country": request.headers.get("CF-IPCountry")}`.

## Channel list format
```
#EXTM3U
#EXTINF:-1 tvg-logo="https://…/logo.png" group-title="News",Channel Name
https://broadcaster.example/official/stream.m3u8
#EXTINF:-1 group-title="Sport" streamtv-countries="nl",Licensed-for-NL-only Channel
https://…/stream.m3u8
```
Add a channel only when it's licensed for that country or is the broadcaster's own official free stream. Keep a record of your source for each one.

## Project layout
```
www/                  the app (shared by every TV)
  js/platform.js      detects Samsung / LG / Android / browser; keys, exit, screen scaling
  js/region.js        works out the TV's real country
  js/countries.js     CONFIG: launch countries, geo check, channel list server
  js/app.js, nav.js, player.js, m3u.js, storage.js
  channels/           approved channel list per country
platforms/
  tizen/config.xml    Samsung (Tizen 3.0+, 2017 TVs and newer)
  webos/appinfo.json  LG (webOS 4+, 2018 TVs and newer)
  android-tv/         Android Studio project: Android TV, Google TV, Fire TV (Android 7+)
website/index.html    viewer website (channel finder, install, help, privacy)
tools/                checker bot + directory updater
server/worker.js      country check + viewer reports (Cloudflare Worker)
.github/workflows/    schedules: channel check every 3 hours, directory weekly
build.py              builds dist/ for every platform
```

## Build
```
python3 build.py
```
- **Samsung:** open `dist/samsung-tizen` in Tizen Studio (with the TV extension), sign it with a Samsung certificate, then Run As → Tizen Web Application. To publish, use Samsung Seller Office.
- **LG:** `ares-package dist/lg-webos` with the webOS TV CLI, then `ares-install` to test. To publish, use LG Seller Lounge. For the TV's own country check, add LG's `webOSTV.js` library to `www/` and load it in `index.html`.
- **Android TV / Google TV / Fire TV:** open `platforms/android-tv` in Android Studio and choose Build → Generate Signed Bundle. Upload to Google Play (Android TV) and the Amazon Appstore (Fire TV).
- **Website:** upload `website/index.html` with the `channels/` folder next to it, then set `REMOTE_LIST_BASE` in the app to `https://your-domain.com/channels`. Keep `LAUNCH` in the website's script the same as `LAUNCH_COUNTRIES`.

## Automatic channel checks (the bot)
`tools/stream_checker.py` runs every 3 hours on GitHub Actions (`.github/workflows/check-channels.yml`). It:
1. Tests every link in your approved lists (`www/channels/*.m3u`) the way a TV would: playlist, then video variant, then a video segment.
2. **Hides** a channel after 2 failed checks in a row, and **restores** it as soon as it works again.
3. **Switches to a backup link** if the main one fails. Add backups like this:
   `#EXTINF:-1 tvg-id="x" streamtv-backup="https://backup1/…m3u8|https://backup2/…m3u8",Channel`
4. Writes the lists the app and website use (`website/channels/*.m3u`) and a health report (`website/status/report.md`, also shown on every run's page in GitHub).
5. **Never adds channels by itself.** It only uses links you approved, so everything stays legal.

**Check from inside each country.** GitHub's servers are in the US, so add an HTTP proxy located in each launch country as a secret named `STREAMTV_PROXY_NL`, `STREAMTV_PROXY_BE` and so on (Settings › Secrets and variables › Actions). Without one, a regional block is recorded as "unknown" and never hides a channel.

**Viewer reports.** Deploy `server/worker.js` (Cloudflare Workers, free plan) and set in `www/js/countries.js`:
`GEO_URL: "https://<worker>/geo"` and `REPORT_URL: "https://<worker>/report"`.
When a channel fails for a viewer (after trying its backups), the app sends an anonymous note: channel, country, TV type and the kind of error. Add the secrets `STREAMTV_REPORTS_URL` (`https://<worker>/reports`) and `STREAMTV_REPORTS_KEY` so the bot's report shows how many viewers had problems with each channel.

**Setup once:** put this folder in a GitHub repository, connect the `website/` folder to Cloudflare Pages or GitHub Pages (it redeploys automatically when the bot saves new lists), and set `REMOTE_LIST_BASE` in the app to `https://your-domain.com/channels`.

## Channel directory on the website (every country)
The website lists every TV channel in every country, from the public [iptv-org database](https://github.com/iptv-org/database). Channels on your approved list are marked **In HeimvuTV**. The rest are listed for information only, with a link to the broadcaster's official website. No stream links are shown, adult and closed channels are left out, and none of this changes what the app plays.

- **Recommended:** run `python3 tools/update_directory.py` (for example once a week) and upload the `website/directory/` folder next to the site. This makes it fast, and it keeps working if iptv-org's site is down.
- **Without that step**, the website loads the full database in each visitor's browser instead. That works, but it's a slower first load.

## Testing in a browser
Serve `dist/web` (for example `python3 -m http.server`) and open it. Use the arrow keys, Enter and Esc. Most live streams only play on a real TV.
