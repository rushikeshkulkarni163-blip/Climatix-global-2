"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Alert, Async, PageHead, Panel } from "@/components/cxt/ui";
import { type Benchmark, useSri } from "@/lib/sri/api";
import { Band, ConfBadge, DIM_SHORT, HBars, Heatmap, ModuleNav, Tco2e } from "@/components/sri/ui";

/** MODULE D — Sector benchmark detail */
export default function SectorDetail() {
  const { id } = useParams<{ id: string }>();
  const b = useSri<Benchmark>(`/sectors/${id}/benchmark`);
  return (
    <Async r={b} rows={8}>{(s) => (
      <>
        <PageHead eyebrow={<><Link href="/console/reports/sectors">Sector intelligence</Link> / benchmark</>} title={s.name}
          sub={`${s.companies} companies · sector average ${s.average} (repository ${s.universe_average}) · median ${s.median} · range ${s.min}–${s.max}`} />
        <ModuleNav />
        <Alert kind="info">{s.comparability_note}</Alert>
        <div className="cx-grid side">
          <Panel title="Company ranking" flush>
            <table className="t"><thead><tr><th className="r">#</th><th>Company</th><th className="r">Score</th><th>Band</th><th>Confidence</th><th>Period</th></tr></thead>
              <tbody>{s.ranking.map((r) => (
                <tr key={r.company_id}><td className="r muted">{r.rank}</td><td><Link href={`/console/reports/companies/${r.company_id}`}>{r.company}</Link><div className="small muted">{r.report_type}</div></td>
                  <td className="r num">{r.overall}</td><td><Band band={r.band} score={r.overall} /></td><td><ConfBadge band={r.confidence_band} /></td><td className="small">{r.fy_label}</td></tr>))}</tbody></table>
          </Panel>
          <Panel title="Sector vs repository" sub="Dimension averages; tick marks the repository average">
            <HBars rows={Object.entries(s.dimension_averages).map(([k, v]) => ({ label: DIM_SHORT[k], value: v, bench: s.universe_dimension_averages[k] ?? null }))} />
            <p className="small muted" style={{ marginTop: 8 }}>Top: {s.top.join(", ")} · Bottom: {s.bottom.join(", ")}</p>
          </Panel>
        </div>
        <Panel title="Peer heatmap" sub="Dimension scores per company" flush>
          <Heatmap rows={s.matrix.map((m) => ({ id: m.company_id, label: m.company, values: m.dimensions }))} cols={Object.keys(DIM_SHORT).map((k) => ({ id: k, label: DIM_SHORT[k] }))} href={(cid) => `/console/reports/companies/${cid}`} />
        </Panel>
        <div className="cx-grid g2">
          <Panel title="Sector-specific materiality indicators" sub="Share of peers disclosing each indicator (not part of the cross-sector score)" flush>
            <table className="t"><tbody>{s.materiality_module.map((m) => (
              <tr key={m.key}><td>{m.label}<div className="small muted">{m.companies.join(", ") || "No peer disclosed"}</div></td><td style={{ width: 120 }}><div className="cx-bar"><i style={{ width: `${m.share_pct}%` }} /></div></td><td className="r num">{m.disclosing}/{s.companies}</td></tr>))}</tbody></table>
          </Panel>
          <Panel title="Disclosure gaps" sub="Indicators the fewest peers disclose" flush>
            <table className="t"><tbody>{s.disclosure_gaps.slice(0, 14).map((g) => (
              <tr key={g.key}><td>{g.label}<div className="small muted">{g.dimension}{g.not_disclosing.length > 0 && g.not_disclosing.length <= 4 ? ` · missing: ${g.not_disclosing.join(", ")}` : ""}</div></td><td style={{ width: 120 }}><div className="cx-bar"><i style={{ width: `${g.share_pct}%` }} /></div></td><td className="r num">{g.disclosing}/{s.companies}</td></tr>))}</tbody></table>
          </Panel>
        </div>
        <Panel title="Reported GHG emissions" sub="Analyst-verified figures as published. Boundaries, methods and years differ — not an intensity-normalised comparison." flush>
          <div className="cx-table-wrap"><table className="t"><thead><tr><th>Company</th><th className="r">Scope 1</th><th className="r">Scope 2</th><th className="r">Scope 3</th><th className="r">Year</th></tr></thead>
            <tbody>{s.ghg_reported.map((g) => (
              <tr key={g.company}><td>{g.company}</td><td className="r"><Tco2e v={g.scope1 as number | undefined} located={g.located.scope1.located} /></td><td className="r"><Tco2e v={(g.scope2_market ?? g.scope2 ?? g.scope2_location) as number | undefined} located={g.located.scope2.located} /></td><td className="r"><Tco2e v={g.scope3 as number | undefined} located={g.located.scope3.located} /></td><td className="r small">{g.fiscal_year ?? "—"}</td></tr>))}</tbody></table></div>
        </Panel>
      </>
    )}</Async>
  );
}
