import React, { useMemo, useState } from 'react';
import { BarChart3 } from 'lucide-react';

export default function VaRDistributionChart({ varAndCvar, underwaterSeries = [], primaryConfidence = 95 }) {
  const [hoverBinIdx, setHoverBinIdx] = useState(null);

  const { bins, varCutoff, cvarLoss } = useMemo(() => {
    const closes = (underwaterSeries || [])
      .map((p) => p?.close)
      .filter((v) => typeof v === 'number' && Number.isFinite(v) && v > 0);
    if (closes.length < 10) return { bins: [], varCutoff: null, cvarLoss: null };

    const dailyRetsPct = [];
    for (let i = 1; i < closes.length; i += 1) {
      dailyRetsPct.push(((closes[i] - closes[i - 1]) / closes[i - 1]) * 100.0);
    }
    const minR = Math.min(...dailyRetsPct);
    const maxR = Math.max(...dailyRetsPct);
    const span = maxR - minR || 1.0;
    const binCount = 18;
    const step = span / binCount;

    const est = primaryConfidence === 99 ? varAndCvar?.var_99 : varAndCvar?.var_95;
    const vCutoff = typeof est?.historical_var_pct === 'number' ? -est.historical_var_pct : null;
    const cLoss = typeof est?.cvar_expected_shortfall_pct === 'number' ? -est.cvar_expected_shortfall_pct : null;

    const histogram = Array.from({ length: binCount }, (_, idx) => {
      const low = minR + idx * step;
      const high = idx === binCount - 1 ? maxR + 1e-9 : minR + (idx + 1) * step;
      const center = (low + (minR + (idx + 1) * step)) / 2;
      const count = dailyRetsPct.filter((r) => r >= low && r < high).length;
      return {
        idx,
        low,
        high: minR + (idx + 1) * step,
        center,
        count,
        isTail: vCutoff !== null && center <= vCutoff,
      };
    });

    return { bins: histogram, varCutoff: vCutoff, cvarLoss: cLoss };
  }, [underwaterSeries, varAndCvar, primaryConfidence]);

  if (!varAndCvar || varAndCvar.status !== 'available' || bins.length === 0) {
    return (
      <div className="neu-card p-5 min-h-[290px] flex flex-col justify-center items-center text-center gap-2">
        <BarChart3 className="h-5 w-5 text-slate-400" />
        <h3 className="text-sm font-bold text-slate-800">Return Distribution</h3>
        <p className="text-xs text-slate-600 max-w-sm">
          {varAndCvar?.status_reason || 'Insufficient historical returns to construct return distribution.'}
        </p>
      </div>
    );
  }

  const width = 840;
  const height = 260;
  const pad = { top: 28, right: 24, bottom: 44, left: 48 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const maxCount = Math.max(1, ...bins.map((b) => b.count));
  const minX = bins[0].low;
  const maxX = bins[bins.length - 1].high;
  const xSpan = maxX - minX || 1;
  const toX = (val) => pad.left + ((val - minX) / xSpan) * plotW;
  const barW = Math.max(plotW / bins.length - 3, 6);
  const confLabel = primaryConfidence === 99 ? '99%' : '95%';

  return (
    <div className="neu-card p-5 space-y-3 relative">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-300/70 pb-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900">Return Distribution ({confLabel} Tail Risk)</h3>
          <p className="text-xs text-slate-600 mt-0.5">
            Shows how often daily gains (green, right) vs daily losses (red/amber, left) occurred. Wider bars mean bigger swings.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono shrink-0">
          {varCutoff !== null && (
            <span className="px-2.5 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-amber-800 font-semibold">
              VaR {confLabel}: {(-varCutoff).toFixed(2)}%
            </span>
          )}
          {cvarLoss !== null && (
            <span className="px-2.5 py-0.5 rounded-full bg-red-50 border border-red-200 text-red-800 font-semibold">
              CVaR: {(-cvarLoss).toFixed(2)}%
            </span>
          )}
        </div>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="risk-pdf-chart w-full h-auto block"
        onMouseLeave={() => setHoverBinIdx(null)}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((frac, idx) => {
          const y = pad.top + (1 - frac) * plotH;
          const cnt = Math.round(frac * maxCount);
          return (
            <g key={idx}>
              <line x1={pad.left} y1={y} x2={width - pad.right} y2={y} stroke="#CBD5E1" strokeDasharray="3 4" />
              <text x={pad.left - 8} y={y + 4} textAnchor="end" fontSize="10" fill="#475569" fontFamily="monospace">
                {cnt}
              </text>
            </g>
          );
        })}

        {bins.map((b) => {
          const bx = pad.left + b.idx * (plotW / bins.length) + 1.5;
          const bh = (b.count / maxCount) * plotH;
          const by = pad.top + plotH - bh;
          const fill = b.isTail ? '#DC2626' : b.center < 0 ? '#D97706' : '#0D9488';
          const isHover = hoverBinIdx === b.idx;
          return (
            <rect
              key={b.idx}
              x={bx}
              y={by}
              width={barW}
              height={Math.max(bh, 1)}
              rx="3"
              fill={fill}
              fillOpacity={isHover ? 1 : 0.85}
              stroke={isHover ? '#0F172A' : 'none'}
              strokeWidth={isHover ? 1.5 : 0}
              className="cursor-pointer"
              onMouseEnter={() => setHoverBinIdx(b.idx)}
            />
          );
        })}

        {minX < 0 && maxX > 0 && (
          <line x1={toX(0)} y1={pad.top} x2={toX(0)} y2={pad.top + plotH} stroke="#475569" strokeWidth="1" />
        )}

        {varCutoff !== null && varCutoff >= minX && varCutoff <= maxX && (
          <g>
            <line x1={toX(varCutoff)} y1={pad.top} x2={toX(varCutoff)} y2={pad.top + plotH} stroke="#B45309" strokeWidth="2" strokeDasharray="4 3" />
            <text x={toX(varCutoff)} y={pad.top - 7} textAnchor="middle" fontSize="10" fontWeight="bold" fill="#B45309" fontFamily="monospace">
              VaR {confLabel}
            </text>
          </g>
        )}

        {cvarLoss !== null && cvarLoss >= minX && cvarLoss <= maxX && (
          <g>
            <line x1={toX(cvarLoss)} y1={pad.top} x2={toX(cvarLoss)} y2={pad.top + plotH} stroke="#991B1B" strokeWidth="2" strokeDasharray="2 3" />
            <text x={Math.max(pad.left + 20, toX(cvarLoss) - 8)} y={pad.top + 12} textAnchor="end" fontSize="10" fontWeight="bold" fill="#991B1B" fontFamily="monospace">
              CVaR
            </text>
          </g>
        )}

        <text x={pad.left} y={height - 14} textAnchor="start" fontSize="10" fill="#B91C1C" fontFamily="monospace">
          Losses ({minX.toFixed(1)}%)
        </text>
        {minX < 0 && maxX > 0 && (
          <text x={toX(0)} y={height - 14} textAnchor="middle" fontSize="10" fill="#475569" fontFamily="monospace">
            0.0%
          </text>
        )}
        <text x={width - pad.right} y={height - 14} textAnchor="end" fontSize="10" fill="#0F766E" fontFamily="monospace">
          Gains (+{maxX.toFixed(1)}%)
        </text>
      </svg>

      {hoverBinIdx !== null && bins[hoverBinIdx] && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white border border-slate-300 px-3 py-1.5 text-xs font-mono text-slate-800 shadow-sm">
          <span>
            Daily Return Range: <strong>{bins[hoverBinIdx].low.toFixed(2)}% to {bins[hoverBinIdx].high.toFixed(2)}%</strong>
          </span>
          <span>
            Trading Days: <strong>{bins[hoverBinIdx].count}</strong>
          </span>
        </div>
      )}
    </div>
  );
}
