export type DatasetMode = 'imm100' | 'impact119';
export type OrbitRegime = 'leo' | 'cislunar' | 'lunar_surface' | 'mars';
export type TreatmentMode = 'fully_treated' | 'medcap' | 'untreated' | 'custom_kit';
export type OptimizerObjective = 'balanced' | 'min_evac' | 'min_locl' | 'max_chi';
export type ServiceLevel = 'p50' | 'p90' | 'p95' | 'p99' | 'max';
export type LunarDustMitigation = 'none' | 'standard_airlock' | 'suitport_enhanced';

export interface IncidenceOverride {
  relative_risk?: number | null;
  override_type?: 'rate' | 'proportion' | null;
  override_dist?: 'fixed' | 'gamma' | 'beta' | 'lognormal' | null;
  mean?: number | null;
  sd?: number | null;
  events?: number | null;
  exposure?: number | null;
  source_note?: string;
}

export interface CrewMember {
  id: string;
  sex: 'male' | 'female';
  cac?: boolean;
  crowns?: boolean;
  contacts?: boolean;
  prior_abdominal_surgery?: boolean;
  num_evas: number;
  comorbidities: string[];
  condition_overrides?: Record<string, IncidenceOverride>;
}

export interface MissionProfilePayload {
  name: string;
  duration_days: number;
  crew: CrewMember[];
  orbit_regime: OrbitRegime;
  treatment_mode: TreatmentMode;
  custom_kit?: Record<string, number> | null;
  excluded_condition_ids?: string[];
  dataset_mode: DatasetMode;
  resupply_interval_days?: number | null;
  lunar_dust_mitigation?: LunarDustMitigation;
  eva_dcs_risk_multiplier?: number;
}

export interface MissionPreset {
  preset_id: string;
  name: string;
  subtitle: string;
  duration_days: number;
  orbit_regime: OrbitRegime;
  treatment_mode: TreatmentMode;
  resupply_interval_days?: number | null;
  lunar_dust_mitigation?: LunarDustMitigation;
  eva_dcs_risk_multiplier?: number;
  suggested_mass_kg: number;
  suggested_volume_l: number;
  crew: CrewMember[];
}

export interface KitPreset {
  kit_id: string;
  name: string;
  description: string;
  quantities: Record<string, number>;
}

export interface ComorbidityItem {
  id: string;
  name: string;
  category: string;
  description: string;
  clinical_screening_note: string;
  nasa_attribute_flag: string | null;
  effects: Array<{
    condition_id_imm100: string | null;
    condition_id_impact119: string | null;
    adjustment_type: string;
    value: number | Record<string, unknown>;
    citation: string;
    evidence_tier: string;
    notes: string;
  }>;
}

export interface ResourceCatalogEntry {
  resource_id: string;
  canonical_name: string;
  consumable: boolean;
  iss_qty_available: number;
  therapeutic_class: string | null;
  alternative_resource_ids: string[];
  category: string;
  unit_mass_g: number;
  unit_volume_cm3: number;
  formulary_2023: {
    in_2023_iss: boolean;
    pack: string | null;
    drug_class: string | null;
    medication_name_2023: string | null;
    shelf_life_min_months: number | null;
    shelf_life_max_months: number | null;
    status_vs_imm2020: string;
    updated_note: string;
  };
}

export interface FormularyEntry {
  entry_id: string;
  pack: string;
  drug_class: string;
  medication_name: string;
  shelf_life_min_months: number | null;
  shelf_life_max_months: number | null;
  registry_sources: string;
  imm100_resource_id: string | null;
  imm100_canonical_name: string | null;
  status_vs_imm2020: string;
  is_duplicate: boolean;
  is_diluent: boolean;
  notes: string;
}

export interface ConditionMeta {
  condition_id: string;
  title: string;
  category?: string;
  segment?: string;
  incidence_type?: string;
  incidence_dist?: string;
  baseline_mean?: number;
  incidence_unit?: string;
  essential_resource_count?: number;
  resource_mapping_provenance?: string;
  diaz_2023_pack_notes?: string[];
}

