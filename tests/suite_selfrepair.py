"""The app repairing itself: frozen streams, failed starts, anonymous error notes."""
import json

NL = 'window.STREAMTV_TEST_REGION={country:"nl",strong:true,source:"TV region setting"};'


def seeded(**extra):
    data = {"country": "nl", "playlistUrl": "", "favorites": [], "recent": [], "cache": {}, "lastSeenVersion": "9.9.9"}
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


async def run(b, R, base, server):
    check = R.check

    # ---------- frozen picture ----------
    ctx, pg = await open_app(b, base, seeded())
    ev, W = pg.evaluate, pg.wait_for_timeout
    check("a normal start is marked as successful", await ev("Store.get('starting')") is False)
    await ev("CONFIG.STALL_SECONDS=3")
    idx = await ev("[...document.querySelectorAll('.ch-name')].findIndex(e=>e.textContent==='News 24')")
    await ev(f"document.querySelectorAll('.ch-card')[{idx}].click()"); await W(2500)
    await ev("document.getElementById('html-player').pause()")            # the picture freezes by itself
    await W(6000)
    v = await ev("({p:document.getElementById('html-player').paused,t:document.getElementById('html-player').currentTime})")
    check("a frozen stream is restarted automatically", not v["p"] and "froze" in await ev("document.getElementById('toast').textContent"), v)
    await W(1500)
    await ev("document.getElementById('html-player').pause()")            # freezes again
    await W(6500)
    check("if it freezes again, the viewer gets a clear message", await ev("!document.getElementById('player-error').classList.contains('hidden')"))
    await ev("StreamTV.handleKey(10009)"); await W(300)
    check("no JS errors (frozen stream)", not pg.errs, pg.errs)
    await ctx.close()

    # ---------- pausing on purpose is not a freeze ----------
    ctx, pg = await open_app(b, base, seeded())
    ev, W = pg.evaluate, pg.wait_for_timeout
    await ev("CONFIG.STALL_SECONDS=3")
    await ev("document.querySelector('[data-cat=settings]').click()"); await W(200)
    await ev("document.getElementById('set-guide').click()"); await W(2000)
    await ev("StreamTV.handleKey(13)"); await W(6000)                       # OK = pause
    check("pausing the video guide on purpose is not treated as a freeze", await ev("document.getElementById('html-player').paused") and "froze" not in await ev("document.getElementById('toast').textContent"))
    await ctx.close()

    # ---------- start-up that keeps failing ----------
    before = len([p for p in server.posts if p[0] == "/error"])
    ctx, pg = await open_app(b, base, seeded(starting=True, failedStarts=1, favorites=["demo/ch2.webm"], patch={"hide_channels": ["News 24"]}))
    ev = pg.evaluate
    check("after repeated failed starts the app repairs itself", "fixed a problem by itself" in await ev("document.getElementById('toast').textContent"))
    check("self-repair keeps the viewer's country and favourites", await ev("Store.get('country')") == "nl" and await ev("Store.get('favorites')") == ["demo/ch2.webm"])
    errs = [p[1] for p in server.posts if p[0] == "/error"][before:]
    check("self-repair is reported anonymously", any(isinstance(e, dict) and "Self-repair" in e.get("message", "") for e in errs), errs)
    await ctx.close()

    # ---------- anonymous error notes ----------
    before = len([p for p in server.posts if p[0] == "/error"])
    ctx, pg = await open_app(b, base, seeded())
    ev, W = pg.evaluate, pg.wait_for_timeout
    await pg.add_script_tag(content="setTimeout(function(){ throw new Error('Test failure near https://private.example/list.m3u') }, 10);")
    await W(400)
    errs = [p[1] for p in server.posts if p[0] == "/error"][before:]
    check("an app error is sent as an anonymous note", len(errs) == 1 and set(errs[0]) == {"version", "platform", "message", "where"}, errs)
    check("web addresses are removed from error notes", errs and "private.example" not in errs[0]["message"] and "<address>" in errs[0]["message"], errs)
    for i in range(5):
        await pg.add_script_tag(content=f"setTimeout(function(){{ throw new Error('Other failure {i}') }}, 5);")
    await W(500)
    total = len([p for p in server.posts if p[0] == "/error"]) - before
    check("at most 3 error notes per session", total == 3, total)
    await ctx.close()
