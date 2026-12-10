/* ════════════════════════════════════════════════════════════════════
   CLIMACTIX TERMINAL — MODULE 11 · REPORT INTELLIGENCE (published data)

   Real companies, real published reports. Unlike modules 01–10, nothing
   here is demonstration data: every score is computed from the company's
   latest sustainability / ESG / integrated / BRSR report, and every figure
   and credited disclosure links to its page in the official PDF.

   Data: terminal-report-data.json (exported by sustainability_intel/sri/export_static.py)
   Routes: #/ri/<section>  database · scores · company?c= · sectors?s= · investor · compare?c= · method
   Rules kept from the repository: scores measure disclosure quality, not performance;
   "Not disclosed" (topic absent) is distinct from "In report · not isolated"
   (disclosed, figure not verified); missing data is never treated as zero.
   ════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var X = window.CXT, C = window.CXChart, esc = X.esc;
  var DATA = null, BY = {}, loading = null, failed = null;

  function load() {
    if (!loading) loading = fetch('terminal-report-data.json?v=6', { cache: 'force-cache' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (d) {
      DATA = d; d.companies.forEach(function (c) { BY[c.id] = c; });
      d.sectorBy = {}; d.sectors.forEach(function (s) { d.sectorBy[s.id] = s; });
      return d;
    }).catch(function (e) { failed = e; throw e; });
    return loading;
  }
  load().catch(function () {});

  /* Global search hook (used by the shell's search box). */
  window.CXRI = {
    ready: function () { return !!DATA; },
    search: function (q) {
      if (!DATA || !q || q.trim().length < 2) return [];
      q = q.toLowerCase();
      return DATA.companies.filter(function (c) { return (c.name + ' ' + c.sector + ' ' + c.country + ' ' + (c.hq || '')).toLowerCase().indexOf(q) !== -1; }).slice(0, 6);
    }
  };

  var on = function (root, type, sel, fn) { root.addEventListener(type, function (e) { var t = e.target.closest(sel); if (t && root.contains(t)) fn(t, e); }); };
  var DIM_SHORT = { environmental: 'Environmental', climate_risk: 'Climate risk', social: 'Social', governance: 'Governance', supply_chain: 'Supply chain', decarbonisation: 'Decarbonisation', assurance: 'Assurance', frameworks: 'Frameworks' };
  var SCORE_NAMES = [['environmental', 'Environmental'], ['climate_intelligence', 'Climate intelligence'], ['social', 'Social'], ['governance', 'Governance'], ['supply_chain', 'Supply chain'], ['disclosure_transparency', 'Disclosure transparency'], ['assurance_credibility', 'Assurance & credibility']];
  var TABS = [['database', 'Report database'], ['how', 'How it works'], ['scores', 'Score terminal'], ['company', 'Company profile'], ['sectors', 'Sector intelligence'], ['investor', 'Investor intelligence'], ['compare', 'Compare'], ['method', 'Methodology']];

  /* ── small helpers ─────────────────────────────────────────────── */
  function realTag() { return '<span class="chip real" data-tip="Computed from the company’s own published report. Not demonstration data.">Published data</span>'; }
  function grd(s) { return X.grade({ grade: s.band, label: s.band_label || s.band }); }
  function confChip(s) {
    var cls = s.confidence_band === 'High' ? 'acc' : s.confidence_band === 'Medium' ? 'warn' : 'crit';
    return '<span class="chip dot ' + cls + '" data-tip="How far the score can be relied on: text-layer quality, evidence strength, share of GHG figures verified, data recency and assurance. Reported separately from the score.">' + esc(s.confidence_band) + ' · ' + Math.round(s.confidence) + '</span>';
  }
  function hk(v) { return v == null ? 0 : v >= 80 ? 4 : v >= 65 ? 3 : v >= 50 ? 2 : v >= 35 ? 1 : 0; }
  function heatCell(v) { return '<td class="h hk' + hk(v) + '">' + (v == null ? '—' : Math.round(v)) + '</td>'; }
  function compact(v) {
    if (v == null) return '—';
    var a = Math.abs(v);
    if (a >= 1e9) return (v / 1e9).toFixed(2) + ' bn';
    if (a >= 1e6) return (v / 1e6).toFixed(2) + ' mn';
    if (a >= 1e4) return (v / 1e3).toFixed(1) + ' k';
    return X.fmt(Math.round(v * 100) / 100);
  }
  function pageLink(c, page, label) {
    if (!page) return '<span class="muted">—</span>';
    if (!c.report.url) return 'p. ' + page;
    return '<a class="linkbtn" href="' + esc(c.report.url) + '#page=' + page + '" target="_blank" rel="noopener" data-tip="Opens the company’s official report at page ' + page + '.">' + (label || 'p. ' + page) + '</a>';
  }
  function ghg(c, key, mkeys) {
    var m = null;
    (mkeys || [key]).some(function (k) { m = c.metrics.filter(function (x) { return x.metric === k; })[0]; return !!m; });
    if (m) return '<span class="num">' + compact(m.value) + '</span> <small class="muted">tCO₂e</small>';
    if (c.located && c.located[key] && c.located[key].located) return '<span class="muted" data-tip="Disclosed in the report, but the figure was not isolated and verified for publication. Open the cited page.">In report · not isolated</span>';
    return '<span class="muted" data-tip="Not found in this report. Not treated as zero.">Not disclosed</span>';
  }
  function statusChip(st) {
    if (st === 'disclosed') return '<span class="chip dot ok">Disclosed</span>';
    if (st === 'referenced_only') return '<span class="chip dot warn" data-tip="Only referenced in a GRI/ESRS content index.">Index reference only</span>';
    return '<span class="chip dot" data-tip="Not found in this report. Treated as a disclosure gap, never as zero.">Not disclosed</span>';
  }
  function credit(p) { return X.meter(Math.round(p * 100), p >= 1 ? 'pos' : p > 0 ? 'acc' : 'mut'); }
  function kpi(label, value, sub) { return '<div class="panel kpi c3"><div class="kpi-l">' + label + realTag() + '</div><div class="kpi-v num">' + value + '</div><div class="kpi-s">' + sub + '</div></div>'; }
  function scoped(c) { return c.scope && c.scope.partial ? '<div class="callout plain" style="margin-bottom:16px"><b>Document scope: ' + esc(c.scope.scope) + '.</b> ' + esc(c.scope.note) + ' The score reflects this document only.</div>' : ''; }
  function scored() { return DATA.companies.filter(function (c) { return c.score; }); }
  function sectorPills(sel, go) {
    return '<div class="pills" role="group" aria-label="Sector"><button class="pill" data-go="' + go + '" aria-pressed="' + !sel + '">All sectors<span class="ct">' + scored().length + '</span></button>' +
      DATA.sectors.map(function (s) { return '<button class="pill" data-go="' + go + '?s=' + s.id + '" aria-pressed="' + (sel === s.id) + '">' + esc(s.name) + '<span class="ct">' + s.companies + '</span></button>'; }).join('') + '</div>';
  }

  /* ── sections ──────────────────────────────────────────────────── */
  var S = {};

  S.database = function (ctx) {
    var t = DATA.meta.totals, q = ctx.query, ui = ctx.ui;
    var list = scored().filter(function (c) { return (!q.s || c.sector_id === q.s) && (!ui.find || (c.name + c.country + c.sector).toLowerCase().indexOf(ui.find.toLowerCase()) !== -1); })
      .sort(function (a, b) { return b.score.overall - a.score.overall; });
    var pend = DATA.companies.filter(function (c) { return c.pending; });
    var dist = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    scored().forEach(function (c) { dist[Math.min(9, Math.floor(c.score.overall / 10))]++; });
    return '<div class="grid">' +
        kpi('Reports collected', X.count(t.companies), 'Latest official report per company · ' + X.fmt(t.pages) + ' pages read') +
        kpi('Companies scored', X.count(t.companies), t.sectors + ' sectors · ' + t.countries + ' countries · ' + t.pending + ' pending retrieval') +
        kpi('GHG figures verified', X.count(t.verified_ghg), 'Checked against the cited table row · ' + X.fmt(t.evidence) + ' page references') +
        kpi('Average Climactix Score', X.count(t.average, 1) + '<small> / 100</small>', 'Disclosure quality, not performance') +
      '</div>' +
      '<div class="grid">' +
        C.card({ cls: 'c7', title: 'Average disclosure quality by sector', sub: 'Select a sector to open its benchmark.', evidence: 'Published data', evidenceKey: 'real', method: DATA.meta.label,
          body: C.hbars(DATA.sectors.map(function (s) { return { label: s.name, v: s.average, tone: 'acc', go: 'ri/sectors?s=' + s.id, tip: s.companies + ' companies · range ' + s.min + '–' + s.max }; }), { unit: '' }),
          source: esc(DATA.meta.source_note) }) +
        C.card({ cls: 'c5', title: 'Score distribution', sub: 'Companies per 10-point band of the Climactix Score.', evidence: 'Published data', evidenceKey: 'real', method: DATA.meta.label,
          body: C.hbars(dist.map(function (n, i) { return { label: (i * 10) + '–' + (i * 10 + 9), v: n, tone: 'acc', tip: n + ' companies', max: Math.max.apply(null, dist) }; }).reverse().filter(function (_, i, a) { return a.slice(i).some(function (x) { return x.v; }); }), { max: Math.max.apply(null, dist), unit: '' }),
          source: 'Methodology ' + esc(DATA.meta.methodology) + ' · <button class="linkbtn" data-go="ri/method">How the score works</button>' }) +
      '</div>' +
      '<section class="panel"><div class="frow"><span>Sector</span>' + sectorPills(q.s, 'ri/database') + '</div>' +
        '<div class="frow"><span>Search</span><div class="toolbar"><input class="input" data-find placeholder="Company, country or sector" value="' + esc(ui.find || '') + '" aria-label="Search companies" style="width:260px"><span class="note">' + list.length + ' of ' + scored().length + ' companies</span></div></div>' +
        '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Company</th><th>Report assessed</th><th class="r">Score</th><th>Grade</th><th>Completeness</th><th>Confidence</th><th>Official report</th></tr></thead><tbody>' +
        list.map(function (c) {
          return '<tr class="click" data-go="ri/company?c=' + c.id + '"><td><span class="co">' + esc(c.name) + '<small>' + esc(c.sector) + ' · ' + esc(c.country) + '</small></span></td>' +
            '<td><span class="co" style="font-weight:500">' + esc(c.report.type) + '<small>' + esc(c.report.fy) + ' · ' + (c.report.pages || '—') + ' pages' + (c.scope.partial ? ' · ' + esc(c.scope.scope) : '') + '</small></span></td>' +
            '<td class="n">' + c.score.overall.toFixed(1) + '</td><td>' + grd(c.score) + '</td><td>' + X.meter(Math.round(c.score.completeness)) + '</td><td>' + confChip(c.score) + '</td>' +
            '<td>' + (c.report.url ? '<a class="linkbtn" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">Open PDF</a>' : '—') + '</td></tr>';
        }).join('') + '</tbody></table></div></section>' +
      (pend.length ? '<section class="panel" style="margin-top:16px"><div class="panel-h"><h3>Pending retrieval (' + pend.length + ')</h3><div class="sub">Official reports that could not be downloaded automatically. Excluded from scoring — never estimated.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Company</th><th>Report</th><th>Reason</th><th></th></tr></thead><tbody>' +
        pend.map(function (c) { return '<tr><td><span class="co">' + esc(c.name) + '<small>' + esc(c.sector) + '</small></span></td><td class="muted">' + esc(c.report.type) + ' · ' + esc(c.report.fy) + '</td><td class="muted">' + esc(c.pending) + '</td><td>' + (c.report.url ? '<a class="linkbtn" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">Official source</a>' : '') + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>' : '');
  };

  S.how = function () {
    var t = DATA.meta.totals, steps = [
      ['1', 'Collect', 'Latest official sustainability / ESG / integrated / BRSR report per company, downloaded from the company’s or stock exchange’s own website. Stored unmodified with a SHA-256 fingerprint.', X.fmt(t.companies) + ' reports'],
      ['2', 'Read', 'Every page’s text layer is extracted; table rows are rebuilt from word positions so each figure is tied to its year column and unit. Contents and GRI/ESRS index pages are recognised and never count as disclosure.', X.fmt(t.pages) + ' pages'],
      ['3', 'Detect', '63 indicators across eight dimensions are searched with fixed patterns. Each hit keeps its page and an excerpt; targets, assurance, frameworks, climate hazards and scenarios are parsed separately.', X.fmt(t.evidence) + ' evidence references'],
      ['4', 'Verify', 'GHG figures are checked by an analyst against the cited table row and published only if the value appears verbatim there. Other figures are labelled auto-extracted; implausible ones are rejected and logged.', X.fmt(t.verified_ghg) + ' GHG figures verified'],
      ['5', 'Score', 'Each indicator earns credit for evidence quality; dimension scores are weighted into the 1–100 Climactix Score with an AAA–CCC grade. Missing data is a separate penalty, never zero emissions.', 'avg ' + t.average],
      ['6', 'Explain', 'Every point lost is attributed to an indicator; the path to the next grade, framework coverage and lender/insurer/investor views are generated from the same arithmetic.', 'per company'],
      ['7', 'Serve', 'Results load into this module: database, company profiles, score terminal, sector benchmarks, investor screen and comparison — each figure linked back to its page in the official PDF.', 'Module 11']];
    return '<div class="callout" style="margin-bottom:16px"><b>How published reports reach this Terminal.</b> Modules 01–10 illustrate the product on demonstration data. Module 11 runs the same flow on real reports: the pipeline below turns each PDF into evidence, scores and explanations. Modules 12–21 (Climate Intelligence OS) build ORBIT, VECTOR, PRISM, ATLAS, PULSE, SIGNAL, LEDGER and NEXUS on the same company records. <button class="linkbtn" data-go="intel">Open the Climate Intelligence OS</button></div>' +
      '<div class="grid">' + steps.map(function (x) {
        return '<section class="panel c3"><div class="panel-b"><div class="kpi-l"><span>Step ' + x[0] + ' · ' + x[1] + '</span></div><div class="kpi-v md num" style="font-size:20px">' + esc(x[3]) + '</div><p class="note" style="margin-top:8px">' + esc(x[2]) + '</p></div></section>';
      }).join('') + '</div>' +
      '<section class="panel"><div class="panel-h"><h3>How a single disclosure becomes part of the score</h3></div><div class="panel-b"><table class="tbl"><tbody>' +
        '<tr><td>Report page</td><td>“Total Scope 1 emissions … 43,754” — Tata Motors Integrated Annual Report 2024-25, p. 231</td></tr>' +
        '<tr><td>Indicator</td><td>Scope 1 GHG emissions (Environmental Disclosure, weight 2.0 of 15.75 in the dimension)</td></tr>' +
        '<tr><td>Credit</td><td>Figure isolated and analyst-verified → full credit (1.0)</td></tr>' +
        '<tr><td>Contribution</td><td>20% × 2.0 ÷ 15.75 × 100 = up to 2.54 overall points</td></tr>' +
        '<tr><td>Where it shows</td><td>Company profile → Environmental, Investor screen → Scope 1, Compare → Reported emissions, Why this score → points earned</td></tr>' +
      '</tbody></table><p class="note" style="margin-top:12px"><button class="linkbtn" data-go="ri/company?c=tata-motors&t=why">Open Tata Motors → Why this score</button> · <button class="linkbtn" data-go="ri/method">Full methodology</button></p></div></section>';
  };

  S.scores = function (ctx) {
    var q = ctx.query, ui = ctx.ui; ui.sort = ui.sort || 'overall';
    var list = scored().filter(function (c) { return !q.s || c.sector_id === q.s; }).sort(function (a, b) {
      var k = ui.sort, va = k === 'overall' ? a.score.overall : k === 'confidence' ? a.score.confidence : a.score.scores[k], vb = k === 'overall' ? b.score.overall : k === 'confidence' ? b.score.confidence : b.score.scores[k];
      return vb - va;
    });
    return '<section class="panel"><div class="frow"><span>Sector</span>' + sectorPills(q.s, 'ri/scores') + '</div>' +
      '<div class="frow"><span>Sort by</span><div class="toolbar"><select class="select" data-sort aria-label="Sort by"><option value="overall">Overall score</option>' + SCORE_NAMES.map(function (s) { return '<option value="' + s[0] + '"' + (ui.sort === s[0] ? ' selected' : '') + '>' + s[1] + '</option>'; }).join('') + '<option value="confidence"' + (ui.sort === 'confidence' ? ' selected' : '') + '>Confidence</option></select><span class="note">Grades: AAA ≥85 · AA ≥75 · A ≥65 · BBB ≥55 · BB ≥45 · B ≥35 · CCC below 35</span></div></div>' +
      '<div class="panel-b flush tblw"><table class="tbl heat"><thead><tr><th>#</th><th>Company</th><th class="r">Score</th><th>Grade</th>' + SCORE_NAMES.map(function (s) { return '<th style="text-align:center">' + s[1] + '</th>'; }).join('') + '<th>Confidence</th><th class="r">Sector pct.</th></tr></thead><tbody>' +
      list.map(function (c, i) {
        return '<tr class="click" data-go="ri/company?c=' + c.id + '&t=score"><td class="muted">' + (i + 1) + '</td><td><span class="co">' + esc(c.name) + '<small>' + esc(c.sector) + '</small></span></td><td class="n">' + c.score.overall.toFixed(1) + '</td><td>' + grd(c.score) + '</td>' +
          SCORE_NAMES.map(function (s) { return heatCell(c.score.scores[s[0]]); }).join('') + '<td>' + confChip(c.score) + '</td><td class="n">' + c.score.peer.sector_percentile + '</td></tr>';
      }).join('') + '</tbody></table></div></section>';
  };

  S.company = function (ctx) {
    var q = ctx.query, ui = ctx.ui;
    var c = BY[q.c] || BY[ui.last] || scored().slice().sort(function (a, b) { return b.score.overall - a.score.overall; })[0];
    var tab = q.t || 'overview';   // the URL is the source of truth; tab clicks write ?t= into it
    ui.last = c.id; ui.tab = tab;
    var picker = '<select class="select" data-co aria-label="Company">' + DATA.companies.slice().sort(function (a, b) { return a.name.localeCompare(b.name); }).map(function (x) {
      return '<option value="' + x.id + '"' + (x.id === c.id ? ' selected' : '') + '>' + esc(x.name) + (x.pending ? ' (pending)' : '') + '</option>'; }).join('') + '</select>';
    var head = '<section class="panel" style="margin-bottom:16px"><div class="frow"><span>Company</span><div class="toolbar">' + picker + (c.report.url ? '<a class="btn sm" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">Open official report</a>' : '') + (c.pending ? '' : '<button class="btn sm primary" data-go="intel?c=' + c.id + '">Open in Climate Intelligence OS →</button>') + '</div></div></section>';
    if (c.pending) return head + '<section class="panel"><div class="empty"><b>' + esc(c.name) + ' — report pending retrieval.</b><br>' + esc(c.pending) + '. The company is recorded with its official source and is not scored. ' + (c.report.url ? '<a class="linkbtn" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">Official source</a>' : '') + '</div></section>';
    var s = c.score, I = {}; c.ind.forEach(function (r) { I[r[0]] = r; });
    var hero = '<section class="panel" style="margin-bottom:16px"><div class="panel-b" style="display:grid;grid-template-columns:minmax(200px,260px) 1fr;gap:24px;align-items:center" data-ri-hero>' +
        '<div style="text-align:center">' + X.gauge(Math.round(s.overall), { size: 200, ticks: true, band: { grade: s.band, label: s.band_label } }) + '<div style="margin-top:8px">' + confChip(s) + ' <span class="chip">' + s.completeness + '% complete</span></div></div>' +
        '<div><h2 style="font-size:24px">' + esc(c.name) + '</h2><p class="note" style="margin:4px 0 12px">' + esc(c.subsector) + ' · ' + esc(c.hq) + ', ' + esc(c.country) + ' · ' + esc(c.report.type) + ' (' + esc(c.report.fy) + ') ' + realTag() + '</p>' +
        '<div class="barlist">' + SCORE_NAMES.map(function (n) { return '<div class="barrow"><span class="lbl">' + n[1] + '</span>' + X.meter(Math.round(s.scores[n[0]])) + '<span></span></div>'; }).join('') + '</div>' +
        '<p class="note" style="margin-top:12px">Rank ' + s.peer.sector_rank + ' of ' + s.peer.sector_size + ' in ' + esc(c.sector) + ' (sector average ' + s.peer.sector_average + ') · ' + s.peer.universe_percentile + 'th percentile of ' + s.peer.universe_size + ' companies. ' + esc(DATA.meta.label) + '</p></div></div></section>';
    var tabs = '<div class="tabs" role="tablist">' + [['overview', 'Overview'], ['why', 'Why this score'], ['score', 'Score breakdown'], ['initiatives', 'Key initiatives'], ['lens', 'Lender · insurer · investor'], ['frameworks', 'Framework alignment'], ['environment', 'Environmental'], ['climate', 'Climate risk & targets'], ['gov', 'Governance, social & supply chain'], ['sources', 'Sources']].map(function (t) {
      return '<button role="tab" data-ctab="' + t[0] + '" aria-selected="' + (tab === t[0]) + '">' + t[1] + '</button>'; }).join('') + '</div>';
    var body = '';
    var indRows = function (dims) {
      return '<div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Indicator</th><th>Status</th><th>Credit</th><th>Basis</th><th class="r">Page</th></tr></thead><tbody>' +
        c.ind.filter(function (r) { return dims.indexOf(r[2]) !== -1; }).map(function (r) {
          return '<tr><td><span class="co" style="font-weight:500">' + esc(r[1]) + '<small>' + DIM_SHORT[r[2]] + '</small></span>' + (r[6] ? '<div class="note" style="max-width:520px;margin-top:4px">“' + esc(r[6]) + '”</div>' : '') + '</td><td>' + statusChip(r[3] > 0 ? 'disclosed' : 'not_found') + '</td><td>' + credit(r[3]) + '</td><td class="muted" style="font-size:12px">' + esc(r[4]) + '</td><td class="r">' + pageLink(c, r[5]) + '</td></tr>';
        }).join('') + '</tbody></table></div>';
    };
    var E = c.explain;
    if (tab === 'overview') {
      body = '<div class="callout" style="margin-bottom:16px"><b>Why ' + s.overall.toFixed(1) + '?</b> ' + esc(E.rationale[1]) + ' ' + esc(E.rationale[3] || '') + ' <button class="linkbtn" data-ctab="why">See the full reasoning</button></div>' +
        '<div class="grid">' +
        '<section class="panel c6"><div class="panel-h"><h3>Reported emissions</h3><div class="sub">As published. Shown for context — performance is not part of the score.</div></div><div class="panel-b"><table class="tbl"><tbody>' +
          '<tr><td>Scope 1</td><td class="r">' + ghg(c, 'scope1') + '</td></tr><tr><td>Scope 2</td><td class="r">' + ghg(c, 'scope2', ['scope2_market', 'scope2', 'scope2_location']) + '</td></tr><tr><td>Scope 3</td><td class="r">' + ghg(c, 'scope3') + '</td></tr></tbody></table></div></section>' +
        '<section class="panel c6"><div class="panel-h"><h3>Targets and assurance</h3></div><div class="panel-b"><table class="tbl"><tbody>' +
          '<tr><td>Net-zero target</td><td class="r">' + (c.targets.net_zero ? '<b class="num">' + c.targets.net_zero + '</b> ' + pageLink(c, c.targets.net_zero_page) : '<span class="muted">Not disclosed</span>') + '</td></tr>' +
          '<tr><td>Interim targets</td><td class="r">' + (c.targets.interim.length ? c.targets.interim.slice(0, 2).map(function (t) { return t.reduction_pct + '% by ' + t.target_year + (t.base_year ? ' vs ' + t.base_year : ''); }).join('<br>') : '<span class="muted">Not disclosed</span>') + '</td></tr>' +
          '<tr><td>External assurance</td><td class="r">' + (c.assurance.level ? esc(c.assurance.level) + (c.assurance.providers.length ? ' · ' + esc(c.assurance.providers.join(', ')) : '') + ' ' + pageLink(c, c.assurance.page) : '<span class="muted">Not found</span>') + '</td></tr>' +
          '<tr><td>Frameworks</td><td class="r" style="font-size:12px">' + (c.frameworks.map(function (f) { return esc(f[1]); }).join(', ') || '—') + '</td></tr></tbody></table></div></section>' +
        '<section class="panel c6"><div class="panel-h"><h3>Claim–evidence consistency</h3><div class="sub">Analytical observations, not findings of wrongdoing.</div></div><div class="panel-b">' +
          (c.flags.length ? c.flags.map(function (f) { return '<div style="margin-bottom:8px"><span class="chip dot ' + (f[0] === 'elevated' ? 'crit' : f[0] === 'moderate' ? 'warn' : '') + '">' + esc(f[0]) + '</span> ' + esc(f[1]) + '</div>'; }).join('') : '<p class="note">No consistency flags raised.</p>') + '</div></section>' +
        '<section class="panel c6"><div class="panel-h"><h3>Top improvement priorities</h3></div><div class="panel-b"><ol style="margin:0;padding-left:18px">' +
          c.recs.slice(0, 5).map(function (r) { return '<li style="margin-bottom:8px"><b>' + esc(r[0]) + '</b> <span class="chip ' + (r[1] === 'High' ? 'warn' : '') + '">' + esc(r[1]) + '</span><br><span class="note">' + esc(r[2]) + '</span></li>'; }).join('') + '</ol></div></section>' +
      '</div>';
    } else if (tab === 'why') {
      var mxl = E.lost.length ? E.lost[0][2] : 1;
      body = '<div class="grid"><section class="panel c7"><div class="panel-h"><h3>Why ' + esc(c.name) + ' scores ' + s.overall.toFixed(1) + ' and not higher</h3><div class="sub">Generated only from the scoring arithmetic below — no judgement is added.</div></div><div class="panel-b"><ol style="margin:0;padding-left:18px;line-height:1.65">' +
          E.rationale.map(function (r) { return '<li style="margin-bottom:8px">' + esc(r) + '</li>'; }).join('') + '</ol></div></section>' +
        '<section class="panel c5"><div class="panel-h"><h3>From 100 to ' + s.overall.toFixed(1) + '</h3><div class="sub">Every point not earned is accounted for.</div></div><div class="panel-b"><table class="tbl"><tbody>' +
          '<tr><td>Maximum score</td><td class="n">100.0</td></tr><tr><td>Disclosures not found (missing-data penalty)</td><td class="n" style="color:var(--critical-ink)">−' + E.missing_points.toFixed(1) + '</td></tr>' +
          '<tr><td>Present but generic, unquantified or unassured</td><td class="n" style="color:var(--warning-ink)">−' + E.partial_points.toFixed(1) + '</td></tr>' +
          '<tr><td><b>Climactix Score</b></td><td class="n">' + s.overall.toFixed(1) + '</td></tr></tbody></table>' +
          (E.path ? '<div class="callout plain" style="margin-top:16px"><b>Path to ' + esc(E.path.next_band) + ' (' + E.path.threshold + ').</b> Needs +' + E.path.points_needed.toFixed(1) + ' points.<ol style="margin:8px 0 0;padding-left:18px">' +
            E.path.steps.map(function (x) { return '<li><b>' + esc(x.label) + '</b> <span class="chip ok">+' + x.gain.toFixed(1) + '</span><br><span class="note">' + esc(x.action) + '</span></li>'; }).join('') + '</ol></div>' : '<p class="note" style="margin-top:12px">Already at the top grade.</p>') +
        '</div></section></div>' +
        '<section class="panel"><div class="panel-h"><h3>Where the points went</h3><div class="sub">Points lost per indicator, in overall-score points. An indicator can lose at most its weight: dimension weight × indicator weight ÷ dimension total × 100.</div></div><div class="panel-b"><div class="barlist">' +
          E.lost.map(function (x) {
            return '<div class="barrow" style="grid-template-columns:minmax(160px,280px) 1fr 64px" data-tip="' + esc(x[4]) + '"><span class="lbl">' + esc(x[0]) + ' <small class="muted">' + esc(x[1]) + '</small></span>' +
              '<div class="meter-t"><div class="meter-f ' + (x[3] === 'missing' ? 'crit' : 'warn') + '" style="width:' + (100 * x[2] / mxl) + '%"></div></div><span class="num" style="text-align:right">−' + x[2].toFixed(1) + '</span></div>';
          }).join('') + '</div><div class="legend" style="margin-top:12px"><span><i class="k-crit"></i>Not disclosed</span><span><i style="background:var(--warning)"></i>Disclosed partially (generic, unquantified or index-only)</span></div></div></section>';
    } else if (tab === 'initiatives') {
      var ini = c.initiatives || [];
      body = '<div class="callout plain" style="margin-bottom:16px"><b>Company-reported initiatives.</b> Statements quoted from the company’s own report that name a sustainability project and a concrete quantity. Selected by fixed rules (initiative category + action + quantity); <b>not verified by Climactix</b> and not part of the score.</div>' +
        (ini.length ? '<div class="grid">' + ini.map(function (x) {
          return '<section class="panel c6"><div class="panel-b"><div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px"><span class="chip acc">' + esc(x.category) + '</span><span class="chip dot ' + (x.status === 'delivered' ? 'ok' : 'warn') + '">' + (x.status === 'delivered' ? 'Delivered' : 'Planned / committed') + '</span></div>' +
            '<p style="margin:0 0 8px;line-height:1.55">“' + esc(x.text) + '”</p>' + pageLink(c, x.page, 'Source: p. ' + x.page) + '</div></section>';
        }).join('') + '</div>' : '<section class="panel"><div class="empty">No quantified initiative statements met the selection rules in this report.</div></section>');
    } else if (tab === 'lens') {
      var lensCard = function (k) {
        var L = E.lenses[k];
        return '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>' + esc(L.title) + '</h3><div class="sub">' + esc(L.question) + '</div></div><div class="panel-b">' +
          '<div class="barrow" style="grid-template-columns:200px 1fr 56px;margin-bottom:16px"><span class="lbl"><b>Disclosure readiness</b></span>' + X.meter(Math.round(L.readiness)) + '<span></span></div>' +
          '<div class="grid" style="margin-bottom:0"><div class="c6"><h4 style="margin:0 0 8px">What the report evidences (' + L.supports.length + ')</h4>' +
            (L.supports.length ? L.supports.map(function (x) { return '<div style="margin-bottom:10px"><span class="chip dot ok">' + esc(x[0]) + '</span> ' + pageLink(c, x[3]) + '<div class="note">' + esc(x[1]) + '</div></div>'; }).join('') : '<p class="note">Nothing in this lens is fully evidenced.</p>') +
          '</div><div class="c6"><h4 style="margin:0 0 8px">Due-diligence questions (' + L.diligence.length + ')</h4>' +
            (L.diligence.length ? L.diligence.map(function (x) { return '<div style="margin-bottom:10px"><span class="chip dot ' + (x[3] > 0 ? 'warn' : '') + '">' + esc(x[0]) + (x[3] > 0 ? ' · partial' : ' · not disclosed') + '</span><div style="margin-top:4px"><b>' + esc(x[2]) + '</b></div><div class="note">' + esc(x[1]) + '</div></div>'; }).join('') : '<p class="note">No open questions from the disclosures in this lens.</p>') +
          '</div></div></div></section>';
      };
      body = '<div class="callout" style="margin-bottom:16px"><b>Why would a bank lend, an insurer price lower, or an investor invest?</b> These views show which disclosures each institution relies on, why they matter, what this report evidences (with page) and what remains a due-diligence question. ' + esc(E.lens_note) + '</div>' +
        lensCard('lender') + lensCard('insurer') + lensCard('investor');
    } else if (tab === 'frameworks') {
      var F = E.frameworks, order = ['TCFD', 'IFRS S2', 'ESRS', 'GRI', 'BRSR'];
      body = '<div class="callout plain" style="margin-bottom:16px"><b>Two different questions.</b> <i>Declared</i> — does the report say it follows the framework (page cited)? <i>Evidenced</i> — how many of the framework’s requirements does Climactix actually find disclosed, using a topic-level crosswalk of its 63 indicators to each framework.</div>' +
        '<section class="panel" style="margin-bottom:16px"><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Framework</th><th>Declared in report</th><th>Coverage (evidenced)</th><th class="r">Fully</th><th class="r">Partly</th><th class="r">Missing</th></tr></thead><tbody>' +
          order.map(function (k) { var f = F[k]; return '<tr class="click" data-fw="' + k + '"><td><b>' + k + '</b></td><td>' + (f.declared ? '<span class="chip dot ok">Declared</span> ' + pageLink(c, f.declared_page) : '<span class="chip dot">Not declared</span>') + '</td><td>' + X.meter(Math.round(f.coverage)) + '</td><td class="n">' + f.evidenced + '</td><td class="n">' + f.partial + '</td><td class="n">' + f.missing + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>' +
        '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>TCFD — the 11 recommended disclosures</h3><div class="sub">' + E.tcfd.filter(function (t) { return t.status === 'evidenced'; }).length + ' of 11 fully evidenced in this report.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
          E.tcfd.map(function (t) { return '<tr><td style="white-space:nowrap"><b>' + esc(t.code) + '</b></td><td>' + esc(t.text) + '</td><td>' + statusChip(t.status === 'evidenced' ? 'disclosed' : t.status === 'partial' ? 'referenced_only' : 'not_found').replace('Index reference only', 'Partly evidenced') + '</td><td class="r">' + (t.pages.map(function (pg) { return pageLink(c, pg); }).join(' ') || '—') + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>' +
        '<section class="panel"><div class="panel-h"><h3>Requirement-level crosswalk · ' + esc(ui.fw || 'ESRS') + '</h3><div class="sub">Select a framework above to switch.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Requirement</th><th>Climactix indicator</th><th>Credit</th><th class="r">Page</th></tr></thead><tbody>' +
          F[ui.fw || 'ESRS'].rows.map(function (r) { return '<tr><td><b>' + esc(r[1]) + '</b></td><td>' + esc(r[0]) + '</td><td>' + credit(r[2]) + '</td><td class="r">' + pageLink(c, r[3]) + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>';
    } else if (tab === 'score') {
      body = '<div class="grid"><section class="panel c7"><div class="panel-h"><h3>Score by dimension</h3><div class="sub">Each row sums to 100: score earned, partial-disclosure deduction and missing-data penalty (a transparency penalty, never zero emissions).</div></div><div class="panel-b"><div class="barlist">' +
        DATA.meta.dimensions.map(function (d) {
          var v = c.dims[d.id], sec = DATA.sectorBy[c.sector_id];
          return '<div class="barrow" style="grid-template-columns:minmax(120px,190px) 1fr 56px"><span class="lbl">' + esc(d.name) + ' <small class="muted">' + Math.round(d.weight * 100) + '%</small></span>' +
            '<div class="ri-dec" data-tip="Earned ' + v.score + ' · partial deduction ' + v.partial + ' · missing-data penalty ' + v.missing + ' · sector average ' + sec.dims[d.id] + '"><i class="e" style="width:' + v.score + '%"></i><i class="p" style="width:' + v.partial + '%"></i><i class="m" style="width:' + v.missing + '%"></i><b style="left:' + sec.dims[d.id] + '%"></b></div><span class="num" style="text-align:right">' + v.score.toFixed(1) + '</span></div>';
        }).join('') + '</div><div class="legend" style="margin-top:12px"><span><i class="k-acc"></i>Earned</span><span><i style="background:var(--accent-tint)"></i>Partial-disclosure deduction</span><span><i style="background:var(--track)"></i>Missing-data penalty</span><span><i style="background:var(--text);width:2px"></i>Sector average</span></div></div></section>' +
        '<section class="panel c5"><div class="panel-h"><h3>Confidence and completeness</h3></div><div class="panel-b"><table class="tbl"><tbody>' +
          '<tr><td>Data completeness</td><td class="n">' + s.completeness + '%</td></tr><tr><td>Quantified indicators with a figure</td><td class="n">' + s.quantitative + '%</td></tr>' +
          Object.keys(s.confidence_components).map(function (k) { return '<tr><td class="muted">' + esc(k.replace(/_/g, ' ')) + '</td><td class="n">' + Math.round(s.confidence_components[k] * 100) + '%</td></tr>'; }).join('') +
          '<tr><td><b>Confidence</b></td><td class="r">' + confChip(s) + '</td></tr></tbody></table></div></section></div>' +
        '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Missing disclosures (' + c.missing.length + ')</h3><div class="sub">Not found in this report. Each is a transparency gap, not evidence of poor performance.</div></div><div class="panel-b">' +
          (c.missing.length ? c.missing.map(function (m) { return '<span class="chip" style="margin:0 6px 6px 0">' + esc(m) + '</span>'; }).join('') : '<p class="note">Every scored indicator is at least partly disclosed.</p>') + '</div></section>' +
        '<section class="panel"><div class="panel-h"><h3>Indicator evidence</h3><div class="sub">Credit earned, its basis, and the page in the official report.</div></div>' + indRows(['environmental', 'climate_risk', 'social', 'governance', 'supply_chain', 'decarbonisation', 'assurance']) + '</section>';
    } else if (tab === 'environment') {
      body = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Environmental figures</h3><div class="sub">Analyst-verified figures were checked against the cited table row. Auto-extracted figures are machine-read and unreviewed.</div></div><div class="panel-b flush tblw">' +
        (c.metrics.length ? '<table class="tbl"><thead><tr><th>Metric</th><th class="r">Value</th><th>As reported</th><th>Year</th><th>Status</th><th class="r">Page</th></tr></thead><tbody>' + c.metrics.map(function (m) {
          return '<tr><td><span class="co" style="font-weight:500">' + esc(m.label) + (m.note ? '<small>' + esc(m.note) + '</small>' : '') + '</span></td><td class="n">' + compact(m.value) + ' <small class="muted">' + esc(m.unit) + '</small></td><td class="muted">' + esc(m.reported) + '</td><td>' + (m.fy ? 'FY' + m.fy : '—') + '</td><td>' + (m.status === 'analyst_verified' ? '<span class="chip dot ok">Analyst-verified</span>' : '<span class="chip dot acc">Auto-extracted</span>') + '</td><td class="r">' + pageLink(c, m.page) + '</td></tr>';
        }).join('') + '</tbody></table>' : '<div class="empty">Environmental disclosures were located, but no figure could be isolated with enough confidence to publish. See the indicator evidence below.</div>') + '</div></section>' +
        '<section class="panel">' + indRows(['environmental']) + '</section>';
    } else if (tab === 'climate') {
      var cl = c.climate;
      body = '<div class="grid">' + [['Physical risk', cl.physical, 'Hazards named: ' + (cl.hazards.join(', ') || 'none identified')], ['Transition risk', cl.transition, 'Drivers: ' + (cl.drivers.join(', ') || 'none identified')], ['Scenario analysis', cl.scenario, 'Scenarios: ' + (cl.scenarios.join(', ') || 'none referenced')], ['Financial impact', cl.financial, 'Quantified financial effects of climate risk']].map(function (b) {
        return '<section class="panel c3"><div class="panel-b"><div class="kpi-l">' + b[0] + '</div><div style="margin:8px 0">' + statusChip(b[1]) + '</div><div class="note">' + esc(b[2]) + '</div></div></section>'; }).join('') + '</div>' +
        '<section class="panel">' + indRows(['climate_risk', 'decarbonisation']) + '</section>';
    } else if (tab === 'gov') {
      body = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Governance & accountability · Social · Supply chain</h3></div>' + indRows(['governance', 'social', 'supply_chain']) + '</section>' +
        '<section class="panel"><div class="panel-h"><h3>' + esc(c.sector) + ' materiality indicators</h3><div class="sub">Sector-specific disclosures used for benchmarking; not part of the cross-sector score.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
        c.module.map(function (m) { return '<tr><td>' + esc(m[1]) + '</td><td>' + statusChip(m[2]) + '</td><td class="r">' + pageLink(c, m[3]) + '</td></tr>'; }).join('') + '</tbody></table></div></section>';
    } else {
      body = '<section class="panel"><div class="panel-b"><table class="tbl"><tbody>' +
        '<tr><td>Document</td><td>' + esc(c.report.type) + ' · ' + esc(c.report.fy) + ' · ' + (c.report.pages || '—') + ' pages</td></tr>' +
        '<tr><td>Official source</td><td>' + (c.report.url ? '<a class="linkbtn" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">' + esc(c.report.url.length > 90 ? c.report.url.slice(0, 90) + '…' : c.report.url) + '</a>' : '—') + '</td></tr>' +
        '<tr><td>Retrieved</td><td>' + esc(c.report.retrieved || '—') + '</td></tr><tr><td>Integrity</td><td class="muted" style="font-size:12px">SHA-256 ' + esc(c.report.sha256 || '—') + '</td></tr>' +
        '<tr><td>Document scope</td><td>' + esc(c.scope.scope) + '</td></tr></tbody></table><p class="note" style="margin-top:12px">' + esc(DATA.meta.source_note) + '</p></div></section>';
    }
    return head + scoped(c) + hero + tabs + body;
  };

  S.sectors = function (ctx) {
    var q = ctx.query, dims = DATA.meta.dimensions;
    if (!q.s) {
      return '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Sector × dimension heatmap</h3><div class="sub">Average dimension score of scored companies in each sector. Select a sector for its benchmark.</div></div><div class="panel-b flush tblw"><table class="tbl heat"><thead><tr><th>Sector</th><th class="r">Average</th>' +
        dims.map(function (d) { return '<th style="text-align:center">' + DIM_SHORT[d.id] + '</th>'; }).join('') + '<th>Leader</th></tr></thead><tbody>' +
        DATA.sectors.map(function (s) { return '<tr class="click" data-go="ri/sectors?s=' + s.id + '"><td><span class="co">' + esc(s.name) + '<small>' + s.companies + ' companies</small></span></td><td class="n">' + s.average + '</td>' + dims.map(function (d) { return heatCell(s.dims[d.id]); }).join('') + '<td class="muted">' + esc(s.top[0]) + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>';
    }
    var s = DATA.sectorBy[q.s], peers = s.ranking.map(function (id) { return BY[id]; });
    return '<section class="panel" style="margin-bottom:16px"><div class="frow"><span>Sector</span>' + sectorPills(q.s, 'ri/sectors') + '</div></section>' +
      '<div class="callout plain" style="margin-bottom:16px"><b>' + esc(s.name) + '</b> · average ' + s.average + ' · median ' + s.median + ' · range ' + s.min + '–' + s.max + '. ' + esc(s.note) + '</div>' +
      '<div class="grid"><section class="panel c7"><div class="panel-h"><h3>Company ranking</h3></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th class="r">#</th><th>Company</th><th class="r">Score</th><th>Grade</th><th>Confidence</th><th>Period</th></tr></thead><tbody>' +
        peers.map(function (c, i) { return '<tr class="click" data-go="ri/company?c=' + c.id + '"><td class="muted r">' + (i + 1) + '</td><td><span class="co">' + esc(c.name) + '<small>' + esc(c.report.type) + '</small></span></td><td class="n">' + c.score.overall.toFixed(1) + '</td><td>' + grd(c.score) + '</td><td>' + confChip(c.score) + '</td><td class="muted">' + esc(c.report.fy) + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>' +
        C.card({ cls: 'c5', title: 'Sector dimension averages', sub: 'Average score per dimension within the sector.', evidence: 'Published data', evidenceKey: 'real', method: DATA.meta.label,
          body: C.hbars(dims.map(function (d) { return { label: DIM_SHORT[d.id], v: s.dims[d.id], tone: X.tone(s.dims[d.id]) }; }), { unit: '' }), source: 'Computed from ' + s.companies + ' companies’ latest reports.' }) + '</div>' +
      '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Peer heatmap</h3></div><div class="panel-b flush tblw"><table class="tbl heat"><thead><tr><th>Company</th>' + dims.map(function (d) { return '<th style="text-align:center">' + DIM_SHORT[d.id] + '</th>'; }).join('') + '</tr></thead><tbody>' +
        peers.map(function (c) { return '<tr class="click" data-go="ri/company?c=' + c.id + '"><td>' + esc(c.name) + '</td>' + dims.map(function (d) { return heatCell(c.dims[d.id].score); }).join('') + '</tr>'; }).join('') + '</tbody></table></div></section>' +
      '<div class="grid"><section class="panel c6"><div class="panel-h"><h3>Sector-specific materiality indicators</h3><div class="sub">Share of peers disclosing each indicator.</div></div><div class="panel-b"><div class="barlist">' +
        s.module.map(function (m) { return '<div class="barrow" data-tip="' + esc(m[3].join(', ') || 'No peer disclosed') + '"><span class="lbl">' + esc(m[0]) + '</span>' + X.meter(Math.round(m[2]), 'acc') + '<span class="num">' + m[1] + '/' + s.companies + '</span></div>'; }).join('') + '</div></div></section>' +
      '<section class="panel c6"><div class="panel-h"><h3>Largest disclosure gaps</h3><div class="sub">Indicators the fewest peers disclose.</div></div><div class="panel-b"><div class="barlist">' +
        s.gaps.slice(0, 10).map(function (g) { return '<div class="barrow"><span class="lbl" title="' + esc(g[1]) + '">' + esc(g[0]) + '</span>' + X.meter(Math.round(g[3]), 'acc') + '<span class="num">' + g[2] + '/' + s.companies + '</span></div>'; }).join('') + '</div></div></section></div>';
  };

  S.investor = function (ctx) {
    var q = ctx.query, ui = ctx.ui; ui.view = ui.view || 'transition';
    var R = '<span class="chip" data-tip="As published by the company in the cited report.">Reported</span>', Dv = '<span class="chip acc" data-tip="Climactix analytical assessment computed from the report. Not investment advice or a credit view.">Derived</span>';
    var list = scored().filter(function (c) { return !q.s || c.sector_id === q.s; }).sort(function (a, b) { return b.score.overall - a.score.overall; });
    var I = function (c, k) { return c.ind.filter(function (r) { return r[0] === k; })[0]; };
    var rows;
    if (ui.view === 'transition') {
      rows = '<thead><tr><th>Company</th><th>Disclosure quality ' + Dv + '</th><th class="r">Transition prep. ' + Dv + '</th><th>Net zero ' + R + '</th><th class="r">Scope 1 ' + R + '</th><th class="r">Scope 2 ' + R + '</th><th class="r">Scope 3 ' + R + '</th><th>Green finance ' + Dv + '</th></tr></thead><tbody>' + list.map(function (c) {
        var g = ['green_finance', 'climate_capex'].filter(function (k) { return I(c, k)[3] > 0; });
        return '<tr class="click" data-go="ri/company?c=' + c.id + '"><td><span class="co">' + esc(c.name) + '<small>' + esc(c.sector) + ' · ' + esc(c.report.fy) + '</small></span></td><td><span class="num">' + c.score.overall.toFixed(1) + '</span> ' + grd(c.score) + '</td><td class="n">' + Math.round(c.dims.decarbonisation.score) + '</td><td>' + (c.targets.net_zero || '<span class="muted">Not disclosed</span>') + '</td>' +
          '<td class="r">' + ghg(c, 'scope1') + '</td><td class="r">' + ghg(c, 'scope2', ['scope2_market', 'scope2', 'scope2_location']) + '</td><td class="r">' + ghg(c, 'scope3') + '</td><td class="muted" style="font-size:12px">' + (g.length === 2 ? 'Green finance and climate capex' : g.length ? 'Partial' : 'Not disclosed') + '</td></tr>'; }).join('') + '</tbody>';
    } else if (ui.view === 'risk') {
      rows = '<thead><tr><th>Company</th><th class="r">Climate risk ' + Dv + '</th><th>Physical risk ' + R + '</th><th>Scenarios ' + R + '</th><th class="r">Governance ' + Dv + '</th><th>Governance gaps ' + Dv + '</th><th class="r">Supply chain ' + Dv + '</th></tr></thead><tbody>' + list.map(function (c) {
        var gaps = ['esg_committee', 'esg_remuneration', 'climate_governance', 'board_independence', 'anti_corruption', 'whistleblower'].filter(function (k) { return I(c, k)[3] === 0; }).map(function (k) { return I(c, k)[1]; });
        return '<tr class="click" data-go="ri/company?c=' + c.id + '"><td><span class="co">' + esc(c.name) + '<small>' + esc(c.sector) + '</small></span></td><td class="n">' + Math.round(c.dims.climate_risk.score) + '</td><td class="muted" style="font-size:12px">' + (c.climate.hazards.join(', ') || 'None named') + '</td><td class="muted" style="font-size:12px">' + (c.climate.scenarios.join(', ') || 'None') + '</td><td class="n">' + Math.round(c.dims.governance.score) + '</td><td class="muted" style="font-size:12px">' + (gaps.join('; ') || 'None') + '</td><td class="n">' + Math.round(c.dims.supply_chain.score) + '</td></tr>'; }).join('') + '</tbody>';
    } else {
      rows = '<thead><tr><th>Company</th><th>Document scope</th><th>Assurance ' + R + '</th><th>Confidence ' + Dv + '</th><th class="r">Completeness ' + Dv + '</th><th>Consistency flags ' + Dv + '</th></tr></thead><tbody>' + list.map(function (c) {
        return '<tr class="click" data-go="ri/company?c=' + c.id + '"><td><span class="co">' + esc(c.name) + '<small>' + esc(c.sector) + '</small></span></td><td class="muted" style="font-size:12px">' + esc(c.scope.scope) + '</td><td class="muted" style="font-size:12px">' + (c.assurance.level ? esc(c.assurance.level) + (c.assurance.providers.length ? '<br>' + esc(c.assurance.providers.join(', ')) : '') : 'Not found') + '</td><td>' + confChip(c.score) + '</td><td class="n">' + c.score.completeness + '%</td><td style="font-size:12px">' +
          (c.flags.filter(function (f) { return f[0] !== 'info'; }).map(function (f) { return '• ' + esc(f[1]); }).join('<br>') || '<span class="muted">None</span>') + '</td></tr>'; }).join('') + '</tbody>';
    }
    return '<div class="callout" style="margin-bottom:16px"><b>Reading this screen.</b> ' + R + ' columns are statements and figures as published by the company (page-referenced). ' + Dv + ' columns are Climactix analytical assessments under methodology ' + esc(DATA.meta.methodology) + '. Not investment advice, a credit opinion or an underwriting view.</div>' +
      '<section class="panel"><div class="frow"><span>View</span><div class="seg" role="group">' + [['transition', 'Disclosure & transition'], ['risk', 'Climate risk & governance'], ['reliability', 'Data reliability']].map(function (v) { return '<button data-iv="' + v[0] + '" aria-pressed="' + (ui.view === v[0]) + '">' + v[1] + '</button>'; }).join('') + '</div></div>' +
      '<div class="frow"><span>Sector</span>' + sectorPills(q.s, 'ri/investor') + '</div><div class="panel-b flush tblw"><table class="tbl">' + rows + '</table></div></section>';
  };

  S.compare = function (ctx) {
    var q = ctx.query, sel = (q.c || 'holcim,ultratech-cement,tata-steel').split(',').filter(function (id) { return BY[id] && BY[id].score; }).slice(0, 6);
    var cs = sel.map(function (id) { return BY[id]; }), dims = DATA.meta.dimensions;
    var pills = '<div class="pills" role="group" aria-label="Companies">' + scored().slice().sort(function (a, b) { return a.name.localeCompare(b.name); }).map(function (c) {
      var onSel = sel.indexOf(c.id) !== -1, next = onSel ? sel.filter(function (x) { return x !== c.id; }) : sel.length >= 6 ? sel : sel.concat(c.id);
      return '<button class="pill" data-go="ri/compare?c=' + next.join(',') + '" aria-pressed="' + onSel + '">' + esc(c.name) + '</button>'; }).join('') + '</div>';
    if (cs.length < 2) return '<section class="panel"><div class="frow"><span>Companies (' + cs.length + '/6)</span>' + pills + '</div><div class="empty">Select at least two companies.</div></section>';
    var periods = cs.map(function (c) { return c.report.fy; }).filter(function (v, i, a) { return a.indexOf(v) === i; });
    var row = function (label, fn) { return '<tr><td class="muted">' + label + '</td>' + cs.map(function (c) { return '<td>' + fn(c) + '</td>'; }).join('') + '</tr>'; };
    var sub = function (label) { return '<tr><td colspan="' + (cs.length + 1) + '" style="background:var(--card-2);font-weight:600">' + label + '</td></tr>'; };
    return '<section class="panel" style="margin-bottom:16px"><div class="frow"><span>Companies (' + cs.length + '/6)</span>' + pills + '</div></section>' +
      (periods.length > 1 ? '<div class="callout plain" style="margin-bottom:16px"><b>Reporting periods differ</b> (' + esc(periods.join(', ')) + '). Disclosure-quality scores are comparable; reported figures are not period-aligned.</div>' : '') +
      '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>ESG dimension comparison</h3></div><div class="panel-b flush tblw"><table class="tbl heat"><thead><tr><th>Company</th><th class="r">Score</th>' + dims.map(function (d) { return '<th style="text-align:center">' + DIM_SHORT[d.id] + '</th>'; }).join('') + '</tr></thead><tbody>' +
        cs.map(function (c) { return '<tr><td>' + esc(c.name) + '</td><td class="n">' + c.score.overall.toFixed(1) + '</td>' + dims.map(function (d) { return heatCell(c.dims[d.id].score); }).join('') + '</tr>'; }).join('') + '</tbody></table></div></section>' +
      '<section class="panel"><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th></th>' + cs.map(function (c) { return '<th><button class="linkbtn" data-go="ri/company?c=' + c.id + '">' + esc(c.name) + '</button><div class="note">' + esc(c.sector) + ' · ' + esc(c.report.fy) + '</div></th>'; }).join('') + '</tr></thead><tbody>' +
        sub('Climactix Scores') + row('Overall', function (c) { return '<b class="num">' + c.score.overall.toFixed(1) + '</b> ' + grd(c.score); }) +
        SCORE_NAMES.map(function (n) { return row(n[1], function (c) { return X.meter(Math.round(c.score.scores[n[0]])); }); }).join('') +
        row('Data completeness', function (c) { return c.score.completeness + '%'; }) + row('Confidence', function (c) { return confChip(c.score); }) + row('Missing disclosures', function (c) { return c.missing.length; }) +
        sub('Reported emissions (as published)') + row('Scope 1', function (c) { return ghg(c, 'scope1'); }) + row('Scope 2', function (c) { return ghg(c, 'scope2', ['scope2_market', 'scope2', 'scope2_location']); }) + row('Scope 3', function (c) { return ghg(c, 'scope3'); }) +
        sub('Targets') + row('Net-zero year', function (c) { return c.targets.net_zero || '<span class="muted">Not disclosed</span>'; }) +
        row('Interim targets', function (c) { return c.targets.interim.slice(0, 2).map(function (t) { return t.reduction_pct + '% by ' + t.target_year + (t.base_year ? ' vs ' + t.base_year : ''); }).join('<br>') || '<span class="muted">Not disclosed</span>'; }) +
        sub('Climate risk disclosure') + row('Physical risk', function (c) { return statusChip(c.climate.physical); }) + row('Transition risk', function (c) { return statusChip(c.climate.transition); }) + row('Scenario analysis', function (c) { return statusChip(c.climate.scenario) + '<div class="note">' + esc(c.climate.scenarios.join(', ')) + '</div>'; }) +
        sub('Governance and assurance') + row('Governance score', function (c) { return X.meter(Math.round(c.dims.governance.score)); }) + row('Assurance', function (c) { return c.assurance.level ? esc(c.assurance.level) : '<span class="muted">Not found</span>'; }) +
        row('Frameworks', function (c) { return '<span style="font-size:12px">' + esc(c.frameworks.map(function (f) { return f[0]; }).join(', ')) + '</span>'; }) +
      '</tbody></table></div></section>';
  };

  S.method = function () {
    return '<div class="callout" style="margin-bottom:16px"><b>What the score measures.</b> ' + esc(DATA.meta.label) + ' A company that reports high emissions completely and with assurance scores well; reported performance is shown beside the score and never enters it.</div>' +
      '<div class="grid">' + C.card({ cls: 'c6', title: 'Dimensions and weights', sub: 'Eight dimensions, weighted as in the Climactix methodology.', evidence: 'Methodology', evidenceKey: 'real', method: DATA.meta.methodology,
        body: C.hbars(DATA.meta.dimensions.map(function (d) { return { label: d.name, v: Math.round(d.weight * 100), tone: 'acc', tip: Math.round(d.weight * 100) + '% of the overall score' }; }), { unit: '%' }), source: esc(DATA.meta.methodology) }) +
      '<section class="panel c6"><div class="panel-h"><h3>Rules</h3></div><div class="panel-b"><ul style="margin:0;padding-left:18px;line-height:1.7">' +
        ['Each indicator earns credit for evidence quality: a reported figure earns full credit, a quantified statement full credit, a passing mention partial credit, an index reference token credit.',
         'Each indicator counts once — report length and repetition earn nothing.',
         'Missing disclosures are itemised as a separate missing-data penalty, never treated as zero emissions or poor performance.',
         'GHG figures are published only after analyst verification against the cited table row; other figures are labelled auto-extracted.',
         'Confidence (text quality, evidence strength, verification, recency, assurance) is reported beside the score, not inside it.',
         'Grades: ' + DATA.meta.bands.map(function (b) { return b.grade + (b.min ? ' ≥' + b.min : ' below 35'); }).join(' · ') + '.'].map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') +
      '</ul></div></section></div>' +
      '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Indicator credit (0 – 1)</h3></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Indicator type</th><th>Full credit</th><th>Partial credit</th><th>None</th></tr></thead><tbody>' +
        '<tr><td>Quantitative (e.g. Scope 1, water)</td><td>Figure isolated from the report — 1.0</td><td>Figure near the disclosure but not isolated — 0.8 · mentioned without a figure — 0.45 · GRI/ESRS index reference only — 0.2</td><td>Not found — 0</td></tr>' +
        '<tr><td>Narrative (e.g. physical risk, ESG committee)</td><td>Disclosure with a quantified statement — 1.0</td><td>Generic or passing mention — 0.6 · index reference only — 0.3</td><td>Not found — 0</td></tr>' +
        '<tr><td>Target (net zero, interim)</td><td>Dated, with % and base year — 1.0</td><td>Dated % without base year — 0.7 · ambition without quantification — 0.4</td><td>Not found — 0</td></tr>' +
        '<tr><td>Assurance level</td><td>Reasonable — 1.0</td><td>Mixed — 0.9 · limited — 0.7 · level unspecified — 0.4</td><td>No statement — 0</td></tr>' +
      '</tbody></table></div></section>' +
      '<section class="panel"><div class="panel-h"><h3>Formulas</h3></div><div class="panel-b"><table class="tbl"><tbody>' +
        '<tr><td>Dimension score</td><td>100 × Σ(indicator weight × credit) ÷ Σ indicator weight</td></tr>' +
        '<tr><td>Overall Climactix Score</td><td>Σ(dimension weight × dimension score), bounded 1–100</td></tr>' +
        '<tr><td>Points an indicator can lose</td><td>dimension weight × indicator weight ÷ dimension total × 100 × (1 − credit) — summed over all indicators this equals 100 − score</td></tr>' +
        '<tr><td>Climate intelligence</td><td>(20 × Climate Risk + 10 × Decarbonisation) ÷ 30</td></tr>' +
        '<tr><td>Disclosure transparency</td><td>0.5 × completeness + 0.3 × share of quantitative indicators with a figure + 0.2 × framework score</td></tr>' +
        '<tr><td>Confidence</td><td>20% text-layer coverage + 30% evidence strength + 25% GHG figures verified + 15% data recency + 10% assurance (reported beside the score)</td></tr>' +
        '<tr><td>Peer percentile</td><td>Share of sector (or repository) companies with a lower score</td></tr>' +
      '</tbody></table></div></section>';
  };

  X.view('ri', function (ctx) {
    var sec = S[ctx.param] ? ctx.param : 'database';
    var head = X.pageHead('Module 11 · Report intelligence', 'Sustainability report intelligence',
      'Real published reports from ' + (DATA ? DATA.meta.totals.companies : 53) + ' companies across 10 sectors, scored for disclosure quality with page-level evidence from each official PDF.',
      '<button class="btn primary" data-go="ri/company">Open a company</button><button class="btn" data-go="ri/compare">Compare companies</button>');
    var tabs = '<div class="tabs" role="tablist">' + TABS.map(function (t) { return '<button role="tab" data-go="ri/' + t[0] + '" aria-selected="' + (sec === t[0]) + '">' + t[1] + '</button>'; }).join('') + '</div>';
    if (!DATA) {
      ctx.root.innerHTML = head + tabs + '<section class="panel"><div class="empty">' + (failed ? 'The report dataset could not be loaded (' + esc(failed.message) + '). <button class="linkbtn" data-go="ri/' + sec + '">Try again</button>' : 'Loading published report data…') + '</div></section>';
      if (failed) { loading = null; failed = null; }
      load().then(function () { if (location.hash.indexOf('#/ri') === 0) ctx.rerender(); }).catch(function () { if (location.hash.indexOf('#/ri') === 0) ctx.rerender(); });
      return;
    }
    ctx.root.innerHTML = head + tabs + S[sec](ctx);
    on(ctx.root, 'input', '[data-find]', function (t) {
      ctx.ui.find = t.value; var pos = t.selectionStart; ctx.rerender();
      var n = document.querySelector('[data-find]'); if (n) { n.focus(); try { n.setSelectionRange(pos, pos); } catch (e) {} }
    });
    on(ctx.root, 'change', '[data-sort]', function (t) { ctx.ui.sort = t.value; ctx.rerender(); });
    on(ctx.root, 'change', '[data-co]', function (t) { X.go('ri/company?c=' + t.value); });
    on(ctx.root, 'click', '[data-ctab]', function (t) { ctx.ui.tab = t.getAttribute('data-ctab'); X.replaceQuery({ c: ctx.query.c || ctx.ui.last, t: ctx.ui.tab }); ctx.rerender(); });
    on(ctx.root, 'click', '[data-iv]', function (t) { ctx.ui.view = t.getAttribute('data-iv'); ctx.rerender(); });
    on(ctx.root, 'click', '[data-fw]', function (t) { ctx.ui.fw = t.getAttribute('data-fw'); ctx.rerender(); });
  });
})();