export interface CatalogResponse {
  mission_presets: MissionPreset[];
  kit_presets: Record<string, KitPreset>;
  comorbidities: {
    metadata: Record<string, unknown>;
    comorbidities: ComorbidityItem[];
  };
  resources: {
    metadata: Record<string, unknown>;
    resources: Record<string, ResourceCatalogEntry>;
  };
  formulary_2023: {
    metadata: {
      source_citation: string;
      foia_date: string;
      total_pack_entries: number;
      unique_drug_products: number;
      with_public_expiry_data: number;
      without_public_expiry_data: number;
      max_shelf_life_le_36_months: number;
      max_shelf_life_le_24_months: number;
      pack_entry_counts: Record<string, number>;
    };
    entries: FormularyEntry[];
  };
  conditions_imm100: ConditionMeta[];
  conditions_impact119: ConditionMeta[];
}

export interface KitMetrics {
  total_mass_g: number;
  total_mass_kg: number;
  total_mass_lb: number;
  total_volume_cm3: number;
  total_volume_l: number;
  item_count: number;
  total_units: number;
  category_breakdown: Record<string, { items: number; units: number; mass_g: number; volume_cm3: number }>;
  shelf_life_audit: {
    required_months: number;
    unmitigated_required_months?: number;
    resupply_interval_days?: number | null;
    resupply_cycles?: number;
    unmitigated_expired_max?: number;
    mitigated_expiry_count?: number;
    mission_months: number;
    lead_time_months: number;
    counts: { expired_max: number; caution_min: number; no_public_expiry: number; ok: number };
    flagged_items: Array<{
      resource_id: string;
      canonical_name: string;
      qty: number;
      status: string;
      shelf_life_min_months: number | null;
      shelf_life_max_months: number | null;
      required_months: number;
      pack: string | null;
    }>;
  };
}

export interface KitCsvParseResponse {
  matched_kit: Record<string, number>;
  matched_count: number;
  mass_vol_overrides: Record<string, Record<string, number>>;
  unmatched_rows: Array<{ row: number; raw_name: string; qty: number; reason?: string }>;
  kit_metrics: KitMetrics;
}

export interface ConditionSimStat {
  condition_id: string;
  title: string;
  category: string;
  p_ge_1: number;
  mean_occurrences: number;
  mean_qamtl_hrs: number;
  evac_prob_contribution: number;
  locl_prob_contribution: number;
}

export interface ResourceSimStat {
  resource_id: string;
  canonical_name: string;
  consumable: boolean;
  kit_start_qty: number;
  mean_uses: number;
  mean_qty: number;
  mean_mission_total_qty?: number;
  mean_restocked_qty?: number;
  p50: number;
  p90: number;
  p95: number;
  p99: number;
  max_qty: number;
  depletion_prob: number;
}

export interface SimulationResponse {
  mission_name: string;
  dataset_mode: DatasetMode;
  treatment_mode: TreatmentMode;
  n_trials: number;
  runtime_sec: number;
  tme_mean: number;
  tme_sd: number;
  tme_ci95: [number, number];
  chi_mean: number;
  chi_sd: number;
  chi_ci95: [number, number];
  pevac: number;
  pevac_ci95: [number, number];
  plocl: number;
  plocl_ci95: [number, number];
  prtdc: number | null;
  prtdc_ci95: [number, number] | null;
  hstc_impairment: Record<string, number>;
  environmental_subtotals: Record<string, number>;
  non_environmental_subtotals: Record<string, number>;
  top_conditions: ConditionSimStat[];
  top_resources: ResourceSimStat[];
  resupply_summary?: {
    resupply_interval_days: number;
    resupply_cycles: number;
    restock_events: number;
    mean_total_restocked_mass_kg: number;
    top_restocked_items: Array<{
      resource_id: string;
      canonical_name: string;
      mean_restocked_qty: number;
      mean_restocked_mass_g: number;
    }>;
  } | null;
  nasa_baseline_comparison: {
    baseline_tme: number;
    baseline_chi: number;
    baseline_pevac: number;
    baseline_plocl: number;
    delta_tme: number;
    delta_chi: number;
    delta_pevac: number;
    delta_plocl: number;
    evac_multiplier: number | null;
    locl_multiplier: number | null;
  } | null;
  kit_metrics: KitMetrics | null;
  impact119_kit_note?: string | null;
}

export interface ComorbidityDeltaItem {
  comorbidity_id: string;
  name: string;
  category: string;
  tme_mean: number;
  chi_mean: number;
  pevac: number;
  plocl: number;
  delta_tme: number;
  delta_chi: number;
  delta_pevac: number;
  delta_plocl: number;
  evac_multiplier: number | null;
  locl_multiplier: number | null;
  top_affected_conditions: Array<{
    condition_id: string;
    title: string;
    delta_occurrences: number;
    delta_evac_prob: number;
    delta_qamtl_hrs: number;
  }>;
  top_increased_resources: Array<{
    resource_id: string;
    canonical_name: string;
    baseline_mean_qty: number;
    new_mean_qty: number;
    delta_mean_qty: number;
  }>;
}

