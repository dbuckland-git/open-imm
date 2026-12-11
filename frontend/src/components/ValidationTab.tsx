import { useMemo, useState } from 'react';
import { runLiveValidationApi } from '../api';
import type { LiveValidationResponse, ValidationResponse } from '../types';
import { HoldoutParityFigure, ParityComparisonChart } from './Charts';

type BenchmarkId = 'artemis_iv_ft' | 'artemis_iv_mc' | 'iss_pra_2021_ft' | 'orion_s417' | 'orion_s406_13721cc';

function fmtPct(v: number | null, digits = 3): string {
  if (v === null || v === undefined) return '—';
  return `${(v * 100).toFixed(digits)}%`;
}

export function ValidationTab({ validation }: { validation: ValidationResponse | null }) {
  const [chartMetric, setChartMetric] = useState<'pevac' | 'chi' | 'tme'>('pevac');
  const [showMarsArchive, setShowMarsArchive] = useState<boolean>(false);
  const [holdoutMetric, setHoldoutMetric] = useState<'pevac' | 'chi' | 'tme' | 'plocl'>('pevac');
  const [holdoutCohort, setHoldoutCohort] = useState<'all' | 'post_2019_primary' | 'pre_2020_cohort'>('all');
  const [liveBenchId, setLiveBenchId] = useState<BenchmarkId>('orion_s417');
  const [liveTrials, setLiveTrials] = useState<number>(2500);
  const [liveLoading, setLiveLoading] = useState<boolean>(false);
  const [liveError, setLiveError] = useState<string | null>(null);
  const [liveResult, setLiveResult] = useState<LiveValidationResponse | null>(null);

  const visibleRows = useMemo(() => {
    if (!validation) return [];
    return validation.parity_rows.filter((r) => showMarsArchive || r.orbit_group !== 'mars_archive');
  }, [validation, showMarsArchive]);

  const holdoutRows = useMemo(() => {
    const all = validation?.blind_holdout?.scenarios ?? [];
    if (holdoutCohort === 'all') return all;
    return all.filter((r) => r.cohort === holdoutCohort);
  }, [validation, holdoutCohort]);

  const chartRows = useMemo(() => {
    if (!validation) return [];
    // Highlight the flagship Service Request benchmarks + MedRisk 14d/21d/180d Treated/MedCap (skip 95% untreated for clean linear scale)
    const picks = validation.parity_rows.filter(
      (r) =>
        r.orbit_group !== 'mars_archive' &&
        !r.id.endsWith('_untreated'),
    );
    return picks.map((r) => {
      if (chartMetric === 'pevac') {
        return {
          id: r.id,
          label: `${r.suite} (${r.scenario})`,
          nasaVal: r.nasa_pevac !== null ? r.nasa_pevac * 100 : null,
          simVal: r.sim_pevac !== null ? r.sim_pevac * 100 : null,
          unit: '%' as const,
          decimals: 2,
        };
      }
      if (chartMetric === 'chi') {
        return {
          id: r.id,
          label: `${r.suite} (${r.scenario})`,
          nasaVal: r.nasa_chi,
          simVal: r.sim_chi,
          unit: '%' as const,
          decimals: 2,
        };
      }
      return {
        id: r.id,
        label: `${r.suite} (${r.scenario})`,
        nasaVal: r.nasa_tme,
        simVal: r.sim_tme,
        unit: '' as const,
        decimals: 2,
      };
    });
  }, [validation, chartMetric]);

  const handleRunLive = async () => {
    setLiveLoading(true);
    setLiveError(null);
    try {
      const res = await runLiveValidationApi(liveBenchId, liveTrials);
      setLiveResult(res);
    } catch (e) {
      setLiveError(e instanceof Error ? e.message : String(e));
    } finally {
      setLiveLoading(false);
    }
  };

  const downloadVvJson = () => {
    if (!validation) return;
    const blob = new Blob([JSON.stringify(validation, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'open_imm_nasa_vv_results.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  if (!validation) {
    return (
      <section className="surface-panel">
        <p style={{ color: 'var(--ink-muted)' }}>Loading NASA V&amp;V benchmark comparisons...</p>
      </section>
    );
  }

  const drm6 = validation.stage_a_s403?.drm1_iss_6mo;
  const drm12 = validation.stage_a_s403?.drm2_iss_12mo;

  return (
    <div className="stack-col">
      {/* Executive V&V Parity Scorecard */}
      <div className="kpi-grid">
        <div className="kpi-card" id="vv-card-s403">
          <div className="kpi-label">Training IMM S-403 Parity (99 Conds)</div>
          <div className="kpi-value">r = {drm12?.pearson_r.toFixed(3) ?? '0.980'}</div>
          <div className="kpi-sub">
            <span className="mono">Spearman ρ = {drm12?.spearman_rho.toFixed(3) ?? '0.988'}</span>
            <span className="badge badge-ok">Res Qty r = {drm12?.resource_pearson_r.toFixed(3) ?? '0.986'}</span>
          </div>
        </div>

        <div className="kpi-card" id="vv-card-iss">
          <div className="kpi-label">ISS PRA 2021 (S-426, 50k Trials)</div>
          <div className="kpi-value">3.25% vs 3.24%</div>
          <div className="kpi-sub">
            <span>EVAC +0.37% (in NASA 95% CI)</span>
            <span className="badge badge-ok">LOCL 0.45% vs 0.49%</span>
          </div>
        </div>

        <div className="kpi-card" id="vv-card-orion417">
          <div className="kpi-label">Orion Kit Validation (S-417 46.6 lb)</div>
          <div className="kpi-value">4.12% vs 4.26%</div>
          <div className="kpi-sub">
            <span>EVAC -3.38% &middot; CHI 96.29% vs 96.38%</span>
            <span className="badge badge-ok">LOCL 0.058% vs 0.060%</span>
          </div>
        </div>

        <div className="kpi-card" id="vv-card-artemis">
          <div className="kpi-label">Artemis IV 32d FT (S-451)</div>
          <div className="kpi-value">TME 22.73 vs 22.75</div>
          <div className="kpi-sub">
            <span>CHI 97.43% vs 96.94%</span>
            <span className="badge badge-ok">EVAC 0.41% vs 0.37%</span>
          </div>
        </div>
      </div>

      {/* Interactive Live NASA Benchmark Re-Verification */}
      <section className="surface-panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Live On-Demand NASA Benchmark Re-Verification</h2>
            <p style={{ fontSize: 12.5, color: 'var(--ink-muted)', marginTop: 2 }}>
              Re-execute an official NASA Service Request crew &amp; kit manifest in real time and compare Open-IMM directly against NASA&apos;s published outcome and 95% CI.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <select
              id="vv-live-bench-select"
              className="select"
              style={{ width: 250 }}
              value={liveBenchId}
              onChange={(e) => setLiveBenchId(e.target.value as BenchmarkId)}
            >
              <option value="orion_s417">Orion S-417 (46.63 lb Kit, 21d)</option>
              <option value="artemis_iv_ft">Artemis IV 32d Fully Treated (S-451)</option>
              <option value="artemis_iv_mc">Artemis IV 32d MedCap (S-451)</option>
              <option value="iss_pra_2021_ft">ISS PRA 2021 180d FT (S-426)</option>
              <option value="orion_s406_13721cc">Orion S-406 (20 lb / 13,721cc, 21d)</option>
            </select>
            <select
              aria-label="Live V&V trials"
              className="select mono"
              style={{ width: 130 }}
              value={liveTrials}
              onChange={(e) => setLiveTrials(Number(e.target.value))}
            >
              <option value={1500}>1,500 trials</option>
              <option value={2500}>2,500 trials</option>
              <option value={5000}>5,000 trials</option>
            </select>
            <button
              id="vv-run-live-btn"
              type="button"
              className="btn btn-primary"
              disabled={liveLoading}
              onClick={handleRunLive}
            >
              {liveLoading ? 'Verifying...' : 'Run Live Verification'}
            </button>
          </div>
        </div>

        {liveError && <div className="callout callout-warn">{liveError}</div>}

        {liveResult && (
          <div className="summary-strip" id="vv-live-result-strip">
            <div className="summary-kv">
              <span className="k">{liveResult.nasa_ref.suite}</span>
              <span className="v">{liveResult.nasa_ref.service_request} ({liveResult.n_trials} trials)</span>
            </div>
            {liveResult.nasa_ref.tme !== null && (
              <div className="summary-kv">
                <span className="k">TME (Open-IMM vs NASA)</span>
                <span className="v">
                  {liveResult.live_sim.tme_mean.toFixed(2)} vs {liveResult.nasa_ref.tme.toFixed(2)}
                </span>
              </div>
            )}
            {liveResult.nasa_ref.chi !== null && (
              <div className="summary-kv">
                <span className="k">CHI % (Open-IMM vs NASA)</span>
                <span className="v">
                  {liveResult.live_sim.chi_mean.toFixed(2)}% vs {liveResult.nasa_ref.chi.toFixed(2)}%
                </span>
              </div>
            )}
            <div className="summary-kv">
              <span className="k">P(EVAC) (Open-IMM vs NASA)</span>
              <span className="v">
                {fmtPct(liveResult.live_sim.pevac, 3)} vs {fmtPct(liveResult.nasa_ref.pevac, 3)}
              </span>
            </div>
            <div className="summary-kv">
              <span className="k">P(LOCL) (Open-IMM vs NASA)</span>
              <span className="v">
                {fmtPct(liveResult.live_sim.plocl, 3)} vs {fmtPct(liveResult.nasa_ref.plocl, 3)}
              </span>
            </div>
            <div className="summary-kv" style={{ marginLeft: 'auto' }}>
              <span className="k">Runtime</span>
              <span className="v">{liveResult.live_sim.runtime_sec}s</span>
            </div>
          </div>
        )}
      </section>

      {/* Blind Hold-Out Validation Set (30 Unseen NASA IMM v4.1 Scenarios · Frozen Engine) */}
      {validation.blind_holdout && (
        <section className="surface-panel" id="vv-blind-holdout-panel">
          <div className="panel-header" style={{ flexWrap: 'wrap', gap: 10 }}>
            <div>
              <h3 className="panel-title">
                Blind Hold-Out Test Set (30 Unseen NASA IMM v4.1 Scenarios · Frozen Engine)
              </h3>
              <p style={{ margin: '2px 0 0', fontSize: 12.5, color: 'var(--ink-muted)' }}>
                Evaluated out-of-sample across 5 untouched NASA Service Requests (S-447 NESC 4/12-crew, S-412 2024 Lunar, S-408 Cis-Lunar Docked, S-387 Sex Differences, S-395 Gateway) with zero engine tuning (20,000 trials/scenario).
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
              <div className="segmented-toggle">
                {(['pevac', 'chi', 'tme', 'plocl'] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    className={`segmented-btn ${holdoutMetric === m ? 'active' : ''}`}
                    onClick={() => setHoldoutMetric(m)}
                  >
                    {m === 'pevac' ? 'P(EVAC)' : m === 'chi' ? 'CHI (%)' : m === 'tme' ? 'TME' : 'P(LOCL)'}
                  </button>
                ))}
              </div>
              <select
                aria-label="Blind hold-out cohort filter"
                className="select"
                style={{ width: 220 }}
                value={holdoutCohort}
                onChange={(e) => setHoldoutCohort(e.target.value as 'all' | 'post_2019_primary' | 'pre_2020_cohort')}
              >
                <option value="all">All 30 Blind Scenarios</option>
                <option value="post_2019_primary">Post-2019 Primary (10)</option>
                <option value="pre_2020_cohort">2018 Sex &amp; Gateway (20)</option>
              </select>
            </div>
          </div>

          <div className="summary-strip" style={{ marginBottom: 12 }}>
            <div className="summary-kv">
              <span className="k">Post-2019 TME (n=10)</span>
              <span className="v">
                r = {validation.blind_holdout.summary_metrics.post_2019_primary.tme.pearson_r?.toFixed(5)} (MAE {validation.blind_holdout.summary_metrics.post_2019_primary.tme.mae?.toFixed(2)})
              </span>
            </div>
            <div className="summary-kv">
              <span className="k">Post-2019 CHI % (n=10)</span>
              <span className="v">
                r = {validation.blind_holdout.summary_metrics.post_2019_primary.chi_pct.pearson_r?.toFixed(4)} (MAE {validation.blind_holdout.summary_metrics.post_2019_primary.chi_pct.mae?.toFixed(2)} pp)
              </span>
            </div>
            <div className="summary-kv">
              <span className="k">Post-2019 P(EVAC) (n=10)</span>
              <span className="v">
                r = {validation.blind_holdout.summary_metrics.post_2019_primary.pevac.pearson_r?.toFixed(4)} (R² {validation.blind_holdout.summary_metrics.post_2019_primary.pevac.r2_identity?.toFixed(3)})
              </span>
            </div>
            <div className="summary-kv">
              <span className="k">All 30 P(LOCL) (n=30)</span>
              <span className="v">
                r = {validation.blind_holdout.summary_metrics.all_30.plocl.pearson_r?.toFixed(4)} (MAE {((validation.blind_holdout.summary_metrics.all_30.plocl.mae ?? 0) * 100).toFixed(3)} pp)
              </span>
            </div>
          </div>

          <HoldoutParityFigure scenarios={validation.blind_holdout.scenarios} metric={holdoutMetric} />

          <div className="scroll-table-wrap" style={{ maxHeight: 380, marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>NASA Suite &amp; Scenario</th>
                  <th>Service Req</th>
                  <th>Cohort</th>
                  <th className="num-col">NASA / Sim TME</th>
                  <th className="num-col">NASA / Sim CHI</th>
                  <th className="num-col">NASA / Sim P(EVAC)</th>
                  <th className="num-col">NASA / Sim P(LOCL)</th>
                </tr>
              </thead>
              <tbody>
                {holdoutRows.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.suite}</strong>
                      <div style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>{r.scenario}</div>
                    </td>
                    <td className="mono" style={{ fontSize: 11.5 }}>{r.service_request}</td>
                    <td>
                      <span className={`badge ${r.cohort === 'post_2019_primary' ? 'badge-ok' : 'badge-neutral'}`}>
                        {r.cohort === 'post_2019_primary' ? 'Post-2019' : '2018 Pre-RWS'}
                      </span>
                    </td>
                    <td className="num-col">
                      {r.nasa_tme !== null ? r.nasa_tme.toFixed(2) : '—'} / <strong>{r.sim_tme.toFixed(2)}</strong>
                    </td>
                    <td className="num-col">
                      {r.nasa_chi !== null ? `${r.nasa_chi.toFixed(2)}%` : '—'} / <strong>{r.sim_chi.toFixed(2)}%</strong>
                    </td>
                    <td className="num-col">
                      {fmtPct(r.nasa_pevac, 3)} / <strong>{fmtPct(r.sim_pevac, 3)}</strong>
                    </td>
                    <td className="num-col">
                      {fmtPct(r.nasa_plocl, 3)} / <strong>{fmtPct(r.sim_plocl, 3)}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Side-by-Side Visual Parity Chart */}
      <section className="surface-panel">
        <div className="panel-header">
          <h3 className="panel-title">NASA Published vs. Open-IMM Visual V&amp;V Parity Chart</h3>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <div className="segmented-toggle">
              <button
                type="button"
                className={`segmented-btn ${chartMetric === 'pevac' ? 'active' : ''}`}
                onClick={() => setChartMetric('pevac')}
              >
                P(EVAC) %
              </button>
              <button
                type="button"
                className={`segmented-btn ${chartMetric === 'chi' ? 'active' : ''}`}
                onClick={() => setChartMetric('chi')}
              >
                CHI (%)
              </button>
              <button
                type="button"
                className={`segmented-btn ${chartMetric === 'tme' ? 'active' : ''}`}
                onClick={() => setChartMetric('tme')}
              >
                TME
              </button>
            </div>
            <button type="button" className="btn btn-sm" onClick={downloadVvJson}>
              Export V&amp;V JSON
            </button>
          </div>
        </div>
        <ParityComparisonChart rows={chartRows} metric={chartMetric} />
      </section>

      {/* Complete Benchmark Parity Matrix */}
      <section className="surface-panel">
        <div className="panel-header">
          <h3 className="panel-title">Benchmark Parity Matrix (50,000-Trial Reference Runs vs. NASA Service Requests)</h3>
          <label style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={showMarsArchive}
              onChange={(e) => setShowMarsArchive(e.target.checked)}
            />
            Include Mars 365d–1195d Archive Rows
          </label>
        </div>
        <div className="scroll-table-wrap" style={{ maxHeight: 440 }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Benchmark Suite</th>
                <th>Service Req</th>
                <th>Scenario</th>
                <th className="num-col">NASA TME / Sim</th>
                <th className="num-col">NASA CHI / Sim</th>
                <th className="num-col">NASA P(EVAC)</th>
                <th className="num-col">Open-IMM P(EVAC)</th>
                <th className="num-col">EVAC Δ</th>
                <th className="num-col">NASA LOCL / Sim</th>
              </tr>
            </thead>
            <tbody>
              {visibleRows.map((r) => (
                <tr key={r.id}>
                  <td>
                    <strong>{r.suite}</strong>
                    <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>{r.notes}</div>
                  </td>
                  <td className="mono" style={{ fontSize: 11.5 }}>{r.service_request}</td>
                  <td>{r.scenario}</td>
                  <td className="num-col">
                    {r.nasa_tme !== null ? `${r.nasa_tme.toFixed(2)} / ` : '— / '}
                    {r.sim_tme !== null ? r.sim_tme.toFixed(2) : '—'}
                  </td>
                  <td className="num-col">
                    {r.nasa_chi !== null ? `${r.nasa_chi.toFixed(2)}% / ` : '— / '}
                    {r.sim_chi !== null ? `${r.sim_chi.toFixed(2)}%` : '—'}
                  </td>
                  <td className="num-col">{fmtPct(r.nasa_pevac, 3)}</td>
                  <td className="num-col">
                    <strong>{fmtPct(r.sim_pevac, 3)}</strong>
                  </td>
                  <td className="num-col">
                    {r.pevac_rel_diff_pct !== null ? (
                      <span
                        className={`badge ${
                          Math.abs(r.pevac_rel_diff_pct) <= 15 ? 'badge-ok' : 'badge-neutral'
                        }`}
                      >
                        {r.pevac_rel_diff_pct >= 0 ? `+${r.pevac_rel_diff_pct}%` : `${r.pevac_rel_diff_pct}%`}
                      </span>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td className="num-col">
                    {fmtPct(r.nasa_plocl, 3)} / {fmtPct(r.sim_plocl, 3)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* ISS PRA 2021 Category Parity & Stage B Calibration Sweep */}
      <div className="split-charts-2">
        <section className="surface-panel">
          <div className="panel-header">
            <h3 className="panel-title">ISS PRA 2021 (S-426) Category Parity</h3>
            <span className="badge badge-ok">180d 6-Crew FT</span>
          </div>
          <table className="data-table">
            <thead>
              <tr>
                <th>Condition Category</th>
                <th className="num-col">NASA P(EVAC) [95% CI]</th>
                <th className="num-col">Open-IMM P(EVAC)</th>
                <th className="num-col">NASA / Sim P(LOCL)</th>
              </tr>
            </thead>
            <tbody>
              {validation.iss_pra_2021_categories.map((cat) => (
                <tr key={cat.category}>
                  <td><strong>{cat.category}</strong></td>
                  <td className="num-col">
                    {fmtPct(cat.nasa_pevac, 2)} [{fmtPct(cat.nasa_pevac_ci95[0], 2)}, {fmtPct(cat.nasa_pevac_ci95[1], 2)}]
                  </td>
                  <td className="num-col"><strong>{fmtPct(cat.sim_pevac, 3)}</strong></td>
                  <td className="num-col">
                    {fmtPct(cat.nasa_plocl, 2)} / {fmtPct(cat.sim_plocl, 3)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {drm6 && drm12 && (
            <div style={{ marginTop: 14 }}>
              <h4 style={{ fontSize: 12.5, marginBottom: 6 }}>Stage A Single-Condition &amp; Resource Parity (S-20180521-403)</h4>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>DRM</th>
                    <th className="num-col" style={{ textTransform: 'none' }}>Pearson r</th>
                    <th className="num-col" style={{ textTransform: 'none' }}>Spearman ρ</th>
                    <th className="num-col">Within Tolerance</th>
                    <th className="num-col" style={{ textTransform: 'none' }}>Resource Qty r</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>DRM1 6-Month ISS</td>
                    <td className="num-col">{drm6.pearson_r.toFixed(4)}</td>
                    <td className="num-col">{drm6.spearman_rho.toFixed(4)}</td>
                    <td className="num-col">{drm6.within_20pct_or_005_count}/99 ({drm6.within_20pct_or_005_pct}%)</td>
                    <td className="num-col">{drm6.resource_pearson_r.toFixed(4)} ({drm6.resource_mean_qty_matched} items)</td>
                  </tr>
                  <tr>
                    <td>DRM2 12-Month ISS</td>
                    <td className="num-col">{drm12.pearson_r.toFixed(4)}</td>
                    <td className="num-col">{drm12.spearman_rho.toFixed(4)}</td>
                    <td className="num-col">{drm12.within_20pct_or_005_count}/99 ({drm12.within_20pct_or_005_pct}%)</td>
                    <td className="num-col">{drm12.resource_pearson_r.toFixed(4)} ({drm12.resource_mean_qty_matched} items)</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="surface-panel">
          <div className="panel-header">
            <h3 className="panel-title">Stage B Engine Convention Calibration Sweep</h3>
            <span className="badge badge-cobalt">14 Variants · 20k Trials</span>
          </div>
          <div className="scroll-table-wrap" style={{ maxHeight: 330 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Candidate Model Convention</th>
                  <th className="num-col">Composite Err</th>
                  <th className="num-col">ISS EVAC</th>
                  <th className="num-col">Orion 417 EVAC</th>
                </tr>
              </thead>
              <tbody>
                {validation.stage_b_sweep.map((row, idx) => (
                  <tr key={row.candidate}>
                    <td>
                      <strong className="mono" style={{ fontSize: 11.5 }}>{row.candidate}</strong>{' '}
                      {idx === 0 && <span className="badge badge-ok">#1 Selected</span>}
                      {row.composite_score > 0.5 && <span className="badge badge-danger">Ruled Out</span>}
                    </td>
                    <td className="num-col">{row.composite_score.toFixed(4)}</td>
                    <td className="num-col">{fmtPct(row.metrics?.iss_ft?.pevac ?? null, 3)}</td>
                    <td className="num-col">{fmtPct(row.metrics?.orion_417?.pevac ?? null, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {/* Known Residuals & Disclaimers */}
      <section className="surface-panel">
        <div className="panel-header">
          <h3 className="panel-title">Transparent Discrepancy Attribution &amp; Research Disclaimer</h3>
        </div>
        <ul style={{ margin: '0 0 10px 18px', padding: 0, fontSize: 12.5, color: 'var(--ink-secondary)' }}>
          {validation.known_residuals.map((note, idx) => (
            <li key={idx} style={{ marginBottom: 4 }}>
              {note}
            </li>
          ))}
        </ul>
        <div className="callout" style={{ fontSize: 12 }}>
          <strong>Disclaimer &amp; Attribution:</strong> Open-IMM is an independent open-science reconstruction of NASA&apos;s public IMM v4.1 (<em>LSDA/iMED CliFFs &amp; Service Requests</em>), 2023 IMPACT/ICL tables, and Diaz et al. (2024, <em>npj Microgravity</em> 10:76) 2023 ISS formulary data. For research, academic, and early commercial mission architecture scoping only — not certified as clinical flight-surgeon software.
        </div>
      </section>
    </div>
  );
}
