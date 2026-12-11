// Tests server/worker.js with an in-memory store. Run by suite_bot.py.
import w from "__WORKER__";
const store = new Map();
const env = { REPORTS_KEY: "secret", REPORTS: {
  get: async k => store.get(k) ?? null, put: async (k, v) => { store.set(k, v); },
  list: async ({ prefix }) => ({ keys: [...store.keys()].filter(k => k.startsWith(prefix)).map(name => ({ name })), list_complete: true }) } };
const call = (path, init = {}, cf) => { const r = new Request("https://x.dev" + path, init); if (cf) Object.defineProperty(r, "cf", { value: cf }); return w.fetch(r, env); };
const check = (name, ok) => console.log((ok ? "PASS " : "FAIL ") + name);

let r = await call("/geo", {}, { country: "NL" });
check("server: /geo returns the viewer's country", (await r.json()).country === "NL");
for (let i = 0; i < 3; i++) await call("/report", { method: "POST", body: JSON.stringify({ channel: "news24.nl", country: "nl", platform: "tizen", reason: "timeout" }) });
r = await call("/report", { method: "POST", body: "not json" });
check("server: bad report refused", r.status === 400);
r = await call("/reports");
check("server: report list needs the key", r.status === 401);
r = await call("/reports", { headers: { Authorization: "Bearer secret" } });
check("server: reports counted per channel", (await r.json()).nl["news24.nl"] === 3);

r = await call("/error", { method: "POST", body: JSON.stringify({ version: "1.1.0", platform: "tizen", message: "x is undefined at https://secret.example/a?b=1", where: "app.js:12" }) });
if (r.status !== 404) {
  await call("/error", { method: "POST", body: JSON.stringify({ version: "1.1.0", platform: "tizen", message: "x is undefined at https://secret.example/a?b=1", where: "app.js:12" }) });
  r = await call("/errors", { headers: { Authorization: "Bearer secret" } });
  const errs = await r.json();
  check("server: app errors counted, web addresses removed", errs.length === 1 && errs[0].count === 2 && !errs[0].message.includes("secret.example") && errs[0].where === "app.js:12");
  r = await call("/errors");
  check("server: error list needs the key", r.status === 401);
}
const fb = { version: "1.1.0", platform: "tizen", country: "nl", stars: 4, answers: { find: "easy", failures: "sometimes", improve: "speed" }, comment: "" };
r = await call("/feedback", { method: "POST", body: JSON.stringify(fb) });
if (r.status === 404) { console.log("SKIP feedback endpoint not present"); }
else {
  check("server: review accepted", r.status === 200);
  r = await call("/feedback", { method: "POST", body: JSON.stringify({ ...fb, stars: 9 }) });
  check("server: review with invalid stars refused", r.status === 400);
  r = await call("/feedback-summary", { headers: { Authorization: "Bearer secret" } });
  const s = await r.json();
  check("server: review summary per version", s["1.1.0"] && s["1.1.0"].count === 1 && s["1.1.0"].stars === 4 && s["1.1.0"].answers.improve.speed === 1);
}
