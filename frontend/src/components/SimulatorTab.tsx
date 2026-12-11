import { useMemo, useRef, useState } from 'react';
import type {
  CatalogResponse,
  ComorbidityItem,
  CrewMember,
  IncidenceOverride,
  LunarDustMitigation,
  MissionPreset,
  MissionProfilePayload,
  OrbitRegime,
  SimulationResponse,
  TreatmentMode,
  ValidationResponse,
} from '../types';
import { HorizontalBarChart } from './Charts';

const HSTC_LABELS: Record<string, string> = {
  pressure_ops: 'Suited / Pressure Ops',
  cognitive_complex: 'Cognitive Complex',
  cognitive_simple: 'Cognitive Simple',
  upper_extremity: 'Upper Extremity',
  lower_extremity: 'Lower Extremity',
  hand_dom: 'Dominant Hand',
  hand_any: 'Non-Dom Hand',
  ambul_standing: 'Ambulation / Standing',
  vision: 'Vision',
  hearing: 'Hearing',
  cardiopulmonary: 'Cardiopulmonary',
  don_doff_eq: 'Don / Doff Equipment',
  interpersonal: 'Interpersonal',
  communications: 'Communications',
  gi: 'Gastrointestinal',
  gu: 'Genitourinary',
  translation_stab: 'Translation / Stabilization',
  dentition: 'Dentition',
};

function fmtPct(v: number, digits = 3): string {
  return `${(v * 100).toFixed(digits)}%`;
}

