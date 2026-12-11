/* StreamTV server (Cloudflare Worker, free plan is enough)
   GET  /geo      -> {"country":"NL"}   the viewer's country, from their internet connection
                                        (set CONFIG.GEO_URL in the app to https://<your-worker>/geo)
   POST /report   <- {"channel","country","platform","reason"}  anonymous "channel didn't play" note
                                        (set CONFIG.REPORT_URL to https://<your-worker>/report)
   GET  /reports  -> {"nl":{"<channel>":3}}  last 48 hours, for the checker bot
                                        (needs header Authorization: Bearer <REPORTS_KEY>)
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
