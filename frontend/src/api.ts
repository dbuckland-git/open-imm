import type {
  CatalogResponse,
  ComorbidityMarginalResponse,
  KitCsvParseResponse,
  KitMetrics,
  KitOptimizeResponse,
  KitSizeResponse,
  LiveValidationResponse,
  MissionProfilePayload,
  OptimizerObjective,
  ServiceLevel,
  SimulationResponse,
  ValidationResponse,
} from './types';

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      if (err && err.detail) msg = String(err.detail);
    } catch {
      // ignore non-json body
    }
    throw new Error(msg);
  }
  return (await resp.json()) as T;
}

export async function fetchCatalog(): Promise<CatalogResponse> {
  const resp = await fetch('/api/catalog');
  if (!resp.ok) throw new Error(`Failed to load /api/catalog (${resp.status})`);
  return (await resp.json()) as CatalogResponse;
}

export async function fetchValidation(): Promise<ValidationResponse> {
  const resp = await fetch('/api/validation');
  if (!resp.ok) throw new Error(`Failed to load /api/validation (${resp.status})`);
  return (await resp.json()) as ValidationResponse;
}

export async function runLiveValidationApi(
  benchmark_id: 'artemis_iv_ft' | 'artemis_iv_mc' | 'iss_pra_2021_ft' | 'orion_s417' | 'orion_s406_13721cc',
  n_trials = 2500,
): Promise<LiveValidationResponse> {
  return postJson<LiveValidationResponse>('/api/validation/live-check', {
    benchmark_id,
    n_trials,
    seed: 42,
  });
}

export async function runSimulationApi(params: {
  mission: MissionProfilePayload;
  n_trials: number;
  compare_to_nasa_baseline?: boolean;
  lead_time_months?: number;
  mass_vol_overrides?: Record<string, Record<string, number>> | null;
}): Promise<SimulationResponse> {
  return postJson<SimulationResponse>('/api/simulate', {
    mission: params.mission,
    n_trials: params.n_trials,
    compare_to_nasa_baseline: params.compare_to_nasa_baseline ?? true,
    lead_time_months: params.lead_time_months ?? 6.0,
    mass_vol_overrides: params.mass_vol_overrides ?? null,
    seed: 42,
  });
}

export async function runComorbidityMarginalApi(params: {
  mission: MissionProfilePayload;
  comorbidity_ids: string[] | null;
  apply_to_crew_ids: string[] | null;
  n_trials: number;
}): Promise<ComorbidityMarginalResponse> {
  return postJson<ComorbidityMarginalResponse>('/api/comorbidities/marginal', {
    mission: params.mission,
    comorbidity_ids: params.comorbidity_ids,
    apply_to_crew_ids: params.apply_to_crew_ids,
    n_trials: params.n_trials,
    seed: 42,
  });
}

export async function evaluateKitMetricsApi(params: {
  kit: Record<string, number>;
  duration_days: number;
  lead_time_months: number;
  resupply_interval_days?: number | null;
  mass_vol_overrides?: Record<string, Record<string, number>> | null;
}): Promise<KitMetrics> {
  return postJson<KitMetrics>('/api/kit/metrics', params);
}

export async function parseKitCsvApi(params: {
  csv_text: string;
  duration_days: number;
  lead_time_months: number;
  resupply_interval_days?: number | null;
}): Promise<KitCsvParseResponse> {
  return postJson<KitCsvParseResponse>('/api/kit/parse-csv', params);
}

export async function sizeKitApi(params: {
  mission: MissionProfilePayload;
  service_level: ServiceLevel;
  baseline_kit?: Record<string, number> | null;
  n_trials: number;
  lead_time_months: number;
  mass_vol_overrides?: Record<string, Record<string, number>> | null;
}): Promise<KitSizeResponse> {
  return postJson<KitSizeResponse>('/api/kit/size', {
    ...params,
    seed: 42,
  });
}

export async function optimizeKitApi(params: {
  mission: MissionProfilePayload;
  max_mass_g: number;
  max_volume_cm3: number;
  objective: OptimizerObjective;
  locked_kit?: Record<string, number> | null;
  mass_vol_overrides?: Record<string, Record<string, number>> | null;
  n_trials_surrogate: number;
  n_trials_verify: number;
  n_pareto_points: number;
  lead_time_months: number;
}): Promise<KitOptimizeResponse> {
  return postJson<KitOptimizeResponse>('/api/kit/optimize', {
    ...params,
    seed: 42,
  });
}

export async function downloadKitCsvApi(params: {
  kit: Record<string, number>;
  kit_name: string;
  duration_days: number;
  lead_time_months: number;
  resupply_interval_days?: number | null;
  mass_vol_overrides?: Record<string, Record<string, number>> | null;
}): Promise<void> {
  const resp = await fetch('/api/kit/export-csv', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!resp.ok) throw new Error(`Failed to export CSV (${resp.status})`);
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${params.kit_name.toLowerCase().replace(/[^a-z0-9]+/g, '_')}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
