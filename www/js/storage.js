/* Settings, favourites and history, kept in localStorage on the TV. */
var Store = (function () {
  var KEY = "streamtv.v1";
  var data = load();

  function load() {
    try {
      var raw = localStorage.getItem(KEY);
      if (raw) return JSON.parse(raw);
    } catch (e) {}
    return { country: null, playlistUrl: "", favorites: [], recent: [], lastChannel: null, cache: {} };
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(data)); }
    catch (e) { // storage full: drop caches and retry
      data.cache = {};
      try { localStorage.setItem(KEY, JSON.stringify(data)); } catch (e2) {}
    }
  }

  return {
    get: function (k) { return data[k]; },
    set: function (k, v) { data[k] = v; save(); },
    isFavorite: function (url) { return data.favorites.indexOf(url) >= 0; },
    toggleFavorite: function (url) {
      var i = data.favorites.indexOf(url);
      if (i >= 0) data.favorites.splice(i, 1); else data.favorites.unshift(url);
      save();
      return i < 0;
    },
    addRecent: function (url) {
      data.recent = [url].concat(data.recent.filter(function (u) { return u !== url; })).slice(0, 24);
      data.lastChannel = url;
      save();
    },
    cachePlaylist: function (url, text) {
      data.cache = data.cache || {};
      data.cache[url] = { t: Date.now(), text: text };
      save();
    },
    cachedPlaylist: function (url) { return data.cache && data.cache[url] ? data.cache[url].text : null; },
    // Self-repair: drop cached patches and playlists but keep what the viewer chose
    repair: function () {
      var keep = ["country", "playlistUrl", "favorites", "recent", "lastSeenVersion", "reviewedVersion", "launches"];
      var fresh = { cache: {} };
      for (var i = 0; i < keep.length; i++) if (data[keep[i]] !== undefined) fresh[keep[i]] = data[keep[i]];
      fresh.favorites = fresh.favorites || []; fresh.recent = fresh.recent || [];
      data = fresh;
      save();
    },
    reset: function () {
      try { localStorage.removeItem(KEY); } catch (e) {}
      data = load();
    }
  };
})();
