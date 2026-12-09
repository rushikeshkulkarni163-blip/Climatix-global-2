"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Fragment, useState } from "react";
import { Alert, Async, Empty, PageHead, Panel, Tabs } from "@/components/cxt/ui";
import { bytes, date, num } from "@/lib/cxt/format";
import { type IndicatorOut, type Profile, type ReportOut, type ScoreResult, fileUrl, useSri } from "@/lib/sri/api";
import { ANALYTIC_NOTE, Band, ConfBadge, DIM_SHORT, Decomposition, Excerpt, ModuleNav, PageRef, Points, SCORE_LABEL, Status, Tco2e } from "@/components/sri/ui";

type Tab = "overview" | "score" | "environment" | "climate" | "governance" | "supply" | "sources";

/** MODULE B — Company intelligence profile (with MODULE C score terminal tab) */
export default function CompanyProfile() {
  const { id } = useParams<{ id: string }>();
  const p = useSri<Profile>(`/companies/${id}`);
  const [tab, setTab] = useState<Tab>("overview");
  return (
    <Async r={p} rows={8}>{(c) => {
      const primary = c.reports.find((r) => r.is_primary) ?? c.reports[0];
      const f = primary?.file_url ?? null;
      return (
        <>
          <PageHead eyebrow={<><Link href="/console/reports">Report database</Link> / {c.sector.name}</>} title={c.name}
            sub={`${c.subsector} · ${c.headquarters}, ${c.country} · ${primary?.report_type ?? ""} (${primary?.fy_label ?? ""})`}
            actions={f ? <a className="btn sec sm" href={fileUrl(f)} target="_blank" rel="noreferrer">Open original report</a> : undefined} />
          <ModuleNav />
          {c.pending ? (
            <Panel title="Report pending retrieval">
              <Empty title="Not yet scored">The latest report could not be retrieved automatically: {primary?.pending_reason}. It is recorded with its official source and excluded from scoring.
                {primary?.source_url && <> <a href={primary.source_url} target="_blank" rel="noreferrer">Official source</a></>}</Empty>
            </Panel>
          ) : (
            <>
              <Headline c={c} />
              {c.document_scope.partial && <Alert kind="warn"><b>Document scope: {c.document_scope.scope}.</b> {c.document_scope.note} The score reflects this document only.</Alert>}
              <Tabs<Tab> value={tab} onChange={setTab} tabs={[["overview", "Overview"], ["score", "Climactix Score"], ["environment", "Environmental"], ["climate", "Climate risk"], ["governance", "Governance & social"], ["supply", "Supply chain"], ["sources", "Sources"]]} />
              {tab === "overview" && <Overview c={c} f={f} />}
              {tab === "score" && <ScoreTerminal id={c.id} f={f} />}
              {tab === "environment" && <Environment c={c} f={f} />}
              {tab === "climate" && <Climate c={c} f={f} />}
              {tab === "governance" && <div className="cx-grid g2"><Panel title="Governance & accountability" flush><IndList items={c.governance} f={f} /></Panel><Panel title="Social performance disclosure" flush><IndList items={c.social} f={f} /></Panel></div>}
              {tab === "supply" && <Panel title="Supply chain transparency" sub="Supplier assessment, Scope 3 engagement, traceability and labour practices" flush><IndList items={c.supply_chain} f={f} /></Panel>}
              {tab === "sources" && <Sources c={c} />}
            </>
          )}
        </>
      );
    }}</Async>
  );
}

