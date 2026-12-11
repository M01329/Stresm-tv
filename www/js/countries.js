/* Countries offered on first launch. Codes match the iptv-org public index
   (https://iptv-org.github.io/iptv/countries/<code>.m3u). */
var COUNTRIES = [
  ["nl", "Netherlands"], ["be", "Belgium"], ["de", "Germany"], ["fr", "France"],
  ["uk", "United Kingdom"], ["ie", "Ireland"], ["es", "Spain"], ["pt", "Portugal"],
  ["it", "Italy"], ["ch", "Switzerland"], ["at", "Austria"], ["lu", "Luxembourg"],
  ["dk", "Denmark"], ["se", "Sweden"], ["no", "Norway"], ["fi", "Finland"],
  ["pl", "Poland"], ["cz", "Czechia"], ["sk", "Slovakia"], ["hu", "Hungary"],
  ["ro", "Romania"], ["bg", "Bulgaria"], ["gr", "Greece"], ["hr", "Croatia"],
  ["rs", "Serbia"], ["ba", "Bosnia & Herz."], ["al", "Albania"], ["mk", "North Macedonia"],
  ["si", "Slovenia"], ["ua", "Ukraine"], ["tr", "Türkiye"], ["cy", "Cyprus"],
  ["ma", "Morocco"], ["dz", "Algeria"], ["tn", "Tunisia"], ["eg", "Egypt"],
  ["sa", "Saudi Arabia"], ["ae", "UAE"], ["qa", "Qatar"], ["iq", "Iraq"],
  ["sy", "Syria"], ["lb", "Lebanon"], ["ir", "Iran"], ["af", "Afghanistan"],
  ["pk", "Pakistan"], ["in", "India"], ["bd", "Bangladesh"], ["id", "Indonesia"],
  ["my", "Malaysia"], ["ph", "Philippines"], ["vn", "Vietnam"], ["th", "Thailand"],
  ["cn", "China"], ["jp", "Japan"], ["kr", "South Korea"], ["au", "Australia"],
  ["nz", "New Zealand"], ["us", "United States"], ["ca", "Canada"], ["mx", "Mexico"],
  ["br", "Brazil"], ["ar", "Argentina"], ["co", "Colombia"], ["cl", "Chile"],
  ["pe", "Peru"], ["ve", "Venezuela"], ["sr", "Suriname"], ["cw", "Curaçao"],
  ["ng", "Nigeria"], ["gh", "Ghana"], ["ke", "Kenya"], ["za", "South Africa"],
  ["et", "Ethiopia"], ["so", "Somalia"], ["er", "Eritrea"], ["cv", "Cape Verde"]
];

function countryName(code) {
  for (var i = 0; i < COUNTRIES.length; i++) if (COUNTRIES[i][0] === code) return COUNTRIES[i][1];
  return code ? code.toUpperCase() : "";
}

/* LEGAL CHANNELS ONLY
   The app shows only channels from YOUR approved list for each country.
   - Bundled lists live in channels/<code>.m3u inside the app.
   - If REMOTE_LIST_BASE is set, the app fetches <base>/<code>.m3u from your
     server first, so you can add or remove channels without updating the app,
     and falls back to the bundled list if your server can't be reached.
   Put a channel on a country's list only after you've confirmed it is
   licensed / officially free to watch in that country. */
var CONFIG = {
  REMOTE_LIST_BASE: "https://m01329.github.io/Stresm-tv/channels",   // your GitHub Pages site (change if you use your own domain)

  /* LEGAL IN THE VIEWER'S OWN COUNTRY
     LAUNCH_COUNTRIES: the only countries where StreamTV works. Add a country
     only after you've confirmed the app and its channels are legal there.
     Publish the app in the TV stores for these same countries only. */
  LAUNCH_COUNTRIES: ["nl"],

  /* GEO_URL: your own server endpoint that returns the viewer's country from
     their internet connection, as JSON: {"country":"NL"}. This is the most
     reliable check. Without it the app uses the TV's region setting. */
  GEO_URL: "",            // e.g. "https://your-domain.com/streamtv/geo"

  /* REPORT_URL: when a channel fails for a viewer (main link and backups), the app
     sends an anonymous report here: channel, country, TV type and the kind of error.
     No personal data. The checker bot reads these (see server/worker.js). */
  REPORT_URL: "",         // e.g. "https://your-domain.com/streamtv/report"

  /* UPDATES_URL: where the app checks for the newest version and monthly patches
     (version.json and patch.json, published on your website by the monthly release). */
  UPDATES_URL: "https://m01329.github.io/Stresm-tv/updates/",

  /* FEEDBACK_URL: where in-app reviews are sent (server/worker.js › /feedback).
     Empty = the review screen still works but answers are only kept on the TV. */
  FEEDBACK_URL: "",

  // Seconds to wait for a channel before showing a message (can be patched monthly)
  PLAY_TIMEOUT_SECONDS: 20,

  // Seconds a picture may freeze before the app restarts the stream by itself (can be patched)
  STALL_SECONDS: 15,

  /* ERROR_URL: anonymous error notes when the app itself hits a problem
     (server/worker.js › /error). Empty = errors are only kept on the TV. */
  ERROR_URL: "",

  // The video guide (menu › Video guide, and Settings), streamed from your website
  GUIDE_URL: "https://m01329.github.io/Stresm-tv/guide/StreamTV-guide.mp4",

  // Allow viewers to add a playlist from their own legal TV provider
  OWN_PLAYLIST_ENABLED: true,

  // Channel groups that are never shown (adult content)
  BLOCKED_GROUPS: ["xxx", "adult", "adults", "18+", "erotic"]
};

function isLaunchCountry(code) { return CONFIG.LAUNCH_COUNTRIES.indexOf(code) >= 0; }

function countryPlaylistUrls(code) {
  var urls = [];
  if (CONFIG.REMOTE_LIST_BASE) urls.push(CONFIG.REMOTE_LIST_BASE.replace(/\/$/, "") + "/" + code + ".m3u");
  urls.push("channels/" + code + ".m3u");
  return urls;
}

// "the Netherlands", "the United Kingdom" … for use in sentences
function countryInSentence(code) {
  var n = countryName(code);
  return /^(Netherlands|United Kingdom|United States|UAE|Philippines)$/.test(n) ? "the " + n : n;
}