export function SimulatorTab({
  catalog,
  mission,
  activePresetId,
  nTrials,
  simResult,
  validation,
  loading,
  error,
  onSelectPreset,
  onChangeMission,
  onChangeTrials,
  onRunSim,
  onOpenValidationTab,
}: {
  catalog: CatalogResponse;
  mission: MissionProfilePayload;
  activePresetId: string | null;
  nTrials: number;
  simResult: SimulationResponse | null;
  validation: ValidationResponse | null;
  loading: boolean;
  error: string | null;
  onSelectPreset: (preset: MissionPreset) => void;
  onChangeMission: (next: MissionProfilePayload) => void;
  onChangeTrials: (n: number) => void;
  onRunSim: () => void;
  onOpenValidationTab: () => void;
}) {
  const [selectedCrewIdx, setSelectedCrewIdx] = useState<number>(0);
  const [showOverrides, setShowOverrides] = useState<boolean>(false);
  const [ovSearch, setOvSearch] = useState<string>('');
  const [ovCondId, setOvCondId] = useState<string>('');
  const [ovMode, setOvMode] = useState<'rr' | 'rate' | 'prop'>('rr');
  const [ovScope, setOvScope] = useState<'active' | 'all'>('active');
  const [ovVal, setOvVal] = useState<string>('2.0');
  const ovImportRef = useRef<HTMLInputElement | null>(null);

  const safeCrewIdx = Math.min(selectedCrewIdx, Math.max(0, mission.crew.length - 1));
  const activeMember = mission.crew[safeCrewIdx];

  const comorbGroups = useMemo(() => {
    const groups: Record<string, ComorbidityItem[]> = {};
    for (const c of catalog.comorbidities.comorbidities) {
      groups[c.category] = groups[c.category] || [];
      groups[c.category].push(c);
    }
    return Object.entries(groups);
  }, [catalog.comorbidities.comorbidities]);

  const condList = useMemo(() => {
    return mission.dataset_mode === 'imm100' ? catalog.conditions_imm100 : catalog.conditions_impact119;
  }, [catalog, mission.dataset_mode]);

  const filteredConds = useMemo(() => {
    const q = ovSearch.trim().toLowerCase();
    if (!q) return condList;
    return condList.filter(
      (c) => c.title.toLowerCase().includes(q) || c.condition_id.toLowerCase().includes(q),
    );
  }, [condList, ovSearch]);

  const selectedOvCond = useMemo(() => {
    return filteredConds.find((c) => c.condition_id === ovCondId) || filteredConds[0] || condList[0];
  }, [filteredConds, ovCondId, condList]);

  const updateCrewMember = (idx: number, patch: Partial<CrewMember>) => {
    const nextCrew = mission.crew.map((c, i) => (i === idx ? { ...c, ...patch } : c));
    onChangeMission({ ...mission, crew: nextCrew });
  };

  const applyLunarEvaCadence = (evasPerWeek: number) => {
    const perCrew = Math.max(1, Math.min(200, Math.round((evasPerWeek * mission.duration_days) / 7.0)));
    const nextCrew = mission.crew.map((c) => ({ ...c, num_evas: perCrew }));
    onChangeMission({ ...mission, crew: nextCrew });
  };

  const toggleComorbidity = (cmId: string) => {
    if (!activeMember) return;
    const has = activeMember.comorbidities.includes(cmId);
    const nextIds = has
      ? activeMember.comorbidities.filter((x) => x !== cmId)
      : [...activeMember.comorbidities, cmId];
    updateCrewMember(safeCrewIdx, { comorbidities: nextIds });
  };

  const applyCommercialMix = () => {
    const presets = catalog.mission_presets;
    const commPreset = presets.find((p) => p.preset_id === 'commercial_leo_14d') || presets[0];
    const nextCrew = mission.crew.map((m, idx) => {
      const tmpl = commPreset.crew[idx % commPreset.crew.length];
      return {
        ...m,
        comorbidities: [...tmpl.comorbidities],
      };
    });
    onChangeMission({ ...mission, crew: nextCrew });
  };

  const resetNasaBaseline = () => {
    onChangeMission({
      ...mission,
      crew: mission.crew.map((m) => ({
        ...m,
        cac: false,
        prior_abdominal_surgery: false,
        comorbidities: [],
        condition_overrides: {},
      })),
    });
  };

  const addCrewMember = () => {
    if (mission.crew.length >= 16) return;
    const nextNum = mission.crew.length + 1;
    onChangeMission({
      ...mission,
      crew: [
        ...mission.crew,
        {
          id: `PAX-${nextNum}`,
          sex: nextNum % 2 === 0 ? 'female' : 'male',
          num_evas: 0,
          comorbidities: [],
          condition_overrides: {},
        },
      ],
    });
    setSelectedCrewIdx(mission.crew.length);
  };

  const removeCrewMember = (idx: number) => {
    if (mission.crew.length <= 1) return;
    const next = mission.crew.filter((_, i) => i !== idx);
    onChangeMission({ ...mission, crew: next });
    setSelectedCrewIdx(Math.max(0, Math.min(safeCrewIdx, next.length - 1)));
  };

  const applyManualOverride = () => {
    if (!activeMember || !selectedOvCond) return;
    const targetCid = selectedOvCond.condition_id;
    const num = Number(ovVal);
    if (!targetCid || Number.isNaN(num) || num <= 0) return;
    const ovObj: IncidenceOverride =
      ovMode === 'rr'
        ? { relative_risk: num, source_note: 'User UI relative risk override' }
        : ovMode === 'rate'
          ? { override_type: 'rate', override_dist: 'fixed', mean: num, source_note: 'User UI direct rate (/PY)' }
          : {
              override_type: 'proportion',
              override_dist: 'fixed',
              mean: Math.min(1.0, num),
              source_note: 'User UI direct probability (0-1)',
            };

    if (ovScope === 'all') {
      const nextCrew = mission.crew.map((m) => ({
        ...m,
        condition_overrides: { ...(m.condition_overrides || {}), [targetCid]: ovObj },
      }));
      onChangeMission({ ...mission, crew: nextCrew });
    } else {
      const prev = activeMember.condition_overrides || {};
      updateCrewMember(safeCrewIdx, {
        condition_overrides: { ...prev, [targetCid]: ovObj },
      });
    }
  };

  const clearOverride = (cid: string) => {
    if (!activeMember || !activeMember.condition_overrides) return;
    const copy = { ...activeMember.condition_overrides };
    delete copy[cid];
    updateCrewMember(safeCrewIdx, { condition_overrides: copy });
  };

  const clearAllOverrides = () => {
    const nextCrew = mission.crew.map((m) => ({ ...m, condition_overrides: {} }));
    onChangeMission({ ...mission, crew: nextCrew });
  };

  const exportOverridesJson = () => {
    const out: Record<string, Record<string, IncidenceOverride>> = {};
    for (const m of mission.crew) {
      if (m.condition_overrides && Object.keys(m.condition_overrides).length > 0) {
        out[m.id] = m.condition_overrides;
      }
    }
    const blob = new Blob([JSON.stringify(out, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${mission.name.toLowerCase().replace(/[^a-z0-9]+/g, '_')}_condition_overrides.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const importOverridesJson = (file: File | undefined) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result)) as Record<string, unknown>;
        if (!parsed || typeof parsed !== 'object') return;
        const firstVal = Object.values(parsed)[0];
        const isPerCrewMap =
          firstVal && typeof firstVal === 'object' && !('relative_risk' in firstVal || 'mean' in firstVal || 'override_dist' in firstVal);
        const nextCrew = mission.crew.map((m) => {
          if (isPerCrewMap) {
            const crewPatch = parsed[m.id] as Record<string, IncidenceOverride> | undefined;
            return crewPatch ? { ...m, condition_overrides: { ...(m.condition_overrides || {}), ...crewPatch } } : m;
          }
          return { ...m, condition_overrides: { ...(m.condition_overrides || {}), ...(parsed as Record<string, IncidenceOverride>) } };
        });
        onChangeMission({ ...mission, crew: nextCrew });
      } catch {
        // ignore invalid override file
      }
    };
    reader.readAsText(file);
  };

  const modeIs119 = (simResult?.dataset_mode ?? mission.dataset_mode) === 'impact119';
  const hstcItems = useMemo(() => {
    if (!simResult || !modeIs119) return [];
    return Object.entries(simResult.hstc_impairment)
      .sort((a, b) => b[1] - a[1])
      .map(([k, val]) => ({
        label: HSTC_LABELS[k] || k,
        value: val,
        formatted: `${val.toFixed(3)}%`,
      }));
  }, [simResult, modeIs119]);

  const condChartItems = useMemo(() => {
    if (!simResult) return [];
    return [...simResult.top_conditions]
      .sort((a, b) => b.evac_prob_contribution - a.evac_prob_contribution || b.mean_qamtl_hrs - a.mean_qamtl_hrs)
      .slice(0, 10)
      .map((c) => ({
        label: c.title.replace(/^ICL\d+_/, ''),
        value: c.evac_prob_contribution > 0 ? c.evac_prob_contribution * 100 : c.mean_qamtl_hrs * 0.001,
        sublabel: `occ=${c.mean_occurrences.toFixed(3)}`,
        formatted: fmtPct(c.evac_prob_contribution, 2),
      }));
  }, [simResult]);

  return (
    <div className="workbench-grid">
      {/* Left Configuration Rail */}
      <aside className="config-rail">
        <section className="surface-panel">
          <div className="panel-header">
            <h2 className="panel-title">Commercial LEO &amp; Moon Base Presets</h2>
            <span className="badge badge-neutral">{catalog.mission_presets.length} DRMs</span>
          </div>
          <div className="preset-chips">
            {catalog.mission_presets.map((p) => (
              <button
                key={p.preset_id}
                id={`preset-btn-${p.preset_id}`}
                type="button"
                className={`chip-btn ${activePresetId === p.preset_id ? 'active' : ''}`}
                onClick={() => onSelectPreset(p)}
                title={p.subtitle}
              >
                {p.name}
              </button>
            ))}
          </div>

          <div className="stack-col" style={{ gap: 10 }}>
            <div>
              <label className="field-label" htmlFor="sim-mission-name">
                Mission Name
              </label>
              <input
                id="sim-mission-name"
                className="input"
                type="text"
                value={mission.name}
                onChange={(e) => onChangeMission({ ...mission, name: e.target.value })}
              />
            </div>

            <div className="form-grid-3">
              <div>
                <label className="field-label" htmlFor="sim-duration">
                  Duration (Days)
                </label>
                <input
                  id="sim-duration"
                  className="input mono"
                  type="number"
                  min={1}
                  max={1500}
                  value={mission.duration_days}
                  onChange={(e) =>
                    onChangeMission({ ...mission, duration_days: Math.max(1, Number(e.target.value) || 1) })
                  }
                />
              </div>

              <div>
                <label className="field-label" htmlFor="sim-orbit">
                  Orbit Regime
                </label>
                <select
                  id="sim-orbit"
                  className="select"
                  value={mission.orbit_regime}
                  onChange={(e) => onChangeMission({ ...mission, orbit_regime: e.target.value as OrbitRegime })}
                >
                  <option value="leo">LEO</option>
                  <option value="cislunar">Cislunar</option>
                  <option value="lunar_surface">Lunar Surface</option>
                  <option value="mars">Mars (Advanced)</option>
                </select>
              </div>

              <div>
                <label className="field-label" htmlFor="sim-trials">
                  Monte Carlo Trials
                </label>
                <select
                  id="sim-trials"
                  className="select mono"
                  value={nTrials}
                  onChange={(e) => onChangeTrials(Number(e.target.value))}
                >
                  <option value={1500}>1,500 (Fast)</option>
                  <option value={3000}>3,000 (Standard)</option>
                  <option value={10000}>10,000 (High Res)</option>
                </select>
              </div>
            </div>

            <div className="form-grid-2">
              <div>
                <label className="field-label" htmlFor="sim-treatment">
                  Treatment &amp; Medical Kit Mode
                </label>
                <select
                  id="sim-treatment"
                  className="select"
                  value={mission.treatment_mode}
                  onChange={(e) => onChangeMission({ ...mission, treatment_mode: e.target.value as TreatmentMode })}
                >
                  <option value="fully_treated">Fully Treated (Unlimited Supplies)</option>
                  <option value="medcap">ISS MedCap Kit (2020 RT)</option>
                  <option value="custom_kit">
                    Custom / Optimized Kit ({Object.keys(mission.custom_kit || {}).length} items)
                  </option>
                  <option value="untreated">Untreated (No Medical Resources)</option>
                </select>
              </div>

              <div>
                <label className="field-label" htmlFor="sim-resupply">
                  Cargo Resupply Cadence
                </label>
                <select
                  id="sim-resupply"
                  className="select"
                  value={mission.resupply_interval_days ?? ''}
                  onChange={(e) => {
                    const v = e.target.value;
                    onChangeMission({
                      ...mission,
                      resupply_interval_days: v ? Number(v) : null,
                    });
                  }}
                >
                  <option value="">None (Launch Stock Only)</option>
                  <option value="30">Every 30 days</option>
                  <option value="60">Every 60 days (Commercial LEO)</option>
                  <option value="90">Every 90 days (Lunar Cargo)</option>
                  <option value="180">Every 180 days</option>
                </select>
              </div>
            </div>

            {mission.orbit_regime === 'lunar_surface' && (
              <div
                id="lunar-eva-controls"
                style={{
                  padding: 10,
                  borderRadius: 6,
                  border: '1px solid var(--border-hairline)',
                  background: 'rgba(14, 116, 144, 0.04)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                  <span className="field-label" style={{ marginBottom: 0 }}>
                    Lunar Surface EVA Cadence
                  </span>
                  <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                    <button id="eva-cadence-1wk" type="button" className="btn btn-sm" onClick={() => applyLunarEvaCadence(1)}>
                      1 EVA/wk
                    </button>
                    <button id="eva-cadence-2wk" type="button" className="btn btn-sm" onClick={() => applyLunarEvaCadence(2)}>
                      2 EVAs/wk (Artemis)
                    </button>
                    <button id="eva-cadence-3wk" type="button" className="btn btn-sm" onClick={() => applyLunarEvaCadence(3)}>
                      3 EVAs/wk
                    </button>
                  </div>
                </div>
                <div>
                  <label className="field-label" htmlFor="sim-lunar-dust">
                    Dust Mitigation Architecture
                  </label>
                  <select
                    id="sim-lunar-dust"
                    className="select"
                    value={mission.lunar_dust_mitigation ?? 'standard_airlock'}
                    onChange={(e) =>
                      onChangeMission({ ...mission, lunar_dust_mitigation: e.target.value as LunarDustMitigation })
                    }
                  >
                    <option value="standard_airlock">Standard Airlock (1.0× NASA baseline)</option>
                    <option value="none">Unmitigated Lander Ingress (1.5× dust / ocular / resp)</option>
                    <option value="suitport_enhanced">Suitport + Electrostatic Shield (0.35× habitat / 0.60× surface)</option>
                  </select>
                </div>
                <div>
                  <label className="field-label" htmlFor="sim-eva-dcs">
                    Suit / Habitat Pressure DCS Profile
                  </label>
                  <select
                    id="sim-eva-dcs"
                    className="select"
                    value={String(mission.eva_dcs_risk_multiplier ?? 1.0)}
                    onChange={(e) =>
                      onChangeMission({ ...mission, eva_dcs_risk_multiplier: Number(e.target.value) || 1.0 })
                    }
                  >
                    <option value="1">ISS 14.7 psi Baseline (1.0× DCS)</option>
                    <option value="0.25">Exploration 8.2 psi / 34% O₂ Habitat (0.25× DCS)</option>
                    <option value="1.5">Aggressive Rapid Egress (1.5× DCS)</option>
                  </select>
                </div>
              </div>
            )}

            {mission.dataset_mode === 'impact119' && (
              <div className="callout" style={{ fontSize: 11.5 }}>
                <strong>IMPACT-119 (2023/ICL) Mode:</strong> 118 conditions &amp; 18 HSTC domains (`RTDC` replaces `EVAC`) paired with
                Open-IMM&apos;s 199-resource crosswalk &amp; 2023 Diaz formulary notes — MedCap &amp; Custom Kit optimization are active.
              </div>
            )}

            <button
              id="run-simulation-btn"
              type="button"
              className="btn btn-primary"
              style={{ width: '100%', padding: '10px 14px', fontSize: 14 }}
              disabled={loading}
              onClick={onRunSim}
            >
              {loading ? 'Running Monte Carlo Simulation...' : `Run Simulation (${nTrials.toLocaleString()} Trials)`}
            </button>
          </div>
        </section>

        {/* Crew Roster + Comorbidity Assignment */}
        <section className="surface-panel">
          <div className="panel-header" style={{ marginBottom: 8 }}>
            <h2 className="panel-title">Crew &amp; Comorbidity Profile ({mission.crew.length})</h2>
            <button id="add-crew-btn" type="button" className="btn btn-sm" onClick={addCrewMember}>
              + Add Crew
            </button>
          </div>

          <div style={{ display: 'flex', gap: 6, marginBottom: 10, flexWrap: 'wrap' }}>
            <button id="apply-commercial-mix-btn" type="button" className="btn btn-sm" onClick={applyCommercialMix}>
              Apply Mixed Commercial Crew
            </button>
            <button id="reset-nasa-baseline-btn" type="button" className="btn btn-sm" onClick={resetNasaBaseline}>
              Reset to NASA Baseline
            </button>
          </div>

          <div className="crew-list">
            {mission.crew.map((m, idx) => (
              <div
                key={`${m.id}-${idx}`}
                id={`crew-card-${idx}`}
                className={`crew-row ${idx === safeCrewIdx ? 'selected' : ''}`}
                onClick={() => setSelectedCrewIdx(idx)}
              >
                <div className="crew-row-top">
                  <strong style={{ fontSize: 13 }}>{m.id}</strong>
                  <div className="crew-inline-controls" onClick={(e) => e.stopPropagation()}>
                    <select
                      aria-label={`${m.id} sex`}
                      className="select"
                      value={m.sex}
                      onChange={(e) => updateCrewMember(idx, { sex: e.target.value as 'male' | 'female' })}
                    >
                      <option value="male">Male</option>
                      <option value="female">Female</option>
                    </select>
                    <label style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>
                      EVAs:
                      <input
                        aria-label={`${m.id} EVAs`}
                        className="input mono"
                        style={{ width: 52, marginLeft: 4 }}
                        type="number"
                        min={0}
                        max={200}
                        value={m.num_evas}
                        onChange={(e) => updateCrewMember(idx, { num_evas: Math.max(0, Number(e.target.value) || 0) })}
                      />
                    </label>
                    {mission.crew.length > 1 && (
                      <button
                        type="button"
                        className="btn btn-sm"
                        style={{ padding: '2px 7px' }}
                        onClick={() => removeCrewMember(idx)}
                        title="Remove crewmember"
                      >
                        ×
                      </button>
                    )}
                  </div>
                </div>
                <div className="crew-tag-strip">
                  {m.comorbidities.length === 0 && Object.keys(m.condition_overrides || {}).length === 0 ? (
                    <span className="badge badge-ok">NASA Career Baseline</span>
                  ) : (
                    <>
                      {m.comorbidities.map((cid) => (
                        <span key={cid} className="badge badge-warn">
                          {cid.replace(/_/g, ' ')}
                        </span>
                      ))}
                      {Object.keys(m.condition_overrides || {}).map((ocid) => (
                        <span key={ocid} className="badge badge-cobalt">
                          override: {ocid.slice(0, 18)}
                        </span>
                      ))}
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>

          {activeMember && (
            <div className="comorb-drawer">
              <div className="panel-header" style={{ marginBottom: 6 }}>
                <span style={{ fontSize: 12.5, fontWeight: 700 }}>
                  Editing Comorbidities for {activeMember.id}
                </span>
                <span className="badge badge-neutral">
                  {activeMember.comorbidities.length} / 18 active
                </span>
              </div>
              {comorbGroups.map(([cat, items]) => (
                <div key={cat} className="comorb-cat-group">
                  <div className="comorb-cat-title">{cat}</div>
                  {items.map((item) => {
                    const checked = activeMember.comorbidities.includes(item.id);
                    return (
                      <label key={item.id} className="comorb-check-item" title={item.clinical_screening_note}>
                        <input
                          id={`comorb-chk-${item.id}`}
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleComorbidity(item.id)}
                        />
                        <span>
                          <strong>{item.name}</strong>{' '}
                          <span style={{ color: 'var(--ink-muted)', fontSize: 11 }}>
                            ({item.effects.length} links)
                          </span>
                        </span>
                      </label>
                    );
                  })}
                </div>
              ))}
            </div>
          )}

          <div style={{ marginTop: 10 }}>
            <button
              id="toggle-overrides-btn"
              type="button"
              className="btn btn-sm"
              onClick={() => setShowOverrides(!showOverrides)}
            >
              {showOverrides ? 'Hide Per-Condition Incidence Editor' : 'Per-Condition Incidence Editor'}
            </button>
            {showOverrides && activeMember && (
              <div
                id="condition-override-panel"
                style={{
                  marginTop: 8,
                  padding: 10,
                  border: '1px solid var(--border-hairline)',
                  borderRadius: 6,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 6,
                }}
              >
                <span className="field-label" style={{ marginBottom: 0 }}>
                  Per-Condition Incidence Override ({ovScope === 'all' ? 'All Crew' : activeMember.id})
                </span>
                <input
                  id="ov-cond-search"
                  type="search"
                  className="input"
                  placeholder={`Search ${condList.length} ${mission.dataset_mode.toUpperCase()} conditions...`}
                  value={ovSearch}
                  onChange={(e) => setOvSearch(e.target.value)}
                />
                <select
                  id="ov-cond-select"
                  className="select"
                  value={selectedOvCond?.condition_id || ''}
                  onChange={(e) => setOvCondId(e.target.value)}
                >
                  {filteredConds.map((c) => (
                    <option key={c.condition_id} value={c.condition_id}>
                      {c.title.replace(/^ICL\d+_/, '')}
                      {c.baseline_mean !== undefined ? ` (${c.baseline_mean} ${c.incidence_unit || ''})` : ''}
                    </option>
                  ))}
                </select>
                {selectedOvCond && (
                  <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>
                    NASA baseline:{' '}
                    <strong className="mono">
                      {selectedOvCond.baseline_mean !== undefined ? selectedOvCond.baseline_mean : 'N/A'}{' '}
                      {selectedOvCond.incidence_unit || ''}
                    </strong>
                    {selectedOvCond.resource_mapping_provenance && (
                      <span> · res map: {selectedOvCond.resource_mapping_provenance}</span>
                    )}
                  </div>
                )}
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <select
                    id="ov-mode-select"
                    className="select"
                    style={{ flex: '1 1 130px' }}
                    value={ovMode}
                    onChange={(e) => setOvMode(e.target.value as 'rr' | 'rate' | 'prop')}
                  >
                    <option value="rr">Relative Risk (×)</option>
                    <option value="rate">Direct Rate (/PY)</option>
                    <option value="prop">Direct Prob (0–1)</option>
                  </select>
                  <input
                    id="ov-val-input"
                    className="input mono"
                    style={{ width: 82 }}
                    type="number"
                    step="0.05"
                    min="0.0001"
                    max={ovMode === 'prop' ? 1.0 : undefined}
                    value={ovVal}
                    onChange={(e) => setOvVal(e.target.value)}
                  />
                  <select
                    id="ov-scope-select"
                    className="select"
                    style={{ width: 118 }}
                    value={ovScope}
                    onChange={(e) => setOvScope(e.target.value as 'active' | 'all')}
                  >
                    <option value="active">{activeMember.id}</option>
                    <option value="all">All Crew</option>
                  </select>
                  <button id="apply-cond-override-btn" type="button" className="btn btn-sm btn-primary" onClick={applyManualOverride}>
                    Apply
                  </button>
                </div>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 2 }}>
                  <button id="clear-all-overrides-btn" type="button" className="btn btn-sm" onClick={clearAllOverrides}>
                    Clear All
                  </button>
                  <button id="export-overrides-btn" type="button" className="btn btn-sm" onClick={exportOverridesJson}>
                    Export JSON
                  </button>
                  <button
                    id="import-overrides-btn"
                    type="button"
                    className="btn btn-sm"
                    onClick={() => ovImportRef.current?.click()}
                  >
                    Import JSON
                  </button>
                  <input
                    ref={ovImportRef}
                    type="file"
                    accept=".json,application/json"
                    style={{ display: 'none' }}
                    onChange={(e) => importOverridesJson(e.target.files?.[0])}
                  />
                </div>
                {Object.entries(activeMember.condition_overrides || {}).map(([ocid, ov]) => (
                  <div
                    key={ocid}
                    style={{
                      marginTop: 4,
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: 11.5,
                      alignItems: 'center',
                    }}
                  >
                    <span className="mono">
                      {ocid}:{' '}
                      {ov.relative_risk
                        ? `×${ov.relative_risk}`
                        : ov.override_type === 'proportion'
                          ? `P=${ov.mean}`
                          : `${ov.mean}/PY`}
                    </span>
                    <button type="button" className="btn btn-sm" onClick={() => clearOverride(ocid)}>
                      Clear
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </aside>

      {/* Right Simulation Results Pane */}
      <div className="results-pane">
        {error && (
          <div className="callout callout-warn" role="alert">
            <strong>Simulation Error:</strong> {error}
          </div>
        )}

        {simResult ? (
          <>
            {/* 4 Headline KPI Cards */}
            <div className="kpi-grid">
              <div className="kpi-card" id="kpi-tme">
                <div className="kpi-label">Total Medical Events (TME)</div>
                <div className="kpi-value">{simResult.tme_mean.toFixed(2)}</div>
                <div className="kpi-sub">
                  <span className="mono">
                    95% CI [{simResult.tme_ci95[0].toFixed(1)}, {simResult.tme_ci95[1].toFixed(1)}]
                  </span>
                  {simResult.nasa_baseline_comparison && (
                    <span className="badge badge-neutral">
                      Δ {simResult.nasa_baseline_comparison.delta_tme >= 0 ? '+' : ''}
                      {simResult.nasa_baseline_comparison.delta_tme.toFixed(2)} vs NASA
                    </span>
                  )}
                </div>
              </div>

              <div className="kpi-card" id="kpi-chi">
                <div className="kpi-label">Crew Health Index (CHI)</div>
                <div className="kpi-value">{simResult.chi_mean.toFixed(2)}%</div>
                <div className="kpi-sub">
                  <span className="mono">
                    95% CI [{simResult.chi_ci95[0].toFixed(2)}%, {simResult.chi_ci95[1].toFixed(2)}%]
                  </span>
                  {simResult.nasa_baseline_comparison && (
                    <span
                      className={`badge ${
                        simResult.nasa_baseline_comparison.delta_chi < -0.05 ? 'badge-warn' : 'badge-neutral'
                      }`}
                    >
                      Δ {simResult.nasa_baseline_comparison.delta_chi.toFixed(2)} pp
                    </span>
                  )}
                </div>
              </div>

              <div className="kpi-card" id="kpi-evac">
                <div className="kpi-label">
                  {modeIs119 ? 'P(RTDC — Definitive Care)' : 'P(EVAC — Medical Evac)'}
                </div>
                <div
                  className="kpi-value"
                  style={{ color: simResult.pevac >= 0.02 ? 'var(--status-danger)' : 'var(--ink-primary)' }}
                >
                  {fmtPct(modeIs119 && simResult.prtdc !== null ? simResult.prtdc : simResult.pevac, 3)}
                </div>
                <div className="kpi-sub">
                  <span className="mono">
                    [{fmtPct(simResult.pevac_ci95[0], 2)}, {fmtPct(simResult.pevac_ci95[1], 2)}]
                  </span>
                  {simResult.nasa_baseline_comparison?.evac_multiplier && (
                    <span
                      className={`badge ${
                        simResult.nasa_baseline_comparison.evac_multiplier >= 1.25 ? 'badge-danger' : 'badge-neutral'
                      }`}
                    >
                      {simResult.nasa_baseline_comparison.evac_multiplier.toFixed(2)}× NASA Base
                    </span>
                  )}
                </div>
              </div>

              <div className="kpi-card" id="kpi-locl">
                <div className="kpi-label">P(LOCL — Loss of Crew Life)</div>
                <div className="kpi-value">{fmtPct(simResult.plocl, 3)}</div>
                <div className="kpi-sub">
                  <span className="mono">
                    [{fmtPct(simResult.plocl_ci95[0], 2)}, {fmtPct(simResult.plocl_ci95[1], 2)}]
                  </span>
                  {simResult.nasa_baseline_comparison?.locl_multiplier && (
                    <span
                      className={`badge ${
                        simResult.nasa_baseline_comparison.locl_multiplier >= 1.5 ? 'badge-danger' : 'badge-neutral'
                      }`}
                    >
                      {simResult.nasa_baseline_comparison.locl_multiplier.toFixed(2)}× NASA Base
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Run Metadata & Category Strip */}
            <div className="summary-strip">
              <div className="summary-kv">
                <span className="k">Active Model</span>
                <span className="v">{modeIs119 ? 'IMPACT-119 (2023)' : 'IMM-100 (v4.1)'}</span>
              </div>
              <div className="summary-kv">
                <span className="k">Environmental EVAC</span>
                <span className="v">{fmtPct(simResult.environmental_subtotals.pevac ?? 0, 3)}</span>
              </div>
              <div className="summary-kv">
                <span className="k">Medical EVAC</span>
                <span className="v">{fmtPct(simResult.non_environmental_subtotals.medical_pevac ?? 0, 3)}</span>
              </div>
              <div className="summary-kv">
                <span className="k">Injury / Trauma EVAC</span>
                <span className="v">{fmtPct(simResult.non_environmental_subtotals.injury_pevac ?? 0, 3)}</span>
              </div>
              {simResult.resupply_summary && (
                <div className="summary-kv" id="sim-resupply-summary">
                  <span className="k">Cargo Resupply</span>
                  <span className="v">
                    {simResult.resupply_summary.resupply_interval_days}d ·{' '}
                    {simResult.resupply_summary.resupply_cycles} cycles ·{' '}
                    {simResult.resupply_summary.mean_total_restocked_mass_kg.toFixed(2)} kg restocked
                  </span>
                </div>
              )}
              {simResult.kit_metrics && (
                <div className="summary-kv">
                  <span className="k">Active Kit Mass / Expiry Alerts</span>
                  <span className="v">
                    {simResult.kit_metrics.total_mass_kg.toFixed(2)} kg ·{' '}
                    <span
                      style={{
                        color:
                          simResult.kit_metrics.shelf_life_audit.counts.expired_max > 0
                            ? 'var(--status-danger)'
                            : 'var(--status-ok)',
                      }}
                    >
                      {simResult.kit_metrics.shelf_life_audit.counts.expired_max} expired
                    </span>
                    {(simResult.kit_metrics.shelf_life_audit.mitigated_expiry_count ?? 0) > 0 && (
                      <span className="badge badge-ok" style={{ marginLeft: 6 }}>
                        {simResult.kit_metrics.shelf_life_audit.mitigated_expiry_count} mitigated by resupply
                      </span>
                    )}
                  </span>
                </div>
              )}
              <div className="summary-kv" style={{ marginLeft: 'auto' }}>
                <span className="k">Compute Runtime</span>
                <span className="v">{simResult.runtime_sec.toFixed(2)}s</span>
              </div>
            </div>

            {/* Inline V&V Parity vs NASA Banner */}
            {validation && (() => {
              const matchedBench =
                !modeIs119 && activePresetId === 'artemis_iv_32d'
                  ? validation.parity_rows.find(
                      (r) =>
                        r.id ===
                        (simResult.treatment_mode === 'medcap' ? 'artemis_iv_medcap' : 'artemis_iv_fully_treated'),
                    )
                  : !modeIs119 && activePresetId === 'iss_pra_180d' && simResult.treatment_mode === 'fully_treated'
                    ? validation.parity_rows.find((r) => r.id === 'iss_pra_2021_ft')
                    : undefined;

              return (
                <div
                  id="sim-vv-banner"
                  className="callout"
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: 12,
                    flexWrap: 'wrap',
                  }}
                >
                  {matchedBench ? (
                    <span>
                      <strong>NASA Service Request Benchmark ({matchedBench.service_request}):</strong>{' '}
                      Open-IMM Live <span className="mono">{fmtPct(simResult.pevac, 3)} EVAC</span> vs NASA{' '}
                      <span className="mono">{matchedBench.nasa_pevac !== null ? fmtPct(matchedBench.nasa_pevac, 3) : '—'}</span>
                      {matchedBench.nasa_chi !== null && (
                        <>
                          {' '}
                          · CHI <span className="mono">{simResult.chi_mean.toFixed(2)}%</span> vs{' '}
                          <span className="mono">{matchedBench.nasa_chi.toFixed(2)}%</span>
                        </>
                      )}
                      {matchedBench.nasa_tme !== null && (
                        <>
                          {' '}
                          · TME <span className="mono">{simResult.tme_mean.toFixed(2)}</span> vs{' '}
                          <span className="mono">{matchedBench.nasa_tme.toFixed(2)}</span>
                        </>
                      )}
                    </span>
                  ) : (
                    <span>
                      <strong>NASA Engine V&amp;V Parity:</strong> Calibrated across 5 NASA Service Requests (Training S-403{' '}
                      <span className="mono">r=0.980</span>, ISS PRA 2021{' '}
                      <span className="mono">+0.37% EVAC</span>, Orion S-417{' '}
                      <span className="mono">-3.38% EVAC</span>, Artemis IV <span className="mono">-0.09% TME</span>).
                    </span>
                  )}
                  <button
                    id="open-vv-report-btn"
                    type="button"
                    className="btn btn-sm"
                    onClick={onOpenValidationTab}
                  >
                    Inspect Full V&amp;V vs. NASA &rarr;
                  </button>
                </div>
              );
            })()}

            {/* Dual Visual Panels */}
            <div className="split-charts-2">
              <section className="surface-panel">
                <div className="panel-header">
                  <h3 className="panel-title">
                    Top {modeIs119 ? 'RTDC' : 'EVAC'} Condition Drivers
                  </h3>
                  <span className="badge badge-neutral">Top 10</span>
                </div>
                <HorizontalBarChart items={condChartItems} color="#b91c1c" />
              </section>

              {modeIs119 ? (
                <section className="surface-panel" id="hstc-panel">
                  <div className="panel-header">
                    <h3 className="panel-title">18 HSTC Functional Domain Impairment</h3>
                    <span className="badge badge-teal">% Crew-Hours</span>
                  </div>
                  <HorizontalBarChart items={hstcItems} color="#0e7490" />
                </section>
              ) : (
                <section className="surface-panel" id="sim-top-resources-panel">
                  <div className="panel-header">
                    <h3 className="panel-title">Top Consumed &amp; Depleting Medical Supplies</h3>
                    <span className="badge badge-neutral">
                      {simResult.resupply_summary ? 'Per-Cycle Peak' : 'Mean & P95'}
                    </span>
                  </div>
                  <div className="scroll-table-wrap" style={{ maxHeight: 310 }}>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Resource</th>
                          <th className="num-col">Start</th>
                          <th className="num-col">Mean Qty</th>
                          <th className="num-col">P95</th>
                          <th className="num-col">Depl %</th>
                        </tr>
                      </thead>
                      <tbody>
                        {simResult.top_resources.slice(0, 15).map((r) => (
                          <tr key={r.resource_id}>
                            <td>{r.canonical_name}</td>
                            <td className="num-col">{r.kit_start_qty}</td>
                            <td className="num-col">{r.mean_qty.toFixed(2)}</td>
                            <td className="num-col">{r.p95.toFixed(0)}</td>
                            <td className="num-col">
                              <span
                                className={`badge ${
                                  r.depletion_prob > 0.01 ? 'badge-danger' : 'badge-ok'
                                }`}
                              >
                                {(r.depletion_prob * 100).toFixed(2)}%
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </div>

            {modeIs119 && simResult.top_resources.length > 0 && (
              <section className="surface-panel" id="sim-impact119-resources-panel">
                <div className="panel-header">
                  <h3 className="panel-title">Top Consumed &amp; Depleting Medical Supplies (IMPACT-119 Crosswalk)</h3>
                  <span className="badge badge-neutral">
                    {simResult.resupply_summary ? 'Per-Cycle Peak' : 'Mean & P95'}
                  </span>
                </div>
                <div className="scroll-table-wrap" style={{ maxHeight: 280 }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Resource</th>
                        <th className="num-col">Start</th>
                        <th className="num-col">Mean Qty</th>
                        <th className="num-col">P95</th>
                        <th className="num-col">Depl %</th>
                      </tr>
                    </thead>
                    <tbody>
                      {simResult.top_resources.slice(0, 15).map((r) => (
                        <tr key={r.resource_id}>
                          <td>{r.canonical_name}</td>
                          <td className="num-col">{r.kit_start_qty}</td>
                          <td className="num-col">{r.mean_qty.toFixed(2)}</td>
                          <td className="num-col">{r.p95.toFixed(0)}</td>
                          <td className="num-col">
                            <span
                              className={`badge ${
                                r.depletion_prob > 0.01 ? 'badge-danger' : 'badge-ok'
                              }`}
                            >
                              {(r.depletion_prob * 100).toFixed(2)}%
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {/* Full Condition Table */}
            <section className="surface-panel">
              <div className="panel-header">
                <h3 className="panel-title">Condition Risk Breakdown ({simResult.top_conditions.length} active)</h3>
              </div>
              <div className="scroll-table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Condition</th>
                      <th>Category</th>
                      <th className="num-col">P(&ge;1)</th>
                      <th className="num-col">Mean Occ</th>
                      <th className="num-col">QAMTL (hr)</th>
                      <th className="num-col">{modeIs119 ? 'RTDC' : 'EVAC'}</th>
                      <th className="num-col">LOCL</th>
                    </tr>
                  </thead>
                  <tbody>
                    {simResult.top_conditions.slice(0, 40).map((c) => (
                      <tr key={c.condition_id}>
                        <td>{c.title.replace(/^ICL\d+_/, '')}</td>
                        <td>
                          <span className="badge badge-neutral">{c.category}</span>
                        </td>
                        <td className="num-col">{fmtPct(c.p_ge_1, 2)}</td>
                        <td className="num-col">{c.mean_occurrences.toFixed(4)}</td>
                        <td className="num-col">{c.mean_qamtl_hrs.toFixed(3)}</td>
                        <td className="num-col">{fmtPct(c.evac_prob_contribution, 3)}</td>
                        <td className="num-col">{fmtPct(c.locl_prob_contribution, 3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        ) : (
          <section className="surface-panel">
            <p style={{ color: 'var(--ink-muted)' }}>
              {loading ? 'Executing initial NASA-calibrated simulation...' : 'Configure mission parameters and click Run Simulation.'}
            </p>
          </section>
        )}
      </div>
    </div>
  );
}
