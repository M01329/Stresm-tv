"""Backup links + failure reports, Settings remote navigation, video guide."""
NL = 'window.STREAMTV_TEST_REGION={country:"nl",strong:true,source:"TV region setting"};'
SAVED_NL = NL + 'localStorage.setItem("streamtv.v1",JSON.stringify({country:"nl",playlistUrl:"",favorites:[],recent:[],cache:{}}));'
SCREENS = "['onboard','home','settings','player','blocked','privacy','whatsnew','review'].find(s=>{var e=document.getElementById('screen-'+s);return e&&!e.classList.contains('hidden')})"


async def new_page(b, base, init):
    ctx = await b.new_context(viewport={"width": 1920, "height": 1080})
    await ctx.add_init_script(init)
    pg = await ctx.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    await pg.goto(base + "/app/index.html")
    await pg.wait_for_timeout(700)
    return ctx, pg


async def run(b, R, base, server):
    check = R.check

    # ---------- backup links and anonymous reports ----------
    ctx, pg = await new_page(b, base, NL)
    ev, W = pg.evaluate, pg.wait_for_timeout
    await pg.keyboard.press("Enter"); await W(200); await pg.keyboard.press("Enter"); await W(900)
    idx = await ev("[...document.querySelectorAll('.ch-name')].findIndex(e=>e.textContent==='Backup Test Channel')")
    await ev(f"document.querySelectorAll('.ch-card')[{idx}].click()"); await W(3000)
    st = await ev("({src:document.getElementById('html-player').currentSrc,t:document.getElementById('html-player').currentTime,err:!document.getElementById('player-error').classList.contains('hidden')})")
    check("main link broken -> working backup plays", "backup=1" in st["src"] and st["t"] > 0.3 and not st["err"], st)
    await pg.keyboard.press("Escape"); await W(400)
    before = len([p for p in server.posts if p[0] == "/report"])
    idx = await ev("[...document.querySelectorAll('.ch-name')].findIndex(e=>e.textContent==='All Links Broken')")
    await ev(f"document.querySelectorAll('.ch-card')[{idx}].click()"); await W(2500)
    check("all links broken -> friendly error", await ev("!document.getElementById('player-error').classList.contains('hidden')"))
    reps = [p[1] for p in server.posts if p[0] == "/report"][before:]
    check("one anonymous report, no personal data", len(reps) == 1 and isinstance(reps[0], dict) and set(reps[0]) == {"channel", "country", "platform", "reason"}, reps)
    await pg.keyboard.press("Escape"); await W(1500)
    check("closing the player doesn't restart playback", await ev("document.getElementById('html-player').paused") and await ev("!document.body.classList.contains('playing')"))
    check("no JS errors (backups)", not pg.errs, pg.errs)
    await ctx.close()

    # ---------- Settings: every button reachable with the remote ----------
    ctx, pg = await new_page(b, base, SAVED_NL)
    ev, W = pg.evaluate, pg.wait_for_timeout
    await ev("document.querySelector('[data-cat=settings]').click()"); await W(300)
    seen = []
    for _ in range(14):
        seen.append(await ev("(()=>{var f=document.querySelector('.focused');return f.id||f.textContent.trim()})()"))
        await pg.keyboard.press("ArrowDown"); await W(60)
    need = [i for i in ["set-change-country", "set-url", "set-save-url", "set-reload", "set-guide", "set-privacy", "set-reset", "set-back"]
            if await ev(f"!!document.getElementById('{i}')")]
    missing = [n for n in need if n not in seen]
    check("every Settings button reachable with ▼", not missing, missing)
    await ev("Nav.first('#set-back')"); await W(400)
    check("the last Settings button scrolls into view", await ev("(()=>{var r=document.getElementById('set-back').getBoundingClientRect();return r.top>=0&&r.bottom<=1080})()"))
    await ctx.close()

    # ---------- video guide ----------
    ctx, pg = await new_page(b, base, NL)
    ev, W = pg.evaluate, pg.wait_for_timeout
    key = lambda k: ev(f"StreamTV.handleKey({k})")
    scr = lambda: ev(SCREENS)
    vid = lambda: ev("({t:document.getElementById('html-player').currentTime,p:document.getElementById('html-player').paused,src:document.getElementById('html-player').currentSrc})")
    await key(13); await W(200); await key(13); await W(1000)
    labels = await ev("[...document.querySelectorAll('.cat-item .label')].map(e=>e.textContent)")
    check("'▶ Video guide' in the menu", "▶ Video guide" in labels, labels[-4:])
    await ev("Nav.focus(document.querySelector('[data-cat=guide]'))"); await key(13); await W(2500)
    v = await vid()
    check("guide plays full screen", await scr() == "player" and "guide/test.webm" in v["src"] and v["t"] > 0.8 and not v["p"], v)
    t0 = (await vid())["t"]; await key(39); await W(400); t1 = (await vid())["t"]
    check("▶ skips forward 10 seconds", t1 - t0 > 8, (t0, t1))
    await key(37); await W(400); t2 = (await vid())["t"]
    check("◀ skips back 10 seconds", t1 - t2 > 8, (t1, t2))
    await key(13); await W(400)
    check("OK pauses the guide", (await vid())["p"])
    await key(13); await W(500)
    await key(53); await key(428); await W(1800)
    check("number keys and CH± don't leave the guide", "guide/test.webm" in (await vid())["src"])
    await key(10009); await W(500)
    check("Back closes the guide, focus back on the menu item", await scr() == "home" and "Video guide" in await ev("document.querySelector('.focused').textContent"))
    await ev("document.querySelector('[data-cat=settings]').click()"); await W(300)
    await ev("document.getElementById('set-guide').click()"); await W(1500)
    await ev("var v=document.getElementById('html-player'); v.currentTime=v.duration-0.5"); await W(2500)
    check("guide closes by itself at the end, back in Settings", await scr() == "settings")
    check("no JS errors (guide)", not pg.errs, pg.errs)
    await ctx.close()
