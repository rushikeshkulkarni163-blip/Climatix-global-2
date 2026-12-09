"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Async, PageHead, Panel } from "@/components/cxt/ui";
import { SectorSelect } from "@/components/sri/filters";
import { type DocScope, type Overview, useSri } from "@/lib/sri/api";
import { ANALYTIC_NOTE, Band, ConfBadge, Histogram, ModuleNav } from "@/components/sri/ui";

interface Row {
  id: string; name: string; country: string; sector_id: string; sector: string; fy_label: string; overall: number; band: string;
  environmental: number; climate_intelligence: number; social: number; governance: number; supply_chain: number; disclosure_transparency: number; assurance_credibility: number;
  data_completeness: number; confidence: number; confidence_band: string; sector_percentile: number; universe_percentile: number; sector_rank: number; document_scope: DocScope;
}
type K = "overall" | "environmental" | "climate_intelligence" | "social" | "governance" | "supply_chain" | "disclosure_transparency" | "assurance_credibility" | "confidence" | "data_completeness";
const COLS: [K, string][] = [["environmental", "Env."], ["climate_intelligence", "Climate"], ["social", "Social"], ["governance", "Gov."], ["supply_chain", "Supply"], ["disclosure_transparency", "Transp."], ["assurance_credibility", "Assur."]];

/** MODULE C — Climactix Score terminal */
export default function ScoreTerminal() {
  const ov = useSri<Overview>("/intelligence/overview");
  const [sector, setSector] = useState("");
  const [sort, setSort] = useState<K>("overall");
  const list = useSri<{ items: Row[] }>("/scores", { sector });
  const rows = useMemo(() => [...(list.data?.items ?? [])].sort((a, b) => b[sort] - a[sort]), [list.data, sort]);
  return (
    <>
      <PageHead eyebrow="Sustainability report intelligence" title="Climactix Score terminal" sub="Disclosure quality, data credibility and climate readiness across the repository. Select a company for the full breakdown, evidence and recommendations." />
      <ModuleNav />
      <Async r={ov} rows={3}>{(o) => (
        <div className="cx-grid side">
          <Panel title="Score distribution" sub={`${o.totals.companies_scored} companies · average ${o.average_score}`}><Histogram bins={o.score_distribution} /></Panel>
          <Panel title="Disclosure bands">
            <table className="t"><tbody>{Object.entries(o.band_distribution).map(([b, n]) => (
              <tr key={b}><td style={{ width: 60 }}><span className="badge">{b}</span></td><td><div className="cx-bar"><i style={{ width: `${(100 * n) / Math.max(1, o.totals.companies_scored)}%` }} /></div></td><td className="r num">{n}</td></tr>))}</tbody></table>
            <p className="small muted" style={{ marginTop: 8 }}>Bands: AAA ≥85 · AA ≥75 · A ≥65 · BBB ≥55 · BB ≥45 · B ≥35 · CCC &lt;35. {ANALYTIC_NOTE}</p>
          </Panel>
        </div>)}</Async>
      <Panel title="Company scores" flush action={<div className="cx-row" style={{ gap: 8 }}>
        <SectorSelect value={sector} onChange={setSector} />
        <select className="in" style={{ width: 200 }} value={sort} onChange={(e) => setSort(e.target.value as K)} aria-label="Sort by">
          <option value="overall">Sort: overall score</option>{COLS.map(([k, l]) => <option key={k} value={k}>Sort: {l}</option>)}
          <option value="confidence">Sort: confidence</option><option value="data_completeness">Sort: completeness</option>
        </select></div>}>
        <Async r={list}>{() => (
          <div className="cx-table-wrap" style={{ maxHeight: 720, overflow: "auto" }}><table className="t">
            <thead><tr><th>#</th><th>Company</th><th>Sector</th><th className="r">Score</th><th>Band</th>{COLS.map(([k, l]) => <th key={k} className="r">{l}</th>)}<th className="r">Complete</th><th>Confidence</th><th className="r">Sector pct.</th></tr></thead>
            <tbody>{rows.map((c, i) => (
              <tr key={c.id}><td className="muted">{i + 1}</td><td><Link href={`/console/reports/companies/${c.id}`}>{c.name}</Link>{c.document_scope.partial && <div className="small muted">{c.document_scope.scope}</div>}</td>
                <td className="small">{c.sector}</td><td className="r num">{c.overall.toFixed(1)}</td><td><Band band={c.band} score={c.overall} /></td>
                {COLS.map(([k]) => <td key={k} className="r num">{c[k].toFixed(0)}</td>)}
                <td className="r">{c.data_completeness}%</td><td><ConfBadge band={c.confidence_band} value={c.confidence} /></td><td className="r">{c.sector_percentile}</td></tr>))}</tbody>
          </table></div>)}</Async>
      </Panel>
    </>
  );
}
