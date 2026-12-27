import React, { useState, useMemo } from 'react';
import { Activity } from 'lucide-react';
import { buildDiscontinuousLinePath, computeYRange, formatAxisDate } from '../../technicalAnalysis/components/chartUtils';

function SingleRollingSvg({ series, title, subtitle, lineColor, unitSuffix = '', yZeroLine = false, yOneLine = false }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const validVals = useMemo(
    () => series.map((p) => p?.value).filter((v) => typeof v === 'number' && Number.isFinite(v)),
    [series]
  );

  if (validVals.length < 2) {
    return (
      <div className="neu-inset p-4 min-h-[210px] flex flex-col items-center justify-center text-center gap-1">
        <span className="text-xs font-bold text-slate-800">{title}</span>
        <span className="text-xs text-slate-600">Insufficient rolling window observations to display chart.</span>
      </div>
    );
  }

  const width = 840;
  const height = 220;
  const pad = { top: 20, right: 20, bottom: 34, left: 56 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const yRange = computeYRange(validVals, 0.1, 0.5);
  const toY = (v) => pad.top + (1 - (v - yRange.min) / yRange.span) * plotH;

  const pts = series.map((p, i) => ({
    date: p.date,
    value: p.value,
    x: pad.left + (i / Math.max(series.length - 1, 1)) * plotW,
    y: typeof p.value === 'number' && Number.isFinite(p.value) ? toY(p.value) : null,
  }));

  const lineD = buildDiscontinuousLinePath(pts);
  const yTicks = [yRange.min, (yRange.min + yRange.max) / 2, yRange.max];
  const dateTicks = [0, Math.floor((pts.length - 1) / 2), pts.length - 1];
  const activePt = hoverIdx !== null && pts[hoverIdx] && pts[hoverIdx].value !== null ? pts[hoverIdx] : null;

  return (
    <div className="neu-inset p-3.5 space-y-2 relative">
      <div>
        <h4 className="text-xs font-bold text-slate-800">{title}</h4>
        {subtitle && <p className="text-[11px] text-slate-600 mt-0.5">{subtitle}</p>}
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="risk-pdf-chart w-full h-auto block" onMouseLeave={() => setHoverIdx(null)}>
        {yTicks.map((v, idx) => (
          <g key={idx}>
            <line x1={pad.left} y1={toY(v)} x2={width - pad.right} y2={toY(v)} stroke="#CBD5E1" strokeDasharray="3 4" />
            <text x={pad.left - 8} y={toY(v) + 4} textAnchor="end" fontSize="10" fill="#475569" fontFamily="monospace">
              {v.toFixed(1)}{unitSuffix}
            </text>
          </g>
        ))}

        {yZeroLine && yRange.min <= 0 && yRange.max >= 0 && (
          <line x1={pad.left} y1={toY(0)} x2={width - pad.right} y2={toY(0)} stroke="#64748B" strokeWidth="1" />
        )}

        {yOneLine && yRange.min <= 1 && yRange.max >= 1 && (
          <g>
            <line x1={pad.left} y1={toY(1)} x2={width - pad.right} y2={toY(1)} stroke="#D97706" strokeWidth="1.2" strokeDasharray="4 4" />
            <text x={width - pad.right - 4} y={toY(1) - 5} textAnchor="end" fontSize="9.5" fill="#B45309" fontFamily="monospace">
              Market Pace (1.0)
            </text>
          </g>
        )}

        {lineD && <path d={lineD} fill="none" stroke={lineColor} strokeWidth="2.3" />}

        {activePt && (
          <g>
            <line x1={activePt.x} y1={pad.top} x2={activePt.x} y2={height - pad.bottom} stroke="#2563EB" strokeDasharray="3 3" />
            <circle cx={activePt.x} cy={activePt.y} r="4.5" fill={lineColor} stroke="#FFFFFF" strokeWidth="1.5" />
          </g>
        )}

        {dateTicks.map((idx, i) => {
          const p = pts[idx];
          if (!p) return null;
          return (
            <text key={i} x={p.x} y={height - 10} textAnchor="middle" fontSize="10" fill="#475569" fontFamily="monospace">
              {formatAxisDate(p.date)}
            </text>
          );
        })}

        {pts.map((p, i) => {
          const w = Math.max(plotW / pts.length, 4);
          return (
            <rect
              key={`r-hit-${i}`}
              x={p.x - w / 2}
              y={0}
              width={w}
              height={height}
              fill="transparent"
              className="cursor-crosshair"
              onMouseEnter={() => setHoverIdx(i)}
            />
          );
        })}
      </svg>

      {activePt && (
        <div className="flex justify-between rounded-lg bg-white border border-slate-300 px-3 py-1 text-xs font-mono text-slate-800 shadow-sm">
          <span>Date: <strong>{activePt.date}</strong></span>
          <span>Value: <strong>{activePt.value.toFixed(2)}{unitSuffix}</strong></span>
        </div>
      )}
    </div>
  );
}

export default function RollingRiskChart({ volatility, betaAndCorrelation }) {
  const [rightMode, setRightMode] = useState('beta');
  const volSeries = volatility?.rolling_series || [];
  const betaSeries = betaAndCorrelation?.rolling_beta_series || [];
  const corrSeries = betaAndCorrelation?.rolling_correlation_series || [];
  const bench = betaAndCorrelation?.benchmark_ticker || 'Benchmark';

  return (
    <section className="neu-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-300/70 pb-3">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-blue-600" />
          <div>
            <h3 className="text-sm font-bold text-slate-900">Rolling Volatility &amp; Market Sensitivity</h3>
            <p className="text-xs text-slate-600">
              Track how price turbulence and market sensitivity change across time instead of assuming risk stays constant.
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-xl bg-slate-200/70 p-1 gap-1 text-xs font-mono">
          <button
            type="button"
            onClick={() => setRightMode('beta')}
            className={`px-3 py-1 rounded-lg font-semibold transition-all ${
              rightMode === 'beta' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-700 hover:bg-white'
            }`}
          >
            Rolling Beta (30D)
          </button>
          <button
            type="button"
            onClick={() => setRightMode('corr')}
            className={`px-3 py-1 rounded-lg font-semibold transition-all ${
              rightMode === 'corr' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-700 hover:bg-white'
            }`}
          >
            Rolling Corr (30D)
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SingleRollingSvg
          series={volSeries}
          title={`Rolling Volatility — 20D Annualized (${volatility?.latest_rolling_annualized_pct?.toFixed?.(2) ?? 'N/A'}%)`}
          subtitle="Spikes indicate turbulent news or earnings periods; lower lines mean calmer price action."
          lineColor="#2563EB"
          unitSuffix="%"
        />

        {rightMode === 'beta' ? (
          <SingleRollingSvg
            series={betaSeries}
            title={`Rolling Beta vs ${bench} (${betaAndCorrelation?.latest_rolling_beta?.toFixed?.(2) ?? 'N/A'})`}
            subtitle="Beta = 1 moves with market · Below 1 is calmer · Above 1 amplifies market swings."
            lineColor="#0D9488"
            yZeroLine
            yOneLine
          />
        ) : (
          <SingleRollingSvg
            series={corrSeries}
            title={`Rolling Correlation vs ${bench} (${betaAndCorrelation?.latest_rolling_correlation?.toFixed?.(2) ?? 'N/A'})`}
            subtitle="Near +1.0 means daily moves closely follow the market index."
            lineColor="#7C3AED"
            yZeroLine
          />
        )}
      </div>
    </section>
  );
}
