/* ════════════════════════════════════════════════════════════════════
   CLIMACTIX TERMINAL — MODULE 03 · IMPACT SCORE FOR REAL COMPANIES
   For a real-named company, Module 03 shows the impact-driven Climactix
   Score (cis-2.1) built from the company's own published report:
     1 · exact verified GHG values (page + table row)
     2 · product impact — what the products emit in use (Scope 3 cat. 11)
     3 · rating review — every dimension, indicator, weight and the arithmetic
     4 · what would move the rating
   Disclosure quality is shown for context only and carries no weight.
   Synthetic demo entities keep the illustrative model in -modules.js.
   Data: terminal-intel-data.json (python -m sri.intel.build).
   ════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var X = window.CXT, M = window.CXOS, C = window.CXChart, esc = X.esc;
  /* demo profile id → company record in the intelligence dataset */
  var REAL = { 'tata-motors': 'tata-motors', reliance: 'reliance-industries', lnt: 'larsen-toubro', mnm: 'mahindra', infosys: 'infosys' };
  var TYPE = { performance: ['ok', 'Measured impact'], exposure: ['acc', 'Exposure'], capacity: ['acc', 'Financial capacity'], preparedness: ['warn', 'Disclosed preparedness'], disclosure: ['', 'Disclosure'] };

  function num(v, dp) {
    if (v == null || isNaN(v)) return '—';
    var a = Math.abs(v);
    if (a >= 100) return Math.round(v).toLocaleString('en-US');
    if (a >= 1) return v.toFixed(dp == null ? 1 : dp);
    return a === 0 ? '0' : v.toPrecision(3);
  }
  function signed(v, unit) { return v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + (unit || ''); }
  function V() { return window.CXOSV; }
  function rowTip(text) { return text ? ' <button type="button" class="cx-info" data-tip="' + esc('Row on the cited page: “' + text + '”') + '" aria-label="Source row">i</button>' : ''; }
  function typeChip(t) { var x = TYPE[t] || ['', t]; return '<span class="chip dot ' + x[0] + '">' + esc(x[1]) + '</span>'; }

  function handles(demo) { return demo && !demo.synthetic && !!REAL[demo.id]; }

  function render(ctx, demo) {
    var head = X.pageHead('Module 03 · Climactix Intelligence Score', 'Impact score — ' + demo.name,
      'Scored on measured impact taken from the company’s own published report: verified emissions, what its products emit in use, efficiency, achieved change and exposure. How much the company discloses carries no weight.',
      '<div class="toolbar"><label>Company<select class="select" id="s-co">' + X.companyOptions(demo.id) + '</select></label></div>');
    if (!M.ready()) {
      var f = M.failed();
      ctx.root.innerHTML = head + '<section class="panel"><div class="empty">' + (f ? 'The intelligence dataset could not be loaded (' + esc(f.message) + ').' : 'Loading the Climactix intelligence dataset…') + '</div></section>';
      M.load().then(function () { if (location.hash.indexOf('#/score') === 0) ctx.rerender(); }, function () {});
      bindSelect(ctx);
      return;
    }
    var c = M.company(REAL[demo.id]);
    if (!c) {
      ctx.root.innerHTML = head + '<section class="panel"><div class="empty">' + esc(demo.name) + '’s latest report is pending retrieval, so no impact score can be computed yet. No value is shown and none is assumed. <button class="linkbtn" data-go="ri/company?c=' + REAL[demo.id] + '">See status in Module 11</button></div></section>';
      bindSelect(ctx);
      return;
    }
    ctx.root.innerHTML = head + body(c);
    bindSelect(ctx);
  }

  function bindSelect(ctx) {
    var s = ctx.root.querySelector('#s-co');
    if (s) s.addEventListener('change', function () { X.go('score/' + this.value); });
  }

  /* ── page body ─────────────────────────────────────────────────── */
  function body(c) {
    var s = c.cis, I = c.impact, v = V(), g = c.ghg || {}, mt = I.metrics || {}, k = I.calc || {};
    var s12 = c.vector && c.vector.inputs ? c.vector.inputs.s12 : null;
    var s2Field = g.scope2_market ? 'scope2_market' : g.scope2 ? 'scope2' : g.scope2_location ? 'scope2_location' : null;

    /* hero */
    var hero = '<section class="panel hero-score">' + (s.rated ? X.gauge(s.score, { size: 200, band: { grade: s.grade, label: 'Climactix Score grade' } }) : '<div class="kpi-v md">NR</div>') +
      '<div><h2>' + esc(c.name) + ' · ' + (s.rated ? esc(s.grade) + ' · ' + s.score + ' / 100' : 'Not rated') + '</h2>' +
      '<p class="lead">' + (s.rated
        ? 'Impact-driven Climactix Score (' + esc(s.version) + '), ' + esc(s.sector.label) + ' sector weights. Rated dimensions carry ' + s.rated_weight_pct + '% of the weight.'
        : esc(s.not_rated_reason || '')) + '</p>' +
      '<div class="facts">' + v.conf(c) + '<span class="chip">' + esc(c.report.type) + ' · ' + esc(c.report.fy) + '</span>' +
      '<span class="chip" data-tip="Report quality (Module 11). Shown for context only: it has zero weight in the impact score.">Disclosure quality ' + c.sri.overall + ' · zero weight</span>' +
      (c.report.url ? '<a class="btn sm" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">Official report</a>' : '') +
      '<button class="btn sm" data-go="impactintel?c=' + c.id + '">Full impact report (Module 22)</button></div></div></section>';

    /* 1 · exact GHG values */
    var rows = [];
    function ghgRow(key, label) {
      var x = g[key]; if (!x) return;
      rows.push('<tr><td><span class="co" style="font-weight:500">' + esc(label) + '<small>' + esc(x.note || '') + '</small></span></td><td class="r num"><b>' + num(x.value) + '</b> <small class="muted">tCO2e</small></td><td class="r">FY' + x.fy + '</td><td>' + v.plink(c, x.page) + '</td><td>' + v.kind('verified') + '</td></tr>');
    }
    ghgRow('scope1', 'Scope 1 — direct emissions');
    if (s2Field) ghgRow(s2Field, s2Field === 'scope2_market' ? 'Scope 2 — purchased energy (market-based)' : s2Field === 'scope2_location' ? 'Scope 2 — purchased energy (location-based)' : 'Scope 2 — purchased energy (method not stated)');
    if (s12) rows.push('<tr><td><span class="co" style="font-weight:500">Scope 1+2 — own operations<small>Sum of the verified rows above</small></span></td><td class="r num"><b>' + num(s12) + '</b> <small class="muted">tCO2e</small></td><td class="r">FY' + (g.scope1 || g.scope12 || {}).fy + '</td><td></td><td>' + v.kind('calculated') + '</td></tr>');
    ghgRow('scope3', 'Scope 3 — value chain, total');
    [['scope3_cat11', 'of which category 11 — use of sold products'], ['scope3_cat1', 'of which category 1 — purchased goods and services']].forEach(function (p) {
      var x = mt[p[0]]; if (!x) return;
      rows.push('<tr><td><span class="co" style="font-weight:500;padding-left:16px">' + esc(p[1]) + '<small>' + esc(x.note || '') + '</small></span></td><td class="r num"><b>' + num(x.value) + '</b> <small class="muted">tCO2e</small></td><td class="r">FY' + x.year + '</td><td>' + v.plink(c, x.page) + rowTip(x.row) + '</td><td>' + v.kind('verified') + '</td></tr>');
    });
    var ghgPanel = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h2>1 · Verified emissions — exact values</h2><div class="sub">Each value appears verbatim on the cited table row of ' + esc(c.name) + '’s ' + esc(c.report.fy) + ' report. Figures not verified are not shown and never estimated.</div></div>' +
      '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Emissions</th><th class="r">Value</th><th class="r">Year</th><th>Source</th><th>Status</th></tr></thead><tbody>' +
      (rows.length ? rows.join('') : '<tr><td colspan="5" class="empty">No GHG figure could be verified from this report.</td></tr>') + '</tbody></table></div>' +
      (k.ghg_int_rev ? '<div class="panel-b"><div class="formula">Scope 1+2 intensity = ' + num(s12) + ' tCO2e ÷ US$' + num(c.fin.revenue.usd / 1e6) + 'm revenue (' + esc(c.fin.revenue.basis || '') + ') = ' + num(k.ghg_int_rev.value) + ' tCO2e per US$m' +
        (k.ghg_trend ? ' · trend ' + signed(k.ghg_trend.value, '% a year') + ' (FY' + k.ghg_trend.detail.from + '–FY' + k.ghg_trend.detail.to + ')' : '') + '</div></div>' : '') + '</section>';

    /* 2 · product impact */
    var prod;
    if (mt.scope3_cat11) {
      var s3 = g.scope3 ? g.scope3.value : null, u = mt.scope3_cat11.value, p1 = mt.scope3_cat1 ? mt.scope3_cat1.value : 0;
      var parts = [['Use of sold products (cat. 11)', u, 'crit'], ['Purchased goods and services (cat. 1)', p1, 'warn']];
      if (s3) parts.push(['Other Scope 3 categories', s3 - u - p1, 'mut']);
      if (s12) parts.push(['Own operations (Scope 1+2)', s12, 'acc']);
      var tot = parts.reduce(function (a, b) { return a + (b[1] || 0); }, 0);
      var bars = C.hbars(parts.filter(function (x) { return x[1] > 0; }).map(function (x) {
        return { label: x[0], v: Math.round(1000 * x[1] / tot) / 10, tone: x[2], tip: x[0] + ': ' + num(x[1]) + ' tCO2e' };
      }), { unit: '%', max: 100 });
      prod = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h2>2 · Product impact — what the products emit in use</h2><div class="sub">For ' + (/^[aeiou]/i.test(s.sector.label) ? 'an ' : 'a ') + esc(s.sector.label.toLowerCase()) + ' company the material impact is the fuel burned by the vehicles and machines it sells, not its factories. Calculated on the verified figures above.</div></div>' +
        '<div class="grid" style="padding:16px;margin:0">' +
          v.kpi('c3', 'Use-phase emissions', num(u / 1e6, 1) + '<small> MtCO2e</small>', 'Lifetime emissions of products sold in FY' + mt.scope3_cat11.year, v.kind('verified')) +
          (k.use_phase_vs_ops ? v.kpi('c3', 'Products vs own operations', num(k.use_phase_vs_ops.value, 0) + '<small>×</small>', 'Use-phase emissions ÷ verified Scope 1+2', v.kind('calculated')) : '') +
          (k.use_phase_per_unit ? v.kpi('c3', 'Per product sold', num(k.use_phase_per_unit.value) + '<small> tCO2e</small>', 'Lifetime, per unit (' + num(mt.units_sold.value) + ' vehicles and tractors; mixed product types)', v.kind('calculated')) : '') +
          (k.use_phase_trend ? v.kpi('c3', 'Change in use-phase emissions', signed(k.use_phase_trend.value, '%'), 'FY' + k.use_phase_trend.detail.from + ' → FY' + k.use_phase_trend.detail.to + (k.use_phase_share ? ' · ' + num(k.use_phase_share.value, 0) + '% of Scope 3' : ''), v.kind('calculated')) : '') +
        '</div><div class="panel-b" style="padding-top:0"><div class="kpi-l"><span>Where the verified footprint sits (share of Scope 1+2+3)</span></div>' + bars +
        (k.s3_int_rev ? '<div class="formula">Scored as value-chain performance: Scope 3 ' + num(s3) + ' tCO2e ÷ US$' + num(c.fin.revenue.usd / 1e6) + 'm = ' + num(k.s3_int_rev.value) + ' tCO2e per US$m → log scale (20 = 100, 20,000 = 0) → ' + ind(c, 'value_chain', 's3_abs').value + ' / 100</div>' : '') +
        '<p class="note" style="margin-top:8px">Not computed: fleet CO2 compliance cost and the combustion/electric split of sales — no sales-weighted fleet emissions or powertrain mix verified in this report.</p></div></section>';
    } else {
      prod = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h2>2 · Product impact</h2></div><div class="panel-b"><p>' +
        (g.scope3 ? 'Scope 3 is verified at ' + num(g.scope3.value) + ' tCO2e, but no product use-phase category could be isolated and verified from this report.' : 'No product use-phase or Scope 3 figure could be verified from this report, so the impact of the products sold is not measured. It is not assumed to be zero.') +
        '</p></div></section>';
    }

    /* 3 · rating review */
    var dimRows = s.dimensions.map(function (d) {
      return '<details class="acc-row"' + (d.key === 'value_chain' || d.key === 'env' ? ' open' : '') + '><summary class="acc-h"><span class="car" aria-hidden="true">▸</span><span class="nm">' + esc(d.name) + '<small>' + (d.rated ? 'Rated · coverage ' + d.coverage + '%' : 'Not rated — ' + esc(String(d.status).replace(/_/g, ' '))) + '</small></span>' +
        '<span class="wt note">Weight ' + Math.round(d.weight * 100) + '%</span>' + X.meter(d.rated ? Math.round(d.score) : null) + '<span class="cv note">' + (d.rated ? '' : 'NR') + '</span></summary>' +
        '<div class="acc-b"><div class="tblw"><table class="tbl"><thead><tr><th>Indicator</th><th>Type</th><th class="r">Weight</th><th class="r">Score</th><th>Basis</th></tr></thead><tbody>' +
        d.indicators.map(function (x) {
          var w = x.weight === 0 ? '<span class="muted">0 · context</span>' : num(x.weight, 2) + (x.nominal_weight != null && x.nominal_weight !== x.weight ? '<br><span class="note" data-tip="Capped: disclosed preparedness may carry at most 35% of the dimension, measured against the rated performance weight.">capped from ' + num(x.nominal_weight, 2) + '</span>' : '');
          return '<tr><td>' + esc(x.label) + '</td><td>' + typeChip(x.type) + '</td><td class="r">' + w + '</td><td class="r num">' + (x.value == null ? '<span class="muted">' + (x.na ? 'n/a' : '—') + '</span>' : '<b>' + Math.round(x.value) + '</b>') + '</td><td class="note">' + esc(x.basis) + '</td></tr>';
        }).join('') + '</tbody></table></div>' + dimMath(d) + '</div></details>';
    }).join('');
    var rd = s.dimensions.filter(function (d) { return d.rated; });
    var tw = rd.reduce(function (a, d) { return a + d.weight; }, 0);
    var formula = rd.length ? '( ' + rd.map(function (d) { return Math.round(d.score) + ' × ' + Math.round(d.weight * 100); }).join(' + ') + ' ) ÷ ' + Math.round(tw * 100) + ' = ' + (rd.reduce(function (a, d) { return a + d.score * d.weight; }, 0) / tw).toFixed(1) +
      (s.rated ? ' → ' + s.score + ' · ' + s.grade : ' → not published') : 'No dimension can be rated.';
    var review = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h2>3 · Rating review</h2><div class="sub">Open a dimension to see each indicator, its type, its weight and its basis. Measured impact carries the weight; disclosed preparedness is capped at 35% of a dimension; disclosure alone carries none.</div></div>' +
      '<div class="panel-b flush">' + dimRows + '</div><div class="panel-b"><div class="kpi-l"><span>Overall — weighted mean of the rated dimensions</span></div><div class="formula">' + formula + '</div>' +
      (s.rated ? '' : '<p class="note" style="margin-top:8px">' + esc(s.not_rated_reason || '') + '</p>') + '</div></section>';

    /* 4 · what moves the rating */
    var pos = (s.positives || []).map(function (x) { return '<li><b>' + Math.round(x.value) + '</b> ' + esc(x.label) + ' ' + typeChip(x.type) + '</li>'; }).join('');
    var neg = (s.risks || []).map(function (x) { return '<li><b>' + Math.round(x.value) + '</b> ' + esc(x.label) + ' ' + typeChip(x.type) + '</li>'; }).join('');
    var miss = (s.missing || []).filter(function (x) { return !/zero weight/.test(x.indicator); }).map(function (x) { return '<tr><td>' + esc(x.indicator) + '</td><td class="note">' + esc(x.dimension) + '</td><td class="note">' + esc(x.basis) + (x.benchmark_limitation ? ' <span class="chip">Benchmark limitation</span>' : '') + '</td></tr>'; }).join('');
    var acts = (I.actions || []).map(function (a) { return '<li><b>' + esc(a.action) + '.</b> <span class="note">' + esc(a.why) + '</span></li>'; }).join('');
    var moves = '<div class="grid">' +
      '<section class="panel c6"><div class="panel-h"><h2>4 · What holds the rating up, and what pulls it down</h2></div><div class="panel-b"><div class="kpi-l"><span>Strongest contributors</span></div><ul class="os-list">' + (pos || '<li class="muted">None at 65 or above.</li>') + '</ul>' +
        '<div class="kpi-l" style="margin-top:12px"><span>Weakest contributors</span></div><ul class="os-list">' + (neg || '<li class="muted">None below 45.</li>') + '</ul>' +
        (acts ? '<div class="kpi-l" style="margin-top:12px"><span>Priority actions</span></div><ol class="os-list">' + acts + '</ol>' : '') + '</div></section>' +
      '<section class="panel c6"><div class="panel-h"><h2>Not scored</h2><div class="sub">Missing data is never scored as zero; it lowers confidence.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' + (miss || '<tr><td class="muted">Every indicator has data.</td></tr>') + '</tbody></table></div></section></div>' +
      '<p class="note" style="margin-top:16px">' + esc(s.label || '') + ' Synthetic walkthrough entities keep the illustrative disclosure-based demonstration score.</p>';

    return hero + ghgPanel + prod + review + moves;
  }

  function ind(c, dim, key) {
    var d = c.cis.dimensions.filter(function (x) { return x.key === dim; })[0] || { indicators: [] };
    return d.indicators.filter(function (x) { return x.key === key; })[0] || {};
  }
  function dimMath(d) {
    var a = d.indicators.filter(function (x) { return x.value != null && x.weight > 0; });
    if (!a.length) return '<div class="formula">No indicator with data — dimension not rated; its weight is not counted as zero.</div>';
    var w = a.reduce(function (s, x) { return s + x.weight; }, 0);
    return '<div class="formula">( ' + a.map(function (x) { return Math.round(x.value) + ' × ' + num(x.weight, 2); }).join(' + ') + ' ) ÷ ' + num(w, 2) + ' = ' + (a.reduce(function (s, x) { return s + x.value * x.weight; }, 0) / w).toFixed(1) + '</div>';
  }

  window.CXScoreReal = { handles: handles, render: render, REAL: REAL };
})();