export interface ComorbidityMarginalResponse {
  mission_name: string;
  dataset_mode: DatasetMode;
  n_trials: number;
  baseline: {
    tme_mean: number;
    tme_ci95: [number, number];
    chi_mean: number;
    chi_ci95: [number, number];
    pevac: number;
    pevac_ci95: [number, number];
    plocl: number;
    plocl_ci95: [number, number];
  };
  isolated_comorbidity_deltas: ComorbidityDeltaItem[];
  combined_commercial_profile: ComorbidityDeltaItem;
}

export interface ParetoPoint {
  step: number;
  label: string;
  mass_g: number;
  mass_kg: number;
  mass_lb: number;
  volume_cm3: number;
  tme_mean: number;
  chi_mean: number;
  pevac: number;
  pevac_ci95: [number, number];
  plocl: number;
  last_added: string | null;
}

export interface KitOptimizeResponse {
  mission_name: string;
  dataset_mode?: DatasetMode;
  resource_mapping_note?: string;
  objective: OptimizerObjective;
  budget: {
    max_mass_g: number;
    max_mass_kg: number;
    max_mass_lb: number;
    max_volume_cm3: number;
    mass_utilization_pct: number;
    volume_utilization_pct: number;
  };
  optimized_kit: Record<string, number>;
  kit_metrics: KitMetrics;
  verified_outcome: {
    dataset_mode?: DatasetMode;
    tme_mean: number;
    chi_mean: number;
    pevac: number;
    prtdc?: number | null;
    plocl: number;
    pevac_ci95: [number, number];
  };
  empty_outcome: {
    tme_mean: number;
    chi_mean: number;
    pevac: number;
    prtdc?: number | null;
    plocl: number;
  };
  fully_treated_outcome: {
    tme_mean: number;
    chi_mean: number;
    pevac: number;
    prtdc?: number | null;
    plocl: number;
  };
  pareto_frontier: ParetoPoint[];
  packed_items: Array<{
    resource_id: string;
    canonical_name: string;
    category: string;
    consumable: boolean;
    qty: number;
    unit_mass_g: number;
    unit_volume_cm3: number;
    total_mass_g: number;
    total_volume_cm3: number;
    mean_uses: number;
    depletion_prob: number;
  }>;
  top_omitted_high_value: Array<{
    resource_id: string;
    canonical_name: string;
    category: string;
    packed_qty: number;
    desired_qty: number;
    additional_mass_g: number;
    additional_volume_cm3: number;
    marginal_utility: number;
  }>;
  runtime_sec: number;
}

export interface KitSizeResponse {
  mission_name: string;
  dataset_mode?: DatasetMode;
  resource_mapping_note?: string;
  service_level: ServiceLevel;
  sized_kit: Record<string, number>;
  kit_metrics: KitMetrics;
  verified_outcome: {
    tme_mean: number;
    chi_mean: number;
    pevac: number;
    prtdc?: number | null;
    plocl: number;
  };
  fully_treated_outcome: {
    tme_mean: number;
    chi_mean: number;
    pevac: number;
    plocl: number;
  };
  items: Array<{
    resource_id: string;
    canonical_name: string;
    category: string;
    consumable: boolean;
    recommended_qty: number;
    baseline_qty: number;
    delta_vs_baseline: number;
    mean_qty: number;
    p90: number;
    p95: number;
    p99: number;
    max_qty: number;
    total_mass_g: number;
    total_volume_cm3: number;
  }>;
  baseline_diff: Array<{
    resource_id: string;
    canonical_name: string;
    sized_qty: number;
    baseline_qty: number;
    delta: number;
  }>;
  runtime_sec: number;
}

export interface ValidationParityRow {
  id: string;
  suite: string;
  service_request: string;
  scenario: string;
  orbit_group: 'leo' | 'lunar_cislunar' | 'mars_archive';
  n_trials: number;
  nasa_tme: number | null;
  sim_tme: number | null;
  nasa_chi: number | null;
  sim_chi: number | null;
  nasa_pevac: number | null;
  nasa_pevac_ci95: [number, number] | null;
  sim_pevac: number | null;
  sim_pevac_ci95: [number, number] | null;
  nasa_plocl: number | null;
  nasa_plocl_ci95: [number, number] | null;
  sim_plocl: number | null;
  sim_plocl_ci95: [number, number] | null;
  pevac_rel_diff_pct: number | null;
  chi_diff_pp: number | null;
  tme_rel_diff_pct: number | null;
  notes: string;
}

