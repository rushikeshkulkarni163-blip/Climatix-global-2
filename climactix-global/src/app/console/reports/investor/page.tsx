"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Alert, Async, PageHead, Panel } from "@/components/cxt/ui";
import { SectorSelect } from "@/components/sri/filters";
import { useSri } from "@/lib/sri/api";
import { Band, ModuleNav, Tco2e } from "@/components/sri/ui";

interface Item {
  company_id: string; company: string; sector: string; country: string; fy_label: string; document_scope: string;
  reported: { net_zero_year: number | null; interim_targets: number; scope1: number | null; scope2: number | null; scope3: number | null; ghg_fiscal_year: number | null; assurance_level: string | null; assurance_providers: string[]; hazards_identified: string[]; scenarios_referenced: string[]; eu_taxonomy: boolean; ghg_located: Record<"scope1" | "scope2" | "scope3", { located: boolean; page: number | null }> };
  derived: { disclosure_quality: number; band: string; transition_preparedness: number; climate_risk_disclosure: number; physical_risk_disclosure: string; scenario_analysis: string; governance_gaps: string[]; governance_score: number; supply_chain_transparency: number; scope3_share_pct: number | null; green_finance_alignment: string; data_reliability: { confidence: number; band: string; completeness: number; verified_ghg_metrics: number }; flags: string[] };
}
type View = "screen" | "risk" | "reliability";

const R = () => <span className="sri-tag" title="As published by the company (page-referenced)">Reported</span>;
const D = () => <span className="sri-tag derived" title="Climactix analytical assessment">Derived</span>;

