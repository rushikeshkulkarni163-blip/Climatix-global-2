"use client";

import { useSri } from "@/lib/sri/api";

export function SectorSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const s = useSri<{ items: { id: string; name: string }[] }>("/sectors");
  return (
    <select className="in" style={{ width: 210 }} value={value} onChange={(e) => onChange(e.target.value)} aria-label="Sector">
      <option value="">All sectors</option>
      {s.data?.items.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
    </select>
  );
}
