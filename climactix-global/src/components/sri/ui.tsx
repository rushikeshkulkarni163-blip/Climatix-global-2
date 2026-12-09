"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { compact, tone } from "@/lib/cxt/format";
import { fileUrl } from "@/lib/sri/api";

/* ── Labels ──────────────────────────────────────────────────────────── */

export const DIM_SHORT: Record<string, string> = {
  environmental: "Environmental", climate_risk: "Climate risk", social: "Social", governance: "Governance",
  supply_chain: "Supply chain", decarbonisation: "Decarbonisation", assurance: "Assurance", frameworks: "Frameworks",
};
export const SCORE_LABEL: Record<string, string> = {
  overall: "Overall Climactix Score", environmental: "Environmental", climate_intelligence: "Climate intelligence", social: "Social",
  governance: "Governance", supply_chain: "Supply chain", disclosure_transparency: "Disclosure transparency", assurance_credibility: "Assurance & credibility",
};
export const ANALYTIC_NOTE = "Climactix analytical assessment of disclosure quality — not a certification, credit rating or regulatory rating.";

/* ── Module navigation ───────────────────────────────────────────────── */

const MODULES: [string, string][] = [
  ["/console/reports", "Report database"], ["/console/reports/scores", "Score terminal"], ["/console/reports/sectors", "Sector intelligence"],
  ["/console/reports/investor", "Investor intelligence"], ["/console/reports/compare", "Compare"], ["/console/reports/methodology", "Methodology"],
];
export function ModuleNav() {
  const path = usePathname() ?? "";
  return (
    <nav className="sri-modnav" aria-label="Report intelligence modules">
      {MODULES.map(([href, l]) => {
        const on = href === "/console/reports" ? path === href || path.startsWith("/console/reports/companies") : path.startsWith(href);
        return <Link key={href} href={href} className={on ? "on" : ""} aria-current={on ? "page" : undefined}>{l}</Link>;
      })}
    </nav>
  );
}

/* ── Atoms ───────────────────────────────────────────────────────────── */

export function Band({ band, score }: { band: string | null | undefined; score?: number | null }) {
  if (!band) return <span className="badge">Not scored</span>;
  return <span className={`badge ${tone(score ?? null)}`} title="Climactix disclosure band (AAA–CCC)">{band}</span>;
}

export function ConfBadge({ band, value }: { band: string; value?: number }) {
  const t = band === "High" ? "pos" : band === "Medium" ? "warn" : "crit";
  return <span className={`badge ${t}`} title={value !== undefined ? `Confidence ${value.toFixed(0)} / 100` : undefined}>{band} confidence</span>;
}

export function Status({ s }: { s: string }) {
  const m: Record<string, [string, string]> = {
    disclosed: ["pos", "Disclosed"], referenced_only: ["warn", "Index reference only"], not_found: ["", "Not disclosed"],
    analyst_verified: ["pos", "Analyst-verified"], auto_extracted: ["accent", "Auto-extracted"],
  };
  const [t, l] = m[s] ?? ["", s.replace(/_/g, " ")];
  return <span className={`badge ${t}`}>{l}</span>;
}

export function PageRef({ fileUrlPath, page }: { fileUrlPath: string | null | undefined; page: number | null | undefined }) {
  if (!page) return <span className="muted small">—</span>;
  if (!fileUrlPath) return <span className="small">p.{page}</span>;
  return <a className="small" href={fileUrl(fileUrlPath, page)} target="_blank" rel="noreferrer" title="Open the original report at this page">p.{page}</a>;
}

export function Points({ p }: { p: number }) {
  return (
    <span className="sri-pts" role="img" aria-label={`${Math.round(p * 100)}% of indicator credit`}>
      <i style={{ width: `${Math.round(p * 100)}%` }} />
    </span>
  );
}

export function Tco2e({ v, located }: { v: number | null | undefined; located?: boolean }) {
  if ((v === null || v === undefined) && located) return <span className="muted" title="Disclosed in the report, but the figure was not machine-isolated and analyst-verified. Open the evidence page in the company profile.">In report · not isolated</span>;
  if (v === null || v === undefined) return <span className="muted">Not disclosed</span>;
  return <span className="num">{compact(v)} <small className="muted">tCO₂e</small></span>;
}

/* ── Charts (inline SVG, data-driven) ────────────────────────────────── */

/** Horizontal bar list; optional benchmark tick per row. */
export function HBars({ rows, max = 100, unit = "", href }: {
  rows: { label: string; value: number | null; bench?: number | null; id?: string; sub?: string }[]; max?: number; unit?: string; href?: (id: string) => string;
}) {
  return (
    <div className="sri-hbars">
      {rows.map((r) => (
        <div key={r.label} className="row">
          <div className="lab">{r.id && href ? <Link href={href(r.id)}>{r.label}</Link> : r.label}{r.sub && <span className="muted small"> · {r.sub}</span>}</div>
          <div className="cx-bar" style={{ height: 10 }}>
            {r.value !== null && <i style={{ width: `${Math.max(0, Math.min(100, (100 * r.value) / max))}%` }} />}
            {r.bench !== undefined && r.bench !== null && <span className="bench" style={{ left: `${(100 * r.bench) / max}%` }} title={`Benchmark ${r.bench}`} />}
          </div>
          <div className="val num">{r.value === null ? "—" : `${r.value}${unit}`}</div>
        </div>
      ))}
    </div>
  );
}