function Headline({ c }: { c: Profile }) {
  const s = c.score_summary;
  return (
    <section className="cx-panel"><div className="bd">
      <div className="cx-grid sri-headgrid">
        <div>
          <div className="eyebrow">Climactix Score</div>
          <div className="cx-row" style={{ alignItems: "baseline", gap: 10 }}><span className="sri-big">{s.overall.toFixed(1)}</span><Band band={s.band} score={s.overall} /></div>
          <div className="cx-row small" style={{ marginTop: 8, gap: 8 }}><ConfBadge band={s.confidence_band} value={s.confidence} /><span className="badge">{s.data_completeness}% complete</span></div>
          <p className="small muted" style={{ marginTop: 8 }}>Sector rank {s.peer.sector_rank} of {s.peer.sector_size} · {s.peer.sector_percentile}th percentile · sector average {s.peer.sector_average}</p>
        </div>
        <div className="cx-grid g4">
          {(["environmental", "climate_intelligence", "social", "governance", "supply_chain", "disclosure_transparency", "assurance_credibility"] as const).map((k) => (
            <div key={k} className="cx-kpi" style={{ padding: "10px 12px" }}>
              <div className="eyebrow">{SCORE_LABEL[k]}</div>
              <div className="v" style={{ fontSize: 22 }}>{s.scores[k].toFixed(1)}</div>
              <div className={`cx-bar`} style={{ marginTop: 6 }}><i style={{ width: `${s.scores[k]}%` }} /></div>
            </div>))}
          <div className="cx-kpi" style={{ padding: "10px 12px" }}><div className="eyebrow">Universe percentile</div><div className="v" style={{ fontSize: 22 }}>{s.peer.universe_percentile}</div><div className="n">of {s.peer.universe_size} companies</div></div>
        </div>
      </div>
      <p className="small muted" style={{ marginTop: 12 }}>{ANALYTIC_NOTE}</p>
    </div></section>
  );
}

function Overview({ c, f }: { c: Profile; f: string | null }) {
  const m = Object.fromEntries(c.metrics.map((x) => [x.metric_key, x]));
  const s2 = m.scope2_market ?? m.scope2 ?? m.scope2_location;
  return (
    <div className="cx-grid g2">
      <Panel title="Company overview">
        <dl className="cx-kv">
          <dt>Sector</dt><dd><Link href={`/console/reports/sectors/${c.sector.id}`}>{c.sector.name}</Link></dd>
          <dt>Subsector</dt><dd>{c.subsector}</dd>
          <dt>Headquarters</dt><dd>{c.headquarters}, {c.country}</dd>
          <dt>Report assessed</dt><dd>{c.reports[0]?.report_type} · {c.reports[0]?.fy_label}</dd>
          <dt>Document scope</dt><dd>{c.document_scope.scope}</dd>
          <dt>Frameworks</dt><dd>{c.frameworks.map((x) => x.label).join(", ") || "None identified"}</dd>
          <dt>Assurance</dt><dd>{c.assurance.level ? `${c.assurance.level}${c.assurance.providers.length ? ` · ${c.assurance.providers.join(", ")}` : ""}` : "No assurance statement found"} {c.assurance.page && <PageRef fileUrlPath={f} page={c.assurance.page} />}</dd>
          <dt>Net-zero target</dt><dd>{c.decarbonisation.net_zero ? <>{c.decarbonisation.net_zero.target_year} <PageRef fileUrlPath={f} page={c.decarbonisation.net_zero.page} /></> : "Not disclosed"}</dd>
        </dl>
      </Panel>
      <Panel title="Reported emissions" sub="As published; shown for context — performance is not part of the score">
        <dl className="cx-kv">
          <dt>Scope 1</dt><dd><Tco2e v={m.scope1?.value} located={c.ghg_located.scope1.located} /> {m.scope1 && <><PageRef fileUrlPath={f} page={m.scope1.page} /> · FY{m.scope1.fiscal_year}</>}</dd>
          <dt>Scope 2{s2 ? (s2.metric_key.endsWith("_market") ? " (market)" : s2.metric_key.endsWith("_location") ? " (location)" : "") : ""}</dt><dd><Tco2e v={s2?.value} located={c.ghg_located.scope2.located} /> {s2 && <PageRef fileUrlPath={f} page={s2.page} />}</dd>
          <dt>Scope 3</dt><dd><Tco2e v={m.scope3?.value} located={c.ghg_located.scope3.located} /> {m.scope3 && <PageRef fileUrlPath={f} page={m.scope3.page} />}</dd>
        </dl>
        <p className="small muted" style={{ marginTop: 10 }}>&ldquo;Not disclosed&rdquo; means the topic was not found in this report; &ldquo;in report · not isolated&rdquo; means it is disclosed but the figure was not verified for publication here. Neither is ever treated as zero.</p>
      </Panel>
      <Panel title="Claim–evidence consistency" sub="Analytical observations, not findings of wrongdoing">
        {c.flags.length === 0 ? <p className="small t2">No consistency flags raised.</p> : <ul className="cx-stack small" style={{ margin: 0, paddingLeft: 18 }}>
          {c.flags.map((x) => <li key={x.code}><span className={`badge ${x.severity === "elevated" ? "crit" : x.severity === "moderate" ? "warn" : ""}`}>{x.severity}</span> {x.text}</li>)}</ul>}
      </Panel>
      <Panel title="Sector materiality indicators" sub={`${c.sector.name} module — used for benchmarking, not in the cross-sector score`} flush>
        <table className="t"><tbody>{c.sector_module.map((x) => (
          <tr key={x.key}><td>{x.label}</td><td><Status s={x.status} /></td><td className="r"><PageRef fileUrlPath={f} page={x.page} /></td></tr>))}</tbody></table>
      </Panel>
    </div>
  );
}

