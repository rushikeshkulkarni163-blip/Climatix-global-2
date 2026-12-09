"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Alert, Async, Empty, PageHead, Panel } from "@/components/cxt/ui";
import { bytes, date } from "@/lib/cxt/format";
import { type Overview, type Page, type ReportOut, fileUrl, useSri } from "@/lib/sri/api";
import { ANALYTIC_NOTE, HBars, ModuleNav } from "@/components/sri/ui";
import { SectorSelect } from "@/components/sri/filters";

/** MODULE A — Sustainability Report Database */
export default function ReportDatabase() {
  const ov = useSri<Overview>("/intelligence/overview");
  const [q, setQ] = useState("");
  const [sector, setSector] = useState("");
  const [country, setCountry] = useState("");
  const [status, setStatus] = useState("downloaded");
  const reps = useSri<Page<ReportOut>>("/reports", { q, sector, country, status, page_size: 200 });

  return (
    <>
      <PageHead eyebrow="Sustainability report intelligence" title="Sustainability report database"
        sub="Corporate sustainability, ESG, integrated and BRSR reports collected from official company and exchange sources, extracted and scored with page-level evidence." />
      <ModuleNav />
      <Async r={ov} rows={3}>{(o) => (
        <>
          <div className="sri-strip">
            <div><div className="eyebrow">Reports collected</div><div className="v">{o.totals.reports_collected}</div><div className="n">{o.totals.primary_reports} primary · {o.totals.companion_documents} companion</div></div>
            <div><div className="eyebrow">Companies covered</div><div className="v">{o.totals.companies_scored}</div><div className="n">scored · {o.totals.reports_pending} pending retrieval</div></div>
            <div><div className="eyebrow">Sectors</div><div className="v">{o.totals.sectors}</div><div className="n">{o.sectors.map((s) => s.name.split(" ")[0]).slice(0, 3).join(", ")}…</div></div>
            <div><div className="eyebrow">Countries</div><div className="v">{o.countries.length}</div><div className="n">{o.countries.slice(0, 4).join(", ")}…</div></div>
            <div><div className="eyebrow">Reporting years</div><div className="v">{o.reporting_period_end_years[0]}–{o.reporting_period_end_years.at(-1)}</div><div className="n">period end years</div></div>
            <div><div className="eyebrow">Evidence references</div><div className="v">{o.totals.evidence_references.toLocaleString("en-GB")}</div><div className="n">{o.totals.metrics_analyst_verified} GHG figures analyst-verified</div></div>
          </div>
          <div className="cx-grid side">
            <Panel title="Coverage by sector" sub="Average Climactix Score per sector (disclosure quality)">
              <HBars rows={o.sectors.map((s) => ({ label: s.name, value: s.average, id: s.id, sub: `${s.companies} cos` }))} href={(id) => `/console/reports/sectors/${id}`} />
            </Panel>
            <Panel title="Repository basis">
              <div className="cx-stack small t2">
                <p>Every PDF was retrieved from the company&rsquo;s or stock exchange&rsquo;s own website; the official URL is recorded for each report.</p>
                <p>Originals are stored unmodified and verified by SHA-256. Each figure and disclosure links to its page in the original.</p>
                <p>{ANALYTIC_NOTE}</p>
                <p><Link href="/console/reports/methodology">Scoring methodology →</Link></p>
              </div>
            </Panel>
          </div>
        </>
      )}</Async>

      <Panel title="Report database" flush action={
        <div className="cx-row" style={{ gap: 8 }}>
          <input className="in" style={{ width: 220 }} placeholder="Search company, report, country" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search reports" />
          <SectorSelect value={sector} onChange={setSector} />
          <CountrySelect value={country} onChange={setCountry} />
          <select className="in" style={{ width: 150 }} value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Retrieval status">
            <option value="downloaded">Collected</option><option value="pending">Pending</option><option value="">All</option>
          </select>
        </div>}>
        <Async r={reps}>{(d) => d.items.length === 0 ? <Empty title="No reports match these filters" /> : (
          <div className="cx-table-wrap" style={{ maxHeight: 640, overflow: "auto" }}><table className="t">
            <thead><tr><th>Company</th><th>Sector</th><th>Country</th><th>Report</th><th>Period</th><th className="r">Pages</th><th>Frameworks</th><th>Assurance</th><th>Original</th></tr></thead>
            <tbody>{d.items.map((r) => (
              <tr key={r.id}>
                <td>{r.status === "downloaded" ? <Link href={`/console/reports/companies/${r.company_id}`}>{r.company}</Link> : r.company}</td>
                <td className="small">{r.sector.name}</td><td className="small">{r.country}</td>
                <td className="small">{r.report_type}</td><td className="small">{r.fy_label}</td>
                <td className="r num">{r.pages ?? "—"}</td>
                <td className="small muted" style={{ maxWidth: 200 }}>{r.frameworks ?? "—"}</td>
                <td className="small">{r.assurance_status ?? "—"}</td>
                <td className="small">{r.downloadable && r.file_url ? (
                  <a href={fileUrl(r.file_url)} target="_blank" rel="noreferrer" title={`SHA-256 ${r.sha256} · retrieved ${date(r.download_date)}`}>PDF · {bytes(r.size_bytes ?? 0)}</a>
                ) : <span className="badge warn" title={r.pending_reason ?? ""}>Pending</span>}
                  {r.source_url && <> · <a href={r.source_url} target="_blank" rel="noreferrer">source</a></>}</td>
              </tr>))}</tbody></table></div>)}</Async>
      </Panel>
      {status === "pending" && <Alert kind="info">Pending reports could not be retrieved automatically (the publisher refused automated requests, served a non-PDF page, or no direct official link was located). They are recorded with their official URL and are excluded from scoring — never estimated.</Alert>}
    </>
  );
}

function CountrySelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const o = useSri<Overview>("/intelligence/overview");
  const cs = useMemo(() => o.data?.countries ?? [], [o.data]);
  return (
    <select className="in" style={{ width: 150 }} value={value} onChange={(e) => onChange(e.target.value)} aria-label="Country">
      <option value="">All countries</option>
      {cs.map((c) => <option key={c} value={c}>{c}</option>)}
    </select>
  );
}
