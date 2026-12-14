/* ════════════════════════════════════════════════════════════════════
   CLIMACTIX TERMINAL — CLIMATE INTELLIGENCE OS (published data) · 1/2
   Shared company context + Profile (CIS), PRISM™, ORBIT™, VECTOR™.

   Every product reads the same company record (repository company ID,
   carried in ?c=). Values are tagged by kind so reported, verified,
   external, sector-estimate, modelled and missing data never mix:
     Verified · Auto-extracted · External dataset · Sector estimate ·
     Modelled · Assumption · Not available / Not disclosed
   Data: terminal-intel-data.json via window.CXOS (terminal-os-model.js).
   ════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var X = window.CXT, C = window.CXChart, M = window.CXOS, esc = X.esc;
  var DEFAULT_CO = 'tata-steel';
  var PRODUCTS = [
    ['intel', 'Profile', 'Climate Intelligence Score and product summary'],
    ['prism', 'PRISM™', 'Disclosure & credibility'], ['orbit', 'ORBIT™', 'Climate risk'], ['vector', 'VECTOR™', 'Scenarios'],
    ['ledger', 'LEDGER™', 'Financial'], ['atlas', 'ATLAS™', 'Value chain'], ['pulse', 'PULSE™', 'Portfolio'],
    ['signal', 'SIGNAL™', 'Regulatory'], ['nexus', 'NEXUS™', 'Data & lineage'], ['impactintel', 'Impact', 'Company impact intelligence and sector benchmark'], ['brief', 'Brief', 'Decision brief']];

  /* ── shared helpers (exported on window.CXOSV for part 2) ─────── */
  var KIND = {
    verified: ['ok', 'Verified', 'Analyst-verified: the value appears verbatim on the cited row of the company’s report.'],
    analyst_verified: ['ok', 'Verified', 'Analyst-verified: the value appears verbatim on the cited row of the company’s report.'],
    reported: ['ok', 'Reported', 'As published by the company in the cited report, verified by Climactix.'],
    in_report: ['acc', 'Evidence in report', 'Supported by specific or quantitative content in the report; not independently verified.'],
    auto_extracted: ['warn', 'Auto-extracted', 'Pattern-matched from the report and not yet reviewed by an analyst.'],
    report: ['acc', 'Report disclosure', 'Credit for a disclosure located in the report.'],
    external: ['acc', 'External dataset', 'From a dated external dataset (ND-GAIN, ECB). Country-level context, not company data.'],
    methodology: ['', 'Sector estimate', 'Climactix sector-level judgement for a typical company in this business. Not a company fact.'],
    modelled: ['mod', 'Modelled', 'Computed under stated assumptions. Not a forecast and not a reported figure.'],
    calculated: ['acc', 'Calculated', 'Arithmetic on verified reported figures.'],
    assumption: ['mod', 'Assumption', 'A user-editable modelling assumption.'],
    located: ['warn', 'In report · not isolated', 'Disclosed in the report, but the figure could not be isolated and verified.'],
    not_available: ['', 'Not available', 'Not available from the report or connected datasets. Never treated as zero.'],
    not_disclosed: ['', 'Not disclosed', 'Not found in the report. Never treated as zero or as poor performance.'],
    proxy: ['warn', 'Proxy only', 'Only a coarse proxy is available.'],
    available: ['ok', 'Available', 'Available from verified or connected data.'],
    partial: ['warn', 'Partial', 'Only part of the required input is available.'],
    missing: ['', 'Missing', 'Not available from the report or connected datasets.']
  };
  function kind(k, label) { var d = KIND[k] || ['', k]; return '<span class="chip dot os-k ' + d[0] + '" data-tip="' + esc(d[2] || '') + '">' + esc(label || d[1]) + '</span>'; }
  var CLAIM = { verified: 'ok', in_report: 'acc', insufficient: 'warn', contradictory: 'crit', not_disclosed: '', not_applicable: '' };
  function claimChip(c) { return '<span class="chip dot ' + CLAIM[c.status] + '" data-tip="' + esc(c.why) + '">' + esc(c.status_label) + '</span>'; }
  function riskTone(v) { return v == null ? 'mut' : v >= 60 ? 'crit' : v >= 40 ? 'warn' : 'pos'; }
  function riskMeter(v) { return X.meter(v == null ? null : Math.round(v), riskTone(v)); }
  function plink(c, page, label) {
    if (!page) return '<span class="muted">—</span>';
    return c.report.url ? '<a class="linkbtn" href="' + esc(c.report.url) + '#page=' + page + '" target="_blank" rel="noopener" data-tip="Opens the company’s official report at page ' + page + '.">' + (label || 'p. ' + page) + '</a>' : 'p. ' + page;
  }
  function gradeOf(c) { return c.cis.rated ? X.grade({ grade: c.cis.grade, label: 'Climate Intelligence grade' }) : '<span class="grade" data-tip="Not rated: ' + esc(c.cis.not_rated_reason || '') + '">NR</span>'; }
  function conf(c) {
    var b = c.cis.confidence_band, cls = b === 'High' ? 'acc' : b === 'Medium' ? 'warn' : '';
    return '<span class="chip dot ' + cls + '" data-tip="Confidence: weight-averaged data quality across all CIS indicators (verified 1.0, report 0.8, modelled 0.7, external 0.6, sector estimate 0.5; missing 0).">' + esc(b) + ' confidence · ' + c.cis.confidence + '</span>';
  }
  function kpi(cls, label, value, sub, chip) { return '<section class="panel kpi ' + cls + '"><div class="kpi-l"><span>' + label + '</span>' + (chip || '') + '</div><div class="kpi-v md num">' + value + '</div><div class="kpi-s">' + sub + '</div></section>'; }
  function on(root, type, sel, fn) { root.addEventListener(type, function (e) { var t = e.target.closest(sel); if (t && root.contains(t)) fn(t, e); }); }
  function companies() { return M.data().list.slice().sort(function (a, b) { return a.name.localeCompare(b.name); }); }

  function currentCompany(ctx) {
    var q = ctx.query.c || X.state.osCompany || DEFAULT_CO;
    if (!M.company(q)) q = DEFAULT_CO;
    X.state.osCompany = q;
    return M.company(q);
  }

  /* Header shared by all products: page head, company context, product switcher. */
  function shell(ctx, id, n, title, text, body, after) {
    var head = X.pageHead(n, title, text, '');
    if (!M.ready()) {
      var f = M.failed();
      ctx.root.innerHTML = head + '<section class="panel"><div class="empty">' + (f ? 'The intelligence dataset could not be loaded (' + esc(f.message) + '). <button class="linkbtn" data-go="' + id + '">Try again</button>' : 'Loading the Climactix intelligence dataset…') + '</div></section>';
      M.load().then(function () { if (location.hash.indexOf('#/' + id) === 0) ctx.rerender(); }, function () { if (location.hash.indexOf('#/' + id) === 0) ctx.rerender(); });
      return;
    }
    var c = currentCompany(ctx), d = M.data();
    var picker = '<select class="select" data-osco aria-label="Company" style="min-width:240px">' + companies().map(function (x) {
      return '<option value="' + x.id + '"' + (x.id === c.id ? ' selected' : '') + '>' + esc(x.name) + ' — ' + (x.cis.rated ? x.cis.grade + ' ' + x.cis.score : 'not rated') + '</option>';
    }).join('') + '</select>';
    var ctxbar = '<section class="panel os-ctx"><div class="os-ctx-r">' +
      '<div class="os-ctx-co">' + picker + '<span class="note">' + esc(c.subsector) + ' · ' + esc(c.country) + ' · ' + esc(c.report.type) + ' (' + esc(c.report.fy) + ')</span></div>' +
      '<div class="toolbar"><span class="os-cis" data-tip="' + esc('Climactix Score (' + c.cis.version + '): impact-driven, sector-weighted. ' + (c.impact && c.impact.category && c.impact.category.category ? 'Benchmark: ' + c.impact.category.category + (c.impact.category.provisional ? ' (provisional)' : '') + '.' : '')) + '">CIS ' + (c.cis.rated ? '<b class="num">' + c.cis.score + '</b>' : '<b>NR</b>') + gradeOf(c) + '</span>' + conf(c) +
      (c.report.url ? '<a class="btn sm" href="' + esc(c.report.url) + '" target="_blank" rel="noopener">Official report</a>' : '') + '</div></div>' +
      '<nav class="os-prod" aria-label="Climactix products">' + PRODUCTS.map(function (p) {
        return '<button type="button" data-go="' + p[0] + '?c=' + c.id + '" aria-current="' + (p[0] === id ? 'page' : 'false') + '" data-tip="' + esc(p[2]) + '">' + esc(p[1]) + '</button>';
      }).join('') + '</nav></section>';
    ctx.root.innerHTML = head + ctxbar + body(c, d);
    on(ctx.root, 'change', '[data-osco]', function (t) { X.state.osCompany = t.value; X.go(id + '?c=' + t.value); });
    if (after) after(c, d);
  }

  /* ════════════════════════════════════════════════════════════════
     12 · PROFILE — Climate Intelligence Score
     ════════════════════════════════════════════════════════════════ */
  var TYPE_LABEL = { performance: 'Performance', exposure: 'Exposure', preparedness: 'Preparedness', capacity: 'Capacity', disclosure: 'Disclosure' };
  function typeChips(d) {
    var t = {};
    d.indicators.forEach(function (x) { if (x.value != null) t[x.type] = 1; });
    return Object.keys(t).map(function (k) { return '<span class="chip os-t-' + k + '">' + TYPE_LABEL[k] + '</span>'; }).join(' ');
  }
  function tiles(c, d) {
    var v = M.simulate(c, M.defaults()).nz15, s3 = c.atlas.scope3;
    var t = [
      ['prism', 'PRISM™ · Credibility', c.prism.scores.greenwashing_risk == null ? '—' : c.prism.scores.greenwashing_band, 'Greenwashing screen · ' + (c.prism.scores.evidence_backed_pct == null ? 'no claims' : c.prism.scores.evidence_backed_pct + '% of claims evidenced')],
      ['orbit', 'ORBIT™ · Climate risk', Math.round(c.orbit.climate_risk_score) + '<small> / 100</small>', 'Physical ' + Math.round(c.orbit.physical.risk) + ' · transition ' + Math.round(c.orbit.transition.risk) + ' (higher = more risk)'],
      ['vector', 'VECTOR™ · Scenarios', v ? (v.at[2030].pct_ebitda != null ? M.pct(v.at[2030].pct_ebitda) : M.usd(v.at[2030].cost_usd)) : '—', v ? (v.at[2030].pct_ebitda != null ? 'of EBITDA · 1.5°C, 2030 (modelled)' : 'gross carbon cost · 1.5°C, 2030') : 'Verified Scope 1+2 not available'],
      ['ledger', 'LEDGER™ · Financial', c.fin.revenue ? M.usd(c.fin.revenue.usd, 1) : '—', c.fin.revenue ? 'Verified revenue FY' + c.fin.revenue.fy + (c.fin.ebitda ? ' · EBITDA verified' : '') : 'Revenue not verified from this report'],
      ['atlas', 'ATLAS™ · Value chain', s3.status === 'verified' ? M.tonnes(s3.value) : (s3.status === 'located' ? 'In report' : 'Not disclosed'), 'Scope 3' + (s3.share_of_total_pct != null ? ' · ' + s3.share_of_total_pct + '% of footprint' : '') + ' · ' + s3.categories_referenced + '/15 categories referenced'],
      ['pulse', 'PULSE™ · Portfolio', c.rank ? '#' + c.rank + '<small> of ' + d.universe.rated + '</small>' : 'NR', c.rank ? 'Rank by CIS among rated companies' : 'Not ranked: CIS not published'],
      ['signal', 'SIGNAL™ · Regulatory', c.signal.regulatory.length + '<small> instruments</small>', c.signal.alerts.length + ' disclosure alerts from the report (historical)'],
      ['nexus', 'NEXUS™ · Data', (c.nexus.quality_counts.verified || 0) + '<small> verified fields</small>', (c.nexus.quality_counts.auto_extracted || 0) + ' auto-extracted · ' + ((c.nexus.quality_counts.not_disclosed || 0) + (c.nexus.quality_counts.not_available || 0)) + ' not available']];
    return '<div class="grid os-tiles">' + t.map(function (x) {
      return '<button type="button" class="panel kpi c3 os-tile" data-go="' + x[0] + '?c=' + c.id + '"><div class="kpi-l"><span>' + x[1] + '</span><span class="os-go">Open →</span></div><div class="kpi-v md num">' + x[2] + '</div><div class="kpi-s">' + esc(x[3]) + '</div></button>';
    }).join('') + '</div>';
  }

  function profileView(ctx) {
    shell(ctx, 'intel', 'Module 12 · Climate Intelligence OS', 'Company climate intelligence',
      'One company, one record: its published report, verified figures and dated reference data flow into eight products and a consolidated Climate Intelligence Score.', function (c, d) {
      var s = c.cis, tab = ctx.query.t || 'profile';
      var hero = '<section class="panel" style="margin-bottom:16px"><div class="panel-b os-hero">' +
        '<div style="text-align:center">' + X.gauge(s.rated ? s.score : null, { size: 196, ticks: true, sub: s.rated ? 'Climate Intelligence Score' : 'Not rated', band: s.rated ? { grade: s.grade, label: 'Climate Intelligence grade' } : null }) +
        '<div style="margin-top:8px">' + conf(c) + '</div></div>' +
        '<div><h2 style="font-size:24px">' + esc(c.name) + '</h2><p class="note" style="margin:4px 0 12px">' + esc(c.subsector) + ' · ' + esc(c.hq) + ', ' + esc(c.country) + ' · company ID <code>' + esc(c.id) + '</code> · ' + esc(c.report.type) + ' ' + esc(c.report.fy) + ' <span class="chip real">Published data</span></p>' +
        (s.rated ? '' : '<div class="callout plain" style="margin-bottom:12px"><b>Not rated.</b> ' + esc(s.not_rated_reason) + ' Dimension scores below are shown for transparency; no overall score is published.</div>') +
        '<div class="grid" style="margin:0"><div class="c6"><div class="kpi-l"><span>Key positive factors</span></div><ul class="os-list">' + (s.positives.length ? s.positives.map(function (x) { return '<li><span class="chip os-t-' + x.type + '">' + TYPE_LABEL[x.type] + '</span> ' + esc(x.label) + ' <b class="num">' + Math.round(x.value) + '</b></li>'; }).join('') : '<li class="muted">None scoring 65 or above</li>') + '</ul></div>' +
        '<div class="c6"><div class="kpi-l"><span>Key risk factors</span></div><ul class="os-list">' + (s.risks.length ? s.risks.map(function (x) { return '<li><span class="chip os-t-' + x.type + '">' + TYPE_LABEL[x.type] + '</span> ' + esc(x.label) + ' <b class="num">' + Math.round(x.value) + '</b></li>'; }).join('') : '<li class="muted">None scoring below 50</li>') + '</ul></div></div>' +
        '<p class="note" style="margin-top:8px">' + esc(s.label) + ' Disclosure quality (Module 11 score ' + c.sri.overall + ', ' + c.sri.band + ') is shown for context and carries no weight. <button class="linkbtn" data-go="ri/company?c=' + c.id + '">Open the disclosure assessment</button> · <button class="linkbtn" data-go="impactintel?c=' + c.id + '">Open the impact report</button></p></div></div></section>';
      var tabs = '<div class="tabs" role="tablist">' + [['profile', 'Products'], ['score', 'Score breakdown'], ['method', 'Methodology']].map(function (t) {
        return '<button role="tab" data-go="intel?c=' + c.id + '&t=' + t[0] + '" aria-selected="' + (tab === t[0]) + '">' + t[1] + '</button>'; }).join('') + '</div>';
      var body;
      if (tab === 'score') {
        body = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Seven dimensions</h3><div class="sub">Higher = stronger climate position. A dimension is rated only if at least half of its indicator weight has data.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Dimension</th><th class="r">Weight</th><th>Score</th><th class="r">Coverage</th><th>Evidence types used</th><th>Status</th></tr></thead><tbody>' +
          s.dimensions.map(function (x) {
            return '<tr><td><b>' + esc(x.name) + '</b></td><td class="r">' + Math.round(x.weight * 100) + '%</td><td>' + X.meter(x.rated ? Math.round(x.score) : null) + '</td><td class="r">' + x.coverage + '%</td><td>' + typeChips(x) + '</td><td>' +
              (x.rated ? '<span class="chip dot ok">Rated</span>' : '<span class="chip dot" data-tip="Less than half of the indicator weight has data. Excluded — never scored as zero.">Insufficient data</span>') + '</td></tr>';
          }).join('') + '</tbody></table></div></section>' +
          s.dimensions.map(function (x) {
            return '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>' + esc(x.name) + '</h3><div class="sub">' + Math.round(x.weight * 100) + '% of the CIS · ' + (x.rated ? 'score ' + x.score : 'not rated') + '</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Indicator</th><th>Type</th><th class="r">Weight</th><th>Score</th><th>Data</th><th>Basis</th></tr></thead><tbody>' +
              x.indicators.map(function (i) {
                return '<tr><td><span class="co" style="font-weight:500">' + esc(i.label) + '<small>' + esc(i.source) + '</small></span></td><td><span class="chip os-t-' + i.type + '">' + TYPE_LABEL[i.type] + '</span></td><td class="r">' + (i.weight <= 1 ? Math.round(i.weight * 100) + '%' : i.weight) + (i.na ? ' <span class="chip dot" data-tip="Fewer than three comparable peers: excluded from coverage, still lowers confidence.">Benchmark limitation</span>' : '') + '</td><td>' + X.meter(i.value == null ? null : Math.round(i.value)) + '</td><td>' + kind(i.value == null ? 'not_available' : i.quality) + '</td><td class="note" style="max-width:420px">' + esc(i.basis) + '</td></tr>';
              }).join('') + '</tbody></table></div></section>';
          }).join('');
      } else if (tab === 'method') {
        body = '<div class="grid">' + C.card({ cls: 'c5', title: 'Dimension weights', sub: 'Weights for ' + (s.sector ? s.sector.label : 'the default model') + '. Disclosure quality carries no weight.', evidence: 'Methodology', evidenceKey: 'real', method: s.version,
          body: C.hbars(s.dimensions.map(function (x) { return { label: x.name, v: Math.round(x.weight * 100), tone: 'acc' }; }), { unit: '%', max: 30 }), source: 'Climactix Score methodology ' + esc(d.meta.cis_version) + ' · sector impact models ' + esc(d.meta.impact.version) + ' · <button class="linkbtn" data-go="impactintel?c=' + c.id + '&t=sectors">All 20 sector models</button>' }) +
          '<section class="panel c7"><div class="panel-h"><h3>Rules</h3></div><div class="panel-b"><ul class="os-rules">' + [
            'Higher = stronger climate position. The score measures impact and performance — intensities, achieved change, exposure and efficiency — not the volume of reporting.',
            'Seven dimensions with sector-specific weights (20 sector impact models). Disclosure quality and confidence are supporting measures with zero weight.',
            'Absolute intensities are scored on fixed cross-sector anchors; relative positions use sector peers on the same unit. Fewer than three peers is a benchmark limitation: excluded from coverage, still lowering confidence.',
            'Data quality factors: verified 1.0 · calculated 0.95 · report 0.8 · sensitivity 0.75 · modelled 0.7 · external 0.6 · sector estimate 0.5. Confidence is the weight-averaged quality, with missing indicators contributing zero.',
            'A dimension is rated if ≥ 50% of its indicator weight has data and, for environmental, efficiency, transition and value-chain dimensions, at least one performance indicator. The score is published only if rated dimensions carry ≥ 70% of the weight, Environmental Performance is rated and Efficiency or Transition is rated.',
            'Disclosed readiness (targets, plans, capex) is capped at 35% of the transition dimension, and preparedness can lower an ORBIT risk score by at most 40%: a plan is not proof of delivery.',
            'Missing data is never treated as zero; banks and insurers are withheld until financed emissions can be verified.'].map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') + '</ul></div></section></div>' +
          '<section class="panel"><div class="panel-h"><h3>Coverage across the universe</h3></div><div class="panel-b"><p class="note">' + d.meta.totals.cis_rated + ' of ' + d.meta.totals.companies + ' companies have a published CIS. VECTOR financial ratios run for ' + d.meta.totals.vector_financial + ' companies and emissions-only scenarios for ' + d.meta.totals.vector_emissions_only + '. ' + d.meta.totals.verified_financial + ' financial figures and ' + d.meta.totals.verified_ghg + ' GHG figures are analyst-verified. The full methodology, product integration matrix and data-gap report are generated with each build (CIS_METHODOLOGY.md, PRODUCT_INTEGRATION_MATRIX.md, DATA_GAP_REPORT.md).</p></div></section>';
      } else {
        var counts = c.nexus.quality_counts;
        body = tiles(c, d) + '<section class="panel"><div class="panel-h"><h3>How this record is assembled</h3><div class="sub">Status of every field used across the products for ' + esc(c.name) + '.</div></div><div class="panel-b"><div class="toolbar">' +
          ['verified', 'auto_extracted', 'located', 'external', 'methodology', 'modelled', 'not_disclosed', 'not_available'].filter(function (k) { return counts[k]; }).map(function (k) { return kind(k) + ' <b class="num">' + counts[k] + '</b>'; }).join('<span class="muted"> · </span>') +
          '</div><p class="note" style="margin-top:12px">Walkthrough: review disclosures in PRISM → assess climate risk in ORBIT → run scenarios in VECTOR → analyse financial exposure in LEDGER → evaluate the value chain in ATLAS → compare in PULSE → check SIGNAL and NEXUS → generate the decision brief.</p>' +
          '<div class="toolbar" style="margin-top:8px"><button class="btn primary" data-go="prism?c=' + c.id + '">Start with PRISM →</button><button class="btn" data-go="brief?c=' + c.id + '">Decision brief</button></div></div></section>';
      }
      return hero + tabs + body;
    });
  }

  /* ════════════════════════════════════════════════════════════════
     13 · PRISM™ — disclosure intelligence & credibility
     ════════════════════════════════════════════════════════════════ */
  function prismView(ctx) {
    shell(ctx, 'prism', 'Module 13 · PRISM™', 'Disclosure intelligence & credibility',
      'Each climate claim is checked against the evidence in the same report. Missing disclosures are recorded as “not disclosed” — never as greenwashing.', function (c) {
      var P = c.prism, S = P.scores, open = ctx.ui.open || {};
      var gwTone = S.greenwashing_band === 'Elevated' ? 'crit' : S.greenwashing_band === 'Moderate' ? 'warn' : 'ok';
      var top = '<div class="grid">' +
        kpi('c3', 'Disclosure completeness', S.completeness + '<small>%</small>', 'Share of the 63 indicators found in the report', kind('report')) +
        kpi('c3', 'Disclosure consistency', S.consistency + '<small> / 100</small>', P.consistency_penalties.length ? P.consistency_penalties.length + ' issue(s): ' + esc(P.consistency_penalties[0].issue) : 'No consistency issues detected', kind('calculated')) +
        kpi('c3', 'Evidence-backed claims', S.evidence_backed_pct == null ? '—' : S.evidence_backed_pct + '<small>%</small>', P.claims_backed + ' of ' + P.claims_made + ' claims made are verified or evidenced in the report', kind('calculated')) +
        kpi('c3', 'Greenwashing risk screen', S.greenwashing_risk == null ? '—' : S.greenwashing_risk + '<small> / 100</small>', (S.greenwashing_band ? '<span class="chip dot ' + gwTone + '">' + S.greenwashing_band + '</span> ' : '') + 'Narrative credibility ' + (S.narrative_credibility == null ? '—' : S.narrative_credibility), kind('calculated')) + '</div>' +
        '<div class="callout plain" style="margin-bottom:16px"><b>Screening, not an allegation.</b> ' + esc(P.note) + ' Statuses: ' + ['verified', 'in_report', 'insufficient', 'contradictory', 'not_disclosed', 'not_applicable'].map(function (k) { return claimChip({ status: k, status_label: { verified: 'Verified evidence', in_report: 'Evidence in report', insufficient: 'Insufficient evidence', contradictory: 'Contradictory evidence', not_disclosed: 'Not disclosed', not_applicable: 'Not applicable' }[k], why: '' }); }).join(' ') + '</div>';
      var claims = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Claim-to-evidence traceability</h3><div class="sub">Select a claim to see the supporting checks and the statements located in the report.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Claim</th><th>Status</th><th>Reasoning</th><th class="r">Weight</th></tr></thead><tbody>' +
        P.claims.map(function (cl) {
          var isOpen = !!open[cl.key];
          var detail = isOpen ? '<tr class="os-sub"><td colspan="4"><div class="grid" style="margin:0"><div class="c6"><div class="kpi-l"><span>Supporting checks</span></div>' +
            (cl.evidence.length ? '<ul class="os-list">' + cl.evidence.map(function (e) { return '<li>' + (e.ok === false ? '<span class="chip dot">Missing</span>' : '<span class="chip dot ok">Found</span>') + ' ' + esc(e.label) + ' ' + plink(c, e.page) + '</li>'; }).join('') + '</ul>' : '<p class="note">No structured evidence for this claim type.</p>') +
            '</div><div class="c6"><div class="kpi-l"><span>Statements located in the report</span>' + kind('auto_extracted') + '</div>' +
            (cl.statements.length ? '<ul class="os-list">' + cl.statements.map(function (st) { return '<li><span class="chip">' + (st.kind === 'commitment' ? 'Goal' : 'Statement') + '</span> “' + esc(st.text) + '” ' + plink(c, st.page) + '</li>'; }).join('') + '</ul>' : '<p class="note">None located.</p>') + '</div></div></td></tr>' : '';
          return '<tr class="click" data-claim="' + cl.key + '"><td><b>' + esc(cl.label) + '</b> <span class="muted">' + (isOpen ? '▾' : '▸') + '</span></td><td>' + claimChip(cl) + '</td><td class="note" style="max-width:560px">' + esc(cl.why) + '</td><td class="r">' + cl.weight + '</td></tr>' + detail;
        }).join('') + '</tbody></table></div></section>';
      var fwKeys = Object.keys(P.frameworks);
      var fw = '<div class="grid">' + C.card({ cls: 'c6', title: 'Framework compliance mapping', sub: 'Requirements of each framework evidenced in this report (declared = the report says it follows the framework).', evidence: 'Report-based', evidenceKey: 'real',
          method: 'Each framework requirement is mapped to Climactix indicators; coverage = evidenced + half of partially evidenced requirements.',
          body: fwKeys.length ? C.hbars(fwKeys.map(function (k) { var f = P.frameworks[k]; return { label: k + (f.declared ? ' · declared' : ''), v: Math.round(f.coverage || 0), tone: f.declared ? 'acc' : 'neu', tip: f.evidenced + ' evidenced, ' + f.partial + ' partial, ' + f.missing + ' missing of ' + f.mapped + ' requirements' }; }), { unit: '%' }) : '<p class="note">No framework mapping available.</p>',
          source: 'Crosswalk from Module 11 · <button class="linkbtn" data-go="ri/company?c=' + c.id + '&t=frameworks">Open the full crosswalk</button>' }) +
        '<section class="panel c6"><div class="panel-h"><h3>Reporting gap analysis</h3><div class="sub">Highest-priority disclosures missing or partial in this report.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Disclosure</th><th>Priority</th><th>Status</th></tr></thead><tbody>' +
          P.gaps.slice(0, 8).map(function (g) { return '<tr><td><span class="co" style="font-weight:500">' + esc(g.label) + '<small>' + esc(g.action) + '</small></span></td><td>' + esc(g.priority) + '</td><td>' + kind(g.status === 'missing' ? 'not_disclosed' : 'located', g.status === 'missing' ? 'Not disclosed' : 'Partial') + '</td></tr>'; }).join('') +
        '</tbody></table></div></section></div>' +
        '<p class="note">Context: carbon credits / certificates discussed on ' + P.context.offset_mentions + ' page(s); unqualified environmental phrases (e.g. “eco-friendly”) ' + P.context.vague_terms + ' time(s) across ' + P.context.content_pages + ' content pages. Shown for analyst context; not scored.</p>';
      return top + claims + fw;
    }, function () {
      on(ctx.root, 'click', '[data-claim]', function (t) { ctx.ui.open = ctx.ui.open || {}; var k = t.getAttribute('data-claim'); ctx.ui.open[k] = !ctx.ui.open[k]; ctx.rerender(); });
    });
  }

  /* ════════════════════════════════════════════════════════════════
     14 · ORBIT™ — climate risk intelligence
     ════════════════════════════════════════════════════════════════ */
  function quadrant(c, d, key) {
    var W = 420, H = 300, L = 44, B = 34, T = 12, R = 12;
    var x = function (v) { return L + (W - L - R) * v / 100; }, y = function (v) { return T + (H - T - B) * (1 - v / 100); };
    var svg = '<svg class="chart os-quad" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + (key === 'physical' ? 'Physical' : 'Transition') + ' exposure against preparedness">' +
      '<rect class="q-hot" x="' + x(50) + '" y="' + y(50) + '" width="' + (x(100) - x(50)) + '" height="' + (y(0) - y(50)) + '"/>' +
      '<line class="gl" x1="' + x(50) + '" x2="' + x(50) + '" y1="' + T + '" y2="' + (H - B) + '"/><line class="gl" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(50) + '" y2="' + y(50) + '"/>' +
      '<text x="' + (x(100) - 4) + '" y="' + (y(0) - 6) + '" text-anchor="end">Exposed, under-prepared</text><text x="' + (x(100) - 4) + '" y="' + (T + 12) + '" text-anchor="end">Exposed, preparing</text>' +
      '<text x="' + ((L + W - R) / 2) + '" y="' + (H - 6) + '" text-anchor="middle">Exposure →</text><text x="12" y="' + ((T + H - B) / 2) + '" transform="rotate(-90 12 ' + ((T + H - B) / 2) + ')" text-anchor="middle">Preparedness →</text>';
    d.list.forEach(function (o) {
      if (o.sector_id !== c.sector_id || o.id === c.id) return;
      svg += '<circle class="q-peer" cx="' + x(o.orbit[key].exposure).toFixed(1) + '" cy="' + y(o.orbit[key].preparedness).toFixed(1) + '" r="5" data-tip="' + esc(o.name + ' · exposure ' + o.orbit[key].exposure + ', preparedness ' + o.orbit[key].preparedness) + '"/>';
    });
    var e = c.orbit[key];
    svg += '<circle class="q-co" cx="' + x(e.exposure).toFixed(1) + '" cy="' + y(e.preparedness).toFixed(1) + '" r="8" data-tip="' + esc(c.name + ' · exposure ' + e.exposure + ', preparedness ' + e.preparedness + ', residual risk ' + e.risk) + '"/>';
    return svg + '</svg><div class="chart-legend"><span><i class="q-co-l"></i>' + esc(c.name) + '</span><span><i class="q-peer-l"></i>' + esc(c.sector) + ' peers</span></div>';
  }
  function hk(v) { return v == null ? 'na' : v >= 80 ? 4 : v >= 60 ? 3 : v >= 40 ? 2 : v >= 20 ? 1 : 0; }

  function orbitView(ctx) {
    shell(ctx, 'orbit', 'Module 14 · ORBIT™', 'Climate risk intelligence',
      'Physical and transition risk, with exposure, preparedness and residual risk kept separate. Physical exposure uses the domicile country (ND-GAIN) — never presented as site exposure.', function (c, d) {
      var O = c.orbit, ph = O.physical, tr = O.transition;
      var top = '<div class="grid">' +
        kpi('c3', 'Climate Risk Intelligence Score', Math.round(O.climate_risk_score) + '<small> / 100</small>', '0.4 × physical + 0.6 × transition · higher = more risk', kind('modelled')) +
        kpi('c3', 'Physical Risk Score', Math.round(ph.risk) + '<small> / 100</small>', esc(ph.quadrant) + ' · confidence ' + ph.confidence, kind('external', 'Domicile proxy')) +
        kpi('c3', 'Transition Risk Score', Math.round(tr.risk) + '<small> / 100</small>', esc(tr.quadrant) + ' · confidence ' + tr.confidence, kind(tr.components.intensity_percentile != null ? 'verified' : 'methodology', tr.components.intensity_percentile != null ? 'Verified intensity' : 'Sector estimate')) +
        kpi('c3', 'Operational Exposure Score', O.operational_exposure == null ? '—' : Math.round(O.operational_exposure) + '<small> / 100</small>', O.operational_exposure == null ? 'Needs verified Scope 1+2 and revenue' : 'Percentile of Scope 1+2 intensity (' + tr.components.intensity_t_per_usd_m + ' tCO₂e/US$m) among ' + tr.components.intensity_peers + ' companies', kind(O.operational_exposure == null ? 'not_available' : 'calculated')) + '</div>';
      var decomp = function (title, e, rows) {
        return '<section class="panel c6"><div class="panel-h"><h3>' + title + '</h3><div class="sub">Residual risk = exposure × (1 − 0.4 × preparedness ÷ 100)</div></div><div class="panel-b"><div class="barlist">' +
          '<div class="barrow"><span class="lbl">Exposure</span>' + riskMeter(e.exposure) + '<span></span></div>' +
          '<div class="barrow"><span class="lbl">Preparedness</span>' + X.meter(Math.round(e.preparedness)) + '<span></span></div>' +
          '<div class="barrow hl"><span class="lbl">Residual risk</span>' + riskMeter(e.risk) + '<span></span></div></div>' +
          '<table class="tbl" style="margin-top:12px"><tbody>' + rows + '</tbody></table></div></section>';
      };
      var physRows = '<tr><td>Domicile country exposure (ND-GAIN)</td><td class="r">' + (ph.components.country_exposure_percentile == null ? '—' : ph.components.country_exposure_percentile + 'th percentile of 192 countries') + ' ' + kind('external') + '</td></tr>' +
        '<tr><td>Sector physical sensitivity</td><td class="r">Level ' + ph.components.sector_physical_level + ' / 5 ' + kind('methodology') + '</td></tr>' +
        '<tr><td colspan="2" class="note">' + esc(ph.components.sector_physical_why) + ' ' + esc(ph.caveat) + '</td></tr>';
      var trRows = '<tr><td>Sector transition sensitivity</td><td class="r">Level ' + tr.components.sector_transition_level + ' / 5 ' + kind('methodology') + '</td></tr>' +
        '<tr><td>Scope 1+2 carbon intensity</td><td class="r">' + (tr.components.intensity_t_per_usd_m == null ? kind('not_available') : tr.components.intensity_t_per_usd_m.toLocaleString('en-US') + ' tCO₂e/US$m · ' + tr.components.intensity_percentile + 'th pct ' + kind('verified')) + '</td></tr>' +
        '<tr><td colspan="2" class="note">' + esc(tr.components.sector_transition_why) + '</td></tr>';
      var heat = '<section class="panel c7"><div class="panel-h"><h3>Risk heatmap</h3><div class="sub">Physical hazards: ND-GAIN percentile for ' + esc(c.country) + ' (projected change, 192 countries) and whether the report names the hazard. Transition drivers: named in the report, and matching regulatory instruments in SIGNAL.</div></div><div class="panel-b flush tblw"><table class="tbl heat"><thead><tr><th>Physical hazard</th><th style="text-align:center">Country percentile</th><th>Named in report</th><th>Basis</th></tr></thead><tbody>' +
        ph.hazards.map(function (h) { return '<tr><td>' + esc(h.label) + '</td><td class="h hk' + hk(h.country_percentile) + '">' + (h.country_percentile == null ? 'n/a' : Math.round(h.country_percentile)) + '</td><td>' + (h.disclosed ? '<span class="chip dot ok">Named</span>' : '<span class="chip dot">Not named</span>') + '</td><td class="note">' + esc(h.country_basis) + '</td></tr>'; }).join('') +
        '</tbody></table><table class="tbl"><thead><tr><th>Transition driver</th><th>Named in report</th><th class="r">Regulatory instruments (SIGNAL)</th></tr></thead><tbody>' +
        tr.drivers.map(function (x) { return '<tr><td>' + esc(x.label) + '</td><td>' + (x.disclosed ? '<span class="chip dot ok">Named</span>' : '<span class="chip dot">Not named</span>') + '</td><td class="r">' + (x.regulatory_items ? '<button class="linkbtn" data-go="signal?c=' + c.id + '">' + x.regulatory_items + '</button>' : '<span class="muted">—</span>') + '</td></tr>'; }).join('') +
        '</tbody></table></div><div class="cx-foot"><div class="cx-src">ND-GAIN Country Index 2026 (University of Notre Dame), data to ' + (ph.country.ndgain.exposure ? ph.country.ndgain.exposure.year : '2024') + '. Cyclone and wildfire have no ND-GAIN indicator; asset-level hazard data is not connected.</div></div></section>';
      var nd = ph.country.ndgain, ctxp = '<section class="panel c5"><div class="panel-h"><h3>Climate vulnerability assessment</h3><div class="sub">' + esc(c.country) + ' — ND-GAIN country context (domicile).</div></div><div class="panel-b"><div class="barlist">' +
        [['vulnerability', 'Overall vulnerability'], ['exposure', 'Exposure'], ['sensitivity', 'Sensitivity'], ['capacity', 'Lack of adaptive capacity'], ['water', 'Water sector'], ['infrastructure', 'Infrastructure sector'], ['readiness', 'Readiness (higher = better)']].map(function (k) {
          var v = nd[k[0]];
          return '<div class="barrow"><span class="lbl">' + k[1] + '</span>' + (v ? (k[0] === 'readiness' ? X.meter(Math.round(v.percentile)) : riskMeter(v.percentile)) : X.meter(null)) + '<span class="note">' + (v ? v.value.toFixed(2) : '') + '</span></div>';
        }).join('') + '</div><p class="note" style="margin-top:12px">Bars show the percentile among all ND-GAIN countries; values are ND-GAIN scores (0–1). ' + (ph.geography ? 'The report states operations in ' + ph.geography.countries + ' countries (' + plink(c, ph.geography.page) + '), so the domicile proxy may not represent the asset base.' : 'Operating geography was not found in the report.') + '</p>' +
        '<div class="toolbar" style="margin-top:8px"><span class="chip">Physical: ' + esc(ph.quadrant) + '</span><span class="chip">Transition: ' + esc(tr.quadrant) + '</span></div></div></section>';
      return top + '<div class="grid">' + decomp('Physical risk', ph, physRows) + decomp('Transition risk', tr, trRows) + '</div>' +
        '<div class="grid">' + heat + ctxp + '</div>' +
        '<div class="grid">' + C.card({ cls: 'c6', title: 'Physical: exposure vs preparedness', sub: 'Company against ' + c.sector + ' peers in the repository.', evidence: 'Modelled', evidenceKey: 'real', method: 'Exposure = 0.6 × ND-GAIN exposure percentile (domicile) + 0.4 × sector level. Preparedness = weighted disclosure credits.', body: quadrant(c, d, 'physical'), source: 'ORBIT · ND-GAIN 2026 · report disclosures' }) +
        C.card({ cls: 'c6', title: 'Transition: exposure vs preparedness', sub: 'Company against ' + c.sector + ' peers in the repository.', evidence: 'Modelled', evidenceKey: 'real', method: 'Exposure = 0.4 × sector level + 0.6 × intensity percentile (where verified). Preparedness = targets, SBTi, transition plan, carbon price, climate capex, transition-risk assessment credits.', body: quadrant(c, d, 'transition'), source: 'ORBIT · verified GHG and revenue · report disclosures' }) + '</div>';
    });
  }

  /* ════════════════════════════════════════════════════════════════
     15 · VECTOR™ — scenario simulation & financial transmission
     ════════════════════════════════════════════════════════════════ */
  function vectorView(ctx) {
    shell(ctx, 'vector', 'Module 15 · VECTOR™', 'Climate scenario simulation',
      'How carbon-price pathways transmit to revenue and EBITDA, from verified emissions and verified financials. Reported, calculated, modelled and assumed values are labelled separately.', function (c, d) {
      var ui = ctx.ui, A = d.meta.assumptions, inp = c.vector.inputs;
      ui.p = ui.p || M.defaults(); ui.prices = ui.prices || {};
      var p = ui.p, scn = ui.scn || A.defaults.scenario;
      if (!inp.ready) {
        return '<section class="panel"><div class="empty"><b>Scenario simulation not available for ' + esc(c.name) + '.</b><br>' + esc(inp.missing.join('; ')) + '. VECTOR runs only on analyst-verified emissions; nothing is estimated.' +
          (c.ghg.scope3 ? ' A verified Scope 3 figure exists but is not priced (value-chain emissions are not a direct carbon-cost base).' : '') + '<br><button class="linkbtn" data-go="nexus?c=' + c.id + '">See the data status in NEXUS</button></div></section>';
      }
      var res = M.simulate(c, p, ui.prices), cur = res[scn], at = cur.at, unit = inp.ebitda_usd ? 'ebitda' : inp.revenue_usd ? 'revenue' : 'usd';
      var scnSel = '<select class="select" data-vs="scn">' + A.scenarios.map(function (s) { return '<option value="' + s.id + '"' + (s.id === scn ? ' selected' : '') + '>' + esc(s.name) + '</option>'; }).join('') + '</select>';
      var prices = (ui.prices[scn] || d.scenarioBy[scn].prices);
      var controls = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Assumptions</h3><span class="toolbar">' + kind('assumption') + '<button class="btn sm" data-vreset="1">Reset to defaults</button></span><div class="sub">' + esc(A._about) + '</div></div><div class="panel-b"><div class="os-controls">' +
        '<label>Scenario' + scnSel + '</label>' +
        '<label>Emissions path<select class="select" data-vs="emissions_path"><option value="flat"' + (p.emissions_path === 'flat' ? ' selected' : '') + '>Flat — reported level held</option><option value="commitment"' + (p.emissions_path === 'commitment' ? ' selected' : '') + (inp.net_zero ? '' : ' disabled') + '>Commitment — straight line to net zero ' + (inp.net_zero || '(none disclosed)') + '</option></select></label>' +
        '<label>Emissions priced <b class="num">' + p.coverage_pct + '%</b><input type="range" min="0" max="100" step="5" value="' + p.coverage_pct + '" data-vn="coverage_pct"></label>' +
        '<label>Cost passed to customers <b class="num">' + p.pass_through_pct + '%</b><input type="range" min="0" max="100" step="5" value="' + p.pass_through_pct + '" data-vn="pass_through_pct"></label>' +
        '<label>Discount rate <b class="num">' + p.discount_rate_pct + '%</b><input type="range" min="2" max="15" step="1" value="' + p.discount_rate_pct + '" data-vn="discount_rate_pct"></label>' +
        '<label class="os-check"><input type="checkbox" data-vb="include_scope2"' + (p.include_scope2 ? ' checked' : '') + (inp.combined_only ? ' disabled' : '') + '> Price Scope 2 via electricity</label></div>' +
        '<div class="os-prices"><span class="note">Carbon price, US$/tCO₂e — ' + esc(d.scenarioBy[scn].name) + ' (editable):</span>' + A.years.map(function (y, i) { return '<label>' + y + '<input class="input" type="number" min="0" max="2000" step="5" value="' + prices[i] + '" data-vp="' + i + '"></label>'; }).join('') + '</div></div></section>';
      var k = at[2030];
      var top = '<div class="grid">' +
        kpi('c3', 'Gross carbon cost, 2030', M.usd(k.cost_usd), esc(d.scenarioBy[scn].name) + ' · US$' + Math.round(k.price) + '/t · ' + M.tonnes(k.emissions) + ' priced', kind('modelled')) +
        kpi('c3', 'EBITDA at risk, 2030', k.pct_ebitda == null ? '—' : M.pct(k.pct_ebitda) + '<small> of EBITDA</small>', inp.ebitda_usd ? 'Against verified EBITDA ' + M.usd(inp.ebitda_usd, 1) + ' (held flat)' : 'Verified EBITDA not available', kind(inp.ebitda_usd ? 'modelled' : 'not_available')) +
        kpi('c3', 'Revenue at risk (cost ÷ revenue), 2030', k.pct_revenue == null ? '—' : M.pct(k.pct_revenue, 2) + '<small> of revenue</small>', inp.revenue_usd ? 'Margin-pressure proxy: carbon cost ÷ verified revenue ' + M.usd(inp.revenue_usd, 1) + '. Revenue lost to demand shifts is not modelled.' : 'Verified revenue not available', kind(inp.revenue_usd ? 'modelled' : 'not_available')) +
        kpi('c3', 'Transition Climate VaR (proxy)', cur.cvar_pct_ebitda != null ? M.pct(cur.cvar_pct_ebitda) + '<small> of EBITDA</small>' : cur.cvar_pct_revenue != null ? M.pct(cur.cvar_pct_revenue) + '<small> of revenue</small>' : '—',
          'PV of carbon costs 2026–' + p.horizon_end + ' ÷ PV of ' + (cur.cvar_pct_ebitda != null ? 'EBITDA' : cur.cvar_pct_revenue != null ? 'revenue (EBITDA not verified)' : 'EBITDA') + ', both held flat, ' + p.discount_rate_pct + '% discount rate', kind(cur.cvar_pct_ebitda == null && cur.cvar_pct_revenue == null ? 'not_available' : 'modelled')) + '</div>';
      var yrs = [2026, 2030, 2035, 2040, 2045, 2050], metric = unit === 'ebitda' ? 'pct_ebitda' : unit === 'revenue' ? 'pct_revenue' : 'cost_usd';
      var chart = X.lineChart({ labels: yrs.map(String), min: 0, label: 'Carbon cost by scenario', legend: true, series: A.scenarios.map(function (s) {
        return { name: s.name, values: yrs.map(function (y) { var v = res[s.id].at[y][metric]; return metric === 'cost_usd' ? Math.round(v / 1e6) : Math.round(v * 10) / 10; }) };
      }) });
      var cmp = C.card({ cls: 'c7', title: 'Scenario comparison', sub: metric === 'cost_usd' ? 'Gross carbon cost, US$ million a year.' : 'Gross carbon cost as % of ' + (unit === 'ebitda' ? 'reported EBITDA' : 'reported revenue') + ', at your assumptions.', evidence: 'Modelled', evidenceKey: 'real',
        method: 'cost(y) = price(y) × coverage × (Scope 1 + Scope 2) × path(y) × (1 − pass-through). Financials held at the reported level.', body: chart, source: 'Verified ' + (inp.combined_only ? 'Scope 1+2 (combined)' : 'Scope 1 and 2') + ' FY' + inp.ghg_fy + ' · ' + esc(A.version) });
      var tbl = '<section class="panel c5"><div class="panel-h"><h3>Scenario outcomes</h3><div class="sub">2030 · 2040 · 2050 at your assumptions.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Scenario</th><th class="r">2030</th><th class="r">2040</th><th class="r">2050</th><th class="r">VaR proxy</th></tr></thead><tbody>' +
        A.scenarios.map(function (s) {
          var r = res[s.id], cell = function (y) { var v = r.at[y]; return '<td class="r" data-tip="' + M.usd(v.cost_usd) + ' at US$' + Math.round(v.price) + '/t"><b class="num">' + (v[metric] == null ? '—' : metric === 'cost_usd' ? M.usd(v.cost_usd, 0) : M.pct(v[metric])) + '</b></td>'; };
          return '<tr' + (s.id === scn ? ' class="sel"' : '') + '><td><span class="co" style="font-weight:500">' + esc(s.name) + '<small>' + esc(s.family) + '</small></span></td>' + cell(2030) + cell(2040) + cell(2050) + '<td class="r">' + (r.cvar_pct_ebitda != null ? M.pct(r.cvar_pct_ebitda) : r.cvar_pct_revenue != null ? M.pct(r.cvar_pct_revenue) + ' <small class="muted">rev.</small>' : '—') + '</td></tr>';
        }).join('') + '</tbody></table></div><div class="cx-foot"><div class="cx-src">' + (metric === 'cost_usd' ? 'US$ a year' : '% of ' + unit) + '. Prices: Climactix assumptions, not NGFS output.</div></div></section>';
      var provenance = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Inputs and their provenance</h3><div class="sub">Reported financial data, calculated metrics, modelled outcomes and assumptions are separated.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Input</th><th class="r">Value</th><th>Kind</th><th>Source</th></tr></thead><tbody>' +
        (inp.combined_only ? '<tr><td>Scope 1+2 emissions (combined)</td><td class="r num">' + M.tonnes(inp.s12) + '</td><td>' + kind('verified') + '</td><td>' + plink(c, c.ghg.scope12 && c.ghg.scope12.page) + ' · FY' + inp.ghg_fy + (c.ghg.scope12 && c.ghg.scope12.note ? ' · ' + esc(c.ghg.scope12.note) : '') + '</td></tr>' :
          '<tr><td>Scope 1 emissions</td><td class="r num">' + M.tonnes(inp.s1) + '</td><td>' + kind('verified') + '</td><td>' + plink(c, c.ghg.scope1 && c.ghg.scope1.page) + ' · FY' + inp.ghg_fy + (c.ghg.scope1 && c.ghg.scope1.note ? ' · ' + esc(c.ghg.scope1.note) : '') + '</td></tr>' +
          '<tr><td>Scope 2 emissions (' + esc(inp.s2_method || 'not verified') + ')</td><td class="r num">' + (inp.s2 == null ? '—' : M.tonnes(inp.s2)) + '</td><td>' + kind(inp.s2 == null ? 'not_available' : 'verified') + '</td><td>' + (function () { var m = c.ghg.scope2_market || c.ghg.scope2 || c.ghg.scope2_location; return m ? plink(c, m.page) : 'Not verified'; })() + '</td></tr>') +
        ['revenue', 'ebitda'].map(function (key) {
          var f = c.fin[key];
          return '<tr><td>' + (key === 'revenue' ? 'Revenue' : 'EBITDA') + '</td><td class="r num">' + (f ? M.local(f.value, f.currency) + '<div class="note">' + M.usd(f.usd, 1) + '</div>' : '—') + '</td><td>' + kind(f ? 'reported' : 'not_available') + '</td><td>' + (f ? plink(c, f.page) + ' · ' + esc(f.label) + ', FY' + f.fy + ' · ' + esc(f.basis) + (f.currency === 'USD' ? ' · reported in USD' : ' · FX: mean of ' + f.fx.days + ' ECB daily rates') : 'Not verified from this report') + '</td></tr>';
        }).join('') +
        '<tr><td>Net-zero year</td><td class="r num">' + (inp.net_zero || '—') + '</td><td>' + kind(inp.net_zero ? 'auto_extracted' : 'not_disclosed') + '</td><td>' + (inp.net_zero ? plink(c, c.targets.net_zero_page) + ' · company commitment, used only for the commitment path' : 'Not disclosed') + '</td></tr>' +
        '<tr><td>Carbon intensity</td><td class="r num">' + (c.orbit.transition.components.intensity_t_per_usd_m == null ? '—' : c.orbit.transition.components.intensity_t_per_usd_m + ' t/US$m') + '</td><td>' + kind(c.orbit.transition.components.intensity_t_per_usd_m == null ? 'not_available' : 'calculated') + '</td><td>Verified Scope 1+2 ÷ verified revenue (USD)</td></tr>' +
        '</tbody></table></div></section>';
      var notes = (c.vector.notes.length ? '<div class="callout plain" style="margin-bottom:16px"><b>Read with care.</b><ul class="os-list">' + c.vector.notes.map(function (n) { return '<li>' + esc(n) + '</li>'; }).join('') + '</ul></div>' : '') +
        '<p class="note">Not modelled: ' + esc(A.not_modelled.join('; ')) + '.</p>';
      return controls + top + '<div class="grid">' + cmp + tbl + '</div>' + provenance + notes;
    }, function (c, d) {
      var R = ctx.root, ui = ctx.ui;
      if (!ui.p) return;
      on(R, 'change', '[data-vs]', function (t) { var key = t.getAttribute('data-vs'); if (key === 'scn') ui.scn = t.value; else ui.p[key] = t.value; ctx.rerender(); });
      /* sliders: live label while dragging, recompute on release */
      on(R, 'input', '[data-vn]', function (t) { var b = t.parentNode.querySelector('b'); if (b) b.textContent = t.value + '%'; });
      on(R, 'change', '[data-vn]', function (t) { ui.p[t.getAttribute('data-vn')] = +t.value; ctx.rerender(); });
      on(R, 'change', '[data-vb]', function (t) { ui.p[t.getAttribute('data-vb')] = t.checked; ctx.rerender(); });
      on(R, 'change', '[data-vp]', function (t) { var sc = ui.scn || d.meta.assumptions.defaults.scenario, arr = (ui.prices[sc] || d.scenarioBy[sc].prices).slice(); arr[+t.getAttribute('data-vp')] = Math.max(0, +t.value || 0); ui.prices[sc] = arr; ctx.rerender(); });
      on(R, 'click', '[data-vreset]', function () { ui.p = M.defaults(); ui.prices = {}; ui.scn = null; ctx.rerender(); });
    });
  }

  X.view('intel', profileView);
  X.view('prism', prismView);
  X.view('orbit', orbitView);
  X.view('vector', vectorView);
  window.CXOSV = { kind: kind, claimChip: claimChip, riskTone: riskTone, riskMeter: riskMeter, plink: plink, gradeOf: gradeOf, conf: conf, kpi: kpi, on: on, shell: shell, companies: companies, TYPE_LABEL: TYPE_LABEL };
})();
