import { useState } from 'react';
import type { ParetoPoint } from '../types';

interface BarItem {
  label: string;
  value: number;
  sublabel?: string;
  formatted: string;
}

export function HorizontalBarChart({
  items,
  color = '#1d4ed8',
  emptyText = 'No data available.',
}: {
  items: BarItem[];
  color?: string;
  emptyText?: string;
}) {
  if (!items.length) {
    return <p style={{ color: 'var(--ink-muted)', fontSize: 12.5 }}>{emptyText}</p>;
  }
  const maxVal = Math.max(...items.map((x) => x.value), 1e-9);
  const rowH = 26;
  const labelW = 195;
  const valW = 74;
  const barAreaW = 240;
  const width = labelW + barAreaW + valW + 16;
  const height = items.length * rowH + 12;

  return (
    <div className="chart-container">
      <svg viewBox={`0 0 ${width} ${height}`} className="svg-chart" role="img" aria-label="Horizontal bar chart">
        {items.map((it, idx) => {
          const y = idx * rowH + 8;
          const barW = Math.max(2, (it.value / maxVal) * barAreaW);
          const shortLabel = it.label.length > 28 ? `${it.label.slice(0, 26)}...` : it.label;
          return (
            <g key={`${it.label}-${idx}`} transform={`translate(0, ${y})`}>
              <title>
                {it.label}: {it.formatted}
                {it.sublabel ? ` (${it.sublabel})` : ''}
              </title>
              <text
                x={labelW - 8}
                y={14}
                textAnchor="end"
                fontSize={11.5}
                fill="#334155"
                fontFamily="var(--font-sans)"
              >
                {shortLabel}
              </text>
              <rect x={labelW} y={4} width={barAreaW} height={13} rx={3} fill="#eef2f6" />
              <rect x={labelW} y={4} width={barW} height={13} rx={3} fill={color} />
              <text
                x={labelW + barAreaW + 8}
                y={14}
                fontSize={11.5}
                fill="#0f172a"
                fontFamily="var(--font-mono)"
                fontWeight={500}
              >
                {it.formatted}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

interface WaterfallItem {
  id: string;
  label: string;
  delta: number;
  formatted: string;
}

export function MarginalWaterfallChart({
  items,
  positiveColor = '#b91c1c',
  negativeColor = '#047857',
  invertColors = false,
}: {
  items: WaterfallItem[];
  positiveColor?: string;
  negativeColor?: string;
  invertColors?: boolean;
}) {
  if (!items.length) {
    return <p style={{ color: 'var(--ink-muted)', fontSize: 12.5 }}>Run analysis to view isolated marginal deltas.</p>;
  }
  const maxAbs = Math.max(...items.map((d) => Math.abs(d.delta)), 1e-9);
  const rowH = 28;
  const labelW = 215;
  const halfW = 140;
  const zeroX = labelW + halfW + 12;
  const valW = 92;
  const width = zeroX + halfW + valW + 14;
  const height = items.length * rowH + 22;

  return (
    <div className="chart-container">
      <svg viewBox={`0 0 ${width} ${height}`} className="svg-chart" role="img" aria-label="Comorbidity marginal impact chart">
        <line x1={zeroX} y1={6} x2={zeroX} y2={height - 10} stroke="#94a3b8" strokeDasharray="3 3" />
        {items.map((it, idx) => {
          const y = idx * rowH + 8;
          const frac = Math.min(1, Math.abs(it.delta) / maxAbs);
          const barW = Math.max(2, frac * halfW);
          const isPos = it.delta >= 0;
          const x = isPos ? zeroX : zeroX - barW;
          const fill = invertColors
            ? isPos
              ? negativeColor
              : positiveColor
            : isPos
              ? positiveColor
              : negativeColor;
          const shortLabel = it.label.length > 31 ? `${it.label.slice(0, 29)}...` : it.label;

          return (
            <g key={it.id} transform={`translate(0, ${y})`}>
              <title>
                {it.label}: {it.formatted}
              </title>
              <text
                x={labelW - 6}
                y={15}
                textAnchor="end"
                fontSize={11.5}
                fill="#0f172a"
                fontFamily="var(--font-sans)"
              >
                {shortLabel}
              </text>
              <rect x={x} y={4} width={barW} height={15} rx={3} fill={fill} opacity={0.9} />
              <text
                x={zeroX + halfW + 10}
                y={15}
                fontSize={11.5}
                fill={fill}
                fontFamily="var(--font-mono)"
                fontWeight={600}
              >
                {it.formatted}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function ParetoFrontierChart({
  points,
  metricMode,
  emptyOutcome,
  fullyTreatedOutcome,
}: {
  points: ParetoPoint[];
  metricMode: 'evac' | 'chi';
  emptyOutcome: { pevac: number; chi_mean: number };
  fullyTreatedOutcome: { pevac: number; chi_mean: number };
}) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  if (!points.length) return null;

  const w = 680;
  const h = 290;
  const padL = 58;
  const padR = 46;
  const padT = 22;
  const padB = 44;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const maxMass = Math.max(...points.map((p) => p.mass_kg), 1.0) * 1.06;
  const ys = points.map((p) => (metricMode === 'evac' ? p.pevac * 100 : p.chi_mean));
  const ftVal = metricMode === 'evac' ? fullyTreatedOutcome.pevac * 100 : fullyTreatedOutcome.chi_mean;
  const utVal = metricMode === 'evac' ? emptyOutcome.pevac * 100 : emptyOutcome.chi_mean;

  const minYRaw = Math.min(...ys, ftVal, utVal);
  const maxYRaw = Math.max(...ys, ftVal, utVal);
  const spanY = Math.max(maxYRaw - minYRaw, metricMode === 'evac' ? 0.5 : 1.0);
  const yMin = metricMode === 'evac' ? Math.max(0, minYRaw - spanY * 0.12) : Math.max(0, minYRaw - spanY * 0.15);
  const yMax = metricMode === 'evac' ? maxYRaw + spanY * 0.12 : Math.min(100, maxYRaw + spanY * 0.12);

  const sx = (kg: number) => padL + (kg / maxMass) * plotW;
  const sy = (v: number) => padT + plotH - ((v - yMin) / Math.max(yMax - yMin, 1e-9)) * plotH;

  const pathD = points
    .map((p, idx) => {
      const val = metricMode === 'evac' ? p.pevac * 100 : p.chi_mean;
      return `${idx === 0 ? 'M' : 'L'} ${sx(p.mass_kg).toFixed(1)} ${sy(val).toFixed(1)}`;
    })
    .join(' ');

  const ftY = sy(ftVal);
  const orion20X = 9.07 <= maxMass ? sx(9.07) : null;
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => yMin + t * (yMax - yMin));
  const xTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * maxMass * 0.94);

  const hovered = hoverIdx !== null ? points[hoverIdx] : points[points.length - 1];

  return (
    <div>
      <div className="chart-container">
        <svg viewBox={`0 0 ${w} ${h}`} className="svg-chart" role="img" aria-label="Pareto kit optimization frontier">
          {yTicks.map((yt, i) => {
            const yy = sy(yt);
            return (
              <g key={i}>
                <line x1={padL} y1={yy} x2={w - padR} y2={yy} stroke="#e2e8f0" />
                <text x={padL - 8} y={yy + 4} textAnchor="end" fontSize={11} fill="#64748b" fontFamily="var(--font-mono)">
                  {yt.toFixed(metricMode === 'evac' ? 2 : 1)}%
                </text>
              </g>
            );
          })}
          {xTicks.map((xt, i) => {
            const xx = sx(xt);
            return (
              <g key={i}>
                <line x1={xx} y1={padT} x2={xx} y2={padT + plotH} stroke="#f1f5f9" />
                <text x={xx} y={padT + plotH + 17} textAnchor="middle" fontSize={11} fill="#64748b" fontFamily="var(--font-mono)">
                  {xt.toFixed(1)} kg
                </text>
              </g>
            );
          })}

          {/* Axes */}
          <line x1={padL} y1={padT + plotH} x2={w - padR} y2={padT + plotH} stroke="#94a3b8" />
          <line x1={padL} y1={padT} x2={padL} y2={padT + plotH} stroke="#94a3b8" />

          {/* Fully Treated Reference Line */}
          <line x1={padL} y1={ftY} x2={w - padR} y2={ftY} stroke="#047857" strokeDasharray="5 4" strokeWidth={1.5} />
          <text
            x={padL + 8}
            y={ftY > padT + 18 ? ftY - 5 : ftY + 13}
            textAnchor="start"
            fontSize={10.5}
            fill="#047857"
            fontWeight={600}
          >
            Fully Treated Ceiling: {ftVal.toFixed(2)}%
          </text>

          {/* Orion 20 lb Marker */}
          {orion20X !== null && (
            <g>
              <line x1={orion20X} y1={padT} x2={orion20X} y2={padT + plotH} stroke="#0e7490" strokeDasharray="3 3" />
              <text
                x={orion20X > w - 165 ? orion20X - 6 : orion20X + 5}
                y={padT + 12}
                textAnchor={orion20X > w - 165 ? 'end' : 'start'}
                fontSize={10.5}
                fill="#0e7490"
                fontWeight={600}
              >
                Orion 20 lb (9.07 kg)
              </text>
            </g>
          )}

          {/* Curve */}
          <path d={pathD} fill="none" stroke={metricMode === 'evac' ? '#b91c1c' : '#1d4ed8'} strokeWidth={2.5} />

          {/* Checkpoints */}
          {points.map((p, idx) => {
            const val = metricMode === 'evac' ? p.pevac * 100 : p.chi_mean;
            const cx = sx(p.mass_kg);
            const cy = sy(val);
            const isSel = hovered === p;
            return (
              <g
                key={p.step}
                style={{ cursor: 'pointer' }}
                onMouseEnter={() => setHoverIdx(idx)}
                onClick={() => setHoverIdx(idx)}
              >
                <circle
                  cx={cx}
                  cy={cy}
                  r={isSel ? 6.5 : 4.5}
                  fill="#ffffff"
                  stroke={metricMode === 'evac' ? '#b91c1c' : '#1d4ed8'}
                  strokeWidth={2.5}
                />
              </g>
            );
          })}

          <text x={padL + plotW / 2} y={h - 6} textAnchor="middle" fontSize={11.5} fill="#475569" fontWeight={600}>
            Medical Kit Contents Mass (kg)
          </text>
        </svg>
      </div>
      {hovered && (
        <div
          style={{
            marginTop: 8,
            padding: '8px 12px',
            borderRadius: 6,
            background: 'var(--bg-muted-row)',
            border: '1px solid var(--border-hairline)',
            fontSize: 12,
            display: 'flex',
            flexWrap: 'wrap',
            gap: 16,
            alignItems: 'center',
          }}
        >
          <span>
            <strong>Checkpoint:</strong> <span className="mono">{hovered.mass_kg.toFixed(2)} kg</span> (
            <span className="mono">{hovered.mass_lb.toFixed(2)} lb</span>,{' '}
            <span className="mono">{(hovered.volume_cm3 / 1000).toFixed(2)} L</span>)
          </span>
          <span>
            <strong>P(EVAC):</strong> <span className="mono">{(hovered.pevac * 100).toFixed(3)}%</span>
          </span>
          <span>
            <strong>CHI:</strong> <span className="mono">{hovered.chi_mean.toFixed(2)}%</span>
          </span>
          <span>
            <strong>P(LOCL):</strong> <span className="mono">{(hovered.plocl * 100).toFixed(3)}%</span>
          </span>
          {hovered.last_added && (
            <span style={{ color: 'var(--ink-muted)' }}>Last packed: {hovered.last_added}</span>
          )}
        </div>
      )}
    </div>
  );
}

export function ParityComparisonChart({
  rows,
  metric,
}: {
  rows: Array<{
    id: string;
    label: string;
    nasaVal: number | null;
    simVal: number | null;
    unit: '%' | '';
    decimals: number;
  }>;
  metric: 'pevac' | 'chi' | 'tme';
}) {
  const valid = rows.filter((r) => r.nasaVal !== null && r.simVal !== null);
  if (!valid.length) return null;

  const maxV = Math.max(...valid.flatMap((r) => [r.nasaVal ?? 0, r.simVal ?? 0]), 1e-6);
  const minV = metric === 'chi' ? Math.max(0, Math.min(...valid.flatMap((r) => [r.nasaVal ?? 100, r.simVal ?? 100])) - 2) : 0;
  const span = Math.max(maxV - minV, 1e-6);

  const rowH = 42;
  const labelW = 290;
  const barWMax = 285;
  const valW = 120;
  const w = labelW + barWMax + valW + 16;
  const h = valid.length * rowH + 34;

  return (
    <div className="chart-container">
      <svg viewBox={`0 0 ${w} ${h}`} className="svg-chart" role="img" aria-label="NASA vs Open-IMM V&V parity comparison">
        {/* Legend */}
        <g transform={`translate(${labelW}, 6)`}>
          <rect x={0} y={2} width={11} height={11} rx={2} fill="#0e7490" />
          <text x={16} y={11} fontSize={11.5} fill="#334155" fontWeight={600}>
            NASA Published Reference
          </text>
          <rect x={190} y={2} width={11} height={11} rx={2} fill="#1d4ed8" />
          <text x={206} y={11} fontSize={11.5} fill="#0f172a" fontWeight={600}>
            Open-IMM Calibrated
          </text>
        </g>

        {valid.map((r, i) => {
          const y = 30 + i * rowH;
          const nw = Math.max(3, (((r.nasaVal ?? 0) - minV) / span) * barWMax);
          const sw = Math.max(3, (((r.simVal ?? 0) - minV) / span) * barWMax);
          const shortL = r.label.length > 44 ? `${r.label.slice(0, 42)}...` : r.label;
          return (
            <g key={r.id} transform={`translate(0, ${y})`}>
              <text x={labelW - 10} y={21} textAnchor="end" fontSize={11.5} fill="#0f172a" fontWeight={500}>
                {shortL}
              </text>
              <rect x={labelW} y={4} width={nw} height={12} rx={2.5} fill="#0e7490" opacity={0.88} />
              <text
                x={labelW + nw + 6}
                y={14}
                fontSize={10.5}
                fill="#0e7490"
                fontFamily="var(--font-mono)"
                fontWeight={600}
              >
                {r.nasaVal?.toFixed(r.decimals)}
                {r.unit}
              </text>
              <rect x={labelW} y={19} width={sw} height={12} rx={2.5} fill="#1d4ed8" />
              <text
                x={labelW + sw + 6}
                y={29}
                fontSize={10.5}
                fill="#1d4ed8"
                fontFamily="var(--font-mono)"
                fontWeight={600}
              >
                {r.simVal?.toFixed(r.decimals)}
                {r.unit}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

const HOLDOUT_SHORT_LABELS: Record<string, string> = {
  s447_drm1_medcap: 'S-447 4c MedCap',
  s447_drm1_fully_treated: 'S-447 4c FT',
  s447_drm2_medcap: 'S-447 12c MedCap',
  s447_drm2_fully_treated: 'S-447 12c FT',
  s412_lunar_7_5d: 'S-412 7.5d Kit',
  s412_lunar_27_5d: 'S-412 27.5d Kit',
  s408_cislunar_iss_medkit: 'S-408 ISS Kit',
  s408_cislunar_17lb_kit: 'S-408 17.1lb Kit',
};

export function HoldoutParityFigure({
  scenarios,
  metric,
}: {
  scenarios: import('../types').HoldoutScenarioRow[];
  metric: 'pevac' | 'chi' | 'tme' | 'plocl';
}) {
  const [hoverText, setHoverText] = useState<string>(
    'Hover any scatter point or bar below to compare NASA target vs. frozen Open-IMM output.',
  );

  const cfg = {
    pevac: { scale: 100, unit: '%', dec: 2, minV: 0, maxV: 95, barMin: 0, barMax: 27, band: '±15% band', ticks: [0, 25, 50, 75, 95] },
    chi: { scale: 1, unit: '%', dec: 2, minV: 50, maxV: 100, barMin: 89, barMax: 100, band: '±2.0 pp band', ticks: [50, 65, 80, 90, 100] },
    tme: { scale: 1, unit: '', dec: 1, minV: 0, maxV: 255, barMin: 0, barMax: 260, band: '±10% band', ticks: [0, 60, 120, 180, 240] },
    plocl: { scale: 100, unit: '%', dec: 3, minV: 0, maxV: 6.2, barMin: 0, barMax: 1.7, band: '±15% band', ticks: [0, 1.5, 3.0, 4.5, 6.0] },
  }[metric];

  const getVals = (r: import('../types').HoldoutScenarioRow): [number | null, number] => {
    if (metric === 'pevac') return [r.nasa_pevac * 100, r.sim_pevac * 100];
    if (metric === 'chi') return [r.nasa_chi, r.sim_chi];
    if (metric === 'tme') return [r.nasa_tme, r.sim_tme];
    return [r.nasa_plocl * 100, r.sim_plocl * 100];
  };

  const SW = 390, SH = 246, pL = 48, pR = 14, pT = 14, pB = 34;
  const pw = SW - pL - pR, ph = SH - pT - pB;
  const xOf = (v: number) => pL + ((v - cfg.minV) / (cfg.maxV - cfg.minV)) * pw;
  const yOf = (v: number) => pT + (1 - (v - cfg.minV) / (cfg.maxV - cfg.minV)) * ph;

  let bandPoly = '';
  if (metric === 'chi') {
    bandPoly = `${xOf(cfg.minV)},${yOf(Math.min(cfg.maxV, cfg.minV + 2))} ${xOf(cfg.maxV - 2)},${yOf(cfg.maxV)} ${xOf(cfg.maxV)},${yOf(cfg.maxV)} ${xOf(cfg.maxV)},${yOf(cfg.maxV - 2)} ${xOf(cfg.minV + 2)},${yOf(cfg.minV)} ${xOf(cfg.minV)},${yOf(cfg.minV)}`;
  } else {
    const tol = metric === 'tme' ? 0.1 : 0.15;
    const hiMaxX = Math.min(cfg.maxV, cfg.maxV / (1 + tol));
    const loMaxY = cfg.maxV * (1 - tol);
    bandPoly = `${xOf(cfg.minV)},${yOf(cfg.minV)} ${xOf(hiMaxX)},${yOf(cfg.maxV)} ${xOf(cfg.maxV)},${yOf(cfg.maxV)} ${xOf(cfg.maxV)},${yOf(loMaxY)}`;
  }

  const validPts = scenarios
    .filter((r) => getVals(r)[0] !== null)
    .slice()
    .sort((a, b) => (a.cohort === 'pre_2020_cohort' ? -1 : 1) - (b.cohort === 'pre_2020_cohort' ? -1 : 1));

  const barItems = scenarios.filter((r) => Boolean(HOLDOUT_SHORT_LABELS[r.id]));
  const BW = 455, BH = 246, lblW = 124, rPad = 102;
  const rowH = Math.floor((BH - 10) / Math.max(barItems.length, 1));
  const barWMax = BW - lblW - rPad;
  const scaleW = (v: number) => Math.max(2, ((Math.min(cfg.barMax, Math.max(cfg.barMin, v)) - cfg.barMin) / (cfg.barMax - cfg.barMin)) * barWMax);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div className="callout" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, padding: '8px 12px', fontSize: 12.5 }}>
        <span style={{ fontWeight: 500 }}>{hoverText}</span>
        <span style={{ display: 'flex', gap: 12, color: 'var(--ink-muted)', fontSize: 12 }}>
          <span>● Post-2019 Primary (#0e7490 / #1d4ed8)</span>
          <span>● 2018 Sex/Gateway (#7c3aed)</span>
        </span>
      </div>

      <div className="split-charts-2">
        <div className="chart-container" style={{ border: '1px solid var(--border)', borderRadius: 10, padding: 10 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 4 }}>
            <strong>A. 1:1 Parity Scatter (All Blind Runs)</strong>
            <span style={{ color: 'var(--ink-muted)' }}>{cfg.band}</span>
          </div>
          <svg viewBox={`0 0 ${SW} ${SH}`} className="svg-chart" role="img" aria-label="Blind hold-out parity scatter">
            <defs>
              <clipPath id="holdout-plot-clip">
                <rect x={pL} y={pT} width={pw} height={ph} />
              </clipPath>
            </defs>
            {cfg.ticks.map((t) => (
              <g key={t}>
                <line x1={xOf(t)} y1={pT} x2={xOf(t)} y2={pT + ph} stroke="#cbd5e1" strokeDasharray="2 3" />
                <line x1={pL} y1={yOf(t)} x2={pL + pw} y2={yOf(t)} stroke="#cbd5e1" strokeDasharray="2 3" />
                <text x={xOf(t)} y={pT + ph + 14} textAnchor="middle" fontSize={12} fill="#475569">
                  {metric === 'plocl' ? t.toFixed(1) : t}
                </text>
                <text x={pL - 6} y={yOf(t) + 4} textAnchor="end" fontSize={12} fill="#475569">
                  {metric === 'plocl' ? t.toFixed(1) : t}
                </text>
              </g>
            ))}
            <polygon points={bandPoly} clipPath="url(#holdout-plot-clip)" fill="rgba(14, 116, 144, 0.12)" />
            <line x1={xOf(cfg.minV)} y1={yOf(cfg.minV)} x2={xOf(cfg.maxV)} y2={yOf(cfg.maxV)} stroke="#334155" strokeDasharray="4 3" strokeWidth={1.4} />
            <rect x={pL} y={pT} width={pw} height={ph} fill="none" stroke="#94a3b8" />
            {validPts.map((r) => {
              const [vn, vs] = getVals(r);
              if (vn === null) return null;
              const isPost = r.cohort === 'post_2019_primary';
              return (
                <circle
                  key={r.id}
                  cx={xOf(vn)}
                  cy={yOf(vs)}
                  r={isPost ? 4.8 : 4.1}
                  fill={isPost ? '#0e7490' : '#7c3aed'}
                  fillOpacity={0.88}
                  stroke="#ffffff"
                  strokeWidth={1}
                  style={{ cursor: 'pointer' }}
                  onMouseEnter={() => {
                    const d = vs - vn;
                    setHoverText(`${r.suite} (${r.scenario}) — NASA: ${vn.toFixed(cfg.dec)}${cfg.unit} · Open-IMM: ${vs.toFixed(cfg.dec)}${cfg.unit} (Δ ${d >= 0 ? '+' : ''}${d.toFixed(cfg.dec)}${cfg.unit})`);
                  }}
                />
              );
            })}
            <text x={pL + pw / 2} y={SH - 4} textAnchor="middle" fontSize={12} fill="#475569">
              NASA Published {cfg.unit ? `(${cfg.unit})` : ''}
            </text>
            <text x={12} y={pT + ph / 2} textAnchor="middle" fontSize={12} fill="#475569" transform={`rotate(-90 12 ${pT + ph / 2})`}>
              Open-IMM
            </text>
          </svg>
        </div>

        <div className="chart-container" style={{ border: '1px solid var(--border)', borderRadius: 10, padding: 10 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 4 }}>
            <strong>B. Post-2019 Primary Hold-Outs (NASA vs. Open-IMM)</strong>
            <span style={{ color: 'var(--ink-muted)' }}>8 Clinical/Kit Runs</span>
          </div>
          <svg viewBox={`0 0 ${BW} ${BH}`} className="svg-chart" role="img" aria-label="Post-2019 holdout bars">
            {barItems.map((r, i) => {
              const [vn, vs] = getVals(r);
              if (vn === null) return null;
              const y = i * rowH + 4;
              const wn = scaleW(vn);
              const ws = scaleW(vs);
              const tx = lblW + barWMax + 6;
              const digits = cfg.dec === 3 ? 2 : 1;
              return (
                <g
                  key={r.id}
                  style={{ cursor: 'pointer' }}
                  onMouseEnter={() => {
                    const d = vs - vn;
                    setHoverText(`${r.suite} (${r.scenario}) — NASA: ${vn.toFixed(cfg.dec)}${cfg.unit} · Open-IMM: ${vs.toFixed(cfg.dec)}${cfg.unit} (Δ ${d >= 0 ? '+' : ''}${d.toFixed(cfg.dec)}${cfg.unit})`);
                  }}
                >
                  <text x={lblW - 6} y={y + 17} textAnchor="end" fontSize={12} fill="#0f172a">
                    {HOLDOUT_SHORT_LABELS[r.id]}
                  </text>
                  <rect x={lblW} y={y + 3} width={barWMax} height={20} rx={3} fill="#eef2f6" />
                  <rect x={lblW} y={y + 4} width={wn} height={8} rx={2} fill="#0e7490" />
                  <rect x={lblW} y={y + 14} width={ws} height={8} rx={2} fill="#1d4ed8" />
                  <text x={tx} y={y + 17} fontSize={12} fill="#334155" fontFamily="var(--font-mono)">
                    {vn.toFixed(digits)} / {vs.toFixed(digits)}{cfg.unit}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </div>
    </div>
  );
}
