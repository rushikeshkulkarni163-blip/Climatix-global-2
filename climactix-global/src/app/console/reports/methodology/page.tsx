"use client";

import { Async, PageHead, Panel } from "@/components/cxt/ui";
import { useSri } from "@/lib/sri/api";
import { ModuleNav } from "@/components/sri/ui";

interface M {
  version: string; label: string; rules: string[];
  dimensions: { id: string; name: string; weight: number; indicators: { key: string; label: string; kind: string; weight: number }[] }[];
  frameworks: { key: string; label: string; points: number }[]; bands: { floor: number; band: string }[];
}
const KIND: Record<string, string> = { quant: "Quantitative — full credit needs a reported figure", qual: "Narrative — full credit needs a quantified statement", target: "Target — credit scales with specificity", derived: "Derived from report evidence" };

export default function Methodology() {
  const m = useSri<M>("/methodology");
  return (
    <>
      <PageHead eyebrow="Sustainability report intelligence" title="Climactix Score methodology" sub="How disclosure quality is scored, weighted and evidenced." />
      <ModuleNav />
      <Async r={m}>{(d) => (
        <>
          <Panel title={`Principles · ${d.version}`}>
            <ul className="small t2" style={{ margin: 0, paddingLeft: 18 }}>{d.rules.map((r) => <li key={r}>{r}</li>)}</ul>
            <p className="small muted" style={{ marginTop: 8 }}>{d.label} Bands: {d.bands.map((b) => `${b.band} ≥${b.floor}`).join(" · ")}.</p>
          </Panel>
          <div className="cx-grid g2">
            {d.dimensions.map((dim) => (
              <Panel key={dim.id} title={`${dim.name} — ${Math.round(dim.weight * 100)}%`} flush>
                <table className="t"><tbody>
                  {dim.id === "frameworks" ? d.frameworks.map((f) => <tr key={f.key}><td>{f.label}</td><td className="r num">{f.points} pts</td></tr>)
                    : dim.indicators.map((i) => <tr key={i.key}><td>{i.label}<div className="small muted">{KIND[i.kind]}</div></td><td className="r num">×{i.weight}</td></tr>)}
                </tbody></table>
              </Panel>))}
          </div>
        </>
      )}</Async>
    </>
  );
}
