/* Platform layer: one app, many TVs.
   Detects the TV system and smooths over the differences
   (remote keys, exiting, screen size, video player). */
var Platform = (function () {
  var ua = navigator.userAgent || "";
  var name = "browser";
  if (typeof tizen !== "undefined" || /Tizen/i.test(ua)) name = "tizen";            // Samsung
  else if (typeof PalmSystem !== "undefined" || typeof webOS !== "undefined" || /Web0S|webOS/i.test(ua)) name = "webos"; // LG
  else if (/StreamTV-Android/.test(ua) || typeof StreamTVAndroid !== "undefined") name = "android"; // Android TV, Google TV, Fire TV

  var LABELS = { tizen: "Samsung Smart TV", webos: "LG Smart TV", android: "Android TV / Fire TV", browser: "Web browser" };

  // Every "Back" key code we know of
  var BACK_CODES = [10009 /* Samsung */, 461 /* LG */, 8 /* Backspace */, 27 /* Esc */, 4 /* Android */];

  function registerKeys() {
    if (name !== "tizen") return; // other systems send these keys without registering
    try {
      var wanted = ["ChannelUp", "ChannelDown", "ColorF0Red", "ColorF1Green", "ColorF2Yellow",
                    "ColorF3Blue", "MediaPlay", "MediaPause", "MediaPlayPause", "MediaStop", "Info",
                    "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];
      var supported = tizen.tvinputdevice.getSupportedKeys().map(function (k) { return k.name; });
      wanted.forEach(function (k) {
        if (supported.indexOf(k) >= 0) { try { tizen.tvinputdevice.registerKey(k); } catch (e) {} }
      });
    } catch (e) {}
  }

  function exit() {
    try {
      if (name === "tizen") tizen.application.getCurrentApplication().exit();
      else if (name === "webos") { if (window.webOS && webOS.platformBack) webOS.platformBack(); else window.close(); }
      else if (name === "android") StreamTVAndroid.exit();
    } catch (e) {}
  }

  // The app is designed at 1920×1080. Scale it to whatever screen it gets.
  function fitScreen() {
    var w = window.innerWidth, h = window.innerHeight;
    if (!w || !h) return;
    var s = Math.min(w / 1920, h / 1080);
    var b = document.body;
    if (Math.abs(s - 1) < 0.01) { b.style.transform = ""; return; }
    b.style.transformOrigin = "0 0";
    b.style.transform = "translate(" + ((w - 1920 * s) / 2) + "px," + ((h - 1080 * s) / 2) + "px) scale(" + s + ")";
  }

  return {
    name: name,
    label: LABELS[name],
    hasAvPlay: function () { return name === "tizen" && typeof webapis !== "undefined" && !!webapis.avplay; },
    isBack: function (code) { return BACK_CODES.indexOf(code) >= 0; },
    registerKeys: registerKeys,
    exit: exit,
    fitScreen: fitScreen
  };
})();
