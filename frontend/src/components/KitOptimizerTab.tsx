import { useEffect, useMemo, useRef, useState } from 'react';
import {
  downloadKitCsvApi,
  evaluateKitMetricsApi,
  optimizeKitApi,
  parseKitCsvApi,
  sizeKitApi,
} from '../api';
import type {
  CatalogResponse,
  KitCsvParseResponse,
  KitMetrics,
  KitOptimizeResponse,
  KitSizeResponse,
  MissionProfilePayload,
  OptimizerObjective,
  ServiceLevel,
} from '../types';
import { ParetoFrontierChart } from './Charts';

type KitSubTab = 'builder' | 'optimizer' | 'formulary2023';

export function KitOptimizerTab({
  catalog,
  mission,
  onSwitchToImm100,
  onApplyKitToSimulator,
}: {
  catalog: CatalogResponse;
  mission: MissionProfilePayload;
  onSwitchToImm100: () => void;
  onApplyKitToSimulator: (kit: Record<string, number>) => void;
}) {
  const [subTab, setSubTab] = useState<KitSubTab>('optimizer');
  const [activeKitPreset, setActiveKitPreset] = useState<string>('commercial_leo_compact');
  const [kitQuantities, setKitQuantities] = useState<Record<string, number>>(
    () => ({ ...(catalog.kit_presets.commercial_leo_compact?.quantities || {}) }),
  );
  const [massVolOverrides, setMassVolOverrides] = useState<Record<string, Record<string, number>>>({});
  const [leadTimeMonths, setLeadTimeMonths] = useState<number>(6);
  const [builderSearch, setBuilderSearch] = useState<string>('');
  const [builderOnlyPositive, setBuilderOnlyPositive] = useState<boolean>(true);
  const [liveMetrics, setLiveMetrics] = useState<KitMetrics | null>(null);
  const [csvImportResult, setCsvImportResult] = useState<KitCsvParseResponse | null>(null);
  const csvUploadRef = useRef<HTMLInputElement | null>(null);

  // Sizer state
  const [serviceLevel, setServiceLevel] = useState<ServiceLevel>('p95');
  const [sizeLoading, setSizeLoading] = useState<boolean>(false);
  const [sizeResult, setSizeResult] = useState<KitSizeResponse | null>(null);

  // Optimizer state
  const [maxMassKg, setMaxMassKg] = useState<number>(9.07);
  const [maxVolumeL, setMaxVolumeL] = useState<number>(13.72);
  const [objective, setObjective] = useState<OptimizerObjective>('balanced');
  const [paretoMetric, setParetoMetric] = useState<'evac' | 'chi'>('evac');
  const [optLoading, setOptLoading] = useState<boolean>(false);
  const [optResult, setOptResult] = useState<KitOptimizeResponse | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  // Formulary 2023 filters
  const [fPack, setFPack] = useState<string>('ALL');
  const [fSearch, setFSearch] = useState<string>('');

  const activeKitMission: MissionProfilePayload = useMemo(
    () => ({
      ...mission,
      treatment_mode: mission.treatment_mode === 'untreated' ? 'medcap' : mission.treatment_mode,
    }),
    [mission],
  );

  const effectiveResupplyDays =
    mission.resupply_interval_days && mission.resupply_interval_days > 0 && mission.resupply_interval_days < mission.duration_days
      ? mission.resupply_interval_days
      : null;

  useEffect(() => {
    let active = true;
    evaluateKitMetricsApi({
      kit: kitQuantities,
      duration_days: mission.duration_days,
      lead_time_months: leadTimeMonths,
      resupply_interval_days: effectiveResupplyDays,
      mass_vol_overrides: massVolOverrides,
    })
      .then((m) => {
        if (active) setLiveMetrics(m);
      })
      .catch(() => {
        // ignore transient errors
      });
    return () => {
      active = false;
    };
  }, [kitQuantities, mission.duration_days, leadTimeMonths, effectiveResupplyDays, massVolOverrides]);

  const loadPresetKit = (kitId: string) => {
    setActiveKitPreset(kitId);
    const k = catalog.kit_presets[kitId];
    if (k) setKitQuantities({ ...k.quantities });
  };

  const handleUploadKitCsv = async (file: File | undefined) => {
    if (!file) return;
    setErrMsg(null);
    try {
      const text = await file.text();
      const parsed = await parseKitCsvApi({
        csv_text: text,
        duration_days: mission.duration_days,
        lead_time_months: leadTimeMonths,
        resupply_interval_days: effectiveResupplyDays,
      });
      setActiveKitPreset('uploaded_csv');
      setKitQuantities({ ...parsed.matched_kit });
      if (Object.keys(parsed.mass_vol_overrides).length > 0) {
        setMassVolOverrides((prev) => ({ ...prev, ...parsed.mass_vol_overrides }));
      }
      setCsvImportResult(parsed);
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const handleDownloadTemplateCsv = () => {
    const header = 'resource_id,canonical_name,qty,unit_mass_g,unit_volume_cm3\n';
    const sample = Object.values(catalog.resources.resources)
      .slice(0, 12)
      .map((r) => `${r.resource_id},"${r.canonical_name.replace(/"/g, '""')}",${r.iss_qty_available},${r.unit_mass_g},${r.unit_volume_cm3}`)
      .join('\n');
    const blob = new Blob([header + sample + '\n'], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'open_imm_kit_template.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleSizeKit = async () => {
    setSizeLoading(true);
    setErrMsg(null);
    try {
      const res = await sizeKitApi({
        mission: activeKitMission,
        service_level: serviceLevel,
        baseline_kit: kitQuantities,
        n_trials: 2500,
        lead_time_months: leadTimeMonths,
        mass_vol_overrides: massVolOverrides,
      });
      setSizeResult(res);
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setSizeLoading(false);
    }
  };

  const handleOptimizeKit = async () => {
    setOptLoading(true);
    setErrMsg(null);
    try {
      const res = await optimizeKitApi({
        mission: activeKitMission,
        max_mass_g: maxMassKg * 1000,
        max_volume_cm3: maxVolumeL * 1000,
        objective,
        locked_kit: null,
        mass_vol_overrides: massVolOverrides,
        n_trials_surrogate: 2000,
        n_trials_verify: 1800,
        n_pareto_points: 7,
        lead_time_months: leadTimeMonths,
      });
      setOptResult(res);
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setOptLoading(false);
    }
  };

  const handleExportCsv = async (kit: Record<string, number>, kitName: string) => {
    try {
      await downloadKitCsvApi({
        kit,
        kit_name: kitName,
        duration_days: mission.duration_days,
        lead_time_months: leadTimeMonths,
        resupply_interval_days: effectiveResupplyDays,
        mass_vol_overrides: massVolOverrides,
      });
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const resourceList = useMemo(() => {
    const q = builderSearch.trim().toLowerCase();
    return Object.values(catalog.resources.resources)
      .filter((r) => {
        const qty = kitQuantities[r.resource_id] ?? 0;
        if (builderOnlyPositive && qty <= 0) return false;
        if (!q) return true;
        return r.canonical_name.toLowerCase().includes(q) || r.category.toLowerCase().includes(q);
      })
      .sort((a, b) => {
        const qa = (kitQuantities[a.resource_id] ?? 0) * (massVolOverrides[a.resource_id]?.unit_mass_g ?? a.unit_mass_g);
        const qb = (kitQuantities[b.resource_id] ?? 0) * (massVolOverrides[b.resource_id]?.unit_mass_g ?? b.unit_mass_g);
        return qb - qa || a.canonical_name.localeCompare(b.canonical_name);
      });
  }, [catalog.resources.resources, kitQuantities, builderSearch, builderOnlyPositive, massVolOverrides]);

  const effectiveDays = effectiveResupplyDays ?? mission.duration_days;
  const requiredMonths = effectiveDays / 30.4375 + leadTimeMonths;
  const unmitigatedMonths = mission.duration_days / 30.4375 + leadTimeMonths;

  const formularyEntries = useMemo(() => {
    const q = fSearch.trim().toLowerCase();
    return catalog.formulary_2023.entries
      .filter((e) => {
        if (fPack !== 'ALL' && e.pack !== fPack) return false;
        if (!q) return true;
        return (
          e.medication_name.toLowerCase().includes(q) ||
          e.drug_class.toLowerCase().includes(q) ||
          e.pack.toLowerCase().includes(q)
        );
      })
      .map((e) => {
        let status: 'ok' | 'caution' | 'expired' | 'na' | 'diluent' = 'ok';
        if (e.is_diluent) status = 'diluent';
        else if (e.shelf_life_max_months === null) status = 'na';
        else if (e.shelf_life_max_months < requiredMonths) status = 'expired';
        else if (e.shelf_life_min_months !== null && e.shelf_life_min_months < requiredMonths) status = 'caution';
        return { ...e, expiryStatus: status, reqMo: requiredMonths };
      });
  }, [catalog.formulary_2023.entries, fPack, fSearch, requiredMonths]);

  return (
    <div className="stack-col">
      {mission.dataset_mode === 'impact119' && (
        <div
          id="impact119-kit-info-banner"
          className="callout"
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
            flexWrap: 'wrap',
            borderColor: 'rgba(14, 116, 144, 0.35)',
            background: 'rgba(14, 116, 144, 0.06)',
          }}
        >
          <span>
            <strong>IMPACT-119 Crosswalk Active:</strong> All 118 2023 conditions run natively on Open-IMM&apos;s
            199-resource IMM-100 crosswalk + curated 2023 clinical &amp; Diaz formulary mappings (optimizing against{' '}
            <strong>P(RTDC)</strong>, P(LOCL), and CHI).
          </span>
          <button type="button" className="btn btn-sm" onClick={onSwitchToImm100}>
            Switch to IMM-100
          </button>
        </div>
      )}

      {errMsg && (
        <div className="callout callout-warn" role="alert">
          {errMsg}
        </div>
      )}

      {/* Sub-navigation & Global Lead Time Control */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div className="subnav-pills" style={{ marginBottom: 0 }}>
          <button
            id="kitsub-optimizer"
            type="button"
            className={`subnav-btn ${subTab === 'optimizer' ? 'active' : ''}`}
            onClick={() => setSubTab('optimizer')}
          >
            Mass/Volume Budget Optimizer
          </button>
          <button
            id="kitsub-builder"
            type="button"
            className={`subnav-btn ${subTab === 'builder' ? 'active' : ''}`}
            onClick={() => setSubTab('builder')}
          >
            Kit Builder &amp; Demand Sizer
          </button>
          <button
            id="kitsub-formulary"
            type="button"
            className={`subnav-btn ${subTab === 'formulary2023' ? 'active' : ''}`}
            onClick={() => setSubTab('formulary2023')}
          >
            2023 ISS Formulary &amp; Shelf-Life (Diaz et al. 2024)
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <label className="field-label" htmlFor="lead-time-input" style={{ marginBottom: 0 }}>
            Supply-Chain Lead Time (mo):
          </label>
          <input
            id="lead-time-input"
            className="input mono"
            style={{ width: 70 }}
            type="number"
            min={0}
            max={36}
            value={leadTimeMonths}
            onChange={(e) => setLeadTimeMonths(Math.max(0, Number(e.target.value) || 0))}
          />
          <span className="badge badge-neutral mono">
            Required Shelf-Life &ge; {requiredMonths.toFixed(1)} mo
          </span>
          {effectiveResupplyDays && (
            <span className="badge badge-ok mono">
              {effectiveResupplyDays}d resupply (vs {unmitigatedMonths.toFixed(1)} mo unmitigated)
            </span>
          )}
        </div>
      </div>

      {/* Sub-Tab 1: Mass/Volume Budget Optimizer */}
      {subTab === 'optimizer' && (
        <div className="stack-col">
          <section className="surface-panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Constrained Greedy Medical Kit Optimizer</h2>
                <p style={{ fontSize: 12.5, color: 'var(--ink-muted)', marginTop: 2 }}>
                  Maximizes calibrated clinical utility (EVAC, LOCL, and CHI recovery) per gram and cm&sup3; for{' '}
                  <strong>{mission.name}</strong>, verified by Common Random Numbers Monte Carlo.
                </p>
              </div>
              <button
                id="run-kit-optimizer-btn"
                type="button"
                className="btn btn-primary"
                disabled={optLoading}
                onClick={handleOptimizeKit}
              >
                {optLoading ? 'Optimizing & Verifying...' : 'Run Mass/Volume Optimizer'}
              </button>
            </div>

            <div className="preset-chips">
              <button
                type="button"
                className="chip-btn"
                onClick={() => {
                  setMaxMassKg(5.0);
                  setMaxVolumeL(8.5);
                }}
              >
                Commercial Capsule (5.0 kg / 8.5 L)
              </button>
              <button
                id="opt-preset-orion20"
                type="button"
                className="chip-btn"
                onClick={() => {
                  setMaxMassKg(9.07);
                  setMaxVolumeL(13.72);
                }}
              >
                Orion S-406 Cap (9.07 kg [20 lb] / 13.72 L)
              </button>
              <button
                type="button"
                className="chip-btn"
                onClick={() => {
                  setMaxMassKg(15.0);
                  setMaxVolumeL(22.0);
                }}
              >
                Commercial Station (15.0 kg / 22.0 L)
              </button>
              <button
                type="button"
                className="chip-btn"
                onClick={() => {
                  setMaxMassKg(21.15);
                  setMaxVolumeL(29.75);
                }}
              >
                Lunar Base / Orion S-417 (21.15 kg / 29.75 L)
              </button>
            </div>

            <div className="form-grid-3">
              <div>
                <label className="field-label" htmlFor="opt-mass-kg">
                  Max Kit Mass (kg · {(maxMassKg * 2.20462).toFixed(2)} lb)
                </label>
                <input
                  id="opt-mass-kg"
                  className="input mono"
                  type="number"
                  step="0.5"
                  min={0.5}
                  value={maxMassKg}
                  onChange={(e) => setMaxMassKg(Math.max(0.5, Number(e.target.value) || 0.5))}
                />
              </div>
              <div>
                <label className="field-label" htmlFor="opt-vol-l">
                  Max Volume (L · {Math.round(maxVolumeL * 1000)} cm&sup3;)
                </label>
                <input
                  id="opt-vol-l"
                  className="input mono"
                  type="number"
                  step="0.5"
                  min={0.5}
                  value={maxVolumeL}
                  onChange={(e) => setMaxVolumeL(Math.max(0.5, Number(e.target.value) || 0.5))}
                />
              </div>
              <div>
                <label className="field-label" htmlFor="opt-objective">
                  Clinical Priority Objective
                </label>
                <select
                  id="opt-objective"
                  className="select"
                  value={objective}
                  onChange={(e) => setObjective(e.target.value as OptimizerObjective)}
                >
                  <option value="balanced">Balanced (EVAC + LOCL + CHI)</option>
                  <option value="min_evac">Minimize Evacuation Risk P(EVAC)</option>
                  <option value="min_locl">Minimize Loss of Crew Life P(LOCL)</option>
                  <option value="max_chi">Maximize Crew Health Index (CHI)</option>
                </select>
              </div>
            </div>
          </section>

          {optResult && (
            <>
              {optResult.resource_mapping_note && (
                <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginBottom: -4 }}>
                  <span className="badge badge-cobalt" style={{ marginRight: 6 }}>
                    {optResult.dataset_mode === 'impact119' ? 'IMPACT-119' : 'IMM-100'}
                  </span>
                  {optResult.resource_mapping_note}
                </div>
              )}
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">
                    {optResult.dataset_mode === 'impact119' ? 'Optimized P(RTDC) vs. Empty' : 'Optimized P(EVAC) vs. Empty'}
                  </div>
                  <div className="kpi-value" style={{ color: 'var(--status-ok)' }}>
                    {(((optResult.dataset_mode === 'impact119' ? optResult.verified_outcome.prtdc : optResult.verified_outcome.pevac) ?? optResult.verified_outcome.pevac) * 100).toFixed(3)}%
                  </div>
                  <div className="kpi-sub">
                    <span>
                      Empty:{' '}
                      {(((optResult.dataset_mode === 'impact119' ? optResult.empty_outcome.prtdc : optResult.empty_outcome.pevac) ?? optResult.empty_outcome.pevac) * 100).toFixed(2)}%
                    </span>
                    <span>
                      FT Ceiling:{' '}
                      {(((optResult.dataset_mode === 'impact119' ? optResult.fully_treated_outcome.prtdc : optResult.fully_treated_outcome.pevac) ?? optResult.fully_treated_outcome.pevac) * 100).toFixed(3)}%
                    </span>
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Optimized CHI %</div>
                  <div className="kpi-value">{optResult.verified_outcome.chi_mean.toFixed(2)}%</div>
                  <div className="kpi-sub">
                    <span>Empty: {optResult.empty_outcome.chi_mean.toFixed(2)}%</span>
                    <span>FT: {optResult.fully_treated_outcome.chi_mean.toFixed(2)}%</span>
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Packed Contents Mass / Vol</div>
                  <div className="kpi-value">{optResult.kit_metrics.total_mass_kg.toFixed(2)} kg</div>
                  <div className="kpi-sub">
                    <span className="mono">{optResult.kit_metrics.total_mass_lb.toFixed(2)} lb</span>
                    <span>
                      ({optResult.budget.mass_utilization_pct}% mass · {optResult.budget.volume_utilization_pct}% vol)
                    </span>
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">2023 Formulary Expiry Check</div>
                  <div className="kpi-value">
                    {optResult.kit_metrics.shelf_life_audit.counts.expired_max} expired
                  </div>
                  <div className="kpi-sub">
                    <span>
                      {optResult.kit_metrics.shelf_life_audit.counts.caution_min} caution &middot;{' '}
                      {optResult.kit_metrics.item_count} line items
                    </span>
                    {(optResult.kit_metrics.shelf_life_audit.mitigated_expiry_count ?? 0) > 0 && (
                      <span className="badge badge-ok" style={{ marginLeft: 4 }}>
                        {optResult.kit_metrics.shelf_life_audit.mitigated_expiry_count} mitigated
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <section className="surface-panel">
                <div className="panel-header">
                  <h3 className="panel-title">Mass vs. Risk Pareto Frontier ({optResult.pareto_frontier.length} MC Checkpoints)</h3>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                    <div className="segmented-toggle">
                      <button
                        type="button"
                        className={`segmented-btn ${paretoMetric === 'evac' ? 'active' : ''}`}
                        onClick={() => setParetoMetric('evac')}
                      >
                        {optResult.dataset_mode === 'impact119' ? 'P(RTDC) %' : 'P(EVAC) %'}
                      </button>
                      <button
                        type="button"
                        className={`segmented-btn ${paretoMetric === 'chi' ? 'active' : ''}`}
                        onClick={() => setParetoMetric('chi')}
                      >
                        CHI %
                      </button>
                    </div>
                    <button
                      id="apply-optimized-kit-btn"
                      type="button"
                      className="btn btn-sm btn-teal"
                      onClick={() => {
                        setKitQuantities({ ...optResult.optimized_kit });
                        onApplyKitToSimulator(optResult.optimized_kit);
                      }}
                    >
                      Apply Kit to Simulator
                    </button>
                    <button
                      id="export-optimized-csv-btn"
                      type="button"
                      className="btn btn-sm"
                      onClick={() =>
                        handleExportCsv(optResult.optimized_kit, `${mission.name}_opt_${maxMassKg}kg`)
                      }
                    >
                      Export CSV Manifest
                    </button>
                  </div>
                </div>
                <ParetoFrontierChart
                  points={optResult.pareto_frontier}
                  metricMode={paretoMetric}
                  emptyOutcome={optResult.empty_outcome}
                  fullyTreatedOutcome={optResult.fully_treated_outcome}
                />
              </section>

              <div className="split-charts-2">
                <section className="surface-panel">
                  <div className="panel-header">
                    <h3 className="panel-title">Optimized Packing Manifest ({optResult.packed_items.length} items)</h3>
                  </div>
                  <div className="scroll-table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Item</th>
                          <th className="num-col">Qty</th>
                          <th className="num-col">Mass (g)</th>
                          <th className="num-col">Mean Uses</th>
                          <th className="num-col">Depl %</th>
                        </tr>
                      </thead>
                      <tbody>
                        {optResult.packed_items.map((it) => (
                          <tr key={it.resource_id}>
                            <td>{it.canonical_name}</td>
                            <td className="num-col">{it.qty}</td>
                            <td className="num-col">{it.total_mass_g.toFixed(1)}</td>
                            <td className="num-col">{it.mean_uses.toFixed(3)}</td>
                            <td className="num-col">{(it.depletion_prob * 100).toFixed(2)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                <section className="surface-panel">
                  <div className="panel-header">
                    <h3 className="panel-title">Top Omitted / Budget-Limited High-Value Items</h3>
                  </div>
                  <div className="scroll-table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Item</th>
                          <th className="num-col">Packed / Target</th>
                          <th className="num-col">+Mass (g)</th>
                          <th className="num-col">Utility</th>
                        </tr>
                      </thead>
                      <tbody>
                        {optResult.top_omitted_high_value.map((om) => (
                          <tr key={om.resource_id}>
                            <td>{om.canonical_name}</td>
                            <td className="num-col">
                              {om.packed_qty} / {om.desired_qty}
                            </td>
                            <td className="num-col">{om.additional_mass_g.toFixed(0)}</td>
                            <td className="num-col">{om.marginal_utility.toFixed(3)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              </div>
            </>
          )}
        </div>
      )}

      {/* Sub-Tab 2: Kit Builder & Demand Sizer */}
      {subTab === 'builder' && (
        <div className="stack-col">
          <section className="surface-panel">
            <div className="panel-header">
              <h2 className="panel-title">Custom Kit Builder &amp; Demand-Quantile Sizer</h2>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <input
                  ref={csvUploadRef}
                  id="upload-kit-csv-input"
                  type="file"
                  accept=".csv,text/csv"
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    void handleUploadKitCsv(e.target.files?.[0]);
                    e.target.value = '';
                  }}
                />
                <button
                  id="upload-kit-csv-btn"
                  type="button"
                  className="btn btn-sm"
                  onClick={() => csvUploadRef.current?.click()}
                >
                  Upload Custom Kit CSV
                </button>
                <button
                  id="download-kit-template-btn"
                  type="button"
                  className="btn btn-sm"
                  onClick={handleDownloadTemplateCsv}
                >
                  Download Template CSV
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-teal"
                  onClick={() => onApplyKitToSimulator(kitQuantities)}
                >
                  Apply Builder Kit to Simulator
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => handleExportCsv(kitQuantities, `${mission.name}_custom_kit`)}
                >
                  Export Builder CSV
                </button>
              </div>
            </div>

            <div className="preset-chips">
              {Object.values(catalog.kit_presets).map((kp) => (
                <button
                  key={kp.kit_id}
                  type="button"
                  className={`chip-btn ${activeKitPreset === kp.kit_id ? 'active' : ''}`}
                  onClick={() => loadPresetKit(kp.kit_id)}
                  title={kp.description}
                >
                  {kp.name}
                </button>
              ))}
            </div>

            {csvImportResult && (
              <div
                id="kit-csv-import-banner"
                className="callout"
                style={{
                  marginBottom: 12,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 10,
                  flexWrap: 'wrap',
                  borderColor: 'rgba(13, 148, 136, 0.35)',
                  background: 'rgba(13, 148, 136, 0.06)',
                }}
              >
                <div style={{ fontSize: 12.5 }}>
                  <strong>CSV Manifest Imported:</strong> {csvImportResult.matched_count} matched items ·{' '}
                  {csvImportResult.kit_metrics.total_mass_kg.toFixed(2)} kg ·{' '}
                  {csvImportResult.kit_metrics.total_volume_l.toFixed(2)} L
                  {csvImportResult.unmatched_rows.length > 0 && (
                    <span className="badge badge-warn" style={{ marginLeft: 8 }}>
                      {csvImportResult.unmatched_rows.length} unmatched (
                      {csvImportResult.unmatched_rows
                        .slice(0, 3)
                        .map((r) => r.raw_name)
                        .join(', ')}
                      {csvImportResult.unmatched_rows.length > 3 ? ', …' : ''})
                    </span>
                  )}
                </div>
                <div style={{ display: 'flex', gap: 6 }}>
                  <button
                    type="button"
                    className="btn btn-sm btn-teal"
                    onClick={() => onApplyKitToSimulator(kitQuantities)}
                  >
                    Apply Uploaded Kit to Simulator
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setCsvImportResult(null)}
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            )}

            {liveMetrics && (
              <div className="summary-strip" style={{ marginBottom: 14 }}>
                <div className="summary-kv">
                  <span className="k">Kit Mass</span>
                  <span className="v">
                    {liveMetrics.total_mass_kg.toFixed(2)} kg ({liveMetrics.total_mass_lb.toFixed(2)} lb)
                  </span>
                </div>
                <div className="summary-kv">
                  <span className="k">Volume</span>
                  <span className="v">{liveMetrics.total_volume_l.toFixed(2)} L</span>
                </div>
                <div className="summary-kv">
                  <span className="k">Active Line Items</span>
                  <span className="v">{liveMetrics.item_count}</span>
                </div>
                <div className="summary-kv">
                  <span className="k">2023 Shelf-Life Alerts</span>
                  <span className="v">
                    <span className="badge badge-danger">{liveMetrics.shelf_life_audit.counts.expired_max} expired</span>{' '}
                    <span className="badge badge-warn">{liveMetrics.shelf_life_audit.counts.caution_min} caution</span>
                    {(liveMetrics.shelf_life_audit.mitigated_expiry_count ?? 0) > 0 && (
                      <>
                        {' '}
                        <span
                          className="badge badge-ok"
                          title="Items whose shelf-life expiration risk is mitigated by periodic cargo resupply"
                        >
                          {liveMetrics.shelf_life_audit.mitigated_expiry_count} mitigated by {effectiveResupplyDays}d resupply
                        </span>
                      </>
                    )}
                  </span>
                </div>
                <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
                  <select
                    aria-label="Demand service level"
                    className="select mono"
                    style={{ width: 115 }}
                    value={serviceLevel}
                    onChange={(e) => setServiceLevel(e.target.value as ServiceLevel)}
                  >
                    <option value="p90">P90 Demand</option>
                    <option value="p95">P95 Demand</option>
                    <option value="p99">P99 Demand</option>
                    <option value="max">Max Observed</option>
                  </select>
                  <button
                    id="run-demand-sizer-btn"
                    type="button"
                    className="btn btn-primary"
                    disabled={sizeLoading}
                    onClick={handleSizeKit}
                  >
                    {sizeLoading ? 'Sizing...' : 'Auto-Size by Demand'}
                  </button>
                </div>
              </div>
            )}

            <div style={{ display: 'flex', gap: 10, marginBottom: 10, alignItems: 'center' }}>
              <input
                type="search"
                className="input"
                style={{ maxWidth: 340 }}
                placeholder="Filter 199 resources by name or category..."
                value={builderSearch}
                onChange={(e) => setBuilderSearch(e.target.value)}
              />
              <label style={{ fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={builderOnlyPositive}
                  onChange={(e) => setBuilderOnlyPositive(e.target.checked)}
                />
                Show non-zero stocked items only ({Object.values(kitQuantities).filter((q) => q > 0).length})
              </label>
            </div>

            <div className="scroll-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Resource (IMM-100 / IMPACT-119)</th>
                    <th>Category</th>
                    <th className="num-col">Qty</th>
                    <th className="num-col">Unit Mass (g)</th>
                    <th className="num-col">Unit Vol (cm&sup3;)</th>
                    <th className="num-col">Line Mass (g)</th>
                    <th>2023 Formulary Expiry</th>
                  </tr>
                </thead>
                <tbody>
                  {resourceList.map((r) => {
                    const qty = kitQuantities[r.resource_id] ?? 0;
                    const um = massVolOverrides[r.resource_id]?.unit_mass_g ?? r.unit_mass_g;
                    const uv = massVolOverrides[r.resource_id]?.unit_volume_cm3 ?? r.unit_volume_cm3;
                    const f23 = r.formulary_2023;
                    return (
                      <tr key={r.resource_id}>
                        <td>{r.canonical_name}</td>
                        <td>
                          <span className="badge badge-neutral">{r.category}</span>
                        </td>
                        <td className="num-col">
                          <input
                            type="number"
                            min={0}
                            step={1}
                            className="input mono"
                            style={{ width: 68, textAlign: 'right', padding: '3px 6px' }}
                            value={qty}
                            onChange={(e) => {
                              const v = Math.max(0, Number(e.target.value) || 0);
                              setKitQuantities((prev) => ({ ...prev, [r.resource_id]: v }));
                            }}
                          />
                        </td>
                        <td className="num-col">
                          <input
                            type="number"
                            min={0.1}
                            step="0.5"
                            className="input mono"
                            style={{ width: 68, textAlign: 'right', padding: '3px 6px' }}
                            value={um}
                            onChange={(e) => {
                              const val = Math.max(0.1, Number(e.target.value) || 0.1);
                              setMassVolOverrides((prev) => ({
                                ...prev,
                                [r.resource_id]: { ...prev[r.resource_id], unit_mass_g: val },
                              }));
                            }}
                          />
                        </td>
                        <td className="num-col">
                          <input
                            type="number"
                            min={0.1}
                            step="0.5"
                            className="input mono"
                            style={{ width: 68, textAlign: 'right', padding: '3px 6px' }}
                            value={uv}
                            onChange={(e) => {
                              const val = Math.max(0.1, Number(e.target.value) || 0.1);
                              setMassVolOverrides((prev) => ({
                                ...prev,
                                [r.resource_id]: { ...prev[r.resource_id], unit_volume_cm3: val },
                              }));
                            }}
                          />
                        </td>
                        <td className="num-col">{(qty * um).toFixed(1)}</td>
                        <td style={{ fontSize: 11.5 }}>
                          {f23?.in_2023_iss
                            ? f23.shelf_life_max_months
                              ? `${f23.shelf_life_min_months}–${f23.shelf_life_max_months} mo`
                              : 'N/A in registries'
                            : 'Non-drug / legacy'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {sizeResult && (
            <section className="surface-panel">
              <div className="panel-header">
                <div>
                  <h3 className="panel-title">
                    Demand-Sized Result ({sizeResult.service_level.toUpperCase()}): {sizeResult.kit_metrics.total_mass_kg.toFixed(2)} kg ·{' '}
                    {sizeResult.dataset_mode === 'impact119' ? 'Verified P(RTDC)' : 'Verified P(EVAC)'} ={' '}
                    {(((sizeResult.dataset_mode === 'impact119' ? sizeResult.verified_outcome.prtdc : sizeResult.verified_outcome.pevac) ?? sizeResult.verified_outcome.pevac) * 100).toFixed(3)}%
                  </h3>
                  {sizeResult.resource_mapping_note && (
                    <p style={{ fontSize: 11.5, color: 'var(--ink-muted)', marginTop: 2 }}>
                      {sizeResult.resource_mapping_note}
                    </p>
                  )}
                </div>
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={() => {
                    setKitQuantities({ ...sizeResult.sized_kit });
                    onApplyKitToSimulator(sizeResult.sized_kit);
                  }}
                >
                  Load Sized Kit &amp; Simulate
                </button>
              </div>
              <div className="scroll-table-wrap" style={{ maxHeight: 280 }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Resource</th>
                      <th className="num-col">Sized Qty</th>
                      <th className="num-col">Current Builder Qty</th>
                      <th className="num-col">Δ Qty</th>
                      <th className="num-col">Mean Demand</th>
                      <th className="num-col">P95</th>
                      <th className="num-col">P99</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sizeResult.items.slice(0, 35).map((it) => (
                      <tr key={it.resource_id}>
                        <td>{it.canonical_name}</td>
                        <td className="num-col">{it.recommended_qty}</td>
                        <td className="num-col">{it.baseline_qty}</td>
                        <td className="num-col">
                          <span className={`badge ${it.delta_vs_baseline > 0 ? 'badge-warn' : 'badge-ok'}`}>
                            {it.delta_vs_baseline >= 0 ? `+${it.delta_vs_baseline}` : it.delta_vs_baseline}
                          </span>
                        </td>
                        <td className="num-col">{it.mean_qty.toFixed(3)}</td>
                        <td className="num-col">{it.p95.toFixed(0)}</td>
                        <td className="num-col">{it.p99.toFixed(0)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}

      {/* Sub-Tab 3: 2023 ISS Formulary (Diaz et al. 2024) */}
      {subTab === 'formulary2023' && (
        <section className="surface-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">August 2023 ISS Formulary &amp; Shelf-Life Reference</h2>
              <p style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 2 }}>
                {catalog.formulary_2023.metadata.source_citation} ({catalog.formulary_2023.metadata.total_pack_entries} entries /{' '}
                {catalog.formulary_2023.metadata.unique_drug_products} unique medications)
              </p>
            </div>
          </div>

          <div className="preset-chips">
            {['ALL', 'Convenience Pack', 'Emergency Pack', 'Oral Pack', 'Topical & Injectable Pack', 'Vascular Contingency Pack'].map((pk) => (
              <button
                key={pk}
                type="button"
                className={`chip-btn ${fPack === pk ? 'active' : ''}`}
                onClick={() => setFPack(pk)}
              >
                {pk === 'ALL' ? 'All 5 ISS Packs' : pk}
              </button>
            ))}
          </div>

          <div style={{ marginBottom: 12, display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
            <input
              type="search"
              className="input"
              style={{ maxWidth: 340 }}
              placeholder="Search drug name or clinical class (e.g. Apixaban, Vascular)..."
              value={fSearch}
              onChange={(e) => setFSearch(e.target.value)}
            />
            <span style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
              Showing {formularyEntries.length} entries evaluated against{' '}
              <strong>{requiredMonths.toFixed(1)} mo</strong> (
              {effectiveResupplyDays
                ? `${effectiveResupplyDays}d resupply cycle + ${leadTimeMonths} mo lead time vs. ${unmitigatedMonths.toFixed(1)} mo unmitigated`
                : `Mission + ${leadTimeMonths} mo lead time`}
              ).
            </span>
          </div>

          <div className="scroll-table-wrap" style={{ maxHeight: 500 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Pack</th>
                  <th>Class</th>
                  <th>Medication (2023 ISS FOIA)</th>
                  <th className="num-col">Shelf Life (mo)</th>
                  <th>Audit vs. DRM</th>
                  <th>IMM-100 Mapping</th>
                  <th>Registry Notes</th>
                </tr>
              </thead>
              <tbody>
                {formularyEntries.map((e) => (
                  <tr key={e.entry_id}>
                    <td>
                      <span className={`badge ${e.pack.includes('Vascular') ? 'badge-danger' : 'badge-neutral'}`}>
                        {e.pack}
                      </span>
                    </td>
                    <td>{e.drug_class}</td>
                    <td>
                      <strong>{e.medication_name}</strong>
                    </td>
                    <td className="num-col">
                      {e.shelf_life_max_months !== null
                        ? `${e.shelf_life_min_months}–${e.shelf_life_max_months}`
                        : 'N/A'}
                    </td>
                    <td>
                      {e.expiryStatus === 'expired' && <span className="badge badge-danger">Expires &lt; Req</span>}
                      {e.expiryStatus === 'caution' && <span className="badge badge-warn">Min &lt; Req</span>}
                      {e.expiryStatus === 'ok' && <span className="badge badge-ok">Nominal</span>}
                      {e.expiryStatus === 'na' && <span className="badge badge-neutral">No Public Expiry</span>}
                      {e.expiryStatus === 'diluent' && <span className="badge badge-neutral">Diluent</span>}
                    </td>
                    <td style={{ fontSize: 11.5 }}>
                      {e.imm100_canonical_name ? (
                        <span className="badge badge-cobalt">{e.status_vs_imm2020}</span>
                      ) : (
                        <span style={{ color: 'var(--ink-muted)' }}>{e.status_vs_imm2020}</span>
                      )}
                    </td>
                    <td style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>{e.notes || e.registry_sources}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
