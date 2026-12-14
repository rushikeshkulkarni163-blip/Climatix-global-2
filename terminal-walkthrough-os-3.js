/* ════════════════════════════════════════════════════════════════════
   CLIMACTIX TERMINAL — MODULE 22 · COMPANY IMPACT INTELLIGENCE
   What a company reported → what it means → what impact it creates →
   how that impact compares with industry peers.

   Three views, addressed as #/impactintel?c=<company>&t=<view>:
     report     the 10-part Company Impact Intelligence Report
     benchmark  sector benchmarks on comparable denominators
     sectors    the 20 sector impact models and the scoring rules

   Data: company.impact and meta.impact in terminal-intel-data.json
   (python -m sri.intel.build; sri/intel/impact.py + benchmark.py).
   Every value carries its kind — reported, calculated, sensitivity,
   modelled or external — and nothing estimated is shown as realised.
   ════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var X = window.CXT, C = window.CXChart, M = window.CXOS, V = window.CXOSV, esc = X.esc;
  var plink = V.plink, on = V.on, shell = V.shell;
  var ID = 'impactintel';

  /* kinds used by the impact layer; 'sensitivity' is new to this module */
  function kind(k, label) {
    if (k === 'sensitivity') return '<span class="chip dot os-k mod" data-tip="A unit sensitivity: the cost of each US$1 or US$10 change in a price applied to a reported quantity. Not a forecast and not a realised cost.">' + esc(label || 'Sensitivity') + '</span>';
    return V.kind(k, label);
  }
  function num(v, dp) {
    if (v == null || isNaN(v)) return '—';
    var a = Math.abs(v);
    if (a >= 1e9) return (v / 1e9).toFixed(2) + ' bn';
    if (a >= 1e6) return (v / 1e6).toFixed(2) + ' m';
    if (a >= 100) return Math.round(v).toLocaleString('en-US');
    if (a >= 1) return v.toFixed(dp == null ? 2 : dp);
    return a === 0 ? '0' : v.toPrecision(3);
  }
  function signed(v, unit) { return v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + (unit || ''); }
  var POS = { better: ['ok', 'Better than peer median'], 'in line': ['acc', 'In line with peer median'], worse: ['crit', 'Worse than peer median'] };
  function posChip(p) { var x = POS[p]; return x ? '<span class="chip dot ' + x[0] + '">' + esc(x[1]) + '</span>' : '<span class="chip dot">No peer position</span>'; }
  var ADQ = { full: ['ok', 'Full sample', 'Five or more comparable companies: percentile and ranking shown.'],
              provisional: ['warn', 'Provisional', 'Three or four comparable companies: positions are shown and labelled provisional.'],
              pairwise: ['', 'Pairwise only', 'Two comparable companies: a direct comparison only, no percentile.'],
              none: ['', 'No peer sample', 'No other company in the repository has a comparable verified value on the same unit.'] };
  function adqChip(a, n) { var x = ADQ[a] || ADQ.none; return '<span class="chip dot ' + x[0] + '" data-tip="' + esc(x[2]) + '">' + esc(x[1]) + (n != null ? ' · n = ' + n : '') + '</span>'; }
  var CAT = { 'Industry Leader': 'ok', 'Above Industry Average': 'ok', 'Industry Average': 'acc', 'Below Industry Average': 'warn', 'High Impact / High Exposure': 'crit' };
  function catChip(cat) {
    if (!cat || !cat.category) return '<span class="chip dot" data-tip="' + esc(cat ? cat.basis : '') + '">No category</span>';
    return '<span class="chip dot ' + (CAT[cat.category] || '') + '" data-tip="' + esc(cat.basis) + '">' + esc(cat.category) + (cat.provisional ? ' · provisional' : '') + '</span>';
  }
  function dimOf(c, key) { for (var i = 0; i < c.cis.dimensions.length; i++) if (c.cis.dimensions[i].key === key) return c.cis.dimensions[i]; return null; }
  function model(d, c) { return c.impact.sector ? d.meta.impact.sectors[c.impact.sector.key] : null; }

  /* label for a reviewed metric: sector KPI names come from the sector model */
  var BASE_LABEL = { energy: 'Energy consumption', energy_renewable: 'Renewable energy consumed', renewable_pct: 'Renewable share of energy (reported)', water_withdrawal: 'Water withdrawal',
    water_consumption: 'Water consumption', waste: 'Waste generated', waste_recycled: 'Waste recycled or recovered', financed_emissions: 'Financed emissions', kpi_tsr: 'Total shareholder return', kpi_pue: 'Data-centre power usage effectiveness' };
  function metricLabel(c, key, m) {
    var s = c.impact.sector || {};
    if ((key === 'production' || key === 'generation') && s.activity) return s.activity.label;
    if (s.kpi && s.kpi.metric === key) return s.kpi.label;
    if (s.efficiency_kpi && s.efficiency_kpi.metric === key) return s.efficiency_kpi.label;
    return BASE_LABEL[key] || m.label;
  }

  /* small line chart for a year → value series (reported values only) */
  function spark(series, unit, label) {
    var ys = Object.keys(series).map(Number).sort(), W = 360, H = 120, L = 8, R = 8, T = 14, B = 22;
    if (ys.length < 2) return '';
    var vals = ys.map(function (y) { return series[y]; }), mx = Math.max.apply(null, vals), mn = Math.min.apply(null, vals), pad = (mx - mn) * 0.15 || mx * 0.1 || 1;
    var lo = Math.max(0, mn - pad), hi = mx + pad;
    var px = function (i) { return L + (W - L - R) * i / (ys.length - 1); }, py = function (v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); };
    var svg = '<svg class="chart ii-spark" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(label) + '">';
    svg += '<path class="ln s0" pathLength="1" d="' + ys.map(function (y, i) { return (i ? 'L' : 'M') + px(i).toFixed(1) + ' ' + py(series[y]).toFixed(1); }).join('') + '"/>';
    ys.forEach(function (y, i) {
      svg += '<circle class="pt s0" style="--k:' + i + '" cx="' + px(i).toFixed(1) + '" cy="' + py(series[y]).toFixed(1) + '" r="4" data-tip="FY' + y + ' · ' + esc(num(series[y]) + ' ' + unit) + ' (reported)"/>' +
        '<text x="' + px(i).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="' + (i === 0 ? 'start' : i === ys.length - 1 ? 'end' : 'middle') + '">FY' + String(y).slice(2) + '</text>';
    });
    return svg + '</svg>';
  }

  /* dot strip: peer values, inter-quartile band, median, company highlighted */
  function strip(rec, cid) {
    var vals = rec.peers.map(function (p) { return p.value; }).filter(function (v) { return v != null; });
    if (vals.length < 2) return '';
    var mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals), span = mx - mn || 1;
    var x = function (v) { return 4 + 92 * (v - mn) / span; };
    var band = rec.p25 != null && rec.p75 != null ? '<i class="ii-iqr" style="left:' + x(rec.p25) + '%;width:' + Math.max(0.8, x(rec.p75) - x(rec.p25)) + '%" data-tip="Inter-quartile range of peers"></i>' : '';
    var med = rec.median != null ? '<i class="ii-med" style="left:' + x(rec.median) + '%" data-tip="Peer median ' + esc(num(rec.median) + ' ' + rec.unit) + '"></i>' : '';
    return '<div class="ii-strip" aria-label="Peer distribution">' + band + med + rec.peers.map(function (p) {
      return '<b class="' + (p.id === cid ? 'me' : '') + '" style="left:' + x(p.value) + '%" data-tip="' + esc(p.name + ': ' + num(p.value) + ' ' + rec.unit) + '"></b>';
    }).join('') + '</div><div class="ii-strip-x"><span>' + esc(fmtB(rec, mn)) + '</span><span>' + (rec.direction === 'lower' ? 'Lower is better' : 'Higher is better') + '</span><span>' + esc(fmtB(rec, mx)) + '</span></div>';
  }

  function lim(vals) { var a = Math.max.apply(null, vals.map(function (v) { return Math.abs(v.value); }).concat([1])); return Math.ceil(a / 10) * 10; }
  function fmtB(r, v) { return /%/.test(r.unit) ? (v == null ? '—' : signed(v, '%')) : num(v); }
  var TOPIC = { scope12: 'Scope 1+2 GHG', scope3: 'Scope 3 GHG', energy: 'Energy', renewable: 'Renewable energy', water: 'Water', waste: 'Waste and circularity', financed: 'Financed emissions',
                targets: 'Targets and progress', transition_plan: 'Transition plan', financial_effects: 'Anticipated financial effects', governance: 'Climate governance', assurance: 'Assurance' };

  function sec(n, title, sub, body) {
    return '<section class="panel ii-sec" id="ii-s' + n + '"><div class="panel-h"><h3><span class="ii-n num">' + n + '</span>' + esc(title) + '</h3>' + (sub ? '<div class="sub">' + sub + '</div>' : '') + '</div>' + body + '</section>';
  }
  var SECTIONS = ['What was reported', 'What the data indicates', 'Environmental performance', 'Peer comparison', 'Historical progress',
                  'Climate risk exposure', 'Financial consequences', 'Transition preparedness', 'Score and benchmark position', 'Priority actions'];

  /* ════════════════════════════════════════════════════════════════
     REPORT — the 10-part Company Impact Intelligence Report
     ════════════════════════════════════════════════════════════════ */
  function reportBody(c, d) {
    var I = c.impact, s = c.cis, mdl = model(d, c), cat = I.category || {};
    var ghgPath = I.pathways.filter(function (p) { return p.key === 'ghg'; })[0];
    var ghgPage = ghgPath && ghgPath.steps[0].source ? ghgPath.steps[0].source.page : null;
    var gy = Object.keys(I.ghg_series || {}).sort(), gLast = gy.length ? I.ghg_series[gy[gy.length - 1]] : null;

    /* header */
    var head = '<div class="grid">' +
      V.kpi('c3', 'Climactix Score', s.rated ? s.score + '<small> / 100 · ' + esc(s.grade) + '</small>' : 'Not rated', s.rated ? 'Impact-driven, ' + esc(s.version) + ' · ' + s.rated_weight_pct + '% of weight rated' : esc(s.not_rated_reason || ''), s.rated ? kind('calculated', 'Assessment') : kind('not_available', 'Withheld')) +
      V.kpi('c3', 'Industry benchmark', cat.category ? esc(cat.category) : '—', esc(cat.basis || 'No category'), cat.category ? (cat.provisional ? '<span class="chip dot warn" data-tip="Fewer than five rated companies in the sector peer group.">Provisional</span>' : '<span class="chip dot ok">Full sample</span>') : kind('not_available', 'No category')) +
      V.kpi('c3', 'Evidence coverage', I.coverage.pct + '<small>%</small>', I.coverage.items.filter(function (x) { return x.verified; }).length + ' of ' + I.coverage.items.length + ' material data points verified against the report', V.conf(c)) +
      V.kpi('c3', 'Sector impact model', mdl ? esc(mdl.label) : '—', mdl ? 'Activity denominator: ' + esc(mdl.activity ? mdl.activity.label : 'revenue only') + (mdl.sasb ? ' · SASB ' + esc(mdl.sasb) : '') : 'No sector model', kind('methodology', 'Sector model')) + '</div>';
    var toc = '<nav class="ii-toc" aria-label="Report sections">' + SECTIONS.map(function (t, i) { return '<button type="button" data-jump="' + (i + 1) + '"><b class="num">' + (i + 1) + '</b>' + esc(t) + '</button>'; }).join('') +
      '<button type="button" class="btn sm primary" data-ii-print>Print or save as PDF</button></nav>';

    /* 1 · what was reported */
    var rows = [];
    if (gLast != null) rows.push('<tr><td><span class="co" style="font-weight:500">Scope 1+2 GHG emissions<small>Analyst-verified (Module 11)</small></span></td><td class="r num">' + num(gLast) + ' <small class="muted">tCO2e</small></td><td class="r">FY' + gy[gy.length - 1] + '</td><td class="r">' + gy.length + '</td><td>' + plink(c, ghgPage) + '</td><td>' + kind('verified') + '</td></tr>');
    Object.keys(I.metrics).forEach(function (k) {
      var m = I.metrics[k], n = Object.keys(m.series || {}).length;
      rows.push('<tr><td><span class="co" style="font-weight:500">' + esc(metricLabel(c, k, m)) + (m.note ? '<small>' + esc(m.note) + '</small>' : '') + '</span></td><td class="r num">' + num(m.value) + ' <small class="muted">' + esc(m.unit) + '</small></td><td class="r">FY' + m.year + '</td><td class="r">' + (n || 1) + '</td><td>' +
        (m.pages || [m.page]).map(function (p) { return plink(c, p); }).join(' ') + '</td><td>' + kind('reported') + (m.row ? ' <button type="button" class="cx-info" data-tip="' + esc('Row on the cited page: “' + m.row + '”' + (m.reported ? ' · value as printed: ' + m.reported : '')) + '" aria-label="Source row">i</button>' : '') + '</td></tr>');
    });
    var gaps = I.coverage.items.filter(function (x) { return !x.verified; }).map(function (x) { return x.label; });
    var s1 = sec(1, SECTIONS[0], 'Each value is checked against the cited table row of ' + esc(c.name) + '’s ' + esc(c.report.type) + ' (' + esc(c.report.fy) + '): the build stops if a value cannot be found on its page.',
      '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Indicator</th><th class="r">Latest value</th><th class="r">Year</th><th class="r">Years in report</th><th>Source</th><th>Kind</th></tr></thead><tbody>' +
      (rows.length ? rows.join('') : '<tr><td colspan="6" class="empty">No operational figure could be verified from this report. Nothing is estimated in its place.</td></tr>') + '</tbody></table></div>' +
      '<div class="panel-b"><p class="note">' + (gaps.length ? '<b>Not verified from this report:</b> ' + esc(gaps.join(', ')) + '. Missing values are not treated as zero or as poor performance; they lower confidence.' : 'All material data points for the sector model are verified.') + '</p></div>');

    /* 2 · what it indicates — impact pathways */
    var paths = I.pathways.map(function (p) {
      var fw = Object.keys(p.frameworks || {}).map(function (k) { return '<span class="chip" data-tip="Evidence mapping only — frameworks never add points.">' + esc(k) + ' ' + esc(p.frameworks[k]) + '</span>'; }).join(' ');
      return '<div class="ii-pw"><div class="ii-pw-h"><b>' + esc(p.label) + '</b><span class="ii-fw">' + fw + '</span></div><ol class="ii-path">' + p.steps.map(function (st) {
        return '<li><div class="ii-st-h"><span>' + esc(st.stage) + '</span>' + kind(st.kind) + '</div><p>' + esc(st.text) + '</p>' +
          (st.source && st.source.page ? '<div class="note">' + plink(c, st.source.page) + '</div>' : '') +
          (st.external ? '<div class="ii-ext">' + kind('external', 'External reference') + ' ' + esc(st.external) + '</div>' : '') + '</li>';
      }).join('') + '</ol></div>';
    }).join('');
    var s2 = sec(2, SECTIONS[1], 'Impact pathway for each material indicator: reported data → operational meaning → environmental → economic → financial → sector benchmark. Each step states whether it is reported, calculated, a unit sensitivity, modelled or an external reference.',
      '<div class="panel-b">' + (paths || '<p class="note">No impact pathway can be built without verified operational data.</p>') + '</div>');

    /* 3 · environmental performance */
    var env = dimOf(c, 'env'), eff = dimOf(c, 'efficiency');
    var calcRows = Object.keys(I.calc).filter(function (k) { return !/_trend$/.test(k); }).map(function (k) {
      var x = I.calc[k];
      return '<tr><td><span class="co" style="font-weight:500">' + esc(x.label) + '<small>' + esc(x.basis) + '</small></span></td><td class="r num">' + (x.unit === '%' ? M.pct(x.value) : num(x.value) + ' <small class="muted">' + esc(x.unit) + '</small>') + '</td><td class="r">FY' + x.year + '</td><td>' + kind(x.kind) + '</td></tr>';
    }).join('');
    var dimTbl = function (dm) {
      if (!dm) return '';
      return '<table class="tbl"><thead><tr><th>' + esc(dm.name) + ' — indicator</th><th class="r">Weight</th><th>Score</th><th>Basis</th></tr></thead><tbody>' + dm.indicators.map(function (i) {
        return '<tr><td><span class="co" style="font-weight:500">' + esc(i.label) + '<small>' + esc(i.source) + '</small></span></td><td class="r">' + Math.round(i.weight * 100) + '%</td><td>' + X.meter(i.value == null ? null : Math.round(i.value)) +
          (i.na ? ' <span class="chip dot" data-tip="Fewer than three comparable peers. Excluded from coverage; still lowers confidence.">Benchmark limitation</span>' : '') + '</td><td class="note" style="max-width:420px">' + esc(i.basis) + '</td></tr>';
      }).join('') + '</tbody></table>';
    };
    var s3 = sec(3, SECTIONS[2], 'How environmentally intensive the business is: absolute intensities scored on fixed cross-sector anchors, and relative positions among sector peers. Higher score = lower impact.',
      '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Calculated intensity</th><th class="r">Value</th><th class="r">Year</th><th>Kind</th></tr></thead><tbody>' + (calcRows || '<tr><td colspan="4" class="empty">Needs verified operational data and revenue on the same year.</td></tr>') + '</tbody></table>' + dimTbl(env) + dimTbl(eff) + '</div>');

    /* 4 · peer comparison */
    var bks = Object.keys(I.benchmark);
    var s4 = sec(4, SECTIONS[3], 'Comparable denominators only, within the ' + esc(mdl ? mdl.label : '') + ' peer group. Sample adequacy: five or more companies = full; three–four = provisional; two = pairwise; one = no comparison.',
      '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Metric</th><th class="r">' + esc(c.name) + '</th><th class="r">Peer median</th><th>Peer distribution</th><th>Position</th><th>Sample</th></tr></thead><tbody>' +
      (bks.length ? bks.map(function (k) {
        var r = I.benchmark[k];
        return '<tr><td><span class="co" style="font-weight:500">' + esc(r.label) + '<small>' + esc(r.unit) + (r.direction === 'lower' ? ' · lower is better' : ' · higher is better') + '</small></span></td><td class="r num"><b>' + fmtB(r, r.value) + '</b></td><td class="r num">' + fmtB(r, r.median) + '</td><td style="min-width:200px">' + (strip(r, c.id) || '<span class="muted note">—</span>') + '</td><td>' +
          (r.adequacy === 'provisional' || r.adequacy === 'full' ? posChip(r.position) + (r.percentile != null ? '<div class="note">Percentile ' + Math.round(r.percentile) + '</div>' : '') : r.adequacy === 'pairwise' ? posChip(r.position) : '<span class="muted note">—</span>') + '</td><td>' + adqChip(r.adequacy, r.n) + '</td></tr>' +
          ((r.external || r.universe) ? '<tr class="ii-sub"><td colspan="6">' + (r.external ? kind('external', 'External reference') + ' ' + esc(r.external.text) + ' <a class="linkbtn" href="' + esc(r.external.url) + '" target="_blank" rel="noopener">Source</a> · retrieved ' + esc(r.external.retrieved) : '') +
            (r.universe ? (r.external ? '<br>' : '') + '<span class="note">Cross-sector: percentile ' + Math.round(r.universe.percentile) + ' of ' + r.universe.n + ' non-financial companies (median ' + num(r.universe.median) + '). ' + esc(r.universe.note) + '</span>' : '') + '</td></tr>' : '');
      }).join('') : '<tr><td colspan="6" class="empty">No benchmarkable metric: comparable verified values are not available.</td></tr>') + '</tbody></table></div>');

    /* 5 · historical progress */
    var series = [];
    if (gy.length) series.push(['Scope 1+2 GHG emissions', 'tCO2e', I.ghg_series]);
    Object.keys(I.metrics).forEach(function (k) { var m = I.metrics[k]; if (m.series && Object.keys(m.series).length > 1) series.push([metricLabel(c, k, m), m.unit, m.series]); });
    var years = {}; series.forEach(function (x) { Object.keys(x[2]).forEach(function (y) { years[y] = 1; }); });
    years = Object.keys(years).sort();
    var trends = Object.keys(I.calc).filter(function (k) { return /_trend$/.test(k); }).map(function (k) { var x = I.calc[k]; return '<tr><td><span class="co" style="font-weight:500">' + esc(x.label) + '<small>' + esc(x.basis) + '</small></span></td><td class="r num"><b>' + signed(x.value, '% a year') + '</b></td><td>' + kind(x.kind) + '</td></tr>'; }).join('');
    var tp = I.target_pace;
    var s5 = sec(5, SECTIONS[4], 'Multi-year values printed in the current report. Score history needs prior-year reports; this section measures achieved change inside the current report.',
      '<div class="grid" style="margin:0;padding:16px"><div class="c5">' + (gy.length > 1 ? '<div class="kpi-l"><span>Scope 1+2 emissions, reported</span>' + kind('verified') + '</div>' + spark(I.ghg_series, 'tCO2e', 'Scope 1+2 emissions by fiscal year') : '<p class="note">Only one year of verified Scope 1+2 is available — no trend.</p>') + '</div>' +
      '<div class="c7 tblw"><table class="tbl"><thead><tr><th>Achieved change</th><th class="r">Annualised</th><th>Kind</th></tr></thead><tbody>' + (trends || '<tr><td colspan="3" class="empty">No multi-year series verified.</td></tr>') + '</tbody></table>' +
      (tp ? '<div class="callout plain" style="margin-top:12px"><b>Against the stated target.</b> ' + esc(tp.target) + ' ' + plink(c, tp.page) + ' implies ' + tp.required_annual_pct + '% a year; achieved ' + signed(tp.achieved_annual_pct, '% a year') + ' — ' + esc(tp.status) + '. <span class="note">' + esc(tp.caveat) + '</span></div>' : '') + '</div></div>' +
      (series.length && years.length > 1 ? '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Series (as reported)</th><th>Unit</th>' + years.map(function (y) { return '<th class="r">FY' + y + '</th>'; }).join('') + '</tr></thead><tbody>' +
        series.map(function (x) { return '<tr><td>' + esc(x[0]) + '</td><td class="note">' + esc(x[1]) + '</td>' + years.map(function (y) { return '<td class="r num">' + (x[2][y] == null ? '<span class="muted">—</span>' : num(x[2][y])) + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div>' : ''));

    /* 6 · climate risk exposure */
    var O = c.orbit, ex = dimOf(c, 'exposure');
    var s6 = sec(6, SECTIONS[5], 'Physical and transition exposure of the business model (ORBIT). Physical exposure uses the domicile country and sector, not asset locations — low confidence.',
      '<div class="grid" style="margin:0;padding:16px"><div class="c6"><div class="barlist">' +
      [['Physical exposure', O.physical.exposure], ['Physical residual risk', O.physical.risk], ['Transition exposure', O.transition.exposure], ['Transition residual risk', O.transition.risk]].map(function (r) {
        return '<div class="barrow"><span class="lbl">' + r[0] + '</span>' + V.riskMeter(r[1]) + '<span></span></div>'; }).join('') + '</div>' +
      '<div class="toolbar" style="margin-top:12px"><span class="chip">Physical: ' + esc(O.physical.quadrant) + '</span><span class="chip">Transition: ' + esc(O.transition.quadrant) + '</span>' + (ex ? '<span class="chip" data-tip="CIS dimension: higher = lower exposure">Exposure dimension ' + (ex.rated ? Math.round(ex.score) : 'not rated') + '</span>' : '') + '</div>' +
      '<p class="note" style="margin-top:8px">Risk meters: higher = more risk. <button class="linkbtn" data-go="orbit?c=' + c.id + '">Open ORBIT</button></p></div>' +
      '<div class="c6">' + (mdl ? '<div class="kpi-l"><span>How climate change reaches a ' + esc(mdl.label) + ' business</span>' + kind('methodology') + '</div><ul class="os-list">' + mdl.climate_vulnerabilities.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul>' : '') + '</div></div>');

    /* 7 · financial consequences */
    var F = I.financial;
    var s7 = sec(7, SECTIONS[6], 'Unit sensitivities and one modelled scenario, against verified revenue' + (F.profit_base ? ' and ' + esc(F.profit_base.label || 'profit') : '') + '. Gross of pass-through, free allocation and hedging. Nothing here is a realised cost, an impairment or a credit loss.',
      '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Channel</th><th class="r">US$ a year</th><th class="r">% revenue</th><th class="r">% profit</th><th>Kind</th></tr></thead><tbody>' +
      (F.items.length ? F.items.map(function (x) {
        return '<tr><td><span class="co" style="font-weight:500">' + esc(x.label) + '<small>' + esc(x.basis) + '</small></span></td><td class="r num">' + M.usd(x.usd) + '</td><td class="r">' + M.pct(x.pct_revenue, 2) + '</td><td class="r">' + (x.pct_profit == null ? '<span class="muted" data-tip="No verified EBITDA or operating profit on the same boundary.">—</span>' : M.pct(x.pct_profit, 1)) + '</td><td>' + kind(x.kind) + '</td></tr>';
      }).join('') : '<tr><td colspan="5" class="empty">' + (c.financial_sector ? 'Financial institution: impact runs through financed emissions, which are not isolatable from this report. No PD, LGD or expected credit loss is computed.' : 'Needs verified emissions or operational quantities and revenue.') + '</td></tr>') + '</tbody></table></div>' +
      '<div class="panel-b"><p class="note">' + (mdl ? '<b>Sector transmission channels:</b> ' + esc(mdl.financial_channels.join('; ')) + '. ' : '') + (mdl && mdl.not_computed.length ? '<b>Not computed:</b> ' + esc(mdl.not_computed.join('; ')) + '. ' : '') +
      'Carbon prices are Climactix assumptions, not NGFS output. <button class="linkbtn" data-go="vector?c=' + c.id + '">Change them in VECTOR</button> · <button class="linkbtn" data-go="ledger?c=' + c.id + '">Open LEDGER</button></p></div>');

    /* 8 · transition preparedness */
    var tr = dimOf(c, 'transition'), T = c.targets;
    var s8 = sec(8, SECTIONS[7], 'Achieved change carries the weight; disclosed readiness (targets, plans, capex, carbon pricing) is capped at 35% of the dimension — a plan is not proof of delivery.',
      '<div class="panel-b flush tblw">' + dimTbl(tr) + '</div><div class="grid" style="margin:0;padding:16px"><div class="c6 tblw"><table class="tbl"><tbody>' +
      '<tr><td>Net-zero year</td><td class="r">' + (T.net_zero ? T.net_zero + ' ' + plink(c, T.net_zero_page) : '<span class="muted">Not disclosed</span>') + '</td><td>' + kind(T.net_zero ? 'auto_extracted' : 'not_disclosed') + '</td></tr>' +
      '<tr><td>Interim targets located</td><td class="r">' + (T.interim && T.interim.length ? T.interim.length : 0) + '</td><td>' + kind(T.interim && T.interim.length ? 'auto_extracted' : 'not_disclosed') + '</td></tr>' +
      '<tr><td>Science-based target</td><td class="r">' + (c.sbti ? 'Referenced' : 'Not referenced') + '</td><td>' + kind(c.sbti ? 'report' : 'not_disclosed') + '</td></tr></tbody></table></div>' +
      '<div class="c6">' + (mdl ? '<div class="kpi-l"><span>Sector transition challenges</span>' + kind('methodology') + '</div><ul class="os-list">' + mdl.transition_challenges.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul>' : '') + '</div></div>');

    /* 9 · score and benchmark position */
    var sup = s.supporting || {};
    var s9 = sec(9, SECTIONS[8], 'Seven impact dimensions with ' + esc(mdl ? mdl.label : 'default') + ' weights. Disclosure quality and confidence are supporting measures and carry no weight.',
      '<div class="grid" style="margin:0;padding:16px"><div class="c4" style="text-align:center">' + X.gauge(s.rated ? s.score : null, { size: 168, ticks: true, sub: s.rated ? 'Climactix Score' : 'Not rated', band: s.rated ? { grade: s.grade, label: 'Climactix grade' } : null }) +
      '<div style="margin-top:8px">' + catChip(cat) + '</div><p class="note" style="margin-top:8px">' + esc(cat.basis || '') + '</p></div>' +
      '<div class="c8"><div class="tblw"><table class="tbl"><thead><tr><th>Dimension</th><th class="r">Sector weight</th><th>Score</th><th class="r">Coverage</th><th>Status</th></tr></thead><tbody>' + s.dimensions.map(function (x) {
        return '<tr><td><b>' + esc(x.name) + '</b></td><td class="r">' + Math.round(x.weight * 100) + '%</td><td>' + X.meter(x.rated ? Math.round(x.score) : null) + '</td><td class="r">' + x.coverage + '%</td><td>' +
          (x.rated ? '<span class="chip dot ok">Rated</span>' : '<span class="chip dot" data-tip="' + esc(x.status || 'Insufficient data') + '">Not rated</span>') + '</td></tr>';
      }).join('') + '</tbody></table></div>' +
      (s.rated ? '' : '<div class="callout plain" style="margin-top:12px"><b>No score published.</b> ' + esc(s.not_rated_reason) + (s.qualified_assessment && s.qualified_assessment.length ? ' Qualified assessment of the dimensions that can be rated: ' + esc(s.qualified_assessment.map(function (q) { return q.dimension + ' ' + Math.round(q.score); }).join(' · ')) + '.' : '') + '</div>') +
      '<p class="note" style="margin-top:12px"><b>Supporting measures (zero weight).</b> Disclosure quality ' + (sup.disclosure_quality ? sup.disclosure_quality.score + ' (' + esc(sup.disclosure_quality.band) + ', Module 11)' : '—') + ' · evidence coverage ' + (sup.evidence_coverage ? sup.evidence_coverage.pct + '%' : '—') + ' · confidence ' + s.confidence + ' (' + esc(s.confidence_band) + ').</p></div></div>' +
      (s.missing.length ? '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Missing or limited indicator</th><th>Dimension</th><th>Reason</th></tr></thead><tbody>' + s.missing.map(function (m) {
        return '<tr><td>' + esc(m.indicator) + (m.benchmark_limitation ? ' <span class="chip dot">Benchmark limitation</span>' : '') + '</td><td class="note">' + esc(m.dimension) + '</td><td class="note" style="max-width:460px">' + esc(m.basis) + '</td></tr>'; }).join('') + '</tbody></table></div>' : ''));

    /* 10 · actions */
    var PR = { 1: ['crit', 'Priority 1'], 2: ['warn', 'Priority 2'], 3: ['', 'Priority 3'] };
    var s10 = sec(10, SECTIONS[9], 'Derived from the gaps above: performance gaps first, then data gaps that block assessment. Analytical observations — not advice.',
      '<div class="panel-b"><ol class="ii-act">' + (I.actions.length ? I.actions.map(function (a) { var p = PR[a.priority] || PR[3]; return '<li><span class="chip dot ' + p[0] + '">' + p[1] + '</span><div><b>' + esc(a.action) + '</b><p class="note">' + esc(a.why) + '</p></div></li>'; }).join('') : '<li class="muted">No action derived.</li>') + '</ol></div>');

    return head + toc + s1 + s2 + s3 + s4 + s5 + s6 + s7 + s8 + s9 + s10;
  }

  /* printable version */
  function reportDoc(c, d) {
    var I = c.impact, s = c.cis, cat = I.category || {};
    var row = function (a, b) { return '<tr><td>' + a + '</td><td>' + b + '</td></tr>'; };
    var gy = Object.keys(I.ghg_series || {}).sort();
    return '<div class="doc"><div class="doc-flag" style="color:#0B3D91;border-color:#C9D6EA;background:#F1F5FB">Climactix Company Impact Intelligence Report · published report data · calculated, sensitivity and modelled values labelled · not a credit rating or investment advice</div>' +
      '<h3>' + esc(c.name) + ' — Company Impact Intelligence Report</h3><p>' + esc(c.subsector) + ' · ' + esc(c.country) + ' · ' + esc(c.report.type) + ' (' + esc(c.report.fy) + ') · sector model ' + esc(I.sector ? I.sector.label : '—') + ' · built ' + esc(d.meta.generated) + '</p>' +
      '<h4>1 · What was reported</h4><table>' + (gy.length ? row('Scope 1+2 GHG (verified)', num(I.ghg_series[gy[gy.length - 1]]) + ' tCO2e · FY' + gy[gy.length - 1]) : '') +
        Object.keys(I.metrics).map(function (k) { var m = I.metrics[k]; return row(esc(metricLabel(c, k, m)), num(m.value) + ' ' + esc(m.unit) + ' · FY' + m.year + ' · p. ' + (m.pages || [m.page]).join(', ')); }).join('') + '</table>' +
      '<h4>2 · What the data indicates</h4>' + I.pathways.map(function (p) { return '<p><b>' + esc(p.label) + '.</b> ' + p.steps.map(function (st) { return esc(st.stage) + ' (' + esc(st.kind) + '): ' + esc(st.text); }).join(' → ') + '</p>'; }).join('') +
      '<h4>3 · Environmental performance</h4><table>' + Object.keys(I.calc).filter(function (k) { return !/_trend$/.test(k); }).map(function (k) { var x = I.calc[k]; return row(esc(x.label), (x.unit === '%' ? M.pct(x.value) : num(x.value) + ' ' + esc(x.unit)) + ' (' + x.kind + ')'); }).join('') + '</table>' +
      '<h4>4 · Peer comparison</h4><table>' + Object.keys(I.benchmark).map(function (k) { var r = I.benchmark[k]; return row(esc(r.label), esc(r.summary) + ' [' + (ADQ[r.adequacy] || ADQ.none)[1] + ']' + (r.external ? ' — ' + esc(r.external.text) : '')); }).join('') + '</table>' +
      '<h4>5 · Historical progress</h4><table>' + Object.keys(I.calc).filter(function (k) { return /_trend$/.test(k); }).map(function (k) { var x = I.calc[k]; return row(esc(x.label), signed(x.value, '% a year') + ' · ' + esc(x.basis)); }).join('') +
        (I.target_pace ? row('Against stated target', esc(I.target_pace.target) + ': requires ' + I.target_pace.required_annual_pct + '% a year; achieved ' + signed(I.target_pace.achieved_annual_pct, '%') + ' — ' + esc(I.target_pace.status) + '. ' + esc(I.target_pace.caveat)) : '') + '</table>' +
      '<h4>6 · Climate risk exposure (ORBIT)</h4><table>' + row('Physical residual risk', Math.round(c.orbit.physical.risk) + ' / 100 · ' + esc(c.orbit.physical.quadrant) + ' (domicile proxy, low confidence)') + row('Transition residual risk', Math.round(c.orbit.transition.risk) + ' / 100 · ' + esc(c.orbit.transition.quadrant)) + '</table>' +
      '<h4>7 · Financial consequences</h4><table>' + (I.financial.items.length ? I.financial.items.map(function (x) { return row(esc(x.label) + ' (' + x.kind + ')', M.usd(x.usd) + ' · ' + M.pct(x.pct_revenue, 2) + ' of revenue' + (x.pct_profit != null ? ' · ' + M.pct(x.pct_profit) + ' of profit' : '') + '. ' + esc(x.basis)); }).join('') : row('—', 'Not quantifiable from verified data.')) + '</table>' +
      '<h4>8 · Transition preparedness</h4><table>' + (dimOf(c, 'transition') || { indicators: [] }).indicators.map(function (i) { return row(esc(i.label), i.value == null ? 'Not available' : Math.round(i.value) + ' / 100 · ' + esc(i.basis)); }).join('') + '</table>' +
      '<h4>9 · Score and benchmark position</h4><table>' + row('Climactix Score (' + esc(s.version) + ')', s.rated ? s.score + ' / 100 (' + s.grade + ')' : 'Not published — ' + esc(s.not_rated_reason)) + row('Industry benchmark', cat.category ? esc(cat.category) + (cat.provisional ? ' (provisional)' : '') + ' — ' + esc(cat.basis) : 'No category') +
        row('Confidence', s.confidence_band + ' (' + s.confidence + ')') + s.dimensions.map(function (x) { return row(esc(x.name) + ' (' + Math.round(x.weight * 100) + '%)', x.rated ? Math.round(x.score) + ' / 100' : 'Not rated'); }).join('') + '</table>' +
      '<h4>10 · Priority actions</h4><ol>' + I.actions.map(function (a) { return '<li><b>' + esc(a.action) + '.</b> ' + esc(a.why) + '</li>'; }).join('') + '</ol>' +
      '<p style="margin-top:24px">Prepared from the company’s published report (values checked against the cited table rows), ECB reference rates, ND-GAIN country data and dated external sector references. Sensitivities and modelled values depend on stated assumptions and are not forecasts or realised costs. This report supports analysis; it is not a credit rating, an underwriting decision or investment advice.</p></div>';
  }

  /* ════════════════════════════════════════════════════════════════
     BENCHMARK — sector peer groups on comparable denominators
     ════════════════════════════════════════════════════════════════ */
  function benchBody(c, d, sk) {
    var B = d.meta.impact.benchmarks, S = d.meta.impact.sectors, keys = Object.keys(S);
    var sel = '<select class="select" data-ii-sector aria-label="Sector">' + keys.map(function (k) { return '<option value="' + k + '"' + (k === sk ? ' selected' : '') + '>' + esc(S[k].label) + '</option>'; }).join('') + '</select>';
    var members = d.list.filter(function (x) { return x.impact.sector && x.impact.sector.key === sk; }).sort(function (a, b) { return (b.cis.score || -1) - (a.cis.score || -1); });
    var b = B[sk];
    var tbl = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>' + esc(S[sk].label) + ' — companies and benchmark category</h3><span class="toolbar">' + sel + '</span><div class="sub">' + members.length + ' companies in the repository. Category floors: Industry Leader needs a score of 60 or more, Above Industry Average 45 or more; High Impact / High Exposure applies when Environmental Performance is below 30 and Climate Risk Exposure below 40.</div></div>' +
      '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Company</th><th class="r">Score</th><th>Grade</th><th>Category</th><th class="r">Evidence coverage</th><th></th></tr></thead><tbody>' +
      (members.length ? members.map(function (x) {
        return '<tr class="click' + (x.id === c.id ? ' sel' : '') + '" data-go="' + ID + '?c=' + x.id + '"><td><span class="co">' + esc(x.name) + '<small>' + esc(x.subsector) + '</small></span></td><td class="r num">' + (x.cis.rated ? x.cis.score : '<span class="muted">NR</span>') + '</td><td>' + V.gradeOf(x) + '</td><td>' + catChip(x.impact.category) + '</td><td class="r">' + x.impact.coverage.pct + '%</td><td class="note">Open report →</td></tr>';
      }).join('') : '<tr><td colspan="6" class="empty">No company in the repository is mapped to this sector model yet. The model is defined and ready for coverage.</td></tr>') + '</tbody></table></div></section>';
    var cards = b && b.metrics.length ? '<div class="grid">' + b.metrics.map(function (m) {
      var vals = m.values.slice().sort(function (p, q) { return m.direction === 'lower' ? p.value - q.value : q.value - p.value; }), mx = Math.max.apply(null, vals.map(function (v) { return v.value; }).concat([0]));
      return C.card({ cls: 'c6', title: m.label, sub: m.unit + ' · ' + (m.direction === 'lower' ? 'lower is better' : 'higher is better') + (m.median != null ? ' · median ' + num(m.median) : ''), evidence: (ADQ[m.adequacy] || ADQ.none)[1] + ' · n = ' + m.n, evidenceKey: 'real',
        method: (ADQ[m.adequacy] || ADQ.none)[2] + ' Values: verified report figures, or arithmetic on them. Companies with a different unit or boundary are not pooled.',
        body: /_trend$/.test(m.key) ? C.diverge(vals.map(function (v) { return { label: v.name + (v.id === c.id ? ' ◆' : ''), v: Math.round(v.value * 10) / 10, tip: v.name + ': ' + signed(v.value, '% a year') }; }),
                { min: -lim(vals), max: lim(vals), unit: '%' })
              : C.hbars(vals.map(function (v) { return { label: v.name, v: Number(v.value.toPrecision(3)), tone: v.id === c.id ? 'acc' : 'mut', go: ID + '?c=' + v.id + '&t=benchmark', tip: v.name + ': ' + num(v.value) + ' ' + m.unit }; }), { unit: '', max: mx || 1 }),
        source: m.n < 3 ? 'Fewer than three comparable companies — shown for transparency, not ranked.' : 'Ranked within the sector only; cross-sector positions are reported separately in each company report.' });
    }).join('') + '</div>' : '<section class="panel"><div class="empty">No benchmarkable metric for this sector yet: comparable verified values are not available.</div></section>';
    var ext = S[sk].external_refs && S[sk].external_refs.length ? '<section class="panel" style="margin-top:16px"><div class="panel-h"><h3>External sector references</h3><div class="sub">Dated public references used as an indicative yardstick — never pooled with company values.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
      S[sk].external_refs.map(function (r) { return '<tr><td><span class="co" style="font-weight:500">' + esc(r.label) + '<small>' + esc(r.note) + '</small></span></td><td class="r num">' + num(r.value) + ' ' + esc(r.unit) + '</td><td>' + kind('external') + ' <a class="linkbtn" href="' + esc(r.url) + '" target="_blank" rel="noopener">' + esc(r.source) + '</a><div class="note">Retrieved ' + esc(r.retrieved) + '</div></td></tr>'; }).join('') + '</tbody></table></div></section>' : '';
    return tbl + cards + ext;
  }

  /* ════════════════════════════════════════════════════════════════
     SECTORS — the 20 sector impact models and the scoring rules
     ════════════════════════════════════════════════════════════════ */
  function sectorsBody(c, d, sk) {
    var MI = d.meta.impact, S = MI.sectors, m = S[sk], keys = Object.keys(S);
    var list = '<div class="ii-sectors">' + keys.map(function (k) {
      var n = d.list.filter(function (x) { return x.impact.sector && x.impact.sector.key === k; }).length;
      return '<button type="button" data-go="' + ID + '?c=' + c.id + '&t=sectors&s=' + k + '" aria-current="' + (k === sk) + '"><b>' + esc(S[k].label) + '</b><small>' + n + ' compan' + (n === 1 ? 'y' : 'ies') + '</small></button>';
    }).join('') + '</div>';
    var L = function (t, arr) { return '<div class="c6"><div class="kpi-l"><span>' + t + '</span></div><ul class="os-list">' + arr.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></div>'; };
    var w = m.weights;
    var detail = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>' + esc(m.label) + ' impact model</h3><span class="toolbar">' + kind('methodology', 'Climactix sector model') + (m.financial_sector ? '<span class="chip dot warn">Financial sector</span>' : '') + '</span><div class="sub">' + esc(m.operating_model) + '</div></div>' +
      '<div class="grid" style="margin:0;padding:16px">' + L('Material environmental impacts', m.material_impacts) + L('Climate vulnerabilities', m.climate_vulnerabilities) + L('Transition challenges', m.transition_challenges) + L('Financial transmission channels', m.financial_channels) + '</div>' +
      '<div class="panel-b flush tblw"><table class="tbl"><tbody>' +
      '<tr><td>Activity denominator</td><td>' + (m.activity ? esc(m.activity.label) + ' (' + esc(m.activity.unit) + ')' : '<span class="muted">Revenue only — no common physical output for this sector</span>') + '</td></tr>' +
      '<tr><td>Sector KPI</td><td>' + (m.kpi ? esc(m.kpi.label) + ' (' + esc(m.kpi.unit) + ', ' + (m.kpi.direction === 'lower' ? 'lower is better' : 'higher is better') + ')' : '<span class="muted">—</span>') + '</td></tr>' +
      '<tr><td>Efficiency KPI</td><td>' + (m.efficiency_kpi ? esc(m.efficiency_kpi.label) + ' (' + esc(m.efficiency_kpi.unit) + ')' : '<span class="muted">—</span>') + '</td></tr>' +
      '<tr><td>Materiality</td><td>Water ' + esc(m.material.water) + ' · waste ' + esc(m.material.waste) + ' · Scope 3 ' + esc(m.material.scope3) + '</td></tr>' +
      '<tr><td>SASB industry</td><td>' + esc(m.sasb || '—') + '</td></tr>' +
      (m.not_computed.length ? '<tr><td>Not computed</td><td class="note">' + esc(m.not_computed.join('; ')) + '</td></tr>' : '') + '</tbody></table></div></section>';
    var weights = C.card({ cls: 'c5', title: 'Dimension weights — ' + m.label, sub: 'Sector-specific. Disclosure quality is not a dimension and carries no weight.', evidence: 'Methodology', evidenceKey: 'real', method: d.meta.cis_version + ' · ' + MI.version,
      body: C.hbars(MI.dimensions.map(function (x) { return { label: x[1], v: Math.round(w[x[0]] * 100), tone: 'acc', tip: x[2] }; }), { unit: '%', max: 30 }), source: 'Climactix analytical judgement informed by SASB industry materiality.' });
    var rules = '<section class="panel c7"><div class="panel-h"><h3>Scoring rules (' + esc(d.meta.cis_version) + ')</h3></div><div class="panel-b"><ul class="os-rules">' + [
      'Scores measure impact and performance: intensities, achieved change, exposure and efficiency. Extensive reporting does not earn a high score.',
      'Absolute intensities are scored on fixed cross-sector log-scale anchors (for example Scope 1+2 per US$m revenue: ' + MI.anchors.ghg_int_rev.lo + ' scores 100, ' + MI.anchors.ghg_int_rev.hi.toLocaleString('en-US') + ' scores 0), so a low-impact sector cannot be outscored by the cleanest company in a high-impact one.',
      'Relative positions use sector peers on the same unit; with fewer than three peers the indicator is a benchmark limitation — excluded from coverage, still lowering confidence.',
      'Environmental, efficiency, transition and value-chain dimensions need at least one performance indicator to be rated. Disclosed readiness is capped at 35% of the transition dimension.',
      'A dimension is rated when at least 50% of its weight has data. The score is published only when rated dimensions carry 70% of the weight, Environmental Performance is rated and Efficiency or Transition is rated; otherwise a qualified assessment is shown.',
      'Data quality: verified 1.0 · calculated 0.95 · report 0.8 · sensitivity 0.75 · modelled 0.7 · external 0.6 · sector estimate 0.5. Confidence is the weight-averaged quality; missing indicators count as zero.',
      'Benchmark samples: ' + MI.adequacy.full + '+ companies full, ' + MI.adequacy.provisional + '–' + (MI.adequacy.full - 1) + ' provisional, ' + MI.adequacy.pairwise + ' pairwise. Banks and insurers are withheld until financed emissions can be verified.'
    ].map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') + '</ul></div></section>';
    var fw = MI.frameworks, cols = ['GRI', 'ESRS', 'IFRS S2', 'BRSR', 'CDP', 'GHG Protocol'];
    var fwt = '<section class="panel"><div class="panel-h"><h3>Framework evidence mapping</h3><div class="sub">Where each indicator is disclosed under each framework. Used to locate and cross-check evidence — frameworks never add points.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Topic</th>' + cols.map(function (k) { return '<th>' + k + '</th>'; }).join('') + '</tr></thead><tbody>' +
      Object.keys(fw).map(function (t) { return '<tr><td><b>' + esc(TOPIC[t] || t) + '</b></td>' + cols.map(function (k) { return '<td class="note">' + esc(fw[t][k] || '—') + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div></section>';
    return list + detail + '<div class="grid">' + weights + rules + '</div>' + fwt;
  }

  function view(ctx) {
    shell(ctx, ID, 'Module 22 · Company Impact Intelligence', 'From disclosure to impact',
      'What a company reported, what it means, the impact it creates and how that impact compares with industry peers — on one company record, with every value labelled reported, calculated, sensitivity, modelled or external.', function (c, d) {
      var tab = ctx.query.t || 'report', sk = d.meta.impact.sectors[ctx.query.s] ? ctx.query.s : (c.impact.sector ? c.impact.sector.key : Object.keys(d.meta.impact.sectors)[0]);
      var tabs = '<div class="tabs" role="tablist">' + [['report', 'Company impact report'], ['benchmark', 'Sector benchmark'], ['sectors', 'Sector models and rules']].map(function (t) {
        return '<button role="tab" data-go="' + ID + '?c=' + c.id + '&t=' + t[0] + '" aria-selected="' + (tab === t[0]) + '">' + t[1] + '</button>'; }).join('') + '</div>';
      return tabs + (tab === 'benchmark' ? benchBody(c, d, sk) : tab === 'sectors' ? sectorsBody(c, d, sk) : reportBody(c, d));
    }, function (c, d) {
      var R = ctx.root;
      on(R, 'click', '[data-jump]', function (t) { var el = document.getElementById('ii-s' + t.getAttribute('data-jump')); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); });
      on(R, 'click', '[data-ii-print]', function () { X.printDoc(reportDoc(c, d)); });
      on(R, 'change', '[data-ii-sector]', function (t) { X.go(ID + '?c=' + c.id + '&t=benchmark&s=' + t.value); });
    });
  }

  X.view(ID, view);
})();
