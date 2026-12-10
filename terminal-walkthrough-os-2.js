/* ════════════════════════════════════════════════════════════════════
   CLIMACTIX TERMINAL — CLIMATE INTELLIGENCE OS (published data) · 2/2
   LEDGER™, ATLAS™, PULSE™, SIGNAL™, NEXUS™ and the Decision Brief.
   Shared helpers come from part 1 (window.CXOSV).
   ════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var X = window.CXT, C = window.CXChart, M = window.CXOS, V = window.CXOSV, esc = X.esc;
  var kind = V.kind, plink = V.plink, kpi = V.kpi, on = V.on, shell = V.shell;
  var LVL = ['', 'Very low', 'Low', 'Medium', 'High', 'Very high'];
  function lvlChip(n) { return '<span class="chip os-lvl l' + n + '" data-tip="Sector-level estimate (Climactix sector profile), not a company fact.">' + LVL[n] + '</span>'; }

  /* ════════════════════════════════════════════════════════════════
     16 · LEDGER™ — financial intelligence
     ════════════════════════════════════════════════════════════════ */
  function ledgerView(ctx) {
    shell(ctx, 'ledger', 'Module 16 · LEDGER™', 'Financial intelligence',
      'Climate exposure translated into financial terms. Reported, calculated, modelled and missing values are labelled; no PD, LGD or expected credit loss is computed without lender data.', function (c, d) {
      var L = c.ledger, A = d.meta.assumptions, res = M.simulate(c, M.defaults()), cur = c.fin.revenue ? c.fin.revenue.currency : null, fx = c.fin.revenue ? c.fin.revenue.fx.usd_per_unit : null;
      var stm = '<section class="panel c7"><div class="panel-h"><h3>Financial statement items</h3><div class="sub">Analyst-verified against the cited row of the company’s report; converted to USD at the mean ECB rate over the fiscal period.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Item</th><th class="r">As reported</th><th class="r">US$</th><th>Basis</th><th class="r">Page</th></tr></thead><tbody>' +
        (L.statements.length ? L.statements.map(function (s) {
          return '<tr><td><span class="co" style="font-weight:500">' + esc(s.label) + '<small>FY' + s.fiscal_year + (s.note ? ' · ' + esc(s.note) : '') + '</small></span></td><td class="r num">' + esc(s.reported) + '</td><td class="r num">' + M.usd(s.usd, 1) + '</td><td>' + esc(s.basis) + ' ' + kind('reported') + '</td><td class="r">' + plink(c, s.page) + '</td></tr>';
        }).join('') : '<tr><td colspan="5" class="empty">No financial statement figure could be verified from this report (' + esc(c.report.type) + '). Nothing is estimated.</td></tr>') +
        '</tbody></table></div></section>';
      var calc = '<section class="panel c5"><div class="panel-h"><h3>Calculated metrics</h3><div class="sub">Arithmetic on verified figures.</div></div><div class="panel-b"><table class="tbl"><tbody>' +
        (L.calculated.length ? L.calculated.map(function (x) { return '<tr><td><span class="co" style="font-weight:500">' + esc(x.label) + '<small>' + esc(x.basis) + '</small></span></td><td class="r"><b class="num">' + (x.unit === '%' ? M.pct(x.value) : x.value.toLocaleString('en-US') + ' <small class="muted">' + esc(x.unit) + '</small>') + '</b> ' + kind('calculated') + '</td></tr>'; }).join('') : '<tr><td class="muted">Needs verified revenue with EBITDA or emissions.</td></tr>') +
        '</tbody></table></div></section>';
      var liab = '';
      if (res.nz15) {
        liab = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Carbon liability scenarios</h3><span class="toolbar">' + kind('modelled') + '</span><div class="sub">Gross annual carbon cost if all verified Scope 1+2 emissions were priced, before pass-through or free allocation (VECTOR defaults; change them in VECTOR).</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Scenario</th><th class="r">Year</th><th class="r">Price US$/t</th><th class="r">Cost US$</th>' + (cur && cur !== 'USD' ? '<th class="r">Cost ' + esc(cur) + '</th>' : '') + '<th class="r">% revenue</th><th class="r">% EBITDA</th><th class="r">of which Scope 2 (operating cost)</th></tr></thead><tbody>' +
          A.scenarios.map(function (s) {
            return [2030, 2040, 2050].map(function (y, i) {
              var v = res[s.id].at[y];
              return '<tr' + (i === 0 ? ' class="os-grp"' : '') + '><td>' + (i === 0 ? '<b>' + esc(s.name) + '</b>' : '') + '</td><td class="r">' + y + '</td><td class="r">' + Math.round(v.price) + '</td><td class="r num">' + M.usd(v.cost_usd) + '</td>' +
                (cur && cur !== 'USD' ? '<td class="r num">' + M.local(v.cost_usd / fx, cur) + '</td>' : '') + '<td class="r">' + M.pct(v.pct_revenue, 2) + '</td><td class="r">' + M.pct(v.pct_ebitda) + '</td><td class="r">' + (c.vector.inputs.combined_only ? '<span class="muted" data-tip="Only a combined Scope 1+2 figure is verified.">not separable</span>' : M.usd(v.indirect_usd)) + '</td></tr>';
            }).join('');
          }).join('') + '</tbody></table></div><div class="cx-foot"><div class="cx-src">Carbon prices are Climactix assumptions (' + esc(A.version) + '). Local-currency values use the same fiscal-period ECB rate as the reported figures.</div></div></section>';
      } else {
        liab = '<section class="panel" style="margin-bottom:16px"><div class="empty">Carbon liability scenarios need verified Scope 1 and 2 emissions, which are not available for ' + esc(c.name) + '.</div></section>';
      }
      var mat = '<section class="panel c7"><div class="panel-h"><h3>Financial materiality assessment</h3><div class="sub">Bands: High ≥ 20% of EBITDA · Medium ≥ 5% · Low below 5%.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Climate channel</th><th>Measure</th><th class="r">Value</th><th>Band</th></tr></thead><tbody>' +
        L.materiality.map(function (m) {
          var tone = m.band === 'High' ? 'crit' : m.band === 'Medium' ? 'warn' : m.band === 'Low' ? 'ok' : '';
          return '<tr><td><span class="co" style="font-weight:500">' + esc(m.item) + (m.note ? '<small>' + esc(m.note) + '</small>' : '') + '</span></td><td class="note">' + esc(m.measure) + '</td><td class="r num">' + (m.value == null ? '—' : M.pct(m.value)) + '</td><td>' + (m.kind === 'not_available' ? kind('not_available', 'Not quantifiable') : '<span class="chip dot ' + tone + '">' + esc(m.band) + '</span>') + '</td></tr>';
        }).join('') + '</tbody></table></div></section>';
      var ecl = '<section class="panel c5"><div class="panel-h"><h3>Expected credit loss — input availability</h3><div class="sub">For banks and credit institutions. No PD, LGD or ECL is calculated.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
        L.ecl_inputs.map(function (e) { return '<tr><td><span class="co" style="font-weight:500">' + esc(e.input) + '<small>' + esc(e.source || e.note || '') + '</small></span></td><td class="r">' + kind(e.status) + '</td></tr>'; }).join('') + '</tbody></table></div></section>';
      var capex = '<section class="panel c6"><div class="panel-h"><h3>Transition capex and climate-related investment</h3><div class="sub">Excerpts located in the report — figures inside them are not verified.</div></div><div class="panel-b">' +
        (L.transition_capex.length ? '<ul class="os-list">' + L.transition_capex.map(function (x) { return '<li>' + kind(x.kind === 'auto_extracted' ? 'auto_extracted' : 'report', x.kind === 'auto_extracted' ? 'Auto-extracted' : 'Disclosure excerpt') + ' “' + esc(x.text) + '” ' + plink(c, x.page) + '</li>'; }).join('') + '</ul>' : '<p class="note">No climate-related capex disclosure found in this report.</p>') + '</div></section>';
      var ins = '<section class="panel c6"><div class="panel-h"><h3>Capital allocation insights</h3><div class="sub">Rule-based observations from the figures above. Not recommendations.</div></div><div class="panel-b"><ul class="os-list">' +
        L.insights.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul><table class="tbl" style="margin-top:12px"><tbody>' +
        [['Banks', L.lenses.bank], ['Insurers', L.lenses.insurer], ['Investors', L.lenses.investor]].map(function (r) { return '<tr><td><b>' + r[0] + '</b></td><td class="note">' + esc(r[1]) + '</td></tr>'; }).join('') + '</tbody></table></div></section>';
      return '<div class="grid">' + stm + calc + '</div>' + liab + '<div class="grid">' + mat + ecl + '</div><div class="grid">' + capex + ins + '</div>';
    });
  }

  /* ════════════════════════════════════════════════════════════════
     17 · ATLAS™ — value-chain intelligence
     ════════════════════════════════════════════════════════════════ */
  function atlasView(ctx) {
    shell(ctx, 'atlas', 'Module 17 · ATLAS™', 'Supply chain & value-chain intelligence',
      'Where climate exposure sits along the value chain. Sector-level estimates and company evidence are shown side by side; supplier relationships are mapped only when a report names them with evidence.', function (c) {
      var A = c.atlas, s3 = A.scope3;
      var top = '<div class="grid">' +
        kpi('c3', 'Scope 3 emissions', s3.status === 'verified' ? M.tonnes(s3.value) : s3.status === 'located' ? 'In report' : 'Not disclosed', s3.status === 'verified' ? 'FY' + s3.fiscal_year + ' · ' + plink(c, s3.page) : s3.status === 'located' ? 'Disclosed, figure not isolated · ' + plink(c, s3.page) : 'Not found — not treated as zero', kind(s3.status === 'verified' ? 'verified' : s3.status === 'located' ? 'located' : 'not_disclosed')) +
        kpi('c3', 'Scope 3 share of footprint', s3.share_of_total_pct == null ? '—' : s3.share_of_total_pct + '<small>%</small>', s3.share_of_total_pct == null ? 'Needs verified Scope 1, 2 and 3' : 'Scope 3 ÷ (Scope 1 + 2 + 3)', kind(s3.share_of_total_pct == null ? 'not_available' : 'calculated')) +
        kpi('c3', 'Scope 3 categories referenced', s3.categories_referenced + '<small> / 15</small>', 'Category named near a Scope 3 reference in the report', kind('auto_extracted')) +
        kpi('c3', 'Value Chain Score', Math.round(A.value_chain_score) + '<small> / 100</small>', 'Higher = better-managed exposure (CIS dimension input)', kind('modelled')) + '</div>';
      var stages = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Value chain risk map</h3><div class="sub">' + esc(A.sector.label) + ' archetype. Upper badge: sector-level hotspot estimate. Below: what ' + esc(c.name) + '’s report evidences for that stage.</div></div><div class="panel-b"><div class="os-chain">' +
        A.stages.map(function (st) {
          return '<div class="os-stage l' + st.sector_level + '"><div class="os-stage-h"><b>' + esc(st.label) + '</b>' + lvlChip(st.sector_level) + '</div>' +
            '<div class="note">Scope 3 categories: ' + (st.categories.length ? st.categories.map(function (x) { return x.n; }).join(', ') : '—') + '</div>' +
            (st.referenced.length ? '<ul class="os-list">' + st.referenced.map(function (r) { return '<li><span class="chip dot ok">Cat. ' + r.n + '</span> ' + plink(c, r.page) + '</li>'; }).join('') + '</ul>' : '<div class="note" style="margin-top:6px">No company evidence for this stage.</div>') + '</div>';
        }).join('') + '</div><p class="note" style="margin-top:12px">' + esc(A.sector.why) + '</p></div></section>';
      var cats = '<section class="panel c6"><div class="panel-h"><h3>Scope 3 risk profile</h3><div class="sub">GHG Protocol categories referenced in the report (values by category are not extracted).</div></div><div class="panel-b"><div class="os-cats">' +
        s3.categories.map(function (x) { return '<div class="os-cat' + (x.referenced ? ' on' : '') + '" data-tip="' + esc(x.label + (x.referenced ? ' — p. ' + x.page + ': ' + (x.text || '') : ' — not referenced')) + '"><b>' + x.category + '</b><span>' + esc(x.label) + '</span></div>'; }).join('') + '</div></div></section>';
      var sup = '<section class="panel c6"><div class="panel-h"><h3>Supplier exposure assessment</h3><div class="sub">Data points located in the report.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
        A.suppliers.map(function (x) { return '<tr><td><span class="co" style="font-weight:500">' + esc(x.label) + (x.found ? '<small>“' + esc(x.text) + '”</small>' : '') + '</span></td><td class="r">' + (x.found ? kind('auto_extracted') + ' ' + plink(c, x.page) : kind('not_disclosed')) + '</td></tr>'; }).join('') +
        '<tr><td><span class="co" style="font-weight:500">Named supplier relationships<small>' + esc(A.named_suppliers_note) + '</small></span></td><td class="r">' + kind('not_available', 'None mapped') + '</td></tr>' +
        '<tr><td><span class="co" style="font-weight:500">Critical-supplier risk<small>' + (A.critical_suppliers ? '“' + esc(A.critical_suppliers.match) + '”' : 'No count of critical suppliers located') + '</small></span></td><td class="r">' + (A.critical_suppliers ? kind('auto_extracted') + ' ' + plink(c, A.critical_suppliers.page) : kind('not_disclosed')) + '</td></tr>' +
        '<tr><td><span class="co" style="font-weight:500">Supplier concentration risk<small>' + (A.concentration ? 'BRSR concentration-of-purchases disclosure located' : 'No concentration disclosure located') + '</small></span></td><td class="r">' + (A.concentration ? kind('auto_extracted') + ' ' + plink(c, A.concentration.page) : kind('not_disclosed')) + '</td></tr>' +
        '<tr><td><span class="co" style="font-weight:500">Geographic exposure<small>Domicile: ' + esc(A.geography.domicile) + (A.geography.operations ? ' · operations in ' + A.geography.operations.countries + ' countries (' + esc(A.geography.operations.method) + ')' : ' · operating countries not stated') + '</small></span></td><td class="r">' + (A.geography.operations ? kind('auto_extracted') + ' ' + plink(c, A.geography.operations.page) : kind('not_disclosed')) + '</td></tr>' +
        '</tbody></table></div></section>';
      return top + stages + '<div class="grid">' + cats + sup + '</div>';
    });
  }

  /* ════════════════════════════════════════════════════════════════
     18 · PULSE™ — portfolio intelligence (demonstration portfolio)
     ════════════════════════════════════════════════════════════════ */
  var PKEY = 'cx-os-portfolio';
  function loadHoldings(d) {
    try { var s = JSON.parse(localStorage.getItem(PKEY) || 'null'); if (s && s.length && s.every(function (h) { return d.companies[h.id]; })) return s; } catch (e) {}
    return d.portfolio.holdings.map(function (h) { return { id: h.id, weight: h.weight }; });
  }
  function saveHoldings(h) { try { localStorage.setItem(PKEY, JSON.stringify(h)); } catch (e) {} }

  function pulseView(ctx) {
    shell(ctx, 'pulse', 'Module 18 · PULSE™', 'Portfolio intelligence',
      'Aggregate climate intelligence across holdings. No real holdings are connected: the portfolio below is a demonstration you can edit — never presented as real investments.', function (c, d) {
      var ui = ctx.ui; ui.h = ui.h || loadHoldings(d);
      var P = M.portfolio(ui.h), A = d.meta.assumptions, demo = JSON.stringify(ui.h) === JSON.stringify(d.portfolio.holdings.map(function (h) { return { id: h.id, weight: h.weight }; }));
      var top = '<div class="callout" style="margin-bottom:16px"><b>' + (demo ? 'Demonstration portfolio.' : 'Your edited demonstration portfolio.') + '</b> ' + esc(d.portfolio.note) + ' Portfolio metrics use only holdings with data; coverage is shown with each figure.</div>' +
        '<div class="grid">' +
        kpi('c3', 'Portfolio Climate Intelligence Score', P.weighted_cis == null ? '—' : P.weighted_cis.toFixed(1), 'Weighted CIS · coverage ' + P.cis_coverage_pct + '% of weight', kind('calculated')) +
        kpi('c3', 'Portfolio carbon exposure (WACI)', P.waci == null ? '—' : Math.round(P.waci).toLocaleString('en-US') + '<small> t/US$m</small>', 'Weighted Scope 1+2 intensity · coverage ' + P.waci_coverage_pct + '%', kind('calculated')) +
        kpi('c3', 'Portfolio Climate VaR (proxy)', P.climate_var_pct_ebitda == null ? '—' : M.pct(P.climate_var_pct_ebitda) + '<small> of EBITDA</small>', 'Weighted PV of 1.5°C carbon costs to 2050 ÷ PV of EBITDA · coverage ' + P.climate_var_coverage_pct + '% · 2030 cost ' + (P.scenarios.nz15.pct_ebitda_2030 == null ? '—' : M.pct(P.scenarios.nz15.pct_ebitda_2030)) + ' of EBITDA', kind('modelled')) +
        kpi('c3', 'Decarbonisation commitments', P.decarbonisation.net_zero_pct + '<small>% net zero</small>', P.decarbonisation.interim_pct + '% with interim targets · ' + P.decarbonisation.sbti_pct + '% science-based', kind('report')) + '</div>';
      var opts = V.companies().filter(function (x) { return !ui.h.some(function (h) { return h.id === x.id; }); }).map(function (x) { return '<option value="' + x.id + '">' + esc(x.name) + '</option>'; }).join('');
      var hold = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Holdings</h3><span class="toolbar"><select class="select" data-padd-sel aria-label="Add a company"><option value="">Add a company…</option>' + opts + '</select><button class="btn sm" data-peq>Equal weights</button><button class="btn sm" data-preset>Reset demonstration</button></span></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Company</th><th class="r">Weight %</th><th class="r">CIS</th><th class="r">Intensity t/US$m</th><th>Transition risk</th><th>Physical risk</th><th class="r">Carbon cost % EBITDA (1.5°C, 2030)</th><th></th></tr></thead><tbody>' +
        P.holdings.map(function (x, i) {
          return '<tr><td><button class="linkbtn" data-go="intel?c=' + x.id + '">' + esc(x.name) + '</button><div class="note">' + esc(x.sector) + '</div></td><td class="r"><input class="input" type="number" min="0" max="100" step="0.5" value="' + (Math.round(ui.h[i].weight * 1000) / 10) + '" data-pw="' + i + '" style="width:76px;text-align:right"></td>' +
            '<td class="r num">' + (x.cis == null ? '<span class="muted" data-tip="CIS not published">NR</span>' : x.cis) + '</td><td class="r num">' + (x.intensity == null ? '—' : Math.round(x.intensity).toLocaleString('en-US')) + '</td><td>' + V.riskMeter(x.transition_risk) + '</td><td>' + V.riskMeter(x.physical_risk) + '</td>' +
            '<td class="r num">' + (x.cost.nz15 == null ? '—' : M.pct(x.cost.nz15)) + '</td><td><button class="btn sm" data-prm="' + i + '" aria-label="Remove ' + esc(x.name) + '">Remove</button></td></tr>';
        }).join('') + '</tbody></table></div></section>';
      var scen = C.card({ cls: 'c6', title: 'Portfolio scenario analysis', sub: 'Weighted gross carbon cost as % of EBITDA in 2030, by scenario.', evidence: 'Modelled', evidenceKey: 'real', method: 'Σ weight × company carbon cost % EBITDA (VECTOR defaults), over holdings with verified emissions and EBITDA.',
        body: C.hbars(A.scenarios.map(function (s) { var v = P.scenarios[s.id]; return { label: s.name, v: v.pct_ebitda_2030 == null ? 0 : Math.round(v.pct_ebitda_2030 * 10) / 10, tone: 'acc', tip: 'Coverage ' + v.coverage_pct + '% of portfolio weight' }; }), { unit: '%', max: Math.max.apply(null, A.scenarios.map(function (s) { return P.scenarios[s.id].pct_ebitda_2030 || 0; }).concat([1])) }),
        source: 'Holdings without verified EBITDA are excluded and reduce coverage.' });
      var sec = Object.keys(P.sector_weights).sort(function (a, b) { return P.sector_weights[b] - P.sector_weights[a]; });
      var conc = C.card({ cls: 'c6', title: 'Sector concentration', sub: 'Herfindahl index ' + P.sector_hhi.toFixed(3) + ' (1.0 = one sector).', evidence: 'Calculated', evidenceKey: 'real', method: 'Sum of squared sector weights.',
        body: C.hbars(sec.map(function (s) { return { label: s, v: Math.round(P.sector_weights[s] * 1000) / 10, tone: 'acc' }; }), { unit: '%' }),
        source: P.high_risk.length ? 'High-risk holdings (CIS below 45 or transition risk 60+): ' + esc(P.high_risk.join(', ')) : 'No holding meets the high-risk rule (CIS below 45 or transition risk 60+).' });
      var rated = d.universe.ranking.map(function (id) { return d.companies[id]; });
      var rank = '<section class="panel c7"><div class="panel-h"><h3>Climate exposure rankings</h3><div class="sub">All companies with a published CIS (' + rated.length + ' of ' + d.list.length + '). Select a row to open it.</div></div><div class="panel-b flush tblw" style="max-height:520px;overflow:auto"><table class="tbl"><thead><tr><th>#</th><th>Company</th><th class="r">CIS</th><th>Grade</th><th>Transition risk</th><th class="r">Intensity</th></tr></thead><tbody>' +
        rated.map(function (x, i) { return '<tr class="click' + (x.id === c.id ? ' sel' : '') + '" data-go="intel?c=' + x.id + '"><td class="muted">' + (i + 1) + '</td><td><span class="co">' + esc(x.name) + '<small>' + esc(x.sector) + '</small></span></td><td class="n">' + x.cis.score + '</td><td>' + V.gradeOf(x) + '</td><td>' + V.riskMeter(x.orbit.transition.risk) + '</td><td class="r num">' + (x.orbit.transition.components.intensity_t_per_usd_m == null ? '—' : Math.round(x.orbit.transition.components.intensity_t_per_usd_m).toLocaleString('en-US')) + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>';
      var peers = d.list.filter(function (x) { return x.sector_id === c.sector_id; }).sort(function (a, b) { return (b.cis.score || -1) - (a.cis.score || -1); });
      var sectors = '<section class="panel c5"><div class="panel-h"><h3>Where ' + esc(c.name) + ' stands</h3><div class="sub">' + (c.rank ? 'Rank ' + c.rank + ' of ' + d.universe.rated + ' rated companies' : 'Not ranked — CIS not published') + ' · ' + esc(c.sector) + ' peers.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
        peers.map(function (x) { return '<tr class="click' + (x.id === c.id ? ' sel' : '') + '" data-go="pulse?c=' + x.id + '"><td>' + esc(x.name) + '</td><td class="r num">' + (x.cis.rated ? x.cis.score : 'NR') + '</td><td>' + V.riskMeter(x.orbit.transition.risk) + '</td></tr>'; }).join('') +
        '</tbody></table></div><div class="panel-h" style="border-top:1px solid var(--border)"><h3>Sector comparison</h3></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Sector</th><th class="r">Rated</th><th class="r">Avg CIS</th><th class="r">Avg transition risk</th></tr></thead><tbody>' +
        d.universe.sectors.map(function (s) { return '<tr' + (s.id === c.sector_id ? ' class="sel"' : '') + '><td>' + esc(s.name) + '</td><td class="r">' + s.rated + '/' + s.companies + '</td><td class="r num">' + (s.cis_avg == null ? '—' : s.cis_avg) + '</td><td class="r num">' + s.transition_avg + '</td></tr>'; }).join('') +
        '</tbody></table></div></section>';
      return top + hold + '<div class="grid">' + scen + conc + '</div><div class="grid">' + rank + sectors + '</div>' +
        '<p class="note">Not computed: ' + esc(['Financed emissions (needs holding values and EVIC)', 'Portfolio physical Climate VaR (needs asset geolocation)'].join('; ')) + '.</p>';
    }, function (c, d) {
      var ui = ctx.ui, R = ctx.root;
      var commit = function () { saveHoldings(ui.h); ctx.rerender(); };
      on(R, 'change', '[data-padd-sel]', function (t) { if (!t.value) return; ui.h.push({ id: t.value, weight: 1 / (ui.h.length + 1) }); commit(); });
      on(R, 'change', '[data-pw]', function (t) { ui.h[+t.getAttribute('data-pw')].weight = Math.max(0, +t.value || 0) / 100; commit(); });
      on(R, 'click', '[data-prm]', function (t) { if (ui.h.length > 1) { ui.h.splice(+t.getAttribute('data-prm'), 1); commit(); } });
      on(R, 'click', '[data-peq]', function () { ui.h.forEach(function (h) { h.weight = Math.round(1e6 / ui.h.length) / 1e6; }); commit(); });
      on(R, 'click', '[data-preset]', function () { ui.h = d.portfolio.holdings.map(function (h) { return { id: h.id, weight: h.weight }; }); try { localStorage.removeItem(PKEY); } catch (e) {} ctx.rerender(); });
    });
  }

  /* ════════════════════════════════════════════════════════════════
     19 · SIGNAL™ — regulatory & disclosure intelligence
     ════════════════════════════════════════════════════════════════ */
  function signalView(ctx) {
    shell(ctx, 'signal', 'Module 19 · SIGNAL™', 'Climate & regulatory intelligence',
      'External developments that can affect this company’s climate and financial exposure. A dated regulatory register and historical report findings — never presented as live monitoring.', function (c, d) {
      var S = c.signal;
      var feed = '<div class="callout plain os-feed" style="margin-bottom:16px"><b>Live monitoring: not connected.</b> ' + esc(S.events.note) + ' Regulatory register ' + esc(S.register_version) + ', compiled ' + esc(S.register_compiled) + ': status lines reflect the compiler’s knowledge at that date — verify at the official source.</div>';
      var regs = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Regulatory exposure alerts</h3><div class="sub">' + S.regulatory.length + ' instrument(s) whose screening rule (domicile, sector) matches ' + esc(c.name) + '. A screen, not a legal determination.</div></div><div class="panel-b"><div class="os-regs">' +
        (S.regulatory.length ? S.regulatory.map(function (r) {
          return '<article class="os-reg"><div class="os-reg-h"><span class="chip ' + (r.type === 'carbon_price' ? 'warn' : 'acc') + '">' + (r.type === 'carbon_price' ? 'Carbon price' : 'Disclosure') + '</span><span class="note">' + esc(r.jurisdiction) + '</span></div>' +
            '<h4>' + esc(r.title) + '</h4><p class="note">' + esc(r.instrument) + '</p><p>' + esc(r.status) + '</p>' +
            (r.key_dates.length ? '<ul class="os-dates">' + r.key_dates.map(function (k) { return '<li><b class="num">' + esc(k[0]) + '</b> ' + esc(k[1]) + '</li>'; }).join('') + '</ul>' : '') +
            '<p class="note"><b>Channel:</b> ' + esc(r.channel) + ' <b>Screen:</b> ' + esc(r.applies_note) + '</p>' +
            (r.impact ? '<div class="os-impact">' + kind('modelled', 'Potential financial impact') + ' ' + esc(r.impact.text) + (r.impact.page ? ' ' + plink(c, r.impact.page) : '') + '</div>' : '') +
            '<p class="note"><a class="linkbtn" href="' + esc(r.source) + '" target="_blank" rel="noopener">Official source</a>' + (r.source_2 ? ' · <a class="linkbtn" href="' + esc(r.source_2) + '" target="_blank" rel="noopener">Further source</a>' : '') + '</p></article>';
        }).join('') : '<p class="note">No instrument in the register matches this company’s screening profile.</p>') + '</div></div></section>';
      var sev = { elevated: 'crit', moderate: 'warn', info: '' };
      var alerts = '<section class="panel"><div class="panel-h"><h3>Corporate disclosure alerts</h3><div class="sub">Findings from the ' + esc(c.report.fy) + ' report (retrieved ' + esc(c.report.retrieved) + '). Historical — dated by the report, not live.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Severity</th><th>Finding</th><th>Source</th><th>Dated</th></tr></thead><tbody>' +
        (S.alerts.length ? S.alerts.map(function (a) { return '<tr><td><span class="chip dot ' + sev[a.severity] + '">' + esc(a.severity) + '</span></td><td style="max-width:620px">' + esc(a.text) + '</td><td class="note">' + esc(a.source) + '</td><td class="note">' + esc(a.dated) + '</td></tr>'; }).join('') : '<tr><td colspan="4" class="empty">No alerts from this report.</td></tr>') +
        '</tbody></table></div></section>';
      return feed + regs + alerts;
    });
  }

  /* ════════════════════════════════════════════════════════════════
     20 · NEXUS™ — data infrastructure, provenance and lineage
     ════════════════════════════════════════════════════════════════ */
  function nexusView(ctx) {
    shell(ctx, 'nexus', 'Module 20 · NEXUS™', 'Institutional data infrastructure',
      'Where every value came from and how it was transformed: the unified company profile, data quality, evidence lineage, source registry, integration status and audit history.', function (c, d) {
      var N = c.nexus, R = d.meta.sources, tab = ctx.query.t || 'company';
      var tabs = '<div class="tabs" role="tablist">' + [['company', 'Company data'], ['lineage', 'Evidence lineage'], ['sources', 'Source registry'], ['audit', 'Audit history']].map(function (t) {
        return '<button role="tab" data-go="nexus?c=' + c.id + '&t=' + t[0] + '" aria-selected="' + (tab === t[0]) + '">' + t[1] + '</button>'; }).join('') + '</div>';
      var body = '';
      if (tab === 'company') {
        body = '<div class="grid"><section class="panel c5"><div class="panel-h"><h3>Unified company data profile</h3><div class="sub">One master record; every product reads it by company ID.</div></div><div class="panel-b flush"><table class="tbl"><tbody>' +
          [['Company ID', '<code>' + esc(N.profile.company_id) + '</code>'], ['Name', esc(N.profile.name)], ['Sector / sub-sector', esc(N.profile.sector) + ' · ' + esc(N.profile.subsector)], ['Sector archetype', esc(N.profile.archetype)],
           ['Country (ISO)', esc(N.profile.country) + ' (' + esc(N.profile.iso3) + ')'], ['Headquarters', esc(N.profile.headquarters)], ['Report ID', '<code>' + esc(N.profile.report_id) + '</code>'], ['Report', esc(N.profile.report_type) + ' · ' + esc(N.profile.fy)],
           ['Reporting period', esc(N.profile.reporting_period)], ['Report host', esc(N.profile.report_host)], ['SHA-256', '<code style="font-size:11px">' + esc(c.report.sha256) + '</code>']].map(function (r) { return '<tr><td class="muted">' + r[0] + '</td><td>' + r[1] + '</td></tr>'; }).join('') +
          '</tbody></table></div></section>' +
          '<section class="panel c7"><div class="panel-h"><h3>Data quality</h3><div class="sub">Status of each field used by the products.</div></div><div class="panel-b flush tblw" style="max-height:470px;overflow:auto"><table class="tbl"><thead><tr><th>Field</th><th>Status</th><th>Source</th><th class="r">Page</th></tr></thead><tbody>' +
          N.quality.map(function (q) { return '<tr><td>' + esc(q.field) + '</td><td>' + kind(q.status) + '</td><td class="note">' + esc(q.source) + '</td><td class="r">' + plink(c, q.page) + '</td></tr>'; }).join('') +
          '</tbody></table></div></section></div>' +
          (N.alignment.length ? '<div class="callout plain" style="margin-bottom:16px"><b>Boundary and period alignment.</b><ul class="os-list">' + N.alignment.map(function (a) { return '<li>' + esc(a) + '</li>'; }).join('') + '</ul></div>' : '') +
          '<section class="panel"><div class="panel-h"><h3>Data refresh status</h3></div><div class="panel-b"><table class="tbl"><tbody>' +
          '<tr><td>Report retrieved from the official source</td><td class="r num">' + esc(N.refresh.report_retrieved) + '</td></tr><tr><td>ECB reference rates up to</td><td class="r num">' + esc(N.refresh.fx_to) + '</td></tr>' +
          '<tr><td>ND-GAIN Country Index retrieved</td><td class="r num">' + esc(N.refresh.ndgain) + '</td></tr><tr><td>Regulatory register compiled</td><td class="r num">' + esc(N.refresh.register) + '</td></tr><tr><td>Intelligence build</td><td class="r num">' + esc(d.meta.generated) + '</td></tr></tbody></table></div></section>';
      } else if (tab === 'lineage') {
        body = N.lineage.length ? N.lineage.map(function (l) {
          return '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>' + esc(l.label) + '</h3><span class="toolbar">' + kind('verified') + '</span></div><div class="panel-b"><ol class="os-lineage">' +
            l.steps.map(function (s) { return '<li><b>' + esc(s.step) + '</b><span>' + esc(s.detail) + (s.page ? ' ' + plink(c, s.page, 'Open p. ' + s.page) : '') + (s.url ? ' <a class="linkbtn" href="' + esc(s.url) + '" target="_blank" rel="noopener">Official PDF</a>' : '') + '</span></li>'; }).join('') + '</ol></div></section>';
        }).join('') : '<section class="panel"><div class="empty">No analyst-verified figure for ' + esc(c.name) + ' yet, so there is no lineage to show. Disclosure evidence remains page-referenced in PRISM and Module 11.</div></section>';
      } else if (tab === 'sources') {
        body = '<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h3>Data source registry</h3><div class="sub">External datasets with retrieval time and SHA-256, and curated Climactix references.</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Dataset</th><th>Publisher</th><th>Retrieved</th><th>Used by</th><th>Licence / terms</th></tr></thead><tbody>' +
          R.external.map(function (e) { return '<tr><td><a class="linkbtn" href="' + esc(e.landing) + '" target="_blank" rel="noopener">' + esc(e.name) + '</a><div class="note"><code style="font-size:11px">' + esc(e.sha256.slice(0, 20)) + '…</code></div></td><td>' + esc(e.publisher) + '</td><td class="num">' + esc(e.retrieved_at.slice(0, 10)) + '</td><td>' + esc(e.used_by.join(', ')) + '</td><td class="note">' + esc(e.licence) + '</td></tr>'; }).join('') +
          R.curated.map(function (e) { return '<tr><td>' + esc(e.name) + '<div class="note">' + esc(e.version) + '</div></td><td>Climactix (curated)</td><td class="num">' + esc(d.meta.generated) + '</td><td>—</td><td class="note">' + esc((e.about || '').slice(0, 220)) + '…</td></tr>'; }).join('') +
          '</tbody></table></div></section><div class="grid"><section class="panel c6"><div class="panel-h"><h3>API integration status</h3><div class="sub">Climactix intelligence API (sustainability_intel, FastAPI, authenticated).</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
          R.api.map(function (a) { return '<tr><td><code style="font-size:12px">' + esc(a.route) + '</code><div class="note">' + esc(a.purpose) + '</div></td><td class="r"><span class="chip dot ok">Implemented</span></td></tr>'; }).join('') +
          '</tbody></table></div></section><section class="panel c6"><div class="panel-h"><h3>Integrations</h3><div class="sub">Connected sources and the datasets still needed.</div></div><div class="panel-b flush tblw"><table class="tbl"><tbody>' +
          R.integrations.map(function (a) { return '<tr><td><span class="co" style="font-weight:500">' + esc(a.name) + '<small>' + esc(a.provider) + ' · ' + esc(a.note) + '</small></span></td><td class="r">' + (a.status === 'connected' ? '<span class="chip dot ok">Connected</span>' : '<span class="chip dot">Not connected</span>') + '</td></tr>'; }).join('') +
          '</tbody></table></div></section></div>';
      } else {
        body = '<section class="panel"><div class="panel-h"><h3>Audit history</h3><div class="sub">Repository audit trail for ' + esc(c.name) + ' (retrieval, verification, scoring).</div></div><div class="panel-b flush tblw"><table class="tbl"><thead><tr><th>Time (UTC)</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead><tbody>' +
          (N.audit.length ? N.audit.slice().reverse().map(function (a) { return '<tr><td class="num note">' + esc(a.ts) + '</td><td>' + esc(a.actor) + '</td><td><code style="font-size:12px">' + esc(a.action) + '</code></td><td class="note">' + esc(a.entity_id) + '</td><td class="note" style="max-width:420px">' + esc(a.detail) + '</td></tr>'; }).join('') : '<tr><td colspan="5" class="empty">No audit events recorded.</td></tr>') +
          '</tbody></table></div></section>';
      }
      return tabs + body;
    });
  }

  /* ════════════════════════════════════════════════════════════════
     21 · DECISION BRIEF — synthesis across products (printable)
     ════════════════════════════════════════════════════════════════ */
  function briefDoc(c, d) {
    var s = c.cis, res = M.simulate(c, M.defaults()), nz = res.nz15, b2 = res.b2, P = c.prism, O = c.orbit;
    var row = function (a, b) { return '<tr><td>' + a + '</td><td>' + b + '</td></tr>'; };
    var gaps = s.missing.slice(0, 8);
    var qs = [];
    P.claims.forEach(function (cl) { if (cl.status === 'insufficient') qs.push('Provide the evidence behind: ' + cl.label.toLowerCase() + ' — ' + cl.why); });
    if (!c.fin.ebitda && !c.financial_sector) qs.push('Provide EBITDA (or operating profit) for the reporting year so carbon-cost sensitivity can be expressed against earnings.');
    if (!c.vector.inputs.ready) qs.push('Provide Scope 1 and Scope 2 emissions in a verifiable table with the consolidation boundary.');
    if (O.physical.geography == null) qs.push('Disclose the locations of material assets so physical risk can be assessed at site level.');
    (P.gaps || []).filter(function (g) { return g.priority === 'High'; }).slice(0, 3).forEach(function (g) { qs.push(g.action); });
    return '<div class="doc"><div class="doc-flag" style="color:#0B3D91;border-color:#C9D6EA;background:#F1F5FB">Climactix intelligence brief · published report data · modelled values labelled · not a credit rating or investment advice</div>' +
      '<h3>' + esc(c.name) + ' — Climate decision brief</h3><p>' + esc(c.subsector) + ' · ' + esc(c.country) + ' · ' + esc(c.report.type) + ' (' + esc(c.report.fy) + ') · company ID ' + esc(c.id) + ' · built ' + esc(d.meta.generated) + '</p>' +
      '<h4>1 · Position</h4><table>' + row('Climate Intelligence Score', s.rated ? s.score + ' / 100 (' + s.grade + ')' : 'Not rated — ' + esc(s.not_rated_reason)) + row('Confidence', s.confidence_band + ' (' + s.confidence + ' / 100)') + row('Disclosure quality (Module 11)', c.sri.overall + ' / 100 (' + c.sri.band + ')') + row('Rank', c.rank ? c.rank + ' of ' + d.universe.rated + ' rated companies' : 'Not ranked') + '</table>' +
      '<h4>2 · Climate risk (ORBIT)</h4><table>' + row('Physical risk (domicile proxy, low confidence)', Math.round(O.physical.risk) + ' / 100 · ' + esc(O.physical.quadrant)) + row('Transition risk', Math.round(O.transition.risk) + ' / 100 · ' + esc(O.transition.quadrant)) +
        row('Carbon intensity', O.transition.components.intensity_t_per_usd_m == null ? 'Not available' : O.transition.components.intensity_t_per_usd_m.toLocaleString('en-US') + ' tCO₂e / US$m revenue') + '</table>' +
      '<h4>3 · Scenario exposure (VECTOR, modelled)</h4>' + (nz ? '<table>' + row('Gross carbon cost 2030, 1.5°C (US$' + Math.round(nz.at[2030].price) + '/t)', M.usd(nz.at[2030].cost_usd) + (nz.at[2030].pct_ebitda != null ? ' · ' + M.pct(nz.at[2030].pct_ebitda) + ' of EBITDA' : '')) +
        row('Gross carbon cost 2030, below 2°C', M.usd(b2.at[2030].cost_usd) + (b2.at[2030].pct_ebitda != null ? ' · ' + M.pct(b2.at[2030].pct_ebitda) + ' of EBITDA' : '')) +
        row('Transition Climate VaR proxy (1.5°C, to 2050)', nz.cvar_pct_ebitda == null ? 'Needs verified EBITDA' : M.pct(nz.cvar_pct_ebitda) + ' of PV EBITDA') + '</table><p>Assumptions: all verified Scope 1+2 emissions priced, no pass-through, emissions held flat; carbon prices are Climactix assumptions, not NGFS output.</p>' : '<p>Not modelled: verified Scope 1 and 2 emissions are not available.</p>') +
      '<h4>4 · Disclosure credibility (PRISM)</h4><table>' + row('Evidence-backed claims', P.scores.evidence_backed_pct == null ? '—' : P.scores.evidence_backed_pct + '% (' + P.claims_backed + ' of ' + P.claims_made + ')') + row('Greenwashing screen', P.scores.greenwashing_risk == null ? 'No claims' : P.scores.greenwashing_risk + ' / 100 (' + P.scores.greenwashing_band + ') — screening indicator, not an allegation') + row('Consistency', P.scores.consistency + ' / 100') + '</table>' +
      '<h4>5 · Value chain (ATLAS)</h4><p>Scope 3: ' + (c.atlas.scope3.status === 'verified' ? M.tonnes(c.atlas.scope3.value) + (c.atlas.scope3.share_of_total_pct != null ? ' (' + c.atlas.scope3.share_of_total_pct + '% of footprint)' : '') : c.atlas.scope3.status === 'located' ? 'disclosed, figure not isolated' : 'not disclosed') + '. ' + c.atlas.scope3.categories_referenced + ' of 15 categories referenced. No supplier relationships mapped (none evidenced).</p>' +
      '<h4>6 · Regulatory exposure (SIGNAL, register ' + esc(c.signal.register_compiled) + ')</h4>' + (c.signal.regulatory.length ? '<ul>' + c.signal.regulatory.map(function (r) { return '<li>' + esc(r.title) + '</li>'; }).join('') + '</ul>' : '<p>None matched.</p>') +
      '<h4>7 · Financial materiality (LEDGER)</h4><table>' + c.ledger.materiality.map(function (m) { return row(esc(m.item), m.value == null ? 'Not quantifiable' : M.pct(m.value) + ' · ' + m.band); }).join('') + '</table>' +
      '<h4>8 · Data gaps and confidence</h4>' + (gaps.length ? '<ul>' + gaps.map(function (g) { return '<li>' + esc(g.dimension) + ' — ' + esc(g.indicator) + ': ' + esc(g.basis) + '</li>'; }).join('') + '</ul>' : '<p>No missing indicators.</p>') +
      '<h4>9 · Questions for management</h4>' + (qs.length ? '<ol>' + qs.slice(0, 7).map(function (q) { return '<li>' + esc(q) + '</li>'; }).join('') + '</ol>' : '<p>None generated.</p>') +
      '<p style="margin-top:24px">Prepared from the company’s published report, analyst-verified figures, ECB reference rates, ND-GAIN country data and the dated Climactix regulatory register. Modelled values depend on stated assumptions. This brief supports analysis; it is not a credit rating, an underwriting decision or investment advice.</p></div>';
  }

  function briefView(ctx) {
    shell(ctx, 'brief', 'Module 21 · Decision intelligence', 'Decision brief',
      'The walkthrough’s final step: one page that brings the products together for a credit committee, underwriting review or investment meeting — with every figure’s kind and limits stated.', function (c, d) {
      return '<div class="toolbar" style="margin-bottom:16px"><button class="btn primary" data-brief-print>Print or save as PDF</button><button class="btn" data-go="intel?c=' + c.id + '">Back to the profile</button></div>' + briefDoc(c, d);
    }, function (c, d) {
      on(ctx.root, 'click', '[data-brief-print]', function () { X.printDoc(briefDoc(c, d)); });
    });
  }

  X.view('ledger', ledgerView);
  X.view('atlas', atlasView);
  X.view('pulse', pulseView);
  X.view('signal', signalView);
  X.view('nexus', nexusView);
  X.view('brief', briefView);
})();
