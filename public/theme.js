/* Theme clair/sombre -- inclus dans le <head> de chaque page, APRES le
   script Plotly (s'il y en a un) et la feuille style.css.
   - applique le theme avant le premier rendu (pas de flash)
   - memorise le choix (localStorage), sinon suit le systeme
   - injecte l'interrupteur (coin bas-droite)
   - adapte les graphiques Plotly (existants et futurs) */
(function () {
  'use strict';
  var KEY = 'theme';
  var root = document.documentElement;

  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function store(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  function systemDark() { return !!(window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches); }
  function current() { return root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'; }

  var PALETTES = {
    light: { paper: '#ffffff', text: '#333333', muted: '#555555', grid: '#e8e8e8', line: '#cfcfcf' },
    dark:  { paper: '#1b2220', text: '#e3e7e4', muted: '#a9b3ae', grid: '#2f3836', line: '#46504d' }
  };
  window.themeColors = function () { return PALETTES[current()]; };

  /* ---------- Plotly ---------- */
  var LEGACY_GREYS = ['#555555', '#555', '#a9b3ae'];

  function axisKeys(layout) {
    var keys = ['xaxis', 'yaxis'];
    Object.keys(layout || {}).forEach(function (k) { if (/^[xy]axis\d*$/.test(k) && keys.indexOf(k) < 0) keys.push(k); });
    return keys;
  }

  // Remplit le layout avec les couleurs du theme (sans ecraser un choix explicite autre que les gris d'origine)
  function themedLayout(layout) {
    var p = PALETTES[current()];
    var out = Object.assign({}, layout || {});
    out.paper_bgcolor = p.paper;
    out.plot_bgcolor = p.paper;
    out.font = Object.assign({}, out.font, { color: p.text });
    axisKeys(out).forEach(function (k) {
      out[k] = Object.assign({}, out[k], { gridcolor: p.grid, zerolinecolor: p.line, linecolor: p.line });
    });
    if (out.legend) out.legend = Object.assign({}, out.legend, { font: Object.assign({}, out.legend.font, { color: p.text }) });
    if (Array.isArray(out.annotations)) {
      out.annotations = out.annotations.map(function (a) {
        if (a && a.font && LEGACY_GREYS.indexOf(String(a.font.color).toLowerCase()) >= 0) {
          return Object.assign({}, a, { font: Object.assign({}, a.font, { color: p.muted }) });
        }
        return a;
      });
    }
    return out;
  }

  function patchPlotly() {
    var P = window.Plotly;
    if (!P || P.__themed) return;
    P.__themed = true;
    ['react', 'newPlot'].forEach(function (fn) {
      var orig = P[fn];
      if (typeof orig !== 'function') return;
      P[fn] = function (gd, data, layout, config) {
        return orig.call(P, gd, data, themedLayout(layout), config);
      };
    });
  }

  function retheme() {
    var P = window.Plotly;
    if (!P) return;
    document.querySelectorAll('.js-plotly-plot').forEach(function (gd) {
      if (!gd.layout) return;
      var t = themedLayout(gd.layout);
      var upd = { paper_bgcolor: t.paper_bgcolor, plot_bgcolor: t.plot_bgcolor, 'font.color': t.font.color };
      axisKeys(gd.layout).forEach(function (k) {
        upd[k + '.gridcolor'] = t[k].gridcolor; upd[k + '.zerolinecolor'] = t[k].zerolinecolor; upd[k + '.linecolor'] = t[k].linecolor;
      });
      if (Array.isArray(t.annotations)) t.annotations.forEach(function (a, i) {
        if (a && a.font) upd['annotations[' + i + '].font.color'] = a.font.color;
      });
      try { P.relayout(gd, upd); } catch (e) {}
    });
  }

  /* ---------- Theme ---------- */
  function apply(theme, persist) {
    root.setAttribute('data-theme', theme);
    if (persist) store(theme);
    var sw = document.getElementById('theme-switch');
    if (sw) {
      sw.setAttribute('aria-checked', theme === 'dark' ? 'true' : 'false');
      sw.title = theme === 'dark' ? 'Passer en mode clair' : 'Passer en mode sombre';
    }
    retheme();
    try { window.dispatchEvent(new CustomEvent('themechange', { detail: { theme: theme } })); } catch (e) {}
  }

  // Applique tout de suite (script charge dans le <head>)
  root.setAttribute('data-theme', stored() || (systemDark() ? 'dark' : 'light'));
  patchPlotly();

  function buildSwitch() {
    if (document.getElementById('theme-switch')) return;
    var b = document.createElement('button');
    b.id = 'theme-switch';
    b.className = 'theme-switch';
    b.type = 'button';
    b.setAttribute('role', 'switch');
    b.setAttribute('aria-label', 'Mode sombre');
    b.innerHTML =
      '<svg class="ts-icon ts-sun" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>' +
      '<svg class="ts-icon ts-moon" viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true">' +
      '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>' +
      '<span class="ts-knob" aria-hidden="true"></span>';
    b.addEventListener('click', function () { apply(current() === 'dark' ? 'light' : 'dark', true); });
    document.body.appendChild(b);
    apply(current(), false);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', buildSwitch);
  else buildSwitch();

  // Suit le systeme tant que l'utilisateur n'a pas choisi manuellement
  if (window.matchMedia) {
    var mq = matchMedia('(prefers-color-scheme: dark)');
    var onSys = function (e) { if (!stored()) apply(e.matches ? 'dark' : 'light', false); };
    if (mq.addEventListener) mq.addEventListener('change', onSys); else if (mq.addListener) mq.addListener(onSys);
  }
})();