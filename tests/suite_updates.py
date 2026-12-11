"""Versions, What's new, update notices, monthly patches and the in-app review."""
import json, os

NL = 'window.STREAMTV_TEST_REGION={country:"nl",strong:true,source:"TV region setting"};'
SCREENS = "['onboard','home','settings','player','blocked','privacy','whatsnew','review'].find(s=>{var e=document.getElementById('screen-'+s);return e&&!e.classList.contains('hidden')})"


def saved(**extra):
    data = {"country": "nl", "playlistUrl": "", "favorites": [], "recent": [], "cache": {}}
    data.update(extra)
    return NL + "if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');localStorage.setItem('streamtv.v1'," + json.dumps(json.dumps(data)) + ");}"


async def open_app(b, base, init):
    ctx = await b.new_context(viewport={"width": 1920, "height": 1080})
    await ctx.add_init_script(init)
    pg = await ctx.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    await pg.goto(base + "/app/index.html")
    await pg.wait_for_timeout(1200)
    return ctx, pg


async def run(b, R, base, server, work):
    check = R.check
    upd = os.path.join(work, "updates")
    local = json.load(open(os.path.join(work, "app", "version.json")))
    v = local["version"]

    def publish(version=None, patch=None):
        json.dump({"version": version or v, "notes": ["x"]}, open(os.path.join(upd, "version.json"), "w"))
        json.dump(patch or {}, open(os.path.join(upd, "patch.json"), "w"))

    # ---------- version in Settings, up to date ----------
    publish()
    ctx, pg = await open_app(b, base, saved(lastSeenVersion=v))
    ev = pg.evaluate
    await ev("document.querySelector('[data-cat=settings]').click()"); await pg.wait_for_timeout(300)
    check("Settings shows the app version", f"Version {v}" in await ev("document.getElementById('set-version').textContent"))
    check("Settings says up to date", await ev("document.getElementById('set-update').textContent") == "Up to date")
    await ev("document.getElementById('set-whatsnew').click()"); await pg.wait_for_timeout(300)
    check("What's new opens from Settings with the notes", await ev(SCREENS) == "whatsnew" and await ev("document.querySelectorAll('#wn-notes li').length") == len(local["notes"]))
    await ev("StreamTV.handleKey(10009)"); await pg.wait_for_timeout(300)
    check("Back from What's new returns to Settings", await ev(SCREENS) == "settings")
    check("no JS errors (version)", not pg.errs, pg.errs)
    await ctx.close()

    # ---------- What's new after an update ----------
    ctx, pg = await open_app(b, base, saved(lastSeenVersion="1.0.0"))
    ev = pg.evaluate
    check("after an update, What's new opens by itself", await ev(SCREENS) == "whatsnew" and v in await ev("document.getElementById('wn-title').textContent"))
    await ev("StreamTV.handleKey(13)"); await pg.wait_for_timeout(400)
    check("OK goes to the channel guide", await ev(SCREENS) == "home")
    await pg.reload(); await pg.wait_for_timeout(1200)
    check("What's new shows only once per version", await ev(SCREENS) == "home")
    await ctx.close()

    # ---------- newer version available ----------
    publish(version="9.9.0")
    ctx, pg = await open_app(b, base, saved(lastSeenVersion=v))
    ev = pg.evaluate
    check("viewers are told a newer version is out", "9.9.0" in await ev("document.getElementById('toast').textContent"))
    await ev("document.querySelector('[data-cat=settings]').click()"); await pg.wait_for_timeout(300)
    check("Settings shows the newer version", "9.9.0 is available" in await ev("document.getElementById('set-update').textContent"))
    await ctx.close()

    # ---------- monthly patch: hide a channel, message, safe settings only ----------
    publish(patch={"message": {"id": "t1", "text": "Test message from the monthly patch", "until": "2999-12-31"},
                   "hide_channels": ["Sport HD"], "settings": {"PLAY_TIMEOUT_SECONDS": 25, "LAUNCH_COUNTRIES": ["de"], "REMOTE_LIST_BASE": "https://evil.example/"}})
    ctx, pg = await open_app(b, base, saved(lastSeenVersion=v))
    ev = pg.evaluate
    names = await ev("[...document.querySelectorAll('.ch-name')].map(e=>e.textContent)")
    check("patch hides a broken channel", "Sport HD" not in names and "News 24" in names, names)
    check("patch message shown", "Test message" in await ev("document.getElementById('toast').textContent"))
    check("patch can change safe settings", await ev("CONFIG.PLAY_TIMEOUT_SECONDS") == 25)
    check("patch can NOT change launch countries or list address", await ev("CONFIG.LAUNCH_COUNTRIES.join()") == "nl,be" and await ev("CONFIG.REMOTE_LIST_BASE") == "")
    await pg.reload(); await pg.wait_for_timeout(1200)
    check("patch message shown only once", "Test message" not in await ev("document.getElementById('toast').textContent"))
    await ctx.close()

    publish(patch={"min_version": "99.0.0"})
    ctx, pg = await open_app(b, base, saved(lastSeenVersion=v))
    check("too-old app asks the viewer to update", "Please update" in await pg.evaluate("document.getElementById('toast').textContent"))
    await ctx.close()
    publish()

    # ---------- in-app review ----------
    ctx, pg = await open_app(b, base, saved(lastSeenVersion=v))
    ev = pg.evaluate
    key = lambda k: ev(f"StreamTV.handleKey({k})")
    await ev("document.querySelector('[data-cat=settings]').click()"); await pg.wait_for_timeout(300)
    seen = []
    await ev("Nav.first('#set-change-country')")
    for _ in range(14):
        seen.append(await ev("document.querySelector('.focused').id")); await key(40)
    check("▼ reaches Rate StreamTV and What's new in Settings", "set-review" in seen and "set-whatsnew" in seen, seen)
    await ev("document.getElementById('set-review').click()"); await pg.wait_for_timeout(300)
    check("review starts with stars, 4 selected", await ev(SCREENS) == "review" and await ev("document.querySelector('.focused').dataset.stars") == "4")
    await key(39); await pg.wait_for_timeout(100)
    check("▶ lights 5 stars", await ev("document.querySelectorAll('#rv-options .star.lit').length") == 5)
    before = len([p for p in server.posts if p[0] == "/feedback"])
    await key(13); await pg.wait_for_timeout(200)
    check("question 2: finding channels", "find your channels" in await ev("document.getElementById('rv-q').textContent"))
    await key(13); await pg.wait_for_timeout(200)          # Very easy
    await key(39); await key(13); await pg.wait_for_timeout(200)   # Sometimes
    await key(39); await key(39); await key(13); await pg.wait_for_timeout(600)  # Speed
    check("thank-you screen", "Thank you" in await ev("document.getElementById('rv-q').textContent"))
    fb = [p[1] for p in server.posts if p[0] == "/feedback"][before:]
    want = {"version": v, "platform": "browser", "country": "nl", "stars": 5, "answers": {"find": "easy", "failures": "sometimes", "improve": "speed"}}
    check("anonymous review sent with the three answers", len(fb) == 1 and fb[0] == want, fb)
    await key(13); await pg.wait_for_timeout(300)
    check("OK returns to Settings", await ev(SCREENS) == "settings")
    await ev("document.getElementById('set-review').click()"); await pg.wait_for_timeout(200)
    await key(10009); await pg.wait_for_timeout(200)
    check("Back = Not now, nothing sent", await ev(SCREENS) == "settings" and len([p for p in server.posts if p[0] == "/feedback"]) == before + 1)
    check("no JS errors (review)", not pg.errs, pg.errs)
    await ctx.close()

    # asked automatically after some use, once per version
    ctx, pg = await open_app(b, base, saved(lastSeenVersion=v, launches=6, recent=["demo/ch1.webm", "demo/ch2.webm", "demo/ch3.webm"]))
    check("review is offered after regular use", await pg.evaluate(SCREENS) == "review")
    await pg.evaluate("StreamTV.handleKey(10009)"); await pg.wait_for_timeout(300)
    await pg.reload(); await pg.wait_for_timeout(1200)
    check("not asked again straight away", await pg.evaluate(SCREENS) == "home")
    await ctx.close()