/** MODULE E — Investor intelligence */
export default function Investor() {
  const [sector, setSector] = useState("");
  const [view, setView] = useState<View>("screen");
  const [minQ, setMinQ] = useState(0);
  const r = useSri<{ items: Item[]; legend: { reported: string; derived: string } }>("/investor/screen", { sector });
  const items = useMemo(() => (r.data?.items ?? []).filter((x) => x.derived.disclosure_quality >= minQ), [r.data, minQ]);
  return (
    <>
      <PageHead eyebrow="Sustainability report intelligence" title="Investor intelligence" sub="A screen for banks, investors and insurers: disclosure quality, climate-risk and transition readiness, governance gaps, supply-chain exposure and data reliability." />
      <ModuleNav />
      <Async r={r}>{(d) => (
        <>
          <Alert kind="info"><b>Reading this screen.</b> <R /> {d.legend.reported} <D /> {d.legend.derived}</Alert>
          <Panel title={`Screen — ${items.length} companies`} flush action={<div className="cx-row" style={{ gap: 8 }}>
            <div className="seg" role="tablist">{([["screen", "Disclosure & transition"], ["risk", "Climate risk & governance"], ["reliability", "Data reliability"]] as [View, string][]).map(([k, l]) => <button key={k} className={view === k ? "on" : ""} onClick={() => setView(k)}>{l}</button>)}</div>
            <SectorSelect value={sector} onChange={setSector} />
            <select className="in" style={{ width: 170 }} value={minQ} onChange={(e) => setMinQ(Number(e.target.value))} aria-label="Minimum disclosure quality">
              <option value={0}>Any disclosure quality</option><option value={55}>Quality ≥ 55 (BBB+)</option><option value={65}>Quality ≥ 65 (A+)</option><option value={75}>Quality ≥ 75 (AA+)</option>
            </select></div>}>
            <div className="cx-table-wrap" style={{ maxHeight: 720, overflow: "auto" }}>
              {view === "screen" && <table className="t">
                <thead><tr><th>Company</th><th>Disclosure quality <D /></th><th className="r">Transition prep. <D /></th><th>Net zero <R /></th><th className="r">Interim targets <R /></th><th className="r">Scope 1 <R /></th><th className="r">Scope 2 <R /></th><th className="r">Scope 3 <R /></th><th className="r">Scope 3 share <D /></th><th>Green finance <D /></th></tr></thead>
                <tbody>{items.map((x) => (
                  <tr key={x.company_id}><td><Link href={`/console/reports/companies/${x.company_id}`}>{x.company}</Link><div className="small muted">{x.sector} · {x.fy_label}</div></td>
                    <td><span className="num">{x.derived.disclosure_quality.toFixed(1)}</span> <Band band={x.derived.band} score={x.derived.disclosure_quality} /></td>
                    <td className="r num">{x.derived.transition_preparedness.toFixed(0)}</td><td>{x.reported.net_zero_year ?? <span className="muted">Not disclosed</span>}</td><td className="r">{x.reported.interim_targets || <span className="muted">—</span>}</td>
                    <td className="r small"><Tco2e v={x.reported.scope1} located={x.reported.ghg_located.scope1.located} /></td><td className="r small"><Tco2e v={x.reported.scope2} located={x.reported.ghg_located.scope2.located} /></td><td className="r small"><Tco2e v={x.reported.scope3} located={x.reported.ghg_located.scope3.located} /></td>
                    <td className="r">{x.derived.scope3_share_pct !== null ? `${x.derived.scope3_share_pct}%` : <span className="muted">Insufficient evidence</span>}</td><td className="small">{x.derived.green_finance_alignment}</td></tr>))}</tbody></table>}
              {view === "risk" && <table className="t">
                <thead><tr><th>Company</th><th className="r">Climate risk disclosure <D /></th><th>Physical risk <D /></th><th>Hazards named <R /></th><th>Scenario analysis <D /></th><th>Scenarios <R /></th><th className="r">Governance <D /></th><th>Governance gaps <D /></th><th className="r">Supply chain <D /></th></tr></thead>
                <tbody>{items.map((x) => (
                  <tr key={x.company_id}><td><Link href={`/console/reports/companies/${x.company_id}`}>{x.company}</Link><div className="small muted">{x.sector}</div></td>
                    <td className="r num">{x.derived.climate_risk_disclosure.toFixed(0)}</td><td className="small">{x.derived.physical_risk_disclosure}</td><td className="small">{x.reported.hazards_identified.join(", ") || <span className="muted">None named</span>}</td>
                    <td className="small">{x.derived.scenario_analysis}</td><td className="small">{x.reported.scenarios_referenced.join(", ") || <span className="muted">None</span>}</td>
                    <td className="r num">{x.derived.governance_score.toFixed(0)}</td><td className="small">{x.derived.governance_gaps.length ? x.derived.governance_gaps.join("; ") : <span className="muted">None</span>}</td><td className="r num">{x.derived.supply_chain_transparency.toFixed(0)}</td></tr>))}</tbody></table>}
              {view === "reliability" && <table className="t">
                <thead><tr><th>Company</th><th>Document scope</th><th>Assurance <R /></th><th>Confidence <D /></th><th className="r">Completeness <D /></th><th className="r">Verified GHG figures <D /></th><th>EU Taxonomy <R /></th><th>Consistency flags <D /></th></tr></thead>
                <tbody>{items.map((x) => (
                  <tr key={x.company_id}><td><Link href={`/console/reports/companies/${x.company_id}`}>{x.company}</Link></td><td className="small">{x.document_scope}</td>
                    <td className="small">{x.reported.assurance_level ?? <span className="muted">Not found</span>}{x.reported.assurance_providers.length > 0 && <div className="muted">{x.reported.assurance_providers.join(", ")}</div>}</td>
                    <td><span className={`badge ${x.derived.data_reliability.band === "High" ? "pos" : x.derived.data_reliability.band === "Medium" ? "warn" : "crit"}`}>{x.derived.data_reliability.band} · {x.derived.data_reliability.confidence.toFixed(0)}</span></td>
                    <td className="r">{x.derived.data_reliability.completeness}%</td><td className="r num">{x.derived.data_reliability.verified_ghg_metrics}</td><td className="small">{x.reported.eu_taxonomy ? "Referenced" : "—"}</td>
                    <td className="small">{x.derived.flags.length ? x.derived.flags.map((f, i) => <div key={i}>• {f}</div>) : <span className="muted">None</span>}</td></tr>))}</tbody></table>}
            </div>
          </Panel>
          <p className="small muted">Not investment advice, a credit opinion or an underwriting view. Derived measures assess what each company discloses in the cited report, under the published Climactix methodology.</p>
        </>
      )}</Async>
    </>
  );
}
