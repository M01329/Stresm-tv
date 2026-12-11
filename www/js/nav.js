/* Remote-control key mapping + spatial (arrow-key) navigation. */
var Keys = {
  LEFT: 37, UP: 38, RIGHT: 39, DOWN: 40, ENTER: 13,
  BACK: 10009, BACKSPACE: 8, ESC: 27,
  CH_UP: 427, CH_DOWN: 428, PAGE_UP: 33, PAGE_DOWN: 34,
  RED: 403, GREEN: 404, YELLOW: 405, BLUE: 406,
  PLAY: 415, PAUSE: 19, PLAY_PAUSE: 10252, STOP: 413, INFO: 457, EXIT: 10182,
  LG_BACK: 461
};

var Nav = (function () {
  var root = document;
  var current = null;

  function setRoot(el) { root = el || document; }

  function candidates() {
    var list = root.querySelectorAll(".focusable");
    var out = [];
    for (var i = 0; i < list.length; i++) {
      var el = list[i];
      if (el.offsetParent === null) continue; // hidden
      out.push(el);
    }
    return out;
  }

  function focus(el, opts) {
    if (!el) return;
    if (current) current.classList.remove("focused");
    current = el;
    el.classList.add("focused");
    if (el.tagName === "INPUT") el.focus(); else if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    if (!(opts && opts.noScroll)) scrollIntoView(el);
    if (typeof el.onfocusin === "function") el.onfocusin();
  }

  function scrollIntoView(el) {
    var p = el.parentElement;
    while (p && p !== document.body) {
      var s = getComputedStyle(p);
      if ((s.overflowY === "auto" || s.overflowY === "scroll") && p.scrollHeight > p.clientHeight) {
        var er = el.getBoundingClientRect(), pr = p.getBoundingClientRect(), pad = 40;
        if (er.top < pr.top + pad) p.scrollTop -= (pr.top + pad - er.top);
        else if (er.bottom > pr.bottom - pad) p.scrollTop += (er.bottom - pr.bottom + pad);
        return;
      }
      p = p.parentElement;
    }
  }

  // Pick the nearest element in the pressed direction (geometry based).
  function move(dir) {
    var els = candidates();
    if (!current || els.indexOf(current) < 0) { focus(els[0]); return true; }
    var a = current.getBoundingClientRect();
    var ax = a.left + a.width / 2, ay = a.top + a.height / 2;
    var best = null, bestScore = Infinity;
    els.forEach(function (el) {
      if (el === current) return;
      var b = el.getBoundingClientRect();
      var bx = b.left + b.width / 2, by = b.top + b.height / 2;
      var main, cross, centre;
      // main = gap between edges in the pressed direction
      // cross = sideways gap (0 when the two items overlap, e.g. a wide field below a button)
      if (dir === "left") { if (b.right > a.left + 4) return; main = a.left - b.right; cross = Math.max(0, b.top - a.bottom, a.top - b.bottom); centre = Math.abs(b.top - a.top); }
      if (dir === "right") { if (b.left < a.right - 4) return; main = b.left - a.right; cross = Math.max(0, b.top - a.bottom, a.top - b.bottom); centre = Math.abs(b.top - a.top); }
      if (dir === "up") { if (b.bottom > a.top + 4) return; main = a.top - b.bottom; cross = Math.max(0, b.left - a.right, a.left - b.right); centre = Math.abs(b.left - a.left); }
      if (dir === "down") { if (b.top < a.bottom - 4) return; main = b.top - a.bottom; cross = Math.max(0, b.left - a.right, a.left - b.right); centre = Math.abs(b.left - a.left); }
      var score = Math.max(0, main) + cross * 3 + centre * 0.05;
      if (score < bestScore) { bestScore = score; best = el; }
    });
    if (best) { focus(best); return true; }
    return false;
  }

  // Pointer remotes (LG Magic Remote, air mice): hovering moves the focus
  document.addEventListener("mouseover", function (e) {
    var t = e.target;
    while (t && t !== document && !(t.classList && t.classList.contains("focusable"))) t = t.parentNode;
    if (t && t !== document && t !== current && root.contains(t)) focus(t, { noScroll: true });
  });

  return {
    setRoot: setRoot,
    focus: focus,
    move: move,
    current: function () { return current; },
    first: function (sel) {
      var el = root.querySelector(sel || ".focusable");
      if (el) focus(el);
    }
  };
})();
