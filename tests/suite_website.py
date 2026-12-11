"""Website: channel directory for every country, video guide, phone layout."""
import json


async def run(b, R, base, server, api_channels, api_logos):
    check = R.check
    url = base + "/site/index.html"

    for vp, label in [((1280, 800), "desktop"), ((390, 844), "phone")]:
        ctx = await b.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="nl-NL", color_scheme="dark")

        async def api(route):
            body = api_logos if "logos" in route.request.url else api_channels
            await route.fulfill(body=json.dumps(body), content_type="application/json")
        await ctx.route("https://iptv-org.github.io/**", api)
        await ctx.route(lambda u: not u.startswith("http://127.0.0.1") and "iptv-org" not in u, lambda r: r.abort())
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        ev = pg.evaluate
        await pg.goto(url)
        await pg.wait_for_timeout(1300)
        if label == "desktop":
            check("country list includes countries from the directory", await ev("[...document.querySelectorAll('#countryList option')].some(o=>o.value==='Faroe Islands')"))
            check("NL directory shows the first 48 channels", await ev("document.querySelectorAll('#dir .ch').length") == 48)
            check("total count shown", "131 channels" in await ev("document.querySelector('#dir .rhead').textContent"))
            check("approved channel marked In HeimvuTV", await ev("[...document.querySelectorAll('#dir .ch')].some(c=>c.textContent.includes('News 24')&&c.textContent.includes('In HeimvuTV'))"))
            await pg.click("#dirMore"); await pg.wait_for_timeout(200)
            check("Show more loads the rest", await ev("document.querySelectorAll('#dir .ch').length") == 131)
            await pg.fill("#dirSearch", "sample 01"); await pg.wait_for_timeout(500)
            check("search filters and keeps typing focus", await ev("document.querySelectorAll('#dir .ch').length") == 10 and await ev("document.activeElement.id") == "dirSearch")
            await pg.fill("#dirSearch", ""); await pg.wait_for_timeout(400)
            await pg.click("[data-dcat=news]"); await pg.wait_for_timeout(200)
            check("category filter", await ev("[...document.querySelectorAll('#dir .gr')].every(g=>g.textContent.includes('News'))"))
            await pg.click("[data-c=de]"); await pg.wait_for_timeout(800)
            check("not-launched country: app part says not available", "isn't available in Germany" in await ev("document.getElementById('result').textContent"))
            check("...but its full directory is still listed", await ev("document.querySelectorAll('#dir .ch').length") == 40 and await ev("!document.querySelector('#dir .st.in')"))
            await pg.fill("#q", "Faroe"); await pg.click("#pickForm button"); await pg.wait_for_timeout(1200)
            names = await ev("[...document.querySelectorAll('#dir .nm')].map(e=>e.textContent)")
            check("country without saved copy loads from the public database", names == ["Faroe News", "Faroe One"], names)
            check("adult and closed channels left out", "Hidden Adult" not in names and "Closed Channel" not in names)
            # video guide
            check("video guide: 14 steps listed", await ev("document.querySelectorAll('#chap button').length") == 14)
            await pg.click("#chap button[data-t='18']"); await pg.wait_for_timeout(1500)
            t = await ev("document.getElementById('gvid').currentTime")
            check("clicking a step jumps there and plays", 18 <= t < 22 and not await ev("document.getElementById('gvid').paused"), t)
            check("current step highlighted", "Confirm your country" in await ev("(document.querySelector('#chap button[aria-current=true]')||{}).textContent||''"))
            await ev("document.getElementById('gvid').pause()")
            if await ev("!!document.getElementById('whatsnew')"):
                check("What's new section shows the current version", await ev("/\\d+\\.\\d+\\.\\d+/.test(document.getElementById('whatsnew').textContent)"))
        else:
            check("phone: no sideways scrolling", await ev("document.documentElement.scrollWidth") <= 390, await ev("document.documentElement.scrollWidth"))
        check(f"no JS errors ({label})", not errs, errs)
        await ctx.close()