function ScoreTerminal({ id, f }: { id: string; f: string | null }) {
  const s = useSri<ScoreResult>(`/companies/${id}/score`);
  return (
    <Async r={s}>{(r) => {
      const dims = Object.values(r.dimensions).map((d) => ({ ...d, bench: r.sector_dimension_averages?.[d.id] ?? null }));
      const byDim = (d: string) => Object.values(r.indicators).filter((i) => i.dimension === d);
      return (
        <>
          <div className="cx-grid side">
            <Panel title="Score breakdown by dimension" sub="Each bar sums to 100: score earned + partial-disclosure deduction + missing-data penalty">
              <Decomposition dims={dims} />
            </Panel>
            <Panel title="Disclosure quality and credibility">
              <dl className="cx-kv">
                <dt>Data completeness</dt><dd>{r.data_completeness}% of weighted indicators disclosed</dd>
                <dt>Quantified indicators</dt><dd>{r.quantitative_share}% with a figure isolated</dd>
                <dt>Confidence</dt><dd><ConfBadge band={r.confidence_band} value={r.confidence} /></dd>
                {Object.entries(r.confidence_components).map(([k, v]) => <Fragment key={k}><dt className="small">· {k.replace(/_/g, " ")}</dt><dd className="small">{Math.round(v * 100)}% (weight {Math.round(r.confidence_weights[k] * 100)}%)</dd></Fragment>)}
                <dt>Peer percentile</dt><dd>{r.peer.sector_percentile} in sector · {r.peer.universe_percentile} overall</dd>
                <dt>Methodology</dt><dd className="small">{r.methodology_version}</dd>
              </dl>
            </Panel>
          </div>
          <div className="cx-grid g2">
            <Panel title="Strengths and weaknesses">
              <div className="cx-stack small">
                <div><b>Strengths</b> {r.strengths.length ? r.strengths.map((x) => <span key={x.dimension} className="badge pos" style={{ marginLeft: 6 }}>{x.dimension} {x.score}</span>) : <span className="muted">— no dimension at 75 or above</span>}</div>
                <div><b>Weaknesses</b> {r.weaknesses.length ? r.weaknesses.map((x) => <span key={x.dimension} className="badge crit" style={{ marginLeft: 6 }}>{x.dimension} {x.score}</span>) : <span className="muted">— no dimension below 50</span>}</div>
              </div>
            </Panel>
            <Panel title="Improvement recommendations" sub="Ranked by score impact">
              <ol className="small" style={{ margin: 0, paddingLeft: 18 }}>{r.recommendations.map((x) => <li key={x.indicator} style={{ marginBottom: 6 }}><b>{x.indicator}</b> <span className={`badge ${x.priority === "High" ? "warn" : ""}`}>{x.priority}</span> <span className="muted">({x.status})</span><br />{x.action}</li>)}</ol>
            </Panel>
          </div>
          <Panel title={`Missing disclosures (${r.missing_disclosures.length})`} flush>
            {r.missing_disclosures.length === 0 ? <p className="small t2" style={{ padding: 16 }}>Every scored indicator is at least partly disclosed.</p> : (
              <table className="t"><thead><tr><th>Indicator</th><th>Dimension</th><th>What a complete disclosure contains</th></tr></thead>
                <tbody>{r.missing_disclosures.map((m) => <tr key={m.key}><td>{m.label}</td><td className="small">{m.dimension}</td><td className="small t2">{m.recommendation}</td></tr>)}</tbody></table>)}
          </Panel>
          <Panel title="Indicator-level evidence" sub="Points earned, the basis for them, and the page in the original report" flush>
            <div className="cx-table-wrap"><table className="t">
              <thead><tr><th>Dimension</th><th>Indicator</th><th>Credit</th><th>Basis</th><th className="r">Page</th></tr></thead>
              <tbody>{Object.keys(DIM_SHORT).filter((d) => d !== "frameworks").flatMap((d) => byDim(d).map((i) => (
                <tr key={i.key}><td className="small muted">{DIM_SHORT[d]}</td><td>{i.label}</td><td><Points p={i.points} /></td><td className="small t2">{i.basis}</td><td className="r"><PageRef fileUrlPath={f} page={i.page} /></td></tr>)))}</tbody>
            </table></div>
          </Panel>
          <Panel title="Regulatory & framework alignment" flush>
            <table className="t"><thead><tr><th>Framework</th><th>Evidence</th><th className="r">Points</th><th className="r">Page</th></tr></thead>
              <tbody>{(r.dimensions.frameworks.frameworks ?? []).map((x) => <tr key={x.framework}><td>{x.label}</td><td className="small">{x.evidence_type === "index" ? "Content index" : "Referenced in report"}</td><td className="r num">{x.points}</td><td className="r"><PageRef fileUrlPath={f} page={x.page} /></td></tr>)}</tbody></table>
          </Panel>
        </>
      );
    }}</Async>
  );
}