/** Score distribution histogram. */
export function Histogram({ bins, height = 160 }: { bins: { range: string; count: number }[]; height?: number }) {
  const W = 560, H = height, pad = 28, bw = (W - pad * 2) / bins.length;
  const mx = Math.max(1, ...bins.map((b) => b.count));
  return (
    <div className="cx-chart">
      <svg viewBox={`0 0 ${W} ${H + 30}`} role="img" aria-label="Distribution of Climactix Scores">
        <line className="axis" x1={pad} x2={W - pad} y1={H} y2={H} />
        {bins.map((b, i) => {
          const h = ((H - 16) * b.count) / mx;
          return (
            <g key={b.range}>
              <rect x={pad + i * bw + 3} y={H - h} width={bw - 6} height={h} rx={3} fill="var(--accent)" opacity={0.85}><title>{`${b.range}: ${b.count} companies`}</title></rect>
              {b.count > 0 && <text x={pad + i * bw + bw / 2} y={H - h - 4} textAnchor="middle">{b.count}</text>}
              <text x={pad + i * bw + bw / 2} y={H + 16} textAnchor="middle">{b.range}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

/** Heatmap: rows × columns of 0–100 scores. Single-hue sequential scale. */
export function Heatmap({ rows, cols, href }: { rows: { id: string; label: string; values: Record<string, number | null> }[]; cols: { id: string; label: string }[]; href?: (id: string) => string }) {
  return (
    <div className="cx-table-wrap">
      <table className="t sri-heat">
        <thead><tr><th>{""}</th>{cols.map((c) => <th key={c.id} className="r">{c.label}</th>)}</tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.id}>
            <td className="lab">{href ? <Link href={href(r.id)}>{r.label}</Link> : r.label}</td>
            {cols.map((c) => {
              const v = r.values[c.id];
              const pct = v === null || v === undefined ? 0 : Math.round(8 + 0.82 * v);
              return <td key={c.id} className="r cell" style={{ background: v === null || v === undefined ? "var(--card-2)" : `color-mix(in srgb, var(--accent) ${pct}%, var(--card))`, color: pct > 55 ? "#fff" : "var(--text)" }} title={`${r.label} · ${c.label}: ${v ?? "n/a"}`}>{v === null || v === undefined ? "—" : v.toFixed(0)}</td>;
            })}
          </tr>
        ))}</tbody>
      </table>
      <div className="sri-scale small muted" aria-hidden><span>0</span>{[8, 28, 49, 69, 90].map((p) => <i key={p} style={{ background: `color-mix(in srgb, var(--accent) ${p}%, var(--card))` }} />)}<span>100</span></div>
    </div>
  );
}

/** Dimension decomposition: earned score, partial deduction, missing-data penalty (sums to 100). */
export function Decomposition({ dims }: { dims: { name: string; weight: number; score: number; partial_deduction: number; missing_penalty: number; bench?: number | null }[] }) {
  return (
    <div className="sri-decomp">
      <div className="cx-legend" style={{ marginBottom: 8 }}>
        <span><i style={{ background: "var(--accent)" }} />Score earned</span>
        <span><i style={{ background: "var(--accent-line)" }} />Partial-disclosure deduction</span>
        <span><i style={{ background: "var(--card-2)", outline: "1px solid var(--border)" }} />Missing-data penalty</span>
        <span><i className="tgt" style={{ background: "var(--text)", borderRadius: 0, width: 2, height: 10 }} />Sector average</span>
      </div>
      {dims.map((d) => (
        <div key={d.name} className="row">
          <div className="lab">{d.name} <span className="muted small">{Math.round(d.weight * 100)}%</span></div>
          <div className="stack" role="img" aria-label={`${d.name}: ${d.score} earned, ${d.partial_deduction} partial deduction, ${d.missing_penalty} missing-data penalty`}>
            <i style={{ width: `${d.score}%`, background: "var(--accent)" }} />
            <i style={{ width: `${d.partial_deduction}%`, background: "var(--accent-line)" }} />
            <i style={{ width: `${d.missing_penalty}%`, background: "var(--card-2)" }} />
            {d.bench !== undefined && d.bench !== null && <span className="bench" style={{ left: `${d.bench}%` }} title={`Sector average ${d.bench}`} />}
          </div>
          <div className="val num">{d.score.toFixed(1)}</div>
        </div>
      ))}
    </div>
  );
}

/** Grouped horizontal bars for comparing several companies on several dimensions. */
export function GroupedBars({ series, cats }: { series: { name: string; values: Record<string, number | null> }[]; cats: { id: string; label: string }[] }) {
  const shades = [100, 70, 45, 28, 16, 8];
  return (
    <div>
      <div className="cx-legend" style={{ marginBottom: 10 }}>
        {series.map((s, i) => <span key={s.name}><i style={{ background: `color-mix(in srgb, var(--accent) ${shades[i]}%, var(--card))`, height: 8 }} />{s.name}</span>)}
      </div>
      <div className="sri-group">
        {cats.map((c) => (
          <div key={c.id} className="grp">
            <div className="lab">{c.label}</div>
            <div className="bars">
              {series.map((s, i) => {
                const v = s.values[c.id];
                return (
                  <div key={s.name} className="b">
                    <span style={{ width: `${v ?? 0}%`, background: `color-mix(in srgb, var(--accent) ${shades[i]}%, var(--card))` }} title={`${s.name}: ${v ?? "n/a"}`} />
                    <em className="num small">{v === null || v === undefined ? "—" : v.toFixed(0)}</em>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Excerpt({ text }: { text: string | null | undefined }) {
  if (!text) return null;
  return <blockquote className="cx-quote" style={{ margin: "6px 0 0" }}>{text.length > 420 ? text.slice(0, 420) + "…" : text}</blockquote>;
}
