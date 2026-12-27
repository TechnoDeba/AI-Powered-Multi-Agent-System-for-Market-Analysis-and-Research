import React from 'react';
import { Flame, Info } from 'lucide-react';

export default function StressTestPanel({ stressTest, loading = false, error = null }) {
  if (loading && !stressTest) {
    return (
      <section className="neu-card p-5 text-xs font-mono text-slate-600">
        Computing hypothetical stress scenarios...
      </section>
    );
  }
  if (error && !stressTest) {
    return (
      <section className="neu-card p-5 text-xs text-red-700">
        Stress test unavailable: {error}
      </section>
    );
  }
  if (!stressTest) return null;

  const extremes = stressTest.historical_extremes || {};

  return (
    <section className="neu-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-3">
        <div className="flex items-center gap-2">
          <Flame className="h-4 w-4 text-orange-600" />
          <div>
            <h3 className="text-base font-bold text-slate-900">Market Stress Testing</h3>
            <p className="text-xs text-slate-600">
              Hypothetical what-if scenarios using historical Beta — not market predictions.
            </p>
          </div>
        </div>
        <span className="px-2.5 py-0.5 rounded-full border border-amber-300 bg-amber-50 text-amber-900 text-xs font-mono font-semibold">
          Hypothetical Simulation — Not a Prediction
        </span>
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50/70 px-3.5 py-2 text-xs text-slate-700">
        <Info className="h-4 w-4 shrink-0 text-blue-600 mt-0.5" />
        <span>{stressTest.is_hypothetical_warning}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 grid grid-cols-1 sm:grid-cols-3 gap-3.5">
          {(stressTest.scenarios || []).map((sc) => {
            const avail = sc.status === 'available' && sc.estimated_stock_impact_pct !== null;
            return (
              <div key={sc.scenario_id} className="neu-inset p-4 space-y-2.5 flex flex-col justify-between">
                <div>
                  <div className="text-[11px] font-mono uppercase text-slate-500">Scenario</div>
                  <div className="text-sm font-bold text-slate-900 mt-0.5">
                    Market decline of {Math.abs(sc.market_shock_pct)}%
                  </div>
                </div>

                <div>
                  <div className="text-[11px] font-mono uppercase text-slate-500">Estimated Impact</div>
                  <div className={`text-2xl font-extrabold font-mono mt-0.5 ${avail ? 'text-red-700' : 'text-slate-500 text-base'}`}>
                    {avail ? `${sc.estimated_stock_impact_pct.toFixed(2)}%` : 'Unavailable'}
                  </div>
                </div>

                <div className="text-xs text-slate-700 border-t border-slate-300/60 pt-2 leading-snug">
                  <span className="text-[10px] font-mono uppercase text-slate-500 block mb-0.5">Explanation</span>
                  {avail
                    ? `With Beta ${sc.beta_used.toFixed(2)}, a ${Math.abs(sc.market_shock_pct)}% index drop implies roughly a ${Math.abs(sc.estimated_stock_impact_pct).toFixed(1)}% move.`
                    : sc.status_reason || 'Beta unavailable for hypothetical simulation.'}
                </div>
              </div>
            );
          })}
        </div>

        <div className="lg:col-span-4 neu-inset p-4 space-y-3">
          <h4 className="text-xs font-mono font-bold uppercase text-slate-700">
            Actual Past Worst Drops ({stressTest.period?.toUpperCase()})
          </h4>
          <div className="space-y-2 text-xs font-mono">
            <div className="flex justify-between gap-2">
              <span className="text-slate-600">Worst 1-Day Loss:</span>
              <strong className="text-red-700">
                {extremes.worst_1day_loss_pct !== null && extremes.worst_1day_loss_pct !== undefined
                  ? `${extremes.worst_1day_loss_pct.toFixed(2)}% (${extremes.worst_1day_date || 'N/A'})`
                  : 'Unavailable'}
              </strong>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-600">Worst 5-Day Loss:</span>
              <strong className="text-red-700">
                {extremes.worst_5day_loss_pct !== null && extremes.worst_5day_loss_pct !== undefined
                  ? `${extremes.worst_5day_loss_pct.toFixed(2)}% (${extremes.worst_5day_end_date || 'N/A'})`
                  : 'Unavailable'}
              </strong>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-600">Peak-to-Trough Drop:</span>
              <strong className="text-slate-900">
                {extremes.max_drawdown_pct !== null && extremes.max_drawdown_pct !== undefined
                  ? `${extremes.max_drawdown_pct.toFixed(2)}%`
                  : 'Unavailable'}
              </strong>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
