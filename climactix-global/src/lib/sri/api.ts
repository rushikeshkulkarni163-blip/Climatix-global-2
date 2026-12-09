/**
 * Sustainability Report Intelligence (SRI) API client.
 *
 * Calls go to /sri-api/* on the same origin; next.config.mjs rewrites them to the
 * SRI service (SRI_API_URL, default :8200). The service validates the caller's
 * Terminal session cookie, so the same sign-in covers both services.
 */
"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/cxt/api";

export const SRI_BASE = "/sri-api";

type Query = Record<string, string | number | boolean | null | undefined>;

export async function sriGet<T>(path: string, query?: Query): Promise<T> {
  const p = new URLSearchParams();
  Object.entries(query ?? {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.set(k, String(v)); });
  const qs = p.toString();
  let res: Response;
  try {
    res = await fetch(`${SRI_BASE}${path}${qs ? `?${qs}` : ""}`, { credentials: "same-origin", cache: "no-store" });
  } catch {
    throw new ApiError(0, "The report intelligence service could not be reached. Start it with `uvicorn sri.api:app --port 8200` in sustainability_intel/.");
  }
  const text = await res.text();
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = null; }
  if (!res.ok) {
    const err = (data as { error?: { message?: string } } | null)?.error;
    throw new ApiError(res.status, err?.message ?? `Request failed (${res.status})`);
  }
  return data as T;
}

export const fileUrl = (reportFileUrl: string, page?: number | null) => `${SRI_BASE}${reportFileUrl}${page ? `#page=${page}` : ""}`;

