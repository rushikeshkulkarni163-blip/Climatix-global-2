"use client";

import Link from "next/link";
import { Async, PageHead, Panel } from "@/components/cxt/ui";
import { type Dimension, useSri } from "@/lib/sri/api";
import { DIM_SHORT, HBars, Heatmap, ModuleNav } from "@/components/sri/ui";

interface SectorRow { id: string; name: string; companies: number; companies_scored: number; average: number | null; median: number | null; min: number | null; max: number | null; top: string[] | null; bottom: string[] | null; dimension_averages: Record<string, number> | null }

/** MODULE D — Sector intelligence (overview) */
export default function Sectors() {
  const s = useSri<{ items: SectorRow[]; dimensions: Dimension[] }>("/sectors");
  return (
    <>
      <PageHead eyebrow="Sustainability report intelligence" title="Sector intelligence" sub="Average disclosure quality by sector and dimension. Select a sector for rankings, disclosure gaps and sector-specific materiality indicators." />
      <ModuleNav />
      <Async r={s}>{(d) => (
        <>
          <Panel title="Sector × dimension heatmap" sub="Average dimension score of scored companies in each sector (0–100)" flush>
            <Heatmap rows={d.items.map((x) => ({ id: x.id, label: x.name, values: x.dimension_averages ?? {} }))}
              cols={d.dimensions.map((x) => ({ id: x.id, label: DIM_SHORT[x.id] }))} href={(id) => `/console/reports/sectors/${id}`} />
          </Panel>
          <div className="cx-grid g2">
            <Panel title="Sector comparison" sub="Average Climactix Score; tick marks the sector median">
              <HBars rows={d.items.map((x) => ({ label: x.name, value: x.average, bench: x.median, id: x.id, sub: `${x.companies_scored} scored` }))} href={(id) => `/console/reports/sectors/${id}`} />
            </Panel>
            <Panel title="Leaders and laggards" flush>
              <table className="t"><thead><tr><th>Sector</th><th>Highest</th><th>Lowest</th><th className="r">Range</th></tr></thead>
                <tbody>{d.items.map((x) => (
                  <tr key={x.id}><td><Link href={`/console/reports/sectors/${x.id}`}>{x.name}</Link></td><td className="small">{x.top?.[0] ?? "—"}</td><td className="small">{x.bottom?.[0] ?? "—"}</td><td className="r small">{x.min}–{x.max}</td></tr>))}</tbody></table>
            </Panel>
          </div>
        </>
      )}</Async>
    </>
  );
}