function Environment({ c, f }: { c: Profile; f: string | null }) {
  return (
    <>
      <Panel title="Environmental metrics" sub="Reported figures with page reference. Analyst-verified figures were checked against the cited table row; auto-extracted figures are machine-read and unreviewed." flush>
        {c.metrics.length === 0 ? <Empty title="No figures isolated">Environmental disclosures were located but no figure could be isolated with sufficient confidence. See indicator evidence below.</Empty> : (
          <div className="cx-table-wrap"><table className="t">
            <thead><tr><th>Metric</th><th className="r">Value (normalised)</th><th>As reported</th><th>Year</th><th>Status</th><th className="r">Page</th></tr></thead>
            <tbody>{c.metrics.map((m) => (
              <tr key={m.metric_key}><td>{m.label}{m.note && <div className="small muted">{m.note}</div>}</td><td className="r num">{num(m.value)} <small className="muted">{m.unit}</small></td>
                <td className="small">{m.value_as_reported} {m.unit_as_reported}</td><td className="small">{m.fiscal_year ? `FY${m.fiscal_year}` : "—"}</td><td><Status s={m.verification_status} /></td><td className="r"><PageRef fileUrlPath={f} page={m.page} /></td></tr>))}</tbody>
          </table></div>)}
      </Panel>
      <Panel title="Environmental disclosure indicators" flush><IndList items={c.environmental} f={f} /></Panel>
    </>
  );
}

