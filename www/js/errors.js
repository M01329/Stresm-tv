/* Anonymous error reports: if the app hits a programming error on a TV, a short
   note goes to CONFIG.ERROR_URL so it shows up in the monthly maintenance report.
   Sent: app version, TV type, the error text (web addresses removed) and where it
   happened. Nothing about the viewer. At most 3 different errors per session. */
var ErrorReports = (function () {
  var sent = {}, count = 0;

  function clean(s, n) {
    return String(s || "").replace(/https?:\/\/\S+/g, "<address>").replace(/\s+/g, " ").slice(0, n);
  }

  function send(message, where) {
    var msg = clean(message, 140), at = clean(where, 60);
    var key = msg + "@" + at;
    if (!msg || sent[key] || count >= 3) return;
    sent[key] = true; count++;
    var body = { version: (window.Updates && Updates.local().version) || "", platform: (window.Platform && Platform.name) || "",
                 message: msg, where: at };
    try { if (window.Store) Store.set("lastError", body); } catch (e) {}
    if (!window.CONFIG || !CONFIG.ERROR_URL) return;
    try {
      var data = JSON.stringify(body);
      if (navigator.sendBeacon) navigator.sendBeacon(CONFIG.ERROR_URL, data);
      else { var x = new XMLHttpRequest(); x.open("POST", CONFIG.ERROR_URL, true); x.setRequestHeader("Content-Type", "text/plain"); x.send(data); }
    } catch (e) {}
  }

  window.addEventListener("error", function (e) {
    var file = String(e.filename || "").split("/").pop();
    send(e.message || (e.error && e.error.message), file + ":" + (e.lineno || 0));
  });
  window.addEventListener("unhandledrejection", function (e) {
    send("Unhandled: " + ((e.reason && e.reason.message) || e.reason), "promise");
  });
  return { send: send };
})();
