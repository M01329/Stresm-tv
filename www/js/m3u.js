/* Minimal, tolerant M3U / M3U8 playlist parser. */
var M3U = (function () {
  var ATTR_RE = /([a-zA-Z0-9_-]+)="([^"]*)"/g;

  function parse(text, sourceName) {
    var lines = String(text || "").replace(/\r/g, "").split("\n");
    var channels = [];
    var current = null;

    for (var i = 0; i < lines.length; i++) {
      var line = lines[i].trim();
      if (!line) continue;

      if (line.indexOf("#EXTINF") === 0) {
        current = { attrs: {}, opts: {} };
        var m;
        ATTR_RE.lastIndex = 0;
        while ((m = ATTR_RE.exec(line)) !== null) current.attrs[m[1].toLowerCase()] = m[2];
        var comma = findTitleComma(line);
        current.name = comma >= 0 ? line.slice(comma + 1).trim() : "";
      } else if (line.indexOf("#EXTVLCOPT:") === 0 && current) {
        var kv = line.slice(11).split("=");
        var key = kv.shift();
        current.opts[key] = kv.join("=");
      } else if (line.indexOf("#EXTGRP:") === 0 && current) {
        current.attrs["group-title"] = current.attrs["group-title"] || line.slice(8).trim();
      } else if (line.charAt(0) !== "#") {
        if (!current) current = { attrs: {}, opts: {}, name: "" };
        var a = current.attrs;
        var name = current.name || a["tvg-name"] || line;
        var groups = (a["group-title"] || "Other").split(";").map(function (g) { return g.trim() || "Other"; });
        channels.push({
          id: a["tvg-id"] || name,
          name: cleanName(name),
          logo: a["tvg-logo"] || "",
          groups: groups,
          url: line,
          userAgent: current.opts["http-user-agent"] || a["user-agent"] || "",
          referrer: current.opts["http-referrer"] || a["referrer"] || "",
          backups: (a["streamtv-backup"] || "").split("|").map(function (u) { return u.trim(); }).filter(Boolean),
          countries: (a["streamtv-countries"] || "").toLowerCase().split(/[,; ]+/).filter(Boolean),
          source: sourceName || ""
        });
        current = null;
      }
    }
    return channels;
  }

  // The title follows the first comma that is outside a quoted attribute.
  function findTitleComma(line) {
    var inQuote = false;
    for (var i = 0; i < line.length; i++) {
      var c = line.charAt(i);
      if (c === '"') inQuote = !inQuote;
      else if (c === "," && !inQuote) return i;
    }
    return -1;
  }

  // iptv-org appends things like "(1080p)" or "[Geo-blocked]"; keep names tidy.
  function cleanName(n) {
    return n.replace(/\s*\((\d{3,4}p|\d{3,4}i)\)/gi, "")
            .replace(/\s*\[(not 24\/7|geo-blocked)\]/gi, "")
            .trim();
  }

  return { parse: parse };
})();

if (typeof module !== "undefined") module.exports = M3U;
