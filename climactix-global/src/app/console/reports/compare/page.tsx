"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { Alert, Async, Empty, PageHead, Panel } from "@/components/cxt/ui";
import { type CompanyBrief, type Dimension, type Page, useSri } from "@/lib/sri/api";
import { Band, ConfBadge, DIM_SHORT, GroupedBars, ModuleNav, SCORE_LABEL, Tco2e } from "@/components/sri/ui";

interface Cmp extends CompanyBrief {
  pending?: boolean; scores: Record<string, number>; dimensions: Record<string, number>; data_completeness: number; confidence: number; confidence_band: string;
  ghg_located: Record<"scope1" | "scope2" | "scope3", { located: boolean; page: number | null }>;
  emissions: Record<string, { value: number; unit: string; fiscal_year: number | null; page: number; verification_status: string } | null>;
  targets: { net_zero_year: number | null; interim: { reduction_pct: number; target_year: number; base_year: number | null }[] };
  climate_risk: { physical: string; transition: string; scenario_analysis: string; hazards: string[]; scenarios: string[] };
  governance: Record<string, number>; assurance: { level: string | null; providers: string[] }; frameworks: string[]; missing_count: number;
}

const STATUS: Record<string, string> = { disclosed: "Disclosed", not_found: "Not disclosed", referenced_only: "Index only" };

