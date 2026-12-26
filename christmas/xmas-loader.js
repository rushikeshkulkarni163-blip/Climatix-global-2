/* ═══════════════════════════════════════════════════════════════════
   Climactix Global — Seasonal Experience · loader
   Classic script, deferred. Decides whether the experience may run,
   then lazy-imports the WebGL module after the page has loaded and the
   main thread is idle, so it never delays first paint or interaction.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var cfg = window.CX_XMAS_CONFIG;
  if (!cfg || !cfg.enabled) return;

  var PREF_KEY = 'cx-xmas';          // localStorage: 'off' when the visitor disabled it
  var INTRO_KEY = 'cx-xmas-intro';   // sessionStorage: intro already played this session

  /* ── Query overrides: ?xmas=1 previews out of season, ?xmas=0 forces off,
        ?xmas=preview replays the intro on every load ── */
  var q = /[?&]xmas=(0|1|preview)\b/.exec(location.search);
  var forced = q ? q[1] : null;
  if (forced === '0') return;
  var preview = forced === 'preview';
  if (preview) forced = '1';

  /* ── Season window ── */
  function inWindow(w) {
    if (!w) return true;
    var d = new Date();
    var md = (d.getMonth() + 1) * 100 + d.getDate();
    var s = +w.start.replace('-', ''), e = +w.end.replace('-', '');
    return s <= e ? (md >= s && md <= e) : (md >= s || md <= e);
  }
  if (forced !== '1' && !inWindow(cfg.window)) return;

  /* ── Capability gate: WebGL2 + ES modules ── */
  function hasWebGL2() {
    try {
      var c = document.createElement('canvas');
      var gl = c.getContext('webgl2');
      if (!gl) return false;
      var lose = gl.getExtension('WEBGL_lose_context');
      if (lose) lose.loseContext();
      return true;
    } catch (e) { return false; }
  }
  if (!('noModule' in HTMLScriptElement.prototype) || !hasWebGL2()) return;

  /* ── Resolve folder from this script's own URL (works on any page depth) ── */
  var self = document.currentScript && document.currentScript.src;
  var baseURL = self ? self.replace(/[^/]*$/, '') : new URL(cfg.base, location.href).href;

  var css = document.createElement('link');
  css.rel = 'stylesheet';
  css.href = baseURL + 'xmas.css?v=1';
  document.head.appendChild(css);

  var reduceMQ = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  var api = null, starting = false, btn = null;

  function storedOff() {
    try { return localStorage.getItem(PREF_KEY) === 'off'; } catch (e) { return false; }
  }
  function store(v) {
    try { v ? localStorage.removeItem(PREF_KEY) : localStorage.setItem(PREF_KEY, 'off'); } catch (e) {}
  }

  function start(opts) {
    if (api || starting) return;
    starting = true;
    import(baseURL + 'src/main.js?v=3').then(function (mod) {
      starting = false;
      if (btn && btn.getAttribute('aria-pressed') !== 'true') return; // turned off while loading
      api = mod.createSeasonalExperience(Object.assign({}, cfg, opts, { baseURL: baseURL }));
    }).catch(function (err) {
      starting = false;
      if (window.console) console.warn('[cx-xmas] disabled:', err && err.message ? err.message : err);
      if (btn) btn.remove();
    });
  }

  function stop() {
    if (api) { api.dispose(); api = null; }
  }

  /* ── Discreet control (bottom-right) ── */
  function buildToggle(on) {
    btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'cx-xmas-toggle';
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.setAttribute('aria-label', 'Seasonal effects');
    btn.title = on ? 'Turn off seasonal effects' : 'Turn on seasonal effects';
    btn.innerHTML =
      '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round">' +
      '<path d="M12 2.5v19M3.8 7.25l16.4 9.5M3.8 16.75l16.4-9.5"/>' +
      '<path d="M9.6 4.1 12 6.2l2.4-2.1M9.6 19.9 12 17.8l2.4 2.1M4.6 10.3l3.1.6-1 3M19.4 13.7l-3.1-.6 1-3M4.6 13.7l3.1-.6-1-3M19.4 10.3l-3.1.6 1 3"/>' +
      '</svg><span class="cx-xmas-toggle-label">' + (on ? 'Seasonal effects on' : 'Seasonal effects off') + '</span>';
    btn.addEventListener('click', function () {
      var nowOn = btn.getAttribute('aria-pressed') !== 'true';
      btn.setAttribute('aria-pressed', nowOn ? 'true' : 'false');
      btn.title = nowOn ? 'Turn off seasonal effects' : 'Turn on seasonal effects';
      btn.querySelector('.cx-xmas-toggle-label').textContent = nowOn ? 'Seasonal effects on' : 'Seasonal effects off';
      store(nowOn);
      if (nowOn) start({ intro: false, still: !!(reduceMQ && reduceMQ.matches) });
      else stop();
    });
    if (cfg.toggleOffset) {
      if (cfg.toggleOffset.right != null) btn.style.setProperty('--cx-xmas-toggle-right', cfg.toggleOffset.right + 'px');
      if (cfg.toggleOffset.bottom != null) btn.style.setProperty('--cx-xmas-toggle-bottom', cfg.toggleOffset.bottom + 'px');
    }
    document.body.appendChild(btn);
  }

  function boot() {
    var on = !storedOff();
    if (cfg.showToggle !== false) buildToggle(on);
    if (!on) return;

    var firstOfSession = true;
    try { firstOfSession = !sessionStorage.getItem(INTRO_KEY); sessionStorage.setItem(INTRO_KEY, '1'); } catch (e) {}

    start({
      intro: cfg.intro !== false && (firstOfSession || preview),
      still: !!(reduceMQ && reduceMQ.matches)   // reduced motion → one static aurora frame, no flight or snowfall
    });
  }

  if (reduceMQ && reduceMQ.addEventListener) {
    reduceMQ.addEventListener('change', function () {
      if (!api) return;
      stop();
      if (!btn || btn.getAttribute('aria-pressed') === 'true') start({ intro: false, still: reduceMQ.matches });
    });
  }

  /* Never compete with page load: wait for `load`, then an idle slot. */
  function whenIdle(fn) {
    if ('requestIdleCallback' in window) requestIdleCallback(fn, { timeout: 1200 });
    else setTimeout(fn, 200);
  }
  if (document.readyState === 'complete') whenIdle(boot);
  else window.addEventListener('load', function () { whenIdle(boot); }, { once: true });

  /* Debug/QA handle */
  window.__cxXmas = { get api() { return api; }, start: start, stop: stop };
})();
