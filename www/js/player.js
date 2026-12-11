/* Video playback: Samsung AVPlay on the TV, <video> in a browser preview. */
var Player = (function () {
  var hasAvPlay = Platform.hasAvPlay();   // Samsung's native player
  var hls = null;                          // hls.js instance (only for screens without built-in HLS)
  var HLS_JS = "https://cdn.jsdelivr.net/npm/hls.js@1.5.17/dist/hls.min.js";
  var avEl = document.getElementById("av-player");
  var htmlEl = document.getElementById("html-player");
  var handlers = {};
  var timeoutId = null;

  function on(name, fn) { handlers[name] = fn; }
  function emit(name, arg) { if (handlers[name]) handlers[name](arg); }

  var current = null, links = [], linkIdx = 0, attempt = 0;
  var watchdog = null, wd = null, restartedOnce = false, userPaused = false;

  function startTimeout() {
    var my = attempt;
    clearTimeout(timeoutId);
    timeoutId = setTimeout(function () { fail(my, "This channel is not responding right now."); }, (CONFIG.PLAY_TIMEOUT_SECONDS || 20) * 1000);
  }

  // Plays a channel. If its link fails, the approved backup links are tried in turn.
  function play(channel) {
    restartedOnce = false;
    current = channel;
    links = [channel.url].concat(channel.backups || []);
    linkIdx = 0;
    startLink();
  }

  function startLink() {
    stop();
    attempt++;
    var ch = {};
    for (var k in current) ch[k] = current[k];
    ch.url = links[linkIdx];
    document.body.classList.add("playing");
    emit("buffering", true);
    startTimeout();
    if (hasAvPlay) playAv(ch); else playHtml(ch);
    startWatchdog(attempt);
  }

  /* Watchdog: a stream that freezes (picture stops, no error) is restarted once;
     if it freezes again, the next backup link is tried or a message is shown. */
  function startWatchdog(my) {
    clearInterval(watchdog);
    userPaused = false;
    wd = { pos: -1, moved: false, since: Date.now() };
    watchdog = setInterval(function () {
      if (my !== attempt) { clearInterval(watchdog); return; }
      if (userPaused) { wd.since = Date.now(); return; }
      var p = position().now;
      if (p !== wd.pos) { if (wd.pos >= 0) wd.moved = true; wd.pos = p; wd.since = Date.now(); return; }
      if (!wd.moved || Date.now() - wd.since < (CONFIG.STALL_SECONDS || 15) * 1000) return;
      clearInterval(watchdog);
      if (!restartedOnce) { restartedOnce = true; emit("recovering"); startLink(); }
      else fail(my, "This channel stopped playing.");
    }, 1000);
  }

  // A link failed: try the next backup, or give up and tell the app.
  function fail(my, msg) {
    if (my !== attempt) return;          // an older attempt; ignore
    clearTimeout(timeoutId);
    if (linkIdx < links.length - 1) {
      linkIdx++;
      emit("trying-backup", linkIdx);
      startLink();
      return;
    }
    emit("error", msg);
    emit("failed", { channel: current, reason: msg });
  }

  function playAv(ch) {
    var my = attempt;
    avEl.classList.add("active");
    try {
      webapis.avplay.open(ch.url);
      webapis.avplay.setDisplayRect(0, 0, 1920, 1080);
      webapis.avplay.setDisplayMethod("PLAYER_DISPLAY_MODE_LETTER_BOX");
      if (ch.userAgent) {
        try { webapis.avplay.setStreamingProperty("USER_AGENT", ch.userAgent); } catch (e) {}
      }
      // Lower start-up latency for live streams
      try { webapis.avplay.setBufferingParam("PLAYER_BUFFER_FOR_PLAY", "PLAYER_BUFFER_SIZE_IN_SECOND", 4); } catch (e) {}
      webapis.avplay.setListener({
        onbufferingstart: function () { emit("buffering", true); },
        onbufferingcomplete: function () { clearTimeout(timeoutId); emit("buffering", false); },
        onstreamcompleted: function () { if (current && current.isVideo) { clearTimeout(timeoutId); emit("ended"); } else fail(my, "The stream ended."); },
        onerror: function (e) { clearTimeout(timeoutId); fail(my, describeError(e)); },
        onevent: function () {}
      });
      webapis.avplay.prepareAsync(function () {
        try { webapis.avplay.play(); emit("playing"); } catch (e) { fail(my, describeError(e)); }
      }, function (e) {
        clearTimeout(timeoutId);
        fail(my, describeError(e));
      });
    } catch (e) {
      clearTimeout(timeoutId);
      fail(my, describeError(e));
    }
  }

  function playHtml(ch) {
    var my = attempt;
    htmlEl.classList.add("active");
    htmlEl.onplaying = function () { clearTimeout(timeoutId); emit("buffering", false); emit("playing"); };
    htmlEl.onended = function () { if (my === attempt) emit(current && current.isVideo ? "ended" : "error", "The stream ended."); };
    htmlEl.onwaiting = function () { emit("buffering", true); };
    htmlEl.onerror = function () { clearTimeout(timeoutId); fail(my, describeError(htmlEl.error && htmlEl.error.code === 4 ? "UNSUPPORTED" : "CONNECTION")); };
    var isHls = /\.m3u8(\?|$)/i.test(ch.url);
    var nativeHls = !!htmlEl.canPlayType("application/vnd.apple.mpegurl");
    if (isHls && !nativeHls) {
      // LG, Android TV and Fire TV play HLS natively; anything else gets hls.js
      loadHlsJs(function (ok) {
        if (!ok || !window.Hls || !Hls.isSupported()) {
          clearTimeout(timeoutId);
          fail(my, "This screen can't play this type of stream.");
          return;
        }
        hls = new Hls({ lowLatencyMode: true });
        hls.on(Hls.Events.ERROR, function (ev, data) {
          if (data && data.fatal) { clearTimeout(timeoutId); fail(my, "Couldn't connect to this channel. It may be offline or blocked in your region."); }
        });
        hls.loadSource(ch.url);
        hls.attachMedia(htmlEl);
        startHtml();
      });
      return;
    }
    htmlEl.src = ch.url;
    startHtml();
  }

  function startHtml() {
    var p = htmlEl.play();
    if (p && p.catch) p.catch(function () {});
  }

  function loadHlsJs(done) {
    if (window.Hls) return done(true);
    var sc = document.createElement("script");
    sc.src = HLS_JS;
    sc.onload = function () { done(true); };
    sc.onerror = function () { done(false); };
    document.head.appendChild(sc);
  }

  function stop() {
    clearInterval(watchdog);
    clearTimeout(timeoutId);
    if (hasAvPlay) {
      try {
        var st = webapis.avplay.getState();
        if (st !== "NONE" && st !== "IDLE") webapis.avplay.stop();
        webapis.avplay.close();
      } catch (e) {}
    }
    if (hls) { try { hls.destroy(); } catch (e) {} hls = null; }
    try { htmlEl.pause(); htmlEl.removeAttribute("src"); htmlEl.load(); } catch (e) {}
    avEl.classList.remove("active");
    htmlEl.classList.remove("active");
    document.body.classList.remove("playing");
  }

  // Skip forward/back in a video (used by the video guide)
  function seek(seconds) {
    if (hasAvPlay) {
      try { if (seconds > 0) webapis.avplay.jumpForward(seconds * 1000); else webapis.avplay.jumpBackward(-seconds * 1000); } catch (e) {}
    } else {
      try { htmlEl.currentTime = Math.max(0, Math.min((htmlEl.duration || 1e9) - 1, htmlEl.currentTime + seconds)); } catch (e) {}
    }
  }

  function position() {
    try {
      if (hasAvPlay) return { now: webapis.avplay.getCurrentTime() / 1000, total: webapis.avplay.getDuration() / 1000 };
      return { now: htmlEl.currentTime || 0, total: htmlEl.duration || 0 };
    } catch (e) { return { now: 0, total: 0 }; }
  }

  function togglePause() {
    userPaused = !userPaused;
    if (hasAvPlay) {
      try {
        var st = webapis.avplay.getState();
        if (st === "PLAYING") webapis.avplay.pause(); else if (st === "PAUSED") webapis.avplay.play();
      } catch (e) {}
    } else if (htmlEl.paused) htmlEl.play(); else htmlEl.pause();
  }

  function describeError(e) {
    var s = String((e && (e.name || e.message)) || e || "");
    if (/CONNECTION|NETWORK|HTTP/i.test(s)) return "Couldn't connect to this channel. It may be offline or blocked in your region.";
    if (/UNSUPPORTED|CODEC|FORMAT/i.test(s)) return "This channel uses a format the TV can't play.";
    return "This channel isn't available right now." + (s ? " (" + s + ")" : "");
  }

  // Release the decoder when the app goes to the background.
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) { attempt++; stop(); emit("suspended"); }
  });

  return { on: on, play: play, currentLink: function () { return linkIdx; }, stop: function () { attempt++; stop(); }, togglePause: togglePause, seek: seek, position: position, isNative: !!hasAvPlay };
})();
