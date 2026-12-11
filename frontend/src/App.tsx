import { useEffect, useRef, useState } from 'react';
import { fetchCatalog, fetchValidation, runSimulationApi } from './api';
import { ComorbidityTab } from './components/ComorbidityTab';
import { KitOptimizerTab } from './components/KitOptimizerTab';
import { SimulatorTab } from './components/SimulatorTab';
import { ValidationTab } from './components/ValidationTab';
import type {
  CatalogResponse,
  DatasetMode,
  MissionPreset,
  MissionProfilePayload,
  SimulationResponse,
  ValidationResponse,
} from './types';

type MainTab = 'simulator' | 'comorbidity' | 'kit' | 'validation';

export function App() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [validation, setValidation] = useState<ValidationResponse | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<MainTab>('simulator');
  const [activePresetId, setActivePresetId] = useState<string | null>('commercial_leo_14d');
  const [nTrials, setNTrials] = useState<number>(1500);
  const [mission, setMission] = useState<MissionProfilePayload | null>(null);
  const [simResult, setSimResult] = useState<SimulationResponse | null>(null);
  const [simLoading, setSimLoading] = useState<boolean>(false);
  const [simError, setSimError] = useState<string | null>(null);
  const importInputRef = useRef<HTMLInputElement | null>(null);
  const initSimTriggered = useRef<boolean>(false);

  useEffect(() => {
    Promise.all([fetchCatalog(), fetchValidation()])
      .then(([catData, valData]) => {
        setCatalog(catData);
        setValidation(valData);
        const first = catData.mission_presets[0];
        if (first) {
          const initialMission: MissionProfilePayload = {
            name: first.name,
            duration_days: first.duration_days,
            crew: first.crew.map((c) => ({ ...c, comorbidities: [...c.comorbidities] })),
            orbit_regime: first.orbit_regime,
            treatment_mode: first.treatment_mode,
            dataset_mode: 'imm100',
            custom_kit: null,
            excluded_condition_ids: [],
            resupply_interval_days: first.resupply_interval_days ?? null,
            lunar_dust_mitigation: first.lunar_dust_mitigation ?? 'standard_airlock',
            eva_dcs_risk_multiplier: first.eva_dcs_risk_multiplier ?? 1.0,
          };
          setMission(initialMission);
          if (!initSimTriggered.current) {
            initSimTriggered.current = true;
            setSimLoading(true);
            runSimulationApi({ mission: initialMission, n_trials: 1500, compare_to_nasa_baseline: true })
              .then((res) => setSimResult(res))
              .catch((e) => setSimError(e instanceof Error ? e.message : String(e)))
              .finally(() => setSimLoading(false));
          }
        }
      })
      .catch((e) => setLoadError(e instanceof Error ? e.message : String(e)));
  }, []);

  const executeSimulation = async (m: MissionProfilePayload, trials: number) => {
    setSimLoading(true);
    setSimError(null);
    try {
      const res = await runSimulationApi({
        mission: m,
        n_trials: trials,
        compare_to_nasa_baseline: true,
      });
      setSimResult(res);
    } catch (e) {
      setSimError(e instanceof Error ? e.message : String(e));
    } finally {
      setSimLoading(false);
    }
  };

  const handleSelectPreset = (p: MissionPreset) => {
    if (!mission) return;
    setActivePresetId(p.preset_id);
    const next: MissionProfilePayload = {
      name: p.name,
      duration_days: p.duration_days,
      crew: p.crew.map((c) => ({ ...c, comorbidities: [...c.comorbidities] })),
      orbit_regime: p.orbit_regime,
      treatment_mode: p.treatment_mode,
      dataset_mode: mission.dataset_mode,
      custom_kit: null,
      excluded_condition_ids: [],
      resupply_interval_days: p.resupply_interval_days ?? null,
      lunar_dust_mitigation: p.lunar_dust_mitigation ?? 'standard_airlock',
      eva_dcs_risk_multiplier: p.eva_dcs_risk_multiplier ?? 1.0,
    };
    setMission(next);
    void executeSimulation(next, nTrials);
  };

  const handleToggleDatasetMode = (mode: DatasetMode) => {
    if (!mission || mission.dataset_mode === mode) return;
    const next: MissionProfilePayload = {
      ...mission,
      dataset_mode: mode,
    };
    setMission(next);
    void executeSimulation(next, nTrials);
  };

  const handleApplyKitToSimulator = (kit: Record<string, number>) => {
    if (!mission) return;
    const next: MissionProfilePayload = {
      ...mission,
      treatment_mode: 'custom_kit',
      custom_kit: kit,
    };
    setMission(next);
    setActiveTab('simulator');
    void executeSimulation(next, nTrials);
  };

  const exportMissionJson = () => {
    if (!mission) return;
    const blob = new Blob([JSON.stringify(mission, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${mission.name.toLowerCase().replace(/[^a-z0-9]+/g, '_')}_open_imm.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const importMissionJson = (file: File | undefined) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result)) as MissionProfilePayload;
        if (parsed && Array.isArray(parsed.crew) && parsed.duration_days) {
          setActivePresetId(null);
          setMission(parsed);
          void executeSimulation(parsed, nTrials);
        }
      } catch {
        setSimError('Invalid mission JSON configuration file.');
      }
    };
    reader.readAsText(file);
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="topbar-row">
            <div className="brand-block">
              <div className="brand-title-line">
                <h1>Open-IMM</h1>
                <span className="brand-version">v0.1 · Clean-Room NASA IMM &amp; IMPACT Engine</span>
              </div>
              <p className="brand-subtitle">
                Commercial Spaceflight Medical Risk, 18-Factor Comorbidity Checklist &amp; Constrained Kit Optimizer (LEO &amp; Moon Base)
              </p>
            </div>

            <div className="topbar-controls">
              {mission && (
                <div className="segmented-toggle" role="group" aria-label="Dataset mode">
                  <button
                    id="mode-imm100-btn"
                    type="button"
                    className={`segmented-btn ${mission.dataset_mode === 'imm100' ? 'active' : ''}`}
                    onClick={() => handleToggleDatasetMode('imm100')}
                  >
                    IMM-100 (v4.1)
                  </button>
                  <button
                    id="mode-impact119-btn"
                    type="button"
                    className={`segmented-btn ${mission.dataset_mode === 'impact119' ? 'active' : ''}`}
                    onClick={() => handleToggleDatasetMode('impact119')}
                  >
                    IMPACT-119 (2023/ICL)
                  </button>
                </div>
              )}

              <button id="export-mission-btn" type="button" className="btn btn-sm" onClick={exportMissionJson}>
                Export JSON
              </button>
              <button
                id="import-mission-btn"
                type="button"
                className="btn btn-sm"
                onClick={() => importInputRef.current?.click()}
              >
                Import JSON
              </button>
              <input
                ref={importInputRef}
                type="file"
                accept=".json,application/json"
                style={{ display: 'none' }}
                onChange={(e) => importMissionJson(e.target.files?.[0])}
              />
            </div>
          </div>

          <nav className="tab-nav" aria-label="Primary workspaces">
            <button
              id="nav-tab-simulator"
              type="button"
              className={`tab-btn ${activeTab === 'simulator' ? 'active' : ''}`}
              onClick={() => setActiveTab('simulator')}
            >
              1. Mission &amp; Crew Simulator
            </button>
            <button
              id="nav-tab-comorbidity"
              type="button"
              className={`tab-btn ${activeTab === 'comorbidity' ? 'active' : ''}`}
              onClick={() => setActiveTab('comorbidity')}
            >
              2. Comorbidity Checklist &amp; Waterfall
            </button>
            <button
              id="nav-tab-kit"
              type="button"
              className={`tab-btn ${activeTab === 'kit' ? 'active' : ''}`}
              onClick={() => setActiveTab('kit')}
            >
              3. Medical Kit &amp; 2023 Formulary
            </button>
            <button
              id="nav-tab-validation"
              type="button"
              className={`tab-btn ${activeTab === 'validation' ? 'active' : ''}`}
              onClick={() => setActiveTab('validation')}
            >
              4. V&amp;V vs. NASA Results
            </button>
          </nav>
        </div>
      </header>

      <main className="main-container">
        {loadError && (
          <div className="callout callout-warn" role="alert">
            <strong>Failed to load Open-IMM catalog:</strong> {loadError}
          </div>
        )}

        {!catalog || !mission ? (
          <section className="surface-panel">
            <p style={{ color: 'var(--ink-muted)' }}>Initializing NASA IMM-100, IMPACT-119, and 2023 Formulary datasets...</p>
          </section>
        ) : (
          <>
            {activeTab === 'simulator' && (
              <SimulatorTab
                catalog={catalog}
                mission={mission}
                activePresetId={activePresetId}
                nTrials={nTrials}
                simResult={simResult}
                validation={validation}
                loading={simLoading}
                error={simError}
                onSelectPreset={handleSelectPreset}
                onChangeMission={(next) => {
                  setActivePresetId(null);
                  setMission(next);
                }}
                onChangeTrials={setNTrials}
                onRunSim={() => void executeSimulation(mission, nTrials)}
                onOpenValidationTab={() => setActiveTab('validation')}
              />
            )}

            {activeTab === 'comorbidity' && (
              <ComorbidityTab catalog={catalog} mission={mission} />
            )}

            {activeTab === 'kit' && (
              <KitOptimizerTab
                catalog={catalog}
                mission={mission}
                onSwitchToImm100={() => handleToggleDatasetMode('imm100')}
                onApplyKitToSimulator={handleApplyKitToSimulator}
              />
            )}

            {activeTab === 'validation' && <ValidationTab validation={validation} />}
          </>
        )}
      </main>

      <footer className="footer-bar">
        <div className="footer-inner">
          <span>
            Open-IMM · Reconstructed from public NASA LSDA/iMED CliFFs (IMM v4.1 &amp; IMPACT 2023), NASA Service Requests, &amp; Diaz et al. (2024) <em>npj Microgravity</em> 10:76.
          </span>
          <span>Research &amp; Mission Architecture Scoping Tool — Not Certified for Clinical Flight-Surgeon Clearance.</span>
        </div>
      </footer>
    </div>
  );
}

export default App;