function Climate({ c, f }: { c: Profile; f: string | null }) {
  const cr = c.climate_risk, dc = c.decarbonisation;
  return (
    <>
      <div className="cx-grid g3">
        <Panel title="Physical risk"><p><Status s={cr.physical_risk_status} /></p><p className="small t2" style={{ marginTop: 8 }}>Hazards named: {cr.hazards_identified.length ? cr.hazards_identified.join(", ") : "none identified"}</p></Panel>
        <Panel title="Transition risk"><p><Status s={cr.transition_risk_status} /></p><p className="small t2" style={{ marginTop: 8 }}>Drivers: {cr.transition_drivers.length ? cr.transition_drivers.join(", ") : "none identified"}</p></Panel>
        <Panel title="Scenario analysis"><p><Status s={cr.scenario_analysis_status} /></p><p className="small t2" style={{ marginTop: 8 }}>Scenarios referenced: {cr.scenarios_referenced.length ? cr.scenarios_referenced.join(", ") : "none"}</p></Panel>
      </div>
      <div className="cx-grid g2">
        <Panel title="Climate risk & resilience indicators" flush><IndList items={cr.indicators} f={f} /></Panel>
        <Panel title="Decarbonisation strategy" flush>
          <div style={{ padding: "12px 18px" }} className="small">
            <b>Net zero:</b> {dc.net_zero ? <>{dc.net_zero.target_year} <PageRef fileUrlPath={f} page={dc.net_zero.page} /><Excerpt text={dc.net_zero.excerpt} /></> : "Not disclosed"}
            {dc.interim_targets.length > 0 && <div style={{ marginTop: 10 }}><b>Interim targets found:</b><ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{dc.interim_targets.slice(0, 5).map((t, i) => <li key={i}>{t.reduction_pct}% by {t.target_year}{t.base_year ? ` vs ${t.base_year}` : " (base year not stated alongside)"}{t.scope ? ` · ${t.scope}` : ""} <PageRef fileUrlPath={f} page={t.page} /></li>)}</ul></div>}
            {dc.internal_carbon_price && <div style={{ marginTop: 10 }}><b>Internal carbon price:</b> {dc.internal_carbon_price.price} <PageRef fileUrlPath={f} page={dc.internal_carbon_price.page} /></div>}
          </div>
          <IndList items={dc.indicators} f={f} />
        </Panel>
      </div>
    </>
  );
}

function IndList({ items, f }: { items: IndicatorOut[]; f: string | null }) {
  return (
    <div className="cx-table-wrap"><table className="t">
      <thead><tr><th>Indicator</th><th>Status</th><th>Credit</th><th className="r">Page</th></tr></thead>
      <tbody>{items.map((i) => (
        <tr key={i.key}><td>{i.label}<div className="small muted">{i.basis}</div>{i.excerpt && i.points > 0 && <details className="small"><summary className="muted" style={{ cursor: "pointer" }}>Evidence excerpt</summary><Excerpt text={i.excerpt} /></details>}</td>
          <td><Status s={i.status} /></td><td><Points p={i.points} /></td><td className="r"><PageRef fileUrlPath={f} page={i.page} /></td></tr>))}</tbody>
    </table></div>
  );
}

function Sources({ c }: { c: Profile }) {
  return (
    <>
      <Panel title="Documents" flush>
        <table className="t"><thead><tr><th>Role</th><th>Document</th><th>Period</th><th className="r">Pages</th><th>Retrieved</th><th>Integrity</th><th>Links</th></tr></thead>
          <tbody>{c.reports.map((r: ReportOut) => (
            <tr key={r.id}><td>{r.is_primary ? <span className="badge accent">Primary (scored)</span> : <span className="badge">Companion</span>}</td><td className="small">{r.report_type}<div className="muted">{r.file_name}</div></td>
              <td className="small">{r.fy_label ?? "—"}</td><td className="r num">{r.pages ?? "—"}</td><td className="small">{date(r.download_date)}</td>
              <td className="small muted" title={r.sha256 ?? ""}>{r.sha256 ? `SHA-256 ${r.sha256.slice(0, 12)}…` : "—"}{r.size_bytes ? ` · ${bytes(r.size_bytes)}` : ""}</td>
              <td className="small">{r.file_url && <a href={fileUrl(r.file_url)} target="_blank" rel="noreferrer">PDF</a>}{r.source_url && <> · <a href={r.source_url} target="_blank" rel="noreferrer">Official source</a></>}</td></tr>))}</tbody></table>
      </Panel>
      <Panel title="Source attribution">
        <div className="cx-stack small t2">
          <p>{c.reports[0]?.source_attribution}.</p>
          <p>Text layer coverage: {c.reports[0]?.text_layer_coverage !== null ? `${Math.round((c.reports[0]?.text_layer_coverage ?? 0) * 100)}%` : "—"}{(c.reports[0]?.pages_without_text_layer?.length ?? 0) > 0 && ` · ${c.reports[0]?.pages_without_text_layer?.length} image-only pages (not OCR-processed; content on those pages is not assessed)`}</p>
        </div>
      </Panel>
    </>
  );
}
