/* ════════════════════════════════════════════════════════════════════
   CLIMACTIX TERMINAL — CLIMATE INTELLIGENCE OS · DATA + MODELS
   Exports window.CXOS.

   Data: terminal-intel-data.json, exported by sustainability_intel
   (python -m sri.intel.build). Every company record is keyed by the
   repository company ID shared with Module 11.

   VECTOR and PULSE are re-run in the browser so users can change
   assumptions; the formulas mirror sri/intel/vector.py and pulse.py
   exactly (a parity test compares both). Everything here is modelled
   from verified inputs under stated assumptions — never a forecast.
   ════════════════════════════════════════════════════════════════════ */
window.CXOS = (function () {
  'use strict';
  var DATA = null, loading = null, failed = null;

  function load() {
    if (!loading) loading = fetch('terminal-intel-data.json?v=3', { cache: 'force-cache' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (d) {
      DATA = d;
      d.list = Object.keys(d.companies).map(function (k) { return d.companies[k]; });
      d.scenarioBy = {};
      d.meta.assumptions.scenarios.forEach(function (s) { d.scenarioBy[s.id] = s; });
      return d;
    }).catch(function (e) { failed = e; loading = null; throw e; });
    return loading;
  }

  /* ── VECTOR (mirror of sri/intel/vector.py) ─────────────────────── */
  function pricePath(scn, years, first, last) {
    var out = {}, pts = years.map(function (y, i) { return [y, scn.prices[i]]; });
    for (var y = first; y <= last; y++) {
      if (y <= pts[0][0]) { out[y] = pts[0][1]; continue; }
      var hit = false;
      for (var i = 0; i < pts.length - 1; i++) {
        var a = pts[i], b = pts[i + 1];
        if (a[0] <= y && y <= b[0]) { out[y] = a[1] + (b[1] - a[1]) * (y - a[0]) / (b[0] - a[0]); hit = true; break; }
      }
      if (!hit) out[y] = pts[pts.length - 1][1];
    }
    return out;
  }

  function run(inp, scn, years, p) {
    if (!inp.ready) return null;
    var first = 2026, last = +(p.horizon_end || 2050), end = Math.max(last, 2050);
    var prices = pricePath(scn, years, first, end);
    var cov = p.coverage_pct / 100, pt = p.pass_through_pct / 100, r = p.discount_rate_pct / 100;
    var y0 = inp.ghg_fy || first - 1, nz = inp.net_zero;
    var s1 = inp.s1 != null ? inp.s1 : inp.s12;
    var s2 = inp.combined_only ? 0 : (inp.s2 || 0);
    var base = s1 + (p.include_scope2 ? s2 : 0);
    var series = [], pvCost = 0, pvE = 0, pvR = 0;
    for (var y = first; y <= end; y++) {
      var f = 1;
      if (p.emissions_path === 'commitment' && nz && nz > y0) f = Math.max(0, 1 - (y - y0) / (nz - y0));
      var direct = prices[y] * cov * s1 * f * (1 - pt);
      var indirect = prices[y] * cov * (p.include_scope2 ? s2 : 0) * f * (1 - pt);
      var cost = direct + indirect;
      series.push({ year: y, price: Math.round(prices[y] * 100) / 100, emissions: Math.round(base * f * 10) / 10, cost_usd: cost, direct_usd: direct, indirect_usd: indirect,
                    pct_revenue: inp.revenue_usd ? 100 * cost / inp.revenue_usd : null, pct_ebitda: inp.ebitda_usd ? 100 * cost / inp.ebitda_usd : null });
      if (y <= last) {
        var d = Math.pow(1 + r, y - first + 1);
        pvCost += cost / d;
        if (inp.ebitda_usd) pvE += inp.ebitda_usd / d;
        if (inp.revenue_usd) pvR += inp.revenue_usd / d;
      }
    }
    var at = {}; series.forEach(function (s) { at[s.year] = s; });
    return { scenario: scn.id, series: series, at: at, pv_cost_usd: pvCost,
             cvar_pct_ebitda: pvE ? 100 * pvCost / pvE : null, cvar_pct_revenue: pvR ? 100 * pvCost / pvR : null };
  }

  function defaults() { var d = DATA.meta.assumptions.defaults, o = {}; for (var k in d) o[k] = d[k]; return o; }
  function scenarios(overrides) {
    return DATA.meta.assumptions.scenarios.map(function (s) {
      return overrides && overrides[s.id] ? { id: s.id, name: s.name, family: s.family, temperature: s.temperature, narrative: s.narrative, prices: overrides[s.id] } : s;
    });
  }
  function simulate(c, params, overrides) {
    var a = DATA.meta.assumptions, out = {};
    scenarios(overrides).forEach(function (s) { out[s.id] = run(c.vector.inputs, s, a.years, params); });
    return out;
  }

  /* ── PULSE (mirror of sri/intel/pulse.py) ───────────────────────── */
  function portfolio(holdings) {
    var a = DATA.meta.assumptions, p = defaults(), tot = 0;
    holdings.forEach(function (h) { tot += h.weight; });
    tot = tot || 1;
    var rows = holdings.map(function (h) {
      var c = DATA.companies[h.id], res = simulate(c, p), cost = {};
      a.scenarios.forEach(function (s) { cost[s.id] = res[s.id] ? res[s.id].at[2030].pct_ebitda : null; });
      return { id: c.id, name: c.name, sector: c.sector, weight: h.weight / tot, cis: c.cis.score, intensity: c.orbit.transition.components.intensity_t_per_usd_m,
               cvar: res.nz15 ? res.nz15.cvar_pct_ebitda : null,
               transition_risk: c.orbit.transition.risk, physical_risk: c.orbit.physical.risk, cost: cost,
               net_zero: c.targets.net_zero, interim: !!(c.targets.interim && c.targets.interim.length), sbti: c.sbti };
    });
    function wavg(get) {
      var w = 0, s = 0;
      rows.forEach(function (x) { var v = get(x); if (v != null) { w += x.weight; s += x.weight * v; } });
      return { v: w ? s / w : null, cov: Math.round(1000 * w) / 10 };
    }
    var scen = {};
    a.scenarios.forEach(function (s) { var r = wavg(function (x) { return x.cost[s.id]; }); scen[s.id] = { name: s.name, pct_ebitda_2030: r.v, coverage_pct: r.cov }; });
    var sectors = {};
    rows.forEach(function (x) { sectors[x.sector] = (sectors[x.sector] || 0) + x.weight; });
    var hhi = 0; Object.keys(sectors).forEach(function (k) { hhi += sectors[k] * sectors[k]; });
    var share = function (f) { var s = 0; rows.forEach(function (x) { if (f(x)) s += x.weight; }); return Math.round(1000 * s) / 10; };
    var cis = wavg(function (x) { return x.cis; }), waci = wavg(function (x) { return x.intensity; }), cvar = wavg(function (x) { return x.cvar; });
    return { holdings: rows, weighted_cis: cis.v, cis_coverage_pct: cis.cov, waci: waci.v, waci_coverage_pct: waci.cov,
             climate_var_pct_ebitda: cvar.v, climate_var_coverage_pct: cvar.cov,
             transition_risk: wavg(function (x) { return x.transition_risk; }).v, physical_risk: wavg(function (x) { return x.physical_risk; }).v,
             scenarios: scen, sector_weights: sectors, sector_hhi: hhi,
             high_risk: rows.filter(function (x) { return (x.cis != null && x.cis < 45) || (x.transition_risk != null && x.transition_risk >= 60); }).map(function (x) { return x.name; }),
             decarbonisation: { net_zero_pct: share(function (x) { return x.net_zero; }), interim_pct: share(function (x) { return x.interim; }), sbti_pct: share(function (x) { return x.sbti; }) } };
  }

  /* ── Formatting ─────────────────────────────────────────────────── */
  function usd(v, dp) {
    if (v == null || isNaN(v)) return '—';
    var a = Math.abs(v), s = v < 0 ? '−' : '';
    if (a >= 1e9) return s + 'US$' + (a / 1e9).toFixed(dp == null ? 2 : dp) + ' bn';
    if (a >= 1e6) return s + 'US$' + (a / 1e6).toFixed(dp == null ? 1 : dp) + ' m';
    if (a >= 1e3) return s + 'US$' + (a / 1e3).toFixed(0) + ' k';
    return s + 'US$' + a.toFixed(0);
  }
  function tonnes(v) {
    if (v == null) return '—';
    var a = Math.abs(v);
    if (a >= 1e6) return (v / 1e6).toFixed(2) + ' Mt';
    if (a >= 1e3) return (v / 1e3).toFixed(1) + ' kt';
    return Math.round(v) + ' t';
  }
  function local(v, cur) {
    if (v == null) return '—';
    var a = Math.abs(v);
    if (cur === 'INR') return (a >= 1e7 ? '₹' + (v / 1e7).toLocaleString('en-IN', { maximumFractionDigits: 0 }) + ' crore' : '₹' + v.toLocaleString('en-IN'));
    if (a >= 1e9) return cur + ' ' + (v / 1e9).toFixed(2) + ' bn';
    if (a >= 1e6) return cur + ' ' + (v / 1e6).toFixed(1) + ' m';
    return cur + ' ' + Math.round(v).toLocaleString('en-US');
  }
  function pct(v, dp) { return v == null || isNaN(v) ? '—' : v.toFixed(dp == null ? 1 : dp) + '%'; }

  return {
    load: load, ready: function () { return !!DATA; }, failed: function () { return failed; }, data: function () { return DATA; },
    company: function (id) { return DATA && DATA.companies[id]; },
    pricePath: pricePath, run: run, simulate: simulate, defaults: defaults, scenarios: scenarios, portfolio: portfolio,
    usd: usd, tonnes: tonnes, local: local, pct: pct
  };
})();
