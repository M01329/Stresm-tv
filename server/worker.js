/* HeimvuTV server (Cloudflare Worker, free plan is enough)
   GET  /geo      -> {"country":"NL"}   the viewer's country, from their internet connection
                                        (set CONFIG.GEO_URL in the app to https://<your-worker>/geo)
   POST /report   <- {"channel","country","platform","reason"}  anonymous "channel didn't play" note
                                        (set CONFIG.REPORT_URL to https://<your-worker>/report)
   GET  /reports  -> {"nl":{"<channel>":3}}  last 48 hours, for the checker bot
                                        (needs header Authorization: Bearer <REPORTS_KEY>)
   POST /feedback <- {"version","platform","country","stars","answers":{find,failures,improve}}
                                        in-app review (set CONFIG.FEEDBACK_URL to https://<your-worker>/feedback)
   GET  /feedback-summary -> {"1.1.0":{"count","stars","answers":{…},"platforms":{…}}}  (needs the key)
   POST /error    <- {"version","platform","message","where"}  anonymous app error note
                                        (set CONFIG.ERROR_URL to https://<your-worker>/error)
   GET  /errors   -> [{"version","platform","where","message","count"}]  most frequent first (needs the key)
   Setup: create a KV namespace, bind it as REPORTS, and add a secret REPORTS_KEY.
   No IP addresses or other personal data are stored. */
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET,POST,OPTIONS", "Access-Control-Allow-Headers": "Content-Type" };
const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...CORS } });
const clean = (v, max) => String(v || "").replace(/[^\p{L}\p{N} .&+'()_-]/gu, "").slice(0, max);

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { headers: CORS });

    if (url.pathname === "/geo") {
      const country = (request.cf && request.cf.country) || request.headers.get("CF-IPCountry") || "";
      return json({ country });
    }

    if (url.pathname === "/report" && request.method === "POST") {
      let r;
      try { r = JSON.parse(await request.text()); } catch { return json({ ok: false }, 400); }
      const channel = clean(r.channel, 80), country = clean(r.country, 2).toLowerCase();
      const reason = ["blocked", "format", "timeout", "connection"].includes(r.reason) ? r.reason : "connection";
      if (!channel || country.length !== 2) return json({ ok: false }, 400);
      const day = new Date().toISOString().slice(0, 10);
      const key = `r:${country}:${day}:${channel}`;
      const n = parseInt(await env.REPORTS.get(key) || "0", 10);
      await env.REPORTS.put(key, String(n + 1), { expirationTtl: 3 * 86400 });
      return json({ ok: true, reason });
    }

    // In-app review: stars + three multiple-choice answers (no free text, nothing personal)
    if (url.pathname === "/feedback" && request.method === "POST") {
      let f;
      try { f = JSON.parse(await request.text()); } catch { return json({ ok: false }, 400); }
      const ALLOWED = { find: ["easy", "ok", "hard"], failures: ["never", "sometimes", "often"], improve: ["channels", "quality", "speed", "remote", "other"] };
      const version = clean(f.version, 12), stars = Number(f.stars);
      if (!/^\d+\.\d+\.\d+$/.test(version) || !(stars >= 1 && stars <= 5 && Number.isInteger(stars))) return json({ ok: false }, 400);
      const bump = async (key, by = 1) => { const n = parseInt(await env.REPORTS.get(key) || "0", 10); await env.REPORTS.put(key, String(n + by), { expirationTtl: 400 * 86400 }); };
      await bump(`fs:${version}:count`);
      await bump(`fs:${version}:stars`, stars);
      for (const q in ALLOWED) {
        const a = f.answers && f.answers[q];
        if (ALLOWED[q].includes(a)) await bump(`fs:${version}:a:${q}:${a}`);
      }
      const platform = ["tizen", "webos", "android", "browser"].includes(f.platform) ? f.platform : "other";
      await bump(`fs:${version}:p:${platform}`);
      return json({ ok: true });
    }

    // Anonymous app error notes: version, TV type, error text, where (no personal data)
    if (url.pathname === "/error" && request.method === "POST") {
      let e;
      try { e = JSON.parse(await request.text()); } catch { return json({ ok: false }, 400); }
      const version = clean(e.version, 12), msg = String(e.message || "").replace(/https?:\/\/\S+/g, "<address>").slice(0, 140);
      const where = String(e.where || "").replace(/[^\w.:\/ -]/g, "").slice(0, 60), platform = ["tizen", "webos", "android", "browser"].includes(e.platform) ? e.platform : "other";
      if (!/^\d+\.\d+\.\d+$/.test(version) || !msg) return json({ ok: false }, 400);
      const key = `er:${version}:${platform}:${where}|${msg}`.slice(0, 480);
      const n = parseInt(await env.REPORTS.get(key) || "0", 10);
      await env.REPORTS.put(key, String(n + 1), { expirationTtl: 60 * 86400 });
      return json({ ok: true });
    }

    // Error summary for the monthly report (needs the key)
    if (url.pathname === "/errors") {
      if (!env.REPORTS_KEY || request.headers.get("Authorization") !== `Bearer ${env.REPORTS_KEY}`) return json({ error: "unauthorized" }, 401);
      const out = [];
      let cursor;
      do {
        const page = await env.REPORTS.list({ prefix: "er:", cursor });
        for (const k of page.keys) {
          const cut = k.name.indexOf("|"), head = k.name.slice(0, cut), msg = k.name.slice(cut + 1);
          const [, version, platform, ...w] = head.split(":");
          out.push({ version, platform, where: w.join(":"), message: msg, count: parseInt(await env.REPORTS.get(k.name) || "0", 10) });
        }
        cursor = page.list_complete ? null : page.cursor;
      } while (cursor);
      out.sort((a, b) => b.count - a.count);
      return json(out.slice(0, 50));
    }

    // Review summary per app version, for the monthly maintenance (needs the key)
    if (url.pathname === "/feedback-summary") {
      if (!env.REPORTS_KEY || request.headers.get("Authorization") !== `Bearer ${env.REPORTS_KEY}`) return json({ error: "unauthorized" }, 401);
      const out = {};
      let cursor;
      do {
        const page = await env.REPORTS.list({ prefix: "fs:", cursor });
        for (const k of page.keys) {
          const parts = k.name.split(":"), v = parts[1], n = parseInt(await env.REPORTS.get(k.name) || "0", 10);
          const o = out[v] = out[v] || { count: 0, stars: 0, answers: {}, platforms: {} };
          if (parts[2] === "count") o.count = n;
          else if (parts[2] === "stars") o.starsTotal = n;
          else if (parts[2] === "a") ((o.answers[parts[3]] = o.answers[parts[3]] || {})[parts[4]] = n);
          else if (parts[2] === "p") o.platforms[parts[3]] = n;
        }
        cursor = page.list_complete ? null : page.cursor;
      } while (cursor);
      for (const v in out) { out[v].stars = out[v].count ? Math.round(10 * out[v].starsTotal / out[v].count) / 10 : 0; delete out[v].starsTotal; }
      return json(out);
    }

    if (url.pathname === "/reports") {
      if (!env.REPORTS_KEY || request.headers.get("Authorization") !== `Bearer ${env.REPORTS_KEY}`) return json({ error: "unauthorized" }, 401);
      const since = new Date(Date.now() - 2 * 86400000).toISOString().slice(0, 10);
      const out = {};
      let cursor;
      do {
        const page = await env.REPORTS.list({ prefix: "r:", cursor });
        for (const k of page.keys) {
          const [, country, day, ...rest] = k.name.split(":");
          if (day < since) continue;
          const channel = rest.join(":");
          const n = parseInt(await env.REPORTS.get(k.name) || "0", 10);
          (out[country] = out[country] || {})[channel] = ((out[country] || {})[channel] || 0) + n;
        }
        cursor = page.list_complete ? null : page.cursor;
      } while (cursor);
      return json(out);
    }
    return json({ error: "not found" }, 404);
  }
};
