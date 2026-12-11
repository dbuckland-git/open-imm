import { useMemo, useState } from 'react';
import { runComorbidityMarginalApi } from '../api';
import type { CatalogResponse, ComorbidityMarginalResponse, MissionProfilePayload } from '../types';
import { MarginalWaterfallChart } from './Charts';

type DeltaMetric = 'pevac' | 'locl' | 'chi' | 'tme';

export function ComorbidityTab({
  catalog,
  mission,
}: {
  catalog: CatalogResponse;
  mission: MissionProfilePayload;
}) {
  const [selectedIds, setSelectedIds] = useState<string[]>(() =>
    catalog.comorbidities.comorbidities.map((c) => c.id),
  );
  const [nTrials, setNTrials] = useState<number>(2000);
  const [metric, setMetric] = useState<DeltaMetric>('pevac');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ComorbidityMarginalResponse | null>(null);

  const toggleId = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const selectActiveCrewComorbs = () => {
    const active = Array.from(new Set(mission.crew.flatMap((m) => m.comorbidities)));
    setSelectedIds(active.length ? active : catalog.comorbidities.comorbidities.map((c) => c.id));
  };

  const runAnalysis = async () => {
    if (!selectedIds.length) {
      setError('Select at least one comorbidity to isolate.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await runComorbidityMarginalApi({
        mission,
        comorbidity_ids: selectedIds,
        apply_to_crew_ids: null,
        n_trials: nTrials,
      });
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const waterfallItems = useMemo(() => {
    if (!result) return [];
    const list = [...result.isolated_comorbidity_deltas];
    if (metric === 'pevac') {
      list.sort((a, b) => b.delta_pevac - a.delta_pevac);
      return list.map((d) => ({
        id: d.comorbidity_id,
        label: d.name,
        delta: d.delta_pevac * 100,
        formatted: `${d.delta_pevac >= 0 ? '+' : ''}${(d.delta_pevac * 100).toFixed(3)}%`,
      }));
    }
    if (metric === 'locl') {
      list.sort((a, b) => b.delta_plocl - a.delta_plocl);
      return list.map((d) => ({
        id: d.comorbidity_id,
        label: d.name,
        delta: d.delta_plocl * 100,
        formatted: `${d.delta_plocl >= 0 ? '+' : ''}${(d.delta_plocl * 100).toFixed(3)}%`,
      }));
    }
    if (metric === 'chi') {
      list.sort((a, b) => a.delta_chi - b.delta_chi);
      return list.map((d) => ({
        id: d.comorbidity_id,
        label: d.name,
        delta: d.delta_chi,
        formatted: `${d.delta_chi >= 0 ? '+' : ''}${d.delta_chi.toFixed(3)} pp`,
      }));
    }
    list.sort((a, b) => b.delta_tme - a.delta_tme);
    return list.map((d) => ({
      id: d.comorbidity_id,
      label: d.name,
      delta: d.delta_tme,
      formatted: `${d.delta_tme >= 0 ? '+' : ''}${d.delta_tme.toFixed(2)}`,
    }));
  }, [result, metric]);

  const is119 = (result?.dataset_mode ?? mission.dataset_mode) === 'impact119';

  return (
    <div className="stack-col">
      <section className="surface-panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">18-Factor Commercial Comorbidity Marginal Risk Analyzer</h2>
            <p style={{ fontSize: 12.5, color: 'var(--ink-muted)', marginTop: 2 }}>
              Evaluates each condition isolated via Common Random Numbers against NASA&apos;s healthy astronaut baseline
              for <strong>{mission.name}</strong> ({mission.duration_days}d, {mission.crew.length} crew).
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <select
              aria-label="Marginal trial count"
              className="select mono"
              style={{ width: 150 }}
              value={nTrials}
              onChange={(e) => setNTrials(Number(e.target.value))}
            >
              <option value={1500}>1,500 trials (Fast)</option>
              <option value={3000}>3,000 trials</option>
              <option value={5000}>5,000 trials</option>
            </select>
            <button
              id="run-comorbidity-analysis-btn"
              type="button"
              className="btn btn-primary"
              disabled={loading}
              onClick={runAnalysis}
            >
              {loading ? 'Isolating 18 Factors...' : `Analyze ${selectedIds.length} Selected Factors`}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setSelectedIds(catalog.comorbidities.comorbidities.map((c) => c.id))}
          >
            Select All 18
          </button>
          <button type="button" className="btn btn-sm" onClick={selectActiveCrewComorbs}>
            Active Crew Factors Only
          </button>
          <button type="button" className="btn btn-sm" onClick={() => setSelectedIds([])}>
            Clear
          </button>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(265px, 1fr))',
            gap: 8,
          }}
        >
          {catalog.comorbidities.comorbidities.map((c) => {
            const active = selectedIds.includes(c.id);
            return (
              <label
                key={c.id}
                style={{
                  display: 'flex',
                  gap: 8,
                  padding: '8px 10px',
                  border: `1px solid ${active ? 'var(--accent-cobalt)' : 'var(--border-hairline)'}`,
                  background: active ? 'var(--accent-cobalt-soft)' : 'var(--bg-muted-row)',
                  borderRadius: 6,
                  cursor: 'pointer',
                  fontSize: 12,
                }}
                title={c.description}
              >
                <input type="checkbox" checked={active} onChange={() => toggleId(c.id)} />
                <div>
                  <div style={{ fontWeight: 600 }}>{c.name}</div>
                  <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>
                    {c.category} · {c.effects.length} linked conditions
                  </div>
                </div>
              </label>
            );
          })}
        </div>
      </section>

      {error && (
        <div className="callout callout-warn" role="alert">
          {error}
        </div>
      )}

      {result && (
        <>
          <div className="summary-strip">
            <div className="summary-kv">
              <span className="k">NASA Clean Baseline {is119 ? 'P(RTDC)' : 'P(EVAC)'}</span>
              <span className="v">{(result.baseline.pevac * 100).toFixed(3)}%</span>
            </div>
            <div className="summary-kv">
              <span className="k">Baseline CHI</span>
              <span className="v">{result.baseline.chi_mean.toFixed(2)}%</span>
            </div>
            <div className="summary-kv">
              <span className="k">All Selected Combined {is119 ? 'P(RTDC)' : 'P(EVAC)'}</span>
              <span className="v" style={{ color: 'var(--status-danger)' }}>
                {(result.combined_commercial_profile.pevac * 100).toFixed(3)}%{' '}
                {result.combined_commercial_profile.evac_multiplier &&
                  `(${result.combined_commercial_profile.evac_multiplier.toFixed(2)}×)`}
              </span>
            </div>
            <div className="summary-kv">
              <span className="k">Combined P(LOCL)</span>
              <span className="v">
                {(result.combined_commercial_profile.plocl * 100).toFixed(3)}%{' '}
                {result.combined_commercial_profile.locl_multiplier &&
                  `(${result.combined_commercial_profile.locl_multiplier.toFixed(2)}×)`}
              </span>
            </div>
          </div>

          <section className="surface-panel">
            <div className="panel-header">
              <h3 className="panel-title">Isolated Marginal Risk Contribution (vs. NASA Clean Crew)</h3>
              <div className="segmented-toggle">
                <button
                  type="button"
                  className={`segmented-btn ${metric === 'pevac' ? 'active' : ''}`}
                  onClick={() => setMetric('pevac')}
                >
                  Δ {is119 ? 'P(RTDC)' : 'P(EVAC)'}
                </button>
                <button
                  type="button"
                  className={`segmented-btn ${metric === 'locl' ? 'active' : ''}`}
                  onClick={() => setMetric('locl')}
                >
                  Δ P(LOCL)
                </button>
                <button
                  type="button"
                  className={`segmented-btn ${metric === 'chi' ? 'active' : ''}`}
                  onClick={() => setMetric('chi')}
                >
                  Δ CHI %
                </button>
                <button
                  type="button"
                  className={`segmented-btn ${metric === 'tme' ? 'active' : ''}`}
                  onClick={() => setMetric('tme')}
                >
                  Δ TME
                </button>
              </div>
            </div>
            <MarginalWaterfallChart items={waterfallItems} invertColors={metric === 'chi'} />
          </section>

          <section className="surface-panel">
            <div className="panel-header">
              <h3 className="panel-title">Detailed Comorbidity Risk &amp; Formulary Burden Table</h3>
            </div>
            <div className="scroll-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Comorbidity Factor</th>
                    <th>Category</th>
                    <th className="num-col">{is119 ? 'P(RTDC)' : 'P(EVAC)'}</th>
                    <th className="num-col">Mult</th>
                    <th className="num-col">Δ TME</th>
                    <th className="num-col">Δ CHI (pp)</th>
                    <th>Primary Driven Condition</th>
                    <th>Top Extra Supply</th>
                  </tr>
                </thead>
                <tbody>
                  {result.isolated_comorbidity_deltas.map((d) => (
                    <tr key={d.comorbidity_id}>
                      <td>
                        <strong>{d.name}</strong>
                      </td>
                      <td>
                        <span className="badge badge-neutral">{d.category}</span>
                      </td>
                      <td className="num-col">{(d.pevac * 100).toFixed(3)}%</td>
                      <td className="num-col">
                        {d.evac_multiplier ? (
                          <span className={`badge ${d.evac_multiplier >= 1.5 ? 'badge-danger' : 'badge-neutral'}`}>
                            {d.evac_multiplier.toFixed(2)}×
                          </span>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="num-col">{d.delta_tme >= 0 ? `+${d.delta_tme.toFixed(2)}` : d.delta_tme.toFixed(2)}</td>
                      <td className="num-col">{d.delta_chi.toFixed(3)}</td>
                      <td style={{ fontSize: 12 }}>
                        {d.top_affected_conditions[0]
                          ? `${d.top_affected_conditions[0].title.replace(/^ICL\d+_/, '')}`
                          : '—'}
                      </td>
                      <td style={{ fontSize: 12 }}>
                        {d.top_increased_resources[0]
                          ? `${d.top_increased_resources[0].canonical_name} (${
                              d.top_increased_resources[0].delta_mean_qty >= 0 ? '+' : ''
                            }${d.top_increased_resources[0].delta_mean_qty.toFixed(2)})`
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