function CompareInner() {
  const sp = useSearchParams();
  const router = useRouter();
  const initial = (sp?.get("companies") ?? "holcim,ultratech-cement,tata-steel").split(",").filter(Boolean);
  const [sel, setSel] = useState<string[]>(initial);
  const [q, setQ] = useState("");
  const all = useSri<Page<CompanyBrief>>("/companies", { scored_only: true, page_size: 200, sort: "name" });
  const cmp = useSri<{ companies: Cmp[]; dimensions: Dimension[]; governance_indicators: { key: string; label: string }[] }>(sel.length >= 2 ? "/compare" : null, { companies: sel.join(",") });
  const toggle = (id: string) => {
    const next = sel.includes(id) ? sel.filter((x) => x !== id) : sel.length >= 6 ? sel : [...sel, id];
    setSel(next);
    router.replace(`/console/reports/compare?companies=${next.join(",")}`);
  };
  const options = useMemo(() => (all.data?.items ?? []).filter((c) => !q || c.name.toLowerCase().includes(q.toLowerCase()) || c.sector.name.toLowerCase().includes(q.toLowerCase())), [all.data, q]);

  return (
    <>
      <PageHead eyebrow="Sustainability report intelligence" title="Comparative analysis" sub="Select two to six companies to compare Climactix Scores, ESG dimensions, climate-risk disclosure, reported emissions, targets, governance, assurance and completeness." />
      <ModuleNav />
      <Panel title={`Selection (${sel.length}/6)`} action={<input className="in" style={{ width: 240 }} placeholder="Filter by company or sector" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Filter companies" />}>
        <div className="sri-sel">{options.map((c) => <button key={c.id} className={sel.includes(c.id) ? "on" : ""} onClick={() => toggle(c.id)} aria-pressed={sel.includes(c.id)}>{c.name}</button>)}</div>
      </Panel>
      {sel.length < 2 ? <Empty title="Select at least two companies" /> : (
        <Async r={cmp} rows={6}>{(d) => {
          const cs = d.companies.filter((c) => !c.pending);
          const col = (render: (c: Cmp) => React.ReactNode) => cs.map((c) => <td key={c.id}>{render(c)}</td>);
          const periods = new Set(cs.map((c) => c.report.fy_label));
          return (
            <>
              {periods.size > 1 && <Alert kind="warn">Reporting periods differ ({Array.from(periods).join(", ")}). Disclosure-quality scores are comparable; reported figures are not period-aligned.</Alert>}
              <Panel title="ESG dimension comparison">
                <GroupedBars series={cs.map((c) => ({ name: c.name, values: c.dimensions }))} cats={d.dimensions.map((x) => ({ id: x.id, label: DIM_SHORT[x.id] }))} />
              </Panel>
              <Panel title="Side-by-side" flush>
                <div className="cx-table-wrap"><table className="t">
                  <thead><tr><th style={{ width: 220 }}>{""}</th>{cs.map((c) => <th key={c.id}><Link href={`/console/reports/companies/${c.id}`}>{c.name}</Link><div className="small muted" style={{ fontWeight: 400 }}>{c.sector.name} · {c.report.fy_label}</div></th>)}</tr></thead>
                  <tbody>
                    <tr className="sub"><td colSpan={cs.length + 1}>Climactix Scores</td></tr>
                    {Object.keys(SCORE_LABEL).map((k) => <tr key={k}><td>{SCORE_LABEL[k]}</td>{col((c) => <span className="num">{c.scores[k]?.toFixed(1)}{k === "overall" && <> <Band band={c.score?.band} score={c.scores.overall} /></>}</span>)}</tr>)}
                    <tr><td>Data completeness</td>{col((c) => `${c.data_completeness}%`)}</tr>
                    <tr><td>Confidence</td>{col((c) => <ConfBadge band={c.confidence_band} value={c.confidence} />)}</tr>
                    <tr><td>Missing disclosures</td>{col((c) => c.missing_count)}</tr>
                    <tr className="sub"><td colSpan={cs.length + 1}>Reported emissions (as published)</td></tr>
                    <tr><td>Scope 1</td>{col((c) => <><Tco2e v={c.emissions.scope1?.value} located={c.ghg_located.scope1.located} />{c.emissions.scope1 && <div className="small muted">FY{c.emissions.scope1.fiscal_year} · p.{c.emissions.scope1.page}</div>}</>)}</tr>
                    <tr><td>Scope 2</td>{col((c) => { const e = c.emissions.scope2_market ?? c.emissions.scope2 ?? c.emissions.scope2_location; return <><Tco2e v={e?.value} located={c.ghg_located.scope2.located} />{e && <div className="small muted">{c.emissions.scope2_market ? "market-based" : c.emissions.scope2_location && !c.emissions.scope2 ? "location-based" : "method as reported"} · p.{e.page}</div>}</>; })}</tr>
                    <tr><td>Scope 3</td>{col((c) => <><Tco2e v={c.emissions.scope3?.value} located={c.ghg_located.scope3.located} />{c.emissions.scope3 && <div className="small muted">p.{c.emissions.scope3.page}</div>}</>)}</tr>
                    <tr className="sub"><td colSpan={cs.length + 1}>Targets</td></tr>
                    <tr><td>Net-zero year</td>{col((c) => c.targets.net_zero_year ?? <span className="muted">Not disclosed</span>)}</tr>
                    <tr><td>Interim targets</td>{col((c) => c.targets.interim.length ? c.targets.interim.map((t, i) => <div key={i} className="small">{t.reduction_pct}% by {t.target_year}{t.base_year ? ` vs ${t.base_year}` : ""}</div>) : <span className="muted">Not disclosed</span>)}</tr>
                    <tr className="sub"><td colSpan={cs.length + 1}>Climate risk disclosure</td></tr>
                    <tr><td>Physical risk</td>{col((c) => <>{STATUS[c.climate_risk.physical] ?? c.climate_risk.physical}<div className="small muted">{c.climate_risk.hazards.join(", ")}</div></>)}</tr>
                    <tr><td>Transition risk</td>{col((c) => STATUS[c.climate_risk.transition] ?? c.climate_risk.transition)}</tr>
                    <tr><td>Scenario analysis</td>{col((c) => <>{STATUS[c.climate_risk.scenario_analysis] ?? c.climate_risk.scenario_analysis}<div className="small muted">{c.climate_risk.scenarios.join(", ")}</div></>)}</tr>
                    <tr className="sub"><td colSpan={cs.length + 1}>Governance (indicator credit)</td></tr>
                    {d.governance_indicators.map((g) => <tr key={g.key}><td>{g.label}</td>{col((c) => { const p = c.governance[g.key] ?? 0; return p === 0 ? <span className="muted">Not disclosed</span> : <span className="sri-pts"><i style={{ width: `${p * 100}%` }} /></span>; })}</tr>)}
                    <tr className="sub"><td colSpan={cs.length + 1}>Assurance and frameworks</td></tr>
                    <tr><td>Assurance</td>{col((c) => <>{c.assurance.level ?? <span className="muted">Not found</span>}<div className="small muted">{c.assurance.providers.join(", ")}</div></>)}</tr>
                    <tr><td>Frameworks</td>{col((c) => <span className="small">{c.frameworks.join(", ") || "—"}</span>)}</tr>
                  </tbody>
                </table></div>
              </Panel>
            </>
          );
        }}</Async>)}
    </>
  );
}

/** MODULE F — Comparative analysis */
export default function Compare() {
  return <Suspense fallback={null}><CompareInner /></Suspense>;
}