export interface HoldoutMetricStats {
  n: number;
  pearson_r: number | null;
  r2_identity?: number | null;
  mae: number | null;
  rmse: number | null;
}

export interface HoldoutScenarioRow {
  id: string;
  cohort: 'post_2019_primary' | 'pre_2020_cohort';
  service_request: string;
  suite: string;
  scenario: string;
  duration_days: number;
  crew_size: number;
  treatment_mode: string;
  n_trials: number;
  runtime_sec: number;
  nasa_tme: number | null;
  sim_tme: number;
  nasa_chi: number | null;
  sim_chi: number;
  nasa_pevac: number;
  nasa_pevac_ci95: [number, number] | null;
  sim_pevac: number;
  sim_pevac_ci95: [number, number];
  nasa_plocl: number;
  nasa_plocl_ci95: [number, number] | null;
  sim_plocl: number;
  sim_plocl_ci95: [number, number];
  tme_rel_diff_pct: number | null;
  chi_diff_pp: number | null;
  evac_rel_diff_pct: number | null;
  evac_diff_pp: number | null;
  locl_diff_pp: number | null;
}

export interface BlindHoldoutPayload {
  metadata: {
    n_trials_per_scenario: number;
    total_scenarios: number;
    source_service_requests: string[];
    total_runtime_sec: number;
  };
  summary_metrics: Record<
    'post_2019_primary' | 'pre_2020_cohort' | 'all_30',
    {
      count: number;
      tme: HoldoutMetricStats;
      chi_pct: HoldoutMetricStats;
      pevac: HoldoutMetricStats;
      plocl: HoldoutMetricStats;
    }
  >;
  scenarios: HoldoutScenarioRow[];
}

export interface ValidationResponse {
  parity_rows: ValidationParityRow[];
  iss_pra_2021_categories: Array<{
    category: string;
    nasa_pevac: number;
    nasa_pevac_ci95: [number, number];
    sim_pevac: number;
    nasa_plocl: number;
    nasa_plocl_ci95: [number, number];
    sim_plocl: number;
  }>;
  iss_pra_2021_top_evac: Array<[number, string, string, number]>;
  iss_pra_2021_top_locl: Array<[number, string, string]>;
  stage_a_s403: Record<
    string,
    {
      n_trials: number;
      conditions_compared: number;
      pearson_r: number;
      spearman_rho: number;
      mae: number;
      rmse: number;
      within_20pct_or_005_count: number;
      within_20pct_or_005_pct: number;
      resource_mean_qty_matched: number;
      resource_pearson_r: number;
    }
  >;
  stage_a_top_shifts: Record<
    string,
    Array<{
      condition_id: string;
      nasa_name: string;
      nasa_p_gt_0: number;
      sim_p_gt_0: number;
      abs_diff: number;
      rws_note: string;
    }>
  >;
  stage_b_sweep: Array<{
    candidate: string;
    composite_score: number;
    metrics: Record<string, { tme: number; chi: number; pevac: number; plocl: number }>;
  }>;
  impact119_dual_mode: Record<
    string,
    {
      n_trials: number;
      tme_mean: number;
      chi_mean: number;
      prtdc: number;
      plocl: number;
      hstc_domain_impairment_pct?: Record<string, number>;
      top_rtdc_drivers?: Array<[number, string, string]>;
    }
  >;
  orion_kit_mapping_audits: Record<
    string,
    { total_kit_entries: number; matched_entries: number; unmapped_nonzero_count: number }
  >;
  blind_holdout?: BlindHoldoutPayload | null;
  known_residuals: string[];
}

export interface LiveValidationResponse {
  benchmark_id: string;
  n_trials: number;
  nasa_ref: {
    suite: string;
    service_request: string;
    tme: number | null;
    chi: number | null;
    pevac: number;
    pevac_ci95: [number, number] | null;
    plocl: number;
    plocl_ci95: [number, number] | null;
  };
  live_sim: {
    tme_mean: number;
    tme_ci95: [number, number];
    chi_mean: number;
    chi_ci95: [number, number];
    pevac: number;
    pevac_ci95: [number, number];
    plocl: number;
    plocl_ci95: [number, number];
    runtime_sec: number;
  };
}
