import React, { useState, useMemo } from 'react';
import { TrendingDown } from 'lucide-react';
import { buildDiscontinuousLinePath, buildAreaPath, formatAxisDate } from '../../technicalAnalysis/components/chartUtils';

export default function DrawdownChart({ drawdown }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const series = useMemo(() => drawdown?.underwater_series || [], [drawdown]);

  if (!drawdown || drawdown.status !== 'available' || series.length < 2) {
    return (
      <div className="neu-card p-5 min-h-[290px] flex flex-col justify-center items-center text-center gap-2">
        <TrendingDown className="h-5 w-5 text-slate-400" />
        <h3 className="text-sm font-bold text-slate-800">Historical Drawdown</h3>
        <p className="text-xs text-slate-600 max-w-sm">
          {drawdown?.status_reason || 'Insufficient historical price observations to render drawdown curve.'}
        </p>
      </div>
    );
  }

  const width = 840;
  const height = 260;
  const pad = { top: 26, right: 24, bottom: 38, left: 58 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const minDD = Math.min(-1.0, ...series.map((p) => p.drawdown_pct));
  const yMin = Math.floor(minDD * 1.12);
  const yMax = 0.0;
  const span = Math.abs(yMax - yMin) || 1;
  const toY = (v) => pad.top + ((yMax - v) / span) * plotH;

  const pts = series.map((p, i) => ({
    ...p,
    x: pad.left + (i / Math.max(series.length - 1, 1)) * plotW,
    y: toY(p.drawdown_pct),
    value: p.drawdown_pct,
  }));

  const lineD = buildDiscontinuousLinePath(pts);
  const areaD = buildAreaPath(pts, pad.top);

  const troughPt = pts.find((p) => p.date === drawdown.trough_date) || null;
  const peakPt = pts.find((p) => p.date === drawdown.peak_date) || null;
  const activePt = hoverIdx !== null && pts[hoverIdx] ? pts[hoverIdx] : null;
  const yTicks = [0, yMin * 0.33, yMin * 0.66, yMin];
  const dateTicks = [0, Math.floor((pts.length - 1) / 2), pts.length - 1];

  return (
    <div className="neu-card p-5 space-y-3 relative">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-300/70 pb-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900">Historical Drawdown</h3>
          <p className="text-xs text-slate-600 mt-0.5">
            Shows how far the price fell below its previous peak (negative % = temporary loss from high).
          </p>
        </div>
        <span className="text-xs font-mono font-semibold text-red-700 bg-red-50 border border-red-200 px-2.5 py-0.5 rounded-full shrink-0">
          Max Drop: {drawdown.max_drawdown_pct?.toFixed(2)}%
        </span>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="risk-pdf-chart w-full h-auto block"
        onMouseLeave={() => setHoverIdx(null)}
      >
        {yTicks.map((v, idx) => (
          <g key={idx}>
            <line x1={pad.left} y1={toY(v)} x2={width - pad.right} y2={toY(v)} stroke="#CBD5E1" strokeDasharray="3 4" />
            <text x={pad.left - 8} y={toY(v) + 4} textAnchor="end" fontSize="10.5" fill="#475569" fontFamily="monospace">
              {v.toFixed(1)}%
            </text>
          </g>
        ))}

        <line x1={pad.left} y1={pad.top} x2={width - pad.right} y2={pad.top} stroke="#64748B" strokeWidth="1" />

        {areaD && <path d={areaD} fill="#DC2626" fillOpacity="0.16" />}
        {lineD && <path d={lineD} fill="none" stroke="#DC2626" strokeWidth="2.4" />}

        {peakPt && (
          <g>
            <circle cx={peakPt.x} cy={peakPt.y} r="4.5" fill="#0D9488" stroke="#FFFFFF" strokeWidth="1.5" />
            <text x={Math.min(width - 65, Math.max(pad.left + 20, peakPt.x))} y={Math.max(15, peakPt.y - 8)} textAnchor="middle" fontSize="10" fill="#0F766E" fontWeight="bold" fontFamily="monospace">
              Peak ({drawdown.peak_date})
            </text>
          </g>
        )}

        {troughPt && (
          <g>
            <circle cx={troughPt.x} cy={troughPt.y} r="5" fill="#B91C1C" stroke="#FFFFFF" strokeWidth="1.5" />
            <text x={Math.min(width - 75, Math.max(pad.left + 45, troughPt.x))} y={Math.min(height - 20, troughPt.y + 15)} textAnchor="middle" fontSize="10" fill="#B91C1C" fontWeight="bold" fontFamily="monospace">
              Lowest ({drawdown.max_drawdown_pct?.toFixed(1)}%)
            </text>
          </g>
        )}

        {activePt && (
          <g>
            <line x1={activePt.x} y1={pad.top} x2={activePt.x} y2={height - pad.bottom} stroke="#2563EB" strokeDasharray="3 3" />
            <circle cx={activePt.x} cy={activePt.y} r="4.5" fill="#2563EB" stroke="#FFFFFF" strokeWidth="1.5" />
          </g>
        )}

        {dateTicks.map((idx, i) => {
          const pt = pts[idx];
          if (!pt) return null;
          return (
            <text key={i} x={pt.x} y={height - 12} textAnchor="middle" fontSize="10" fill="#475569" fontFamily="monospace">
              {formatAxisDate(pt.date)}
            </text>
          );
        })}

        {pts.map((p, i) => {
          const w = Math.max(plotW / pts.length, 4);
          return (
            <rect
              key={`dd-hit-${i}`}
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
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white border border-slate-300 px-3 py-1.5 text-xs font-mono text-slate-800 shadow-sm">
          <span>Date: <strong>{activePt.date}</strong></span>
          <span>Close: <strong>{activePt.close.toFixed(2)}</strong></span>
          <span>Peak: <strong>{activePt.peak_close.toFixed(2)}</strong></span>
          <span className="text-red-700">Drawdown: <strong>{activePt.drawdown_pct.toFixed(2)}%</strong></span>
        </div>
      )}
    </div>
  );
}
