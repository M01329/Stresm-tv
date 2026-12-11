"""Main app suite: country rules, playback, remote keys, Samsung/LG/Android simulations."""
async def page(b, URL, init="", ua=None, vp=(1920,1080), locale="en-US"):
    ctx=await b.new_context(viewport={"width":vp[0],"height":vp[1]}, user_agent=ua, locale=locale)
    if init: await ctx.add_init_script(init)
    pg=await ctx.new_page(); pg.errs=[]; pg.on("pageerror",lambda e: pg.errs.append(str(e)))
    await pg.goto(URL); await pg.wait_for_timeout(700); return ctx,pg
async def run(b, R, base):
    check=R.check; URL=base+"/app/index.html"
    if True:
        # ---------- A. Browser, country unknown ----------
        ctx,pg=await page(b, URL); ev=pg.evaluate; key=pg.keyboard.press; W=pg.wait_for_timeout
        scr=lambda: ev("['onboard','home','settings','player','blocked','privacy'].find(s=>!document.getElementById('screen-'+s).classList.contains('hidden'))")
        foc=lambda: ev("()=>{var f=document.querySelector('.focused');return f?f.textContent.trim():null}")
        names=lambda: ev("[...document.querySelectorAll('.country-card .name')].map(e=>e.textContent)")
        check("A1 question asks which country you live in", await scr()=="onboard" and "live in" in await ev("document.getElementById('ob-title').textContent"))
        check("A2 only launch countries offered (+ not listed)", await names()==["Netherlands","Belgium","My country isn't listed"], await names())
        await key("ArrowRight"); await key("ArrowRight"); await key("Enter"); await W(200)
        check("A3 'not listed' shows not-available screen", await scr()=="blocked")
        await key("Escape"); await W(200)
        check("A4 Back returns to the question (country unknown)", await scr()=="onboard")
        await key("Enter"); await W(200); await key("Enter"); await W(900)
        cards=await ev("[...document.querySelectorAll('.ch-name')].map(e=>e.textContent)")
        check("A5 NL list loaded", "News 24" in cards and len(cards)==8, cards)
        check("A6 channel licensed only for BE is hidden in NL", "Belgium-only Channel" not in cards)
        check("A7 adult group blocked", "Adult Channel" not in cards and "XXX" not in await ev("document.getElementById('category-list').textContent"))
        await key("ArrowRight"); await key("Enter"); await W(2500)
        check("A8 playback works", await ev("document.getElementById('html-player').currentTime")>0.5 and await scr()=="player")
        await key("ArrowDown"); await W(1200); await ev("StreamTV.handleKey(403)"); await W(200)
        check("A9 zap + RED favourite", "Added" in await ev("document.getElementById('toast').textContent"))
        await key("6"); await W(3500)
        err=await ev("document.getElementById('player-error').textContent")
        check("A10 HLS stream on a screen without built-in HLS fails gracefully", await ev("!document.getElementById('player-error').classList.contains('hidden')") and len(err)>10, err)
        await key("Escape"); await W(400)
        check("A11 Back to list, video stopped", await scr()=="home" and await ev("document.getElementById('html-player').paused"))
        await ev("document.querySelector('[data-cat=settings]').click()"); await W(200)
        await ev("document.getElementById('set-privacy').click()"); await W(200)
        check("A12 Privacy & legal screen", await scr()=="privacy" and "tracking" in await ev("document.getElementById('screen-privacy').textContent"))
        await key("Escape"); await W(200)
        check("A13 Back from privacy to settings", await scr()=="settings")
        await ev("document.getElementById('set-url').value='"+base+"/app/own.m3u'"); await ev("document.getElementById('set-save-url').click()"); await W(900)
        check("A14 own provider playlist adds channel", await ev("document.querySelectorAll('.ch-card').length")==9)
        check("A15 no JS errors (browser)", not pg.errs, pg.errs); await ctx.close()

        # ---------- B. TV is in the Netherlands (strong) ----------
        init='window.STREAMTV_TEST_REGION={country:"nl",strong:true,source:"TV region setting"};localStorage.setItem("streamtv.v1",JSON.stringify({country:"be",playlistUrl:"",favorites:[],recent:[],cache:{}}))'
        ctx,pg=await page(b, URL, init); ev=pg.evaluate; key=pg.keyboard.press; W=pg.wait_for_timeout
        check("B1 saved Belgium overridden by TV's real country", (await ev("document.getElementById('source-label').textContent")).startswith("Netherlands") and "Netherlands" in await ev("document.getElementById('toast').textContent"))
        await ev("document.querySelector('[data-cat=settings]').click()"); await W(200)
        check("B2 settings show how country was checked", "checked with your TV region setting" in await ev("document.getElementById('set-country').textContent"))
        await ev("document.getElementById('set-change-country').click()"); await W(300)
        check("B3 region note on question", "Your TV is in the Netherlands" in await ev("document.getElementById('ob-region').textContent"))
        check("B4 other countries locked", await ev("document.querySelector('[data-code=be]').classList.contains('locked')"))
        await ev("document.querySelector('[data-code=be]').click()"); await W(200)
        check("B5 choosing a locked country is refused", await scr()=="onboard" and "Only its channels" in await ev("document.getElementById('toast').textContent"))
        check("B6 no JS errors", not pg.errs, pg.errs); await ctx.close()

        # ---------- C. TV is in Germany (not a launch country) ----------
        ctx,pg=await page(b, URL, 'window.STREAMTV_TEST_REGION={country:"de",strong:true,source:"internet connection"}'); ev=pg.evaluate
        check("C1 outside launch countries: app blocked, nothing plays", await scr()=="blocked" and "Germany" in await ev("document.getElementById('blocked-title').textContent") and await ev("document.querySelectorAll('.ch-card').length")==0)
        await ctx.close()

        # ---------- D. LG webOS simulation ----------
        ctx,pg=await page(b, URL, 'window.PalmSystem={};'); ev=pg.evaluate; key=pg.keyboard.press; W=pg.wait_for_timeout
        check("D1 detected as LG webOS", await ev("StreamTV.platform")=="webos")
        await key("Enter"); await W(200); await key("Enter"); await W(900); await key("ArrowRight"); await key("Enter"); await W(1500)
        await ev("StreamTV.handleKey(461)"); await W(300)
        check("D2 LG Back key (461) closes player", await scr()=="home")
        await pg.mouse.move(900,300); await W(200)
        check("D3 Magic Remote pointer moves focus", (await ev("document.querySelector('.focused') && document.querySelector('.focused').className"))!=None)
        check("D4 no JS errors", not pg.errs, pg.errs); await ctx.close()

        # ---------- E. Android TV / Fire TV simulation ----------
        stub='window.__exited=false;window.StreamTVAndroid={exit:function(){window.__exited=true},country:function(){return "NL"}};'
        ctx,pg=await page(b, URL, stub,ua="Mozilla/5.0 (Linux; Android 12; BRAVIA 4K) StreamTV-Android",vp=(960,540)); ev=pg.evaluate; key=pg.keyboard.press; W=pg.wait_for_timeout
        check("E1 detected as Android TV", await ev("StreamTV.platform")=="android")
        check("E2 TV country from Android used (locked to NL)", "Your TV is in the Netherlands" in await ev("document.getElementById('ob-region').textContent"))
        check("E3 1920 layout scaled to 960x540 screen", "scale(0.5)" in await ev("document.body.style.transform"))
        await key("Enter"); await W(200); await key("Enter"); await W(900); await key("ArrowRight"); await key("Enter"); await W(1500)
        await ev("StreamTV.handleKey(427)"); await W(800)
        nm=await ev("document.getElementById('pi-name').textContent"); check("E4 Android CH+ key zaps", nm not in ("News 24",""), nm)
        await ev("StreamTV.handleKey(10009)"); await W(300)
        check("E5 Android Back closes player", await scr()=="home")
        await ev("StreamTV.handleKey(10009)"); await W(100); await ev("StreamTV.handleKey(10009)"); await W(200)
        check("E6 Back from menu exits app", await ev("window.__exited"))
        check("E7 no JS errors", not pg.errs, pg.errs); await ctx.close()
