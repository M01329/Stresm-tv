/* Region: works out which country the TV is really in.
   Order of trust:
     1. Your server's location check (CONFIG.GEO_URL), based on the internet connection
     2. The TV's own service country (Samsung, LG, Android TV)
     3. The TV's language/region setting (weak, only used as a suggestion)
   "strong" results lock the app to that country. */
var Region = (function () {
  function norm(code) {
    code = String(code || "").trim().toLowerCase();
    if (code.length === 3) code = ISO3[code] || "";   // some TVs report 3-letter codes
    if (code === "gb") code = "uk";
    return /^[a-z]{2}$/.test(code) ? code : "";
  }
  var ISO3 = { nld: "nl", bel: "be", deu: "de", fra: "fr", gbr: "uk", irl: "ie", esp: "es", prt: "pt", ita: "it",
    che: "ch", aut: "at", lux: "lu", dnk: "dk", swe: "se", nor: "no", fin: "fi", pol: "pl", tur: "tr", mar: "ma",
    usa: "us", can: "ca", aus: "au", bra: "br", ind: "in", are: "ae", sau: "sa", egy: "eg", zaf: "za", sur: "sr" };

  function fromServer(done) {
    if (!CONFIG.GEO_URL) return done("");
    var xhr = new XMLHttpRequest(), finished = false;
    function end(v) { if (!finished) { finished = true; done(v); } }
    try {
      xhr.open("GET", CONFIG.GEO_URL, true);
      xhr.timeout = 6000;
      xhr.onload = function () {
        try { end(norm(JSON.parse(xhr.responseText).country)); } catch (e) { end(""); }
      };
      xhr.onerror = xhr.ontimeout = function () { end(""); };
      xhr.send();
    } catch (e) { end(""); }
  }

  function fromTv(done) {
    var c = "";
    try {
      if (Platform.name === "tizen" && window.webapis && webapis.productinfo) {
        var key = webapis.productinfo.ProductInfoConfigKey;
        c = norm(webapis.productinfo.getSystemConfig(key.CONFIG_KEY_SERVICE_COUNTRY));
      }
    } catch (e) {}
    if (c) return done(c);
    try {
      if (Platform.name === "android" && window.StreamTVAndroid && StreamTVAndroid.country) return done(norm(StreamTVAndroid.country()));
    } catch (e) {}
    try {
      if (Platform.name === "webos" && window.webOS && webOS.service) {
        var answered = false;
        setTimeout(function () { if (!answered) { answered = true; done(""); } }, 3000);
        webOS.service.request("luna://com.webos.settingsservice", {
          method: "getSystemSettings",
          parameters: { category: "option", keys: ["smartServiceCountryCode2"] },
          onSuccess: function (r) { if (!answered) { answered = true; done(norm(r && r.settings && r.settings.smartServiceCountryCode2)); } },
          onFailure: function () { if (!answered) { answered = true; done(""); } }
        });
        return;
      }
    } catch (e) {}
    done("");
  }

  function fromLanguage() {
    var langs = navigator.languages || [navigator.language || ""];
    for (var i = 0; i < langs.length; i++) {
      var parts = String(langs[i]).split(/[-_]/);
      if (parts[1]) { var c = norm(parts[1]); if (c) return c; }
    }
    return "";
  }

  // callback({country, strong, source})
  function detect(callback) {
    if (window.STREAMTV_TEST_REGION) return callback(window.STREAMTV_TEST_REGION); // used by automated tests
    fromServer(function (c) {
      if (c) return callback({ country: c, strong: true, source: "internet connection" });
      fromTv(function (t) {
        if (t) return callback({ country: t, strong: true, source: "TV region setting" });
        callback({ country: fromLanguage(), strong: false, source: "language setting" });
      });
    });
  }

  return { detect: detect, norm: norm };
})();
