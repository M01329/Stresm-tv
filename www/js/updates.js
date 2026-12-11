/* Updates: version information, "What's new", and safe monthly patches.

   version.json (inside the app)        the version this app is
   <UPDATES_URL>version.json            the newest released version
   <UPDATES_URL>patch.json              safe fixes that reach every TV without a store update

   Patches can only change data, never code (TV app stores don't allow downloaded code):
   {
     "message":       {"id": "jan-1", "text": "…", "until": "2027-01-31"},   shown once on the home screen
     "hide_channels": ["channel-id or name", …],                           hidden everywhere
     "settings":      {"PLAY_TIMEOUT_SECONDS": 25, "GUIDE_URL": "https://…", "OWN_PLAYLIST_ENABLED": true},
     "min_version":   "1.1.0"                                              older apps ask viewers to update
   }
   Launch countries and channel-list addresses can NOT be patched: those stay under your control. */
var Updates = (function () {
  var local = { version: "0.0.0", date: "", name: "", notes: [] };
  var remote = null;
  var patch = {};
  var PATCHABLE = {
    PLAY_TIMEOUT_SECONDS: function (v) { return typeof v === "number" && v >= 5 && v <= 60; },
    GUIDE_URL: function (v) { return typeof v === "string" && /^https:\/\//.test(v); },
    OWN_PLAYLIST_ENABLED: function (v) { return typeof v === "boolean"; },
    STALL_SECONDS: function (v) { return typeof v === "number" && v >= 8 && v <= 60; }
  };

  function cmp(a, b) {
    var x = String(a || "0").split("."), y = String(b || "0").split(".");
    for (var i = 0; i < 3; i++) {
      var d = (parseInt(x[i], 10) || 0) - (parseInt(y[i], 10) || 0);
      if (d) return d > 0 ? 1 : -1;
    }
    return 0;
  }

  function getJson(url, cb) {
    var done = false;
    function end(e, d) { if (!done) { done = true; cb(e, d); } }
    try {
      var xhr = new XMLHttpRequest();
      xhr.open("GET", url, true);
      xhr.timeout = 6000;
      xhr.onload = function () {
        if ((xhr.status >= 200 && xhr.status < 300) || (xhr.status === 0 && xhr.responseText)) {
          try { end(null, JSON.parse(xhr.responseText)); } catch (e) { end(e); }
        } else end(new Error("HTTP " + xhr.status));
      };
      xhr.onerror = xhr.ontimeout = function () { end(new Error("network")); };
      xhr.send();
    } catch (e) { end(e); }
  }

  function applyPatch(p) {
    patch = p && typeof p === "object" ? p : {};
    var s = patch.settings || {};
    for (var k in s) {
      if (PATCHABLE[k] && PATCHABLE[k](s[k])) CONFIG[k] = s[k];
    }
  }

  // Loads the app's own version (bundled), then the newest release info and patch.
  function load(callback) {
    getJson("version.json", function (e, d) {
      if (d && d.version) local = d;
      applyPatch(Store.get("patch"));            // last patch we saw, so it works offline too
      if (!CONFIG.UPDATES_URL) return callback();
      var waiting = 2, base = CONFIG.UPDATES_URL.replace(/\/?$/, "/"), t = "?t=" + Date.now();
      function one() { if (--waiting === 0) callback(); }
      getJson(base + "version.json" + t, function (e2, v) { if (v && v.version) remote = v; one(); });
      getJson(base + "patch.json" + t, function (e3, p) {
        if (p && typeof p === "object") { Store.set("patch", p); applyPatch(p); }
        one();
      });
    });
  }

  function isHidden(c) {
    var list = patch.hide_channels;
    if (!list || !list.length) return false;
    var id = String(c.id || "").toLowerCase(), name = String(c.name || "").toLowerCase();
    for (var i = 0; i < list.length; i++) {
      var h = String(list[i]).toLowerCase();
      if (h && (h === id || h === name)) return true;
    }
    return false;
  }

  function today() {
    var d = new Date();
    return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2);
  }

  function message() {
    var m = patch.message;
    if (!m || !m.text || !m.id) return null;
    if (m.until && today() > m.until) return null;
    if (Store.get("seenMessage") === m.id) return null;
    return m;
  }

  return {
    load: load,
    cmp: cmp,
    local: function () { return local; },
    remote: function () { return remote; },
    updateAvailable: function () { return !!(remote && cmp(remote.version, local.version) > 0); },
    mustUpdate: function () { return !!(patch.min_version && cmp(local.version, patch.min_version) < 0); },
    isHidden: isHidden,
    message: message
  };
})();
