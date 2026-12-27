import React from 'react';
import { Layers } from 'lucide-react';

const PILLAR_EXPLANATIONS = {
  historical_volatility: 'Measures how strongly daily prices fluctuate compared to calm equities.',
  tail_loss: 'Captures worst-case 1-day drop severity using historical VaR and CVaR.',
  maximum_drawdown: 'Reflects the deepest historical peak-to-trough decline in the period.',
  market_sensitivity: 'Shows how aggressively the stock amplifies market downturns (Beta & downside capture).',
  risk_adjusted: 'Checks whether historical returns compensated investors for the risk taken (Sharpe & Sortino).',
  fundamental_qualitative: 'Incorporates balance-sheet strength, news sentiment, and filing conflicts when available.',
};

export default function RiskPillarBreakdown({ score }) {
  if (!score?.pillars?.length) return null;

  return (
    <section className="neu-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-3">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-blue-600" />
          <div>
            <h3 className="text-base font-bold text-slate-900">Why Is This Stock Risky? (6 Risk Pillars)</h3>
            <p className="text-xs text-slate-600">
              Each pillar has a maximum weight; actual contribution equals Pillar Score × Applied Weight.
            </p>
          </div>
        </div>
        <span className="text-xs font-mono text-slate-600 bg-slate-100 border border-slate-300 px-3 py-1 rounded-full">
          Weight Coverage: <strong className="text-slate-900">{score.coverage_pct?.toFixed?.(1) ?? 0}%</strong>
        </span>
      </div>

      <div className="space-y-3">
        {score.pillars.map((p) => {
          const ok = p.status === 'available' && p.raw_score !== null;
          const rawScore = ok ? Math.min(100, Math.max(0, p.raw_score)) : 0;
          const barColor =
            rawScore <= 40 ? 'bg-teal-600' : rawScore <= 60 ? 'bg-amber-500' : 'bg-red-600';
          const scoreText =
            rawScore <= 40 ? 'text-teal-700' : rawScore <= 60 ? 'text-amber-700' : 'text-red-700';

          return (
            <div key={p.pillar_id} className="neu-inset p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-bold text-slate-900">{p.pillar_name}</span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-300">
                    Base Weight: {(p.base_weight * 100).toFixed(0)}%
                    {Math.abs(p.applied_weight - p.base_weight) > 0.001 &&
                      ` (Applied: ${(p.applied_weight * 100).toFixed(1)}%)`}
                  </span>
                </div>

                <div className="flex items-center gap-3 text-xs font-mono">
                  {ok ? (
                    <>
                      <span className="text-slate-600">
                        Pillar Score: <strong className={scoreText}>{p.raw_score.toFixed(1)}/100</strong>
                      </span>
                      <span className="px-2 py-0.5 rounded bg-blue-50 border border-blue-200 text-blue-700 font-bold">
                        +{p.weighted_contribution?.toFixed(2) ?? '0.00'} pts
                      </span>
                    </>
                  ) : (
                    <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800">
                      {p.status === 'insufficient_data' ? 'Insufficient Data' : 'Unavailable'}
                    </span>
                  )}
                </div>
              </div>

              <div className="w-full h-2.5 rounded-full bg-slate-200 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${ok ? barColor : 'bg-slate-400'}`}
                  style={{ width: `${ok ? rawScore : 0}%` }}
                />
              </div>

              <p className="text-xs text-slate-600">
                {ok
                  ? PILLAR_EXPLANATIONS[p.pillar_id] || 'Weighted quantitative risk pillar.'
                  : p.status_reason || 'Insufficient data to score this pillar.'}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