export function useSri<T>(path: string | null, query?: Query) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState<boolean>(!!path);
  const key = path ? path + JSON.stringify(query ?? {}) : null;
  const seq = useRef(0);
  const load = useCallback(async () => {
    if (!path) return;
    const n = ++seq.current;
    setLoading(true);
    try {
      const d = await sriGet<T>(path, query);
      if (n === seq.current) { setData(d); setError(null); }
    } catch (e) {
      if (n === seq.current) setError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    } finally {
      if (n === seq.current) setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => { load(); }, [load]);
  return { data, error, loading, reload: load };
}

/* ── Shapes ─────────────────────────────────────────────────────────── */

export interface ScoreBrief { overall: number; band: string; confidence: number; confidence_band: string; data_completeness: number; sector_percentile: number; sector_rank: number }
export interface DocScope { scope: string; note: string | null; partial: boolean }
export interface CompanyBrief {
  id: string; name: string; headquarters: string; country: string; subsector: string; coverage_status: string;
  sector: { id: string; name: string }; score: ScoreBrief | null;
  report: { id: string; type: string; fy_label: string; status: string }; document_scope: DocScope;
}
export interface Page<T> { items: T[]; page: number; page_size: number; total: number; pages: number }
export interface ReportOut {
  id: string; company_id: string; company: string; country: string; sector: { id: string; name: string }; is_primary: boolean; status: string;
  report_type: string; fy_label: string | null; period_start: string | null; period_end: string | null; source_url: string | null; final_url: string | null;
  source_attribution: string; download_date: string | null; file_name: string | null; sha256: string | null;
  size_bytes: number | null; pages: number | null; text_layer_coverage: number | null; frameworks: string | null; assurance_status: string | null;
  pending_reason: string | null; downloadable: boolean; file_url: string | null; pages_without_text_layer: number[] | null;
}
export interface Overview {
  totals: Record<string, number>; countries: string[]; reporting_period_end_years: string[]; fy_labels: string[];
  score_distribution: { range: string; from: number; count: number }[]; band_distribution: Record<string, number>; average_score: number;
  sectors: { id: string; name: string; companies: number; average: number | null }[]; basis: string;
}
export interface Metric {
  metric_key: string; label: string; value: number; unit: string; value_as_reported: string; unit_as_reported: string; fiscal_year: number | null;
  page: number; excerpt: string | null; method: string; confidence: number; verification_status: string; note: string | null;
}
export interface IndicatorOut { key: string; label: string; status: string; points: number; basis: string; page: number | null; excerpt: string | null; kind: string }
export interface Framework { framework: string; label: string; points: number; page: number; excerpt: string | null; evidence_type: string }
export interface Flag { code: string; severity: string; text: string }
export interface Peer { sector: string; sector_percentile: number; sector_rank: number; sector_size: number; sector_average: number; universe_percentile: number; universe_size: number }
export interface Scores { overall: number; environmental: number; climate_intelligence: number; social: number; governance: number; supply_chain: number; disclosure_transparency: number; assurance_credibility: number }
export interface Profile extends CompanyBrief {
  reports: ReportOut[]; pending?: boolean;
  metrics: Metric[]; environmental: IndicatorOut[]; social: IndicatorOut[]; governance: IndicatorOut[]; supply_chain: IndicatorOut[];
  climate_risk: { indicators: IndicatorOut[]; physical_risk_status: string; transition_risk_status: string; scenario_analysis_status: string; financial_impact_status: string; hazards_identified: string[]; transition_drivers: string[]; scenarios_referenced: string[] };
  decarbonisation: { indicators: IndicatorOut[]; net_zero: { target_year: number; page: number; excerpt: string } | null; interim_targets: { reduction_pct: number; target_year: number; base_year: number | null; scope: string | null; page: number; excerpt: string }[]; internal_carbon_price: { price: string; page: number; excerpt: string } | null };
  assurance: { level: string | null; providers: string[]; standards: string[]; page: number | null; excerpt: string | null; indicators: IndicatorOut[] };
  frameworks: Framework[]; sector_module: { key: string; label: string; status: string; page: number | null; excerpt: string | null }[];
  score_summary: { overall: number; band: string; scores: Scores; data_completeness: number; quantitative_share: number; confidence: number; confidence_band: string; peer: Peer; label: string };
  flags: Flag[]; ghg_located: GhgLocated;
}
export type GhgLocated = Record<"scope1" | "scope2" | "scope3", { located: boolean; page: number | null }>;
export interface DimensionResult { id: string; name: string; weight: number; score: number; missing_penalty: number; partial_deduction: number; completeness: number; indicators: string[]; frameworks?: Framework[] }
export interface IndicatorResult { key: string; label: string; dimension: string; weight: number; kind: string; status: string; points: number; basis: string; page: number | null; excerpt: string | null; recommendation: string; value?: number; unit?: string; verification_status?: string }
export interface ScoreResult {
  company_id: string; methodology_version: string; overall: number; band: string; scores: Scores; dimensions: Record<string, DimensionResult>;
  indicators: Record<string, IndicatorResult>; data_completeness: number; quantitative_share: number; confidence: number; confidence_band: string;
  confidence_components: Record<string, number>; confidence_weights: Record<string, number>;
  missing_disclosures: { key: string; label: string; dimension: string; recommendation: string }[];
  partial_disclosures: { key: string; label: string; dimension: string; basis: string }[];
  strengths: { dimension: string; score: number }[]; weaknesses: { dimension: string; score: number }[];
  recommendations: { indicator: string; dimension: string; priority: string; action: string; status: string }[];
  flags: Flag[]; label: string; peer: Peer; sector_dimension_averages: Record<string, number> | null;
}
export interface Benchmark {
  sector_id: string; name: string; companies: number; average: number; median: number; min: number; max: number;
  dimension_averages: Record<string, number>; universe_average: number; universe_dimension_averages: Record<string, number>;
  ranking: { rank: number; company_id: string; company: string; overall: number; band: string; confidence_band: string; fy_label: string; report_type: string }[];
  top: string[]; bottom: string[];
  disclosure_gaps: { key: string; label: string; dimension: string; disclosing: number; share_pct: number; not_disclosing: string[] }[];
  materiality_module: { key: string; label: string; disclosing: number; share_pct: number; companies: string[] }[];
  reporting_periods: string[]; comparability_note: string;
  ghg_reported: ({ company: string; fiscal_year: number | null; located: GhgLocated } & Record<string, number | string | null | GhgLocated>)[];
  matrix: { company_id: string; company: string; dimensions: Record<string, number> }[];
}
export interface Dimension { id: string; name: string; weight: number }
