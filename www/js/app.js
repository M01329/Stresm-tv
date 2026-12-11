/* HeimvuTV – main app controller */
(function () {
  var state = {
    screen: null,
    channels: [],          // all loaded channels (country + own playlist)
    categories: [],        // [{id, label, items}]
    category: "all",
    visible: [],           // channels in the current category
    playingIndex: -1,
    playList: [],          // list used for CH+/CH- while playing
    numberBuffer: "",
    numberTimer: null,
    infoTimer: null,
    lastFocusHome: null
  };

  var $ = function (id) { return document.getElementById(id); };

  /* ---------- helpers ---------- */
  function show(screen) {
    ["onboard", "home", "settings", "player", "blocked", "privacy", "whatsnew", "review"].forEach(function (s) {
      $("screen-" + s).classList.toggle("hidden", s !== screen);
    });
    state.screen = screen;
    Nav.setRoot($("screen-" + screen));
  }

  function toast(msg, ms) {
    var t = $("toast");
    t.textContent = msg;
    t.classList.remove("hidden");
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { t.classList.add("hidden"); }, ms || 2600);
  }

  function loader(on, text) {
    $("loader").classList.toggle("hidden", !on);
    if (text) $("loader-text").textContent = text;
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function fetchText(url) {
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      xhr.open("GET", url, true);
      xhr.timeout = 15000;
      xhr.onload = function () {
        // status 0 is normal for files packaged inside the app
        if ((xhr.status >= 200 && xhr.status < 300) || (xhr.status === 0 && xhr.responseText)) resolve(xhr.responseText);
        else reject(new Error("HTTP " + xhr.status));
      };
      xhr.onerror = function () { reject(new Error("network")); };
      xhr.ontimeout = function () { reject(new Error("timeout")); };
      xhr.send();
    });
  }

  // Try each URL in order; the first that answers wins.
  function fetchFirst(urls) {
    var i = 0;
    function next() {
      if (i >= urls.length) return Promise.reject(new Error("unavailable"));
      var u = urls[i++];
      return fetchText(u).catch(next);
    }
    return next();
  }

  /* ---------- loading ---------- */
  function loadChannels() {
    loader(true, "Loading channels…");
    state.category = "all";   // new channel set: start at "All channels"
    var country = Store.get("country");
    var own = Store.get("playlistUrl");
    var jobs = [];

    if (country) {
      jobs.push(fetchFirst(countryPlaylistUrls(country)).then(function (txt) {
        return M3U.parse(txt, countryName(country));
      }).catch(function () { return []; }));
    }
    if (own && CONFIG.OWN_PLAYLIST_ENABLED) {
      jobs.push(fetchText(own).then(function (txt) {
        Store.cachePlaylist(own, txt);
        return M3U.parse(txt, "My playlist");
      }).catch(function () {
        var cached = Store.cachedPlaylist(own);
        if (cached) { toast("Your playlist is offline – showing the saved copy"); return M3U.parse(cached, "My playlist"); }
        toast("Couldn't load your playlist. Check the URL in Settings.", 4000);
        return [];
      }));
    }

    return Promise.all(jobs).then(function (lists) {
      var seen = {}, all = [];
      lists.forEach(function (l) {
        l.forEach(function (c) {
          if (seen[c.url] || !allowedHere(c)) return;
          seen[c.url] = 1;
          c.number = all.length + 1;
          all.push(c);
        });
      });
      state.channels = all;
      buildCategories();
      loader(false);
    });
  }

  // Legal filter: hide adult groups and channels licensed for other countries
  function allowedHere(c) {
    if (Updates.isHidden(c)) return false;     // hidden by a monthly patch
    var here = Store.get("country");
    for (var i = 0; i < c.groups.length; i++) {
      if (CONFIG.BLOCKED_GROUPS.indexOf(c.groups[i].toLowerCase()) >= 0) return false;
    }
    if (c.countries && c.countries.length && c.countries.indexOf(here) < 0) return false;
    return true;
  }

  function buildCategories() {
    var byGroup = {}, order = [];
    state.channels.forEach(function (c) {
      c.groups.forEach(function (g) {
        if (!byGroup[g]) { byGroup[g] = []; order.push(g); }
        byGroup[g].push(c);
      });
    });
    order.sort(function (a, b) {
      if (a === "Other" || a === "Undefined") return 1;
      if (b === "Other" || b === "Undefined") return -1;
      return a.localeCompare(b);
    });
    state.categories = order.map(function (g) { return { id: "g:" + g, label: g, items: byGroup[g] }; });
  }

  function channelsFor(catId) {
    var byUrl = {};
    state.channels.forEach(function (c) { byUrl[c.url] = c; });
    if (catId === "all") return state.channels;
    if (catId === "fav") return Store.get("favorites").map(function (u) { return byUrl[u]; }).filter(Boolean);
    if (catId === "recent") return Store.get("recent").map(function (u) { return byUrl[u]; }).filter(Boolean);
    for (var i = 0; i < state.categories.length; i++) if (state.categories[i].id === catId) return state.categories[i].items;
    return [];
  }

  /* ---------- onboarding ---------- */
  function renderOnboarding() {
    startedOk();
    var grid = $("country-grid");
    var region = state.region || {};
    grid.innerHTML = "";
    COUNTRIES.forEach(function (c) {
      if (!isLaunchCountry(c[0])) return;
      var locked = region.strong && region.country !== c[0];
      var card = el("div", "country-card focusable" + (locked ? " locked" : ""));
      card.appendChild(el("div", "code", c[0].toUpperCase()));
      card.appendChild(el("div", "name", c[1]));
      card.dataset.code = c[0];
      card.onclick = function () {
        if (locked) { toast("Your TV is in " + countryInSentence(region.country) + ". Only its channels can be watched here.", 3500); return; }
        chooseCountry(c[0]);
      };
      grid.appendChild(card);
    });
    var other = el("div", "country-card focusable special");
    other.appendChild(el("div", "code", "?"));
    other.appendChild(el("div", "name", "My country isn't listed"));
    other.onclick = function () { showBlocked(""); };
    grid.appendChild(other);

    $("ob-step-country").classList.remove("hidden");
    $("ob-step-playlist").classList.add("hidden");
    $("ob-title").textContent = "Which country do you live in?";
    $("ob-sub").textContent = "You'll see the live channels that are legal to watch in your country.";
    var note = $("ob-region");
    if (region.strong) {
      note.textContent = "Your TV is in " + countryInSentence(region.country) + " (checked with your " + region.source + ").";
      note.classList.remove("hidden");
    } else note.classList.add("hidden");
    show("onboard");
    var want = region.country || Store.get("country");
    var target = want && grid.querySelector('[data-code="' + want + '"]');
    Nav.focus(target || grid.firstChild);
  }

  function chooseCountry(code) {
    Store.set("country", code);
    if (state.changingCountry || !CONFIG.OWN_PLAYLIST_ENABLED) {
      state.changingCountry = false;
      loadChannels().then(openHome);
      return;
    }
    // Second question: do you have a subscription from a TV provider?
    $("ob-step-country").classList.add("hidden");
    $("ob-step-playlist").classList.remove("hidden");
    $("ob-region").classList.add("hidden");
    $("ob-title").textContent = "Do you have a TV subscription with a playlist link?";
    $("ob-sub").textContent = "If your legal TV provider gave you an M3U link, add it to watch those channels too. Otherwise just skip.";
    $("ob-url").value = Store.get("playlistUrl") || "";
    Nav.first("#ob-skip");
  }

  function showBlocked(code) {
    startedOk();
    $("blocked-title").textContent = code
      ? "HeimvuTV isn't available in " + countryInSentence(code) + " yet"
      : "HeimvuTV isn't available in your country yet";
    show("blocked");
    Nav.first("#blocked-exit");
  }

  function finishOnboarding(url) {
    if (url !== undefined) Store.set("playlistUrl", url);
    loadChannels().then(function () {
      openHome();
      if (CONFIG.GUIDE_URL) toast("New here? Open ▶ Video guide in the menu to see how everything works.", 5000);
    });
  }

  /* ---------- home ---------- */
  function openHome() {
    startedOk();
    show("home");
    var country = Store.get("country");
    $("source-label").textContent = countryName(country) + (Store.get("playlistUrl") ? " + my playlist" : "");
    renderCategories();
    if (!channelsFor(state.category).length && state.category !== "all") state.category = "all";
    selectCategory(state.category, true);
  }

  function renderCategories() {
    var list = $("category-list");
    list.innerHTML = "";
    var fixed = [
      { id: "all", label: "All channels", n: state.channels.length },
      { id: "fav", label: "★ Favourites", n: channelsFor("fav").length },
      { id: "recent", label: "Recently watched", n: channelsFor("recent").length }
    ];
    fixed.forEach(function (c) { list.appendChild(catItem(c.id, c.label, c.n)); });
    if (state.categories.length) list.appendChild(el("div", "cat-sep"));
    state.categories.forEach(function (c) { list.appendChild(catItem(c.id, c.label, c.items.length)); });
    list.appendChild(el("div", "cat-sep"));
    if (CONFIG.GUIDE_URL) list.appendChild(catItem("guide", "▶ Video guide", ""));
    list.appendChild(catItem("settings", "⚙ Settings", ""));
  }

  function catItem(id, label, n) {
    var item = el("div", "cat-item focusable");
    item.dataset.cat = id;
    item.appendChild(el("span", "label", label));
    item.appendChild(el("span", "count", n === "" ? "" : String(n)));
    item.onclick = function () {
      if (id === "settings") openSettings();
      else if (id === "guide") playGuide("home");
      else { selectCategory(id); var first = $("channel-grid").querySelector(".ch-card"); if (first) Nav.focus(first); }
    };
    return item;
  }

  function selectCategory(id, focusSidebar) {
    state.category = id;
    var items = $("category-list").querySelectorAll(".cat-item");
    for (var i = 0; i < items.length; i++) items[i].classList.toggle("selected", items[i].dataset.cat === id);
    var label = id === "all" ? "All channels" : id === "fav" ? "Favourites" : id === "recent" ? "Recently watched" : id.slice(2);
    $("category-title").textContent = label;
    renderGrid(channelsFor(id));
    if (focusSidebar) {
      var sel = $("category-list").querySelector('[data-cat="' + id + '"]');
      Nav.focus(sel);
    }
  }

  function renderGrid(list) {
    state.visible = list;
    var grid = $("channel-grid");
    grid.innerHTML = "";
    grid.scrollTop = 0;
    $("channel-count").textContent = list.length ? list.length + " channels" : "";
    var empty = $("empty-state");
    grid.classList.toggle("hidden", !list.length);
    if (!list.length) {
      empty.classList.remove("hidden");
      if (state.category === "fav") empty.textContent = "No favourites yet. While watching, press the RED button to add a channel.";
      else if (state.category === "recent") empty.textContent = "Channels you watch will appear here.";
      else empty.textContent = "No approved channels are available for " + countryName(Store.get("country")) +
        " yet. Add a playlist from your own TV provider in Settings, or check back after the channel list is updated.";
      return;
    }
    empty.classList.add("hidden");
    var frag = document.createDocumentFragment();
    list.forEach(function (c, idx) { frag.appendChild(channelCard(c, idx)); });
    grid.appendChild(frag);
  }

  function channelCard(c, idx) {
    var card = el("div", "ch-card focusable");
    var logo = el("div", "ch-logo");
    logo.appendChild(el("span", "ch-num", String(c.number)));
    if (Store.isFavorite(c.url)) logo.appendChild(el("span", "fav", "★"));
    if (c.logo) {
      var img = new Image();
      img.loading = "lazy";
      img.onerror = function () { if (img.parentNode) img.parentNode.replaceChild(el("span", "initials", initials(c.name)), img); };
      img.src = c.logo;
      logo.appendChild(img);
    } else logo.appendChild(el("span", "initials", initials(c.name)));
    card.appendChild(logo);
    card.appendChild(el("div", "ch-name", c.name));
    card.onclick = function () { state.lastFocusHome = card; playFromList(state.visible, idx); };
    return card;
  }

  function initials(name) {
    return name.split(/\s+/).filter(Boolean).slice(0, 2).map(function (w) { return w.charAt(0); }).join("").toUpperCase();
  }

  /* ---------- player ---------- */
  function playFromList(list, idx) {
    state.playList = list.slice();
    state.playingIndex = idx;
    show("player");
    startCurrent();
  }

  function startCurrent() {
    var c = state.playList[state.playingIndex];
    if (!c) return;
    $("player-error").classList.add("hidden");
    $("pi-number").textContent = "CH " + c.number;
    $("pi-name").textContent = (Store.isFavorite(c.url) ? "★ " : "") + c.name;
    $("pi-group").textContent = c.groups.join(" · ") + (c.source ? "  —  " + c.source : "");
    var logo = $("pi-logo");
    if (c.logo) { logo.src = c.logo; logo.style.visibility = "visible"; } else logo.style.visibility = "hidden";
    showInfo();
    Store.addRecent(c.url);
    Player.play(c);
  }

  function showInfo() {
    var info = $("player-info");
    info.classList.remove("faded");
    clearTimeout(state.infoTimer);
    state.infoTimer = setTimeout(function () { info.classList.add("faded"); }, 5000);
  }

  function zap(step) {
    if (!state.playList.length) return;
    state.playingIndex = (state.playingIndex + step + state.playList.length) % state.playList.length;
    startCurrent();
  }

  function startedOk() {
    if (Store.get("starting")) Store.set("starting", false);
    if (state.repaired) { state.repaired = false; toast("HeimvuTV fixed a problem by itself and started normally.", 4500); }
  }

  /* ---------- what's new & update notices ---------- */
  function showWhatsNew(from) {
    var L = Updates.local();
    state.whatsNewFrom = from;
    $("wn-title").textContent = "What's new in HeimvuTV " + L.version;
    $("wn-date").textContent = L.name || L.date || "";
    var ul = $("wn-notes"); ul.innerHTML = "";
    (L.notes || []).forEach(function (n) { ul.appendChild(el("li", "", n)); });
    var up = $("wn-update");
    if (Updates.updateAvailable()) { up.textContent = "Version " + Updates.remote().version + " is already available. Your TV installs it from its app store."; up.classList.remove("hidden"); }
    else up.classList.add("hidden");
    Store.set("lastSeenVersion", L.version);
    show("whatsnew");
    Nav.first("#wn-ok");
  }

  function closeWhatsNew() {
    if (state.whatsNewFrom === "settings") { openSettings(); Nav.first("#set-whatsnew"); }
    else openHome();
  }

  // Runs once after the app has started and the home screen is showing
  function afterStart() {
    var L = Updates.local();
    var seen = Store.get("lastSeenVersion");
    if (!seen) { Store.set("lastSeenVersion", L.version); }          // new install: nothing to announce
    else if (Updates.cmp(L.version, seen) > 0) { showWhatsNew("home"); return; }
    if (Updates.mustUpdate()) { toast("Please update HeimvuTV from your TV's app store to keep watching smoothly.", 6000); return; }
    var m = Updates.message();
    if (m) { Store.set("seenMessage", m.id); toast(m.text, 6000); return; }
    var Rm = Updates.remote();
    if (Updates.updateAvailable() && Store.get("toldUpdate") !== Rm.version) {
      Store.set("toldUpdate", Rm.version);
      toast("HeimvuTV " + Rm.version + " is available. Your TV installs it from its app store.", 5000);
      return;
    }
    if (typeof maybeAskReview === "function") maybeAskReview();
  }

  /* ---------- review: stars + three questions that guide maintenance ---------- */
  var REVIEW = [
    { key: "find", q: "How easy is it to find your channels?", options: [["easy", "Very easy"], ["ok", "OK"], ["hard", "Hard"]] },
    { key: "failures", q: "Do channels stop or fail to play?", options: [["never", "Never"], ["sometimes", "Sometimes"], ["often", "Often"]] },
    { key: "improve", q: "What should we improve first?", options: [["channels", "More channels"], ["quality", "Picture quality"], ["speed", "Speed"], ["remote", "Remote control"], ["other", "Something else"]] }
  ];

  function maybeAskReview() {
    var v = Updates.local().version;
    if (Store.get("reviewedVersion") === v) return;
    if ((Store.get("launches") || 0) < 5 || (Store.get("recent") || []).length < 3) return;
    var last = Store.get("reviewAskedAt") || 0;
    if (Date.now() - last < 30 * 86400000) return;
    Store.set("reviewAskedAt", Date.now());
    startReview("home");
  }

  function startReview(from) {
    state.review = { from: from, step: 0, stars: 0, answers: {} };
    show("review");
    renderReview();
  }

  function renderReview() {
    var r = state.review, box = $("rv-options");
    box.innerHTML = "";
    if (r.step === 0) {
      $("rv-step").textContent = "1 of 4";
      $("rv-q").textContent = "How do you like HeimvuTV?";
      for (var i = 1; i <= 5; i++) {
        (function (n) {
          var b = el("button", "focusable btn star", "★");
          b.dataset.stars = n;
          b.onfocusin = function () { lightStars(n); };
          b.onclick = function () { r.stars = n; r.step = 1; renderReview(); };
          box.appendChild(b);
        })(i);
      }
      Nav.focus(box.children[3]);
      return;
    }
    if (r.step <= REVIEW.length) {
      var q = REVIEW[r.step - 1];
      $("rv-step").textContent = (r.step + 1) + " of 4";
      $("rv-q").textContent = q.q;
      q.options.forEach(function (o) {
        var b = el("button", "focusable btn", o[1]);
        b.dataset.answer = o[0];
        b.onclick = function () { r.answers[q.key] = o[0]; r.step++; renderReview(); };
        box.appendChild(b);
      });
      Nav.focus(box.firstChild);
      return;
    }
    // done
    sendReview(r);
    Store.set("reviewedVersion", Updates.local().version);
    $("rv-step").textContent = "";
    $("rv-q").textContent = "Thank you! Your answers help us improve HeimvuTV every month.";
    var ok = el("button", "focusable btn primary", "OK");
    ok.onclick = closeReview;
    box.appendChild(ok);
    Nav.focus(ok);
  }

  function lightStars(n) {
    var stars = $("rv-options").querySelectorAll(".star");
    for (var i = 0; i < stars.length; i++) stars[i].classList.toggle("lit", i < n);
  }

  function sendReview(r) {
    var body = { version: Updates.local().version, platform: Platform.name, country: Store.get("country") || "",
                 stars: r.stars, answers: r.answers };
    Store.set("lastReview", body);
    if (!CONFIG.FEEDBACK_URL) return;
    try {
      var data = JSON.stringify(body);
      if (navigator.sendBeacon) navigator.sendBeacon(CONFIG.FEEDBACK_URL, data);
      else { var x = new XMLHttpRequest(); x.open("POST", CONFIG.FEEDBACK_URL, true); x.setRequestHeader("Content-Type", "text/plain"); x.send(data); }
    } catch (e) {}
  }

  function closeReview() {
    var from = state.review && state.review.from;
    state.review = null;
    if (from === "settings") { openSettings(); Nav.first("#set-review"); }
    else openHome();
  }

  /* ---------- video guide ---------- */
  function playGuide(from) {
    state.guide = { from: from };
    state.lastFocusHome = Nav.current();
    show("player");
    $("player-error").classList.add("hidden");
    $("pi-number").textContent = "VIDEO GUIDE";
    $("pi-name").textContent = "How to use HeimvuTV";
    $("pi-group").textContent = "OK pause · ◀ ▶ 10 seconds · BACK close";
    $("pi-logo").style.visibility = "hidden";
    $("guide-bar").classList.remove("hidden");
    showInfo();
    Player.play({ name: "Video guide", url: CONFIG.GUIDE_URL, groups: ["Guide"], backups: [], isVideo: true });
    clearInterval(state.guideTimer);
    state.guideTimer = setInterval(updateGuideBar, 500);
  }

  function fmt(t) { t = Math.max(0, Math.floor(t || 0)); return Math.floor(t / 60) + ":" + ("0" + (t % 60)).slice(-2); }
  function updateGuideBar() {
    var p = Player.position();
    $("gb-fill").style.width = p.total ? (100 * p.now / p.total) + "%" : "0";
    $("gb-time").textContent = fmt(p.now) + " / " + fmt(p.total);
  }
  function showGuideBar() {
    var bar = $("guide-bar"); bar.classList.remove("faded");
    clearTimeout(state.guideBarTimer);
    state.guideBarTimer = setTimeout(function () { bar.classList.add("faded"); }, 4000);
  }

  function closeGuide() {
    var from = state.guide && state.guide.from;
    Player.stop();
    clearInterval(state.guideTimer);
    clearTimeout(state.infoTimer);
    $("guide-bar").classList.add("hidden");
    state.guide = null;
    if (from === "settings") { openSettings(); Nav.first("#set-guide"); }
    else if (from === "onboard") { openHome(); }
    else { show("home"); Nav.focus(state.lastFocusHome || $("category-list").querySelector(".cat-item")); }
  }

  function closePlayer() {
    Player.stop();
    clearTimeout(state.infoTimer);
    show("home");
    renderCategories();
    selectCategory(state.category);
    // restore focus on the channel that was playing
    var c = state.playList[state.playingIndex];
    var idx = c ? state.visible.indexOf(c) : -1;
    var cards = $("channel-grid").querySelectorAll(".ch-card");
    Nav.focus(cards[idx >= 0 ? idx : 0] || $("category-list").querySelector(".cat-item"));
  }

  function numberKey(d) {
    state.numberBuffer = (state.numberBuffer + d).slice(-4);
    var box = $("number-entry");
    box.textContent = state.numberBuffer;
    box.classList.remove("hidden");
    clearTimeout(state.numberTimer);
    state.numberTimer = setTimeout(function () {
      box.classList.add("hidden");
      var n = parseInt(state.numberBuffer, 10);
      state.numberBuffer = "";
      var ch = state.channels.filter(function (c) { return c.number === n; })[0];
      if (!ch) { toast("No channel " + n); return; }
      state.playList = state.channels.slice();
      state.playingIndex = state.playList.indexOf(ch);
      if (state.screen !== "player") show("player");
      startCurrent();
    }, 1500);
  }

  Player.on("buffering", function (on) { $("player-spinner").classList.toggle("hidden", !on); });
  Player.on("playing", function () { $("player-spinner").classList.add("hidden"); });
  Player.on("ended", function () { if (state.guide) closeGuide(); });
  Player.on("error", function (msg) {
    if (state.guide) msg = "The video guide couldn't load. Check your internet connection.";
    $("player-spinner").classList.add("hidden");
    var e = $("player-error");
    e.textContent = msg + "  Press ▲/▼ to try another channel.";
    e.classList.remove("hidden");
    showInfo();
  });
  Player.on("recovering", function () { toast("The picture froze, restarting the channel…", 2500); });
  Player.on("trying-backup", function () { toast("Trying another link for this channel…", 2000); });
  Player.on("failed", function (info) { sendReport(info.channel, info.reason); });

  // Anonymous failure report (only when CONFIG.REPORT_URL is set): no personal data
  function sendReport(ch, reason) {
    if (state.guide || (ch && ch.isVideo)) return;
    if (!CONFIG.REPORT_URL || !ch || ch.source === "My playlist") return; // never report viewers' own playlists
    var body = JSON.stringify({
      channel: ch.id || ch.name, country: Store.get("country"), platform: Platform.name,
      reason: /region/i.test(reason) ? "blocked" : /format/i.test(reason) ? "format" : /respond|answer/i.test(reason) ? "timeout" : "connection"
    });
    try {
      if (navigator.sendBeacon) navigator.sendBeacon(CONFIG.REPORT_URL, body);
      else { var x = new XMLHttpRequest(); x.open("POST", CONFIG.REPORT_URL, true); x.setRequestHeader("Content-Type", "text/plain"); x.send(body); }
    } catch (e) {}
  }

  Player.on("suspended", function () { if (state.guide) closeGuide(); else if (state.screen === "player") closePlayer(); });

  /* ---------- settings ---------- */
  function openSettings() {
    show("settings");
    var r = state.region || {};
    $("set-country").textContent = countryName(Store.get("country")) +
      (r.strong && r.country === Store.get("country") ? " · checked with your " + r.source : "");
    $("set-playlist-item").classList.toggle("hidden", !CONFIG.OWN_PLAYLIST_ENABLED);
    var L = Updates.local(), Rm = Updates.remote();
    $("set-version").textContent = "Version " + L.version + (L.name ? " · " + L.name : "");
    $("set-update").textContent = Updates.mustUpdate() ? "Please update HeimvuTV from your TV's app store"
      : Updates.updateAvailable() ? "Version " + Rm.version + " is available. Your TV installs it from its app store."
      : "Up to date";
    $("set-url").value = Store.get("playlistUrl") || "";
    Nav.first("#set-change-country");
  }

  function bindButtons() {
    $("ob-add").onclick = function () {
      var url = $("ob-url").value.trim();
      if (!/^https?:\/\//i.test(url)) { toast("Please enter a link starting with http:// or https://"); return; }
      finishOnboarding(url);
    };
    $("ob-skip").onclick = function () { finishOnboarding(""); };
    $("set-change-country").onclick = function () { state.changingCountry = true; renderOnboarding(); };
    $("set-save-url").onclick = function () {
      var url = $("set-url").value.trim();
      if (url && !/^https?:\/\//i.test(url)) { toast("Please enter a link starting with http:// or https://"); return; }
      Store.set("playlistUrl", url);
      loadChannels().then(function () { toast(url ? "Playlist saved" : "Playlist removed"); openHome(); });
    };
    $("set-remove-url").onclick = function () {
      Store.set("playlistUrl", "");
      $("set-url").value = "";
      loadChannels().then(function () { toast("Playlist removed"); openHome(); });
    };
    $("set-reload").onclick = function () { loadChannels().then(function () { toast("Channels updated"); openHome(); }); };
    $("set-reset").onclick = function () { Store.reset(); state.category = "all"; renderOnboarding(); };
    $("set-back").onclick = openHome;
    $("set-privacy").onclick = function () { show("privacy"); Nav.first("#privacy-back"); };
    $("set-guide").onclick = function () { playGuide("settings"); };
    $("set-whatsnew").onclick = function () { showWhatsNew("settings"); };
    $("set-review").onclick = function () { startReview("settings"); };
    $("rv-later").onclick = closeReview;
    $("wn-ok").onclick = closeWhatsNew;
    $("privacy-back").onclick = function () { openSettings(); Nav.first("#set-privacy"); };
    $("blocked-exit").onclick = function () {
      if (state.region && state.region.strong) exitApp(); else renderOnboarding();
    };
  }

  /* ---------- keys ---------- */
  function exitApp() { Platform.exit(); }

  function onKey(e) {
    var f = Nav.current();
    if ((e.keyCode === 8 || e.keyCode === 37 || e.keyCode === 39) && f && f.tagName === "INPUT" && document.activeElement === f) return;
    if (handleKey(e.keyCode)) e.preventDefault();
  }

  // Returns true when the key was used. Android TV's wrapper calls this directly.
  function handleKey(k) {
    if (Platform.isBack(k)) k = Keys.BACK;
    var focused = Nav.current();
    var typing = focused && focused.tagName === "INPUT" && document.activeElement === focused;

    // Digits: direct channel number entry (not while typing in a field)
    if (!typing && !state.guide && ((k >= 48 && k <= 57) || (k >= 96 && k <= 105))) {
      if (state.screen === "player" || state.screen === "home") { numberKey(String(k >= 96 ? k - 96 : k - 48)); return true; }
    }

    if (state.screen === "player" && state.guide) {
      switch (k) {
        case Keys.ENTER: case Keys.PLAY: case Keys.PAUSE: case Keys.PLAY_PAUSE: Player.togglePause(); showInfo(); showGuideBar(); break;
        case Keys.LEFT: Player.seek(-10); showGuideBar(); break;
        case Keys.RIGHT: Player.seek(10); showGuideBar(); break;
        case Keys.UP: case Keys.DOWN: case Keys.INFO: showInfo(); showGuideBar(); break;
        case Keys.BACK: case Keys.STOP: closeGuide(); break;
        default: return true;   // number keys, CH± etc. do nothing during the guide
      }
      return true;
    }
    if (state.screen === "player") {
      switch (k) {
        case Keys.UP: case Keys.CH_UP: case Keys.PAGE_UP: zap(-1); break;
        case Keys.DOWN: case Keys.CH_DOWN: case Keys.PAGE_DOWN: zap(1); break;
        case Keys.ENTER: case Keys.INFO: case Keys.LEFT: case Keys.RIGHT: showInfo(); break;
        case Keys.RED: {
          var c = state.playList[state.playingIndex];
          if (c) { var added = Store.toggleFavorite(c.url); toast(added ? "Added to favourites" : "Removed from favourites"); $("pi-name").textContent = (added ? "★ " : "") + c.name; showInfo(); }
          break;
        }
        case Keys.PLAY: case Keys.PAUSE: case Keys.PLAY_PAUSE: Player.togglePause(); break;
        case Keys.BACK: case Keys.BACKSPACE: case Keys.ESC: case Keys.STOP: closePlayer(); break;
        default: return false;
      }
      return true;
    }

    if (typing && (k === Keys.LEFT || k === Keys.RIGHT)) return false; // let the field handle it

    switch (k) {
      case Keys.LEFT: Nav.move("left"); break;
      case Keys.RIGHT: Nav.move("right"); break;
      case Keys.UP: Nav.move("up"); break;
      case Keys.DOWN: Nav.move("down"); break;
      case Keys.ENTER:
        if (focused) {
          if (focused.tagName === "INPUT") { focused.blur(); focused.focus(); } // opens TV keyboard
          else focused.click();
        }
        break;
      case Keys.RED:
        if (state.screen === "home" && focused && focused.classList.contains("ch-card")) {
          var idx = Array.prototype.indexOf.call($("channel-grid").children, focused);
          var ch = state.visible[idx];
          if (ch) { var on = Store.toggleFavorite(ch.url); toast(on ? "Added to favourites" : "Removed from favourites"); renderCategories(); selectCategory(state.category); var cards = $("channel-grid").children; Nav.focus(cards[Math.min(idx, cards.length - 1)] || $("category-list").firstChild); }
        }
        break;
      case Keys.BACK: case Keys.BACKSPACE: case Keys.ESC:
        if (state.screen === "settings") openHome();
        else if (state.screen === "privacy") { openSettings(); Nav.first("#set-privacy"); }
        else if (state.screen === "whatsnew") closeWhatsNew();
        else if (state.screen === "review") closeReview();
        else if (state.screen === "blocked") $("blocked-exit").click();
        else if (state.screen === "onboard" && state.changingCountry) { state.changingCountry = false; openSettings(); }
        else if (state.screen === "onboard" && !$("ob-step-playlist").classList.contains("hidden")) renderOnboarding();
        else if (state.screen === "home" && focused && focused.classList.contains("ch-card")) {
          Nav.focus($("category-list").querySelector(".cat-item.selected"));
        } else exitApp();
        break;
      default: return false;
    }
    return true;
  }

  /* ---------- boot ---------- */
  window.StreamTV = window.HeimvuTV = { handleKey: handleKey, platform: Platform.name, version: function () { return Updates.local().version; } };

  function init() {
    Platform.registerKeys();
    Platform.fitScreen();
    window.addEventListener("resize", Platform.fitScreen);
    document.documentElement.setAttribute("data-platform", Platform.name);
    bindButtons();
    document.addEventListener("keydown", onKey);
    loader(true, "Checking your country…");
    var pending = 2, region = null;
    Store.set("launches", (Store.get("launches") || 0) + 1);
    // Self-repair: if the last two starts never reached a screen, clear cached data that might be broken
    var failed = Store.get("starting") ? (Store.get("failedStarts") || 0) + 1 : 0;
    if (failed >= 2) {
      Store.repair();
      failed = 0;
      state.repaired = true;
      if (window.ErrorReports) ErrorReports.send("Self-repair after failed starts", "start");
    }
    Store.set("failedStarts", failed);
    Store.set("starting", true);
    Updates.load(function () { if (--pending === 0) start(region); });
    Region.detect(function (r) { region = r; if (--pending === 0) start(region); });
  }

  function start(r) {
    {
      loader(false);
      state.region = r;
      var saved = Store.get("country");
      if (r.strong) {
        // The TV's real country decides. Outside launch countries the app stops here.
        if (!isLaunchCountry(r.country)) { showBlocked(r.country); return; }
        if (saved && saved !== r.country) {
          Store.set("country", r.country);
          toast("Your TV is in " + countryInSentence(r.country) + ", so you'll see its channels.", 4000);
        }
      } else if (saved && !isLaunchCountry(saved)) {
        Store.set("country", null);
        saved = null;
      }
      if (!Store.get("country")) renderOnboarding();
      else loadChannels().then(function () { openHome(); afterStart(); });
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
