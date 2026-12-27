import React, { useState } from 'react';
import { Info } from 'lucide-react';

function StatusChip({ status }) {
  const map = {
    available: 'bg-teal-50 text-teal-800 border-teal-200',
    insufficient_data: 'bg-amber-50 text-amber-800 border-amber-200',
    unavailable: 'bg-slate-100 text-slate-700 border-slate-300',
  };
  const labels = {
    available: 'Available',
    insufficient_data: 'Insufficient Data',
    unavailable: 'Unavailable',
  };
  return (
    <span className={`px-2 py-0.5 rounded-md border text-[11px] font-mono font-semibold shrink-0 ${map[status] || map.unavailable}`}>
      {labels[status] || 'Unavailable'}
    </span>
  );
}

export default function RiskMetricCards({ metrics, primaryConfidence = 95 }) {
  const [openTip, setOpenTip] = useState(null);
  if (!metrics) return null;

  const vol = metrics.volatility || {};
  const vc = metrics.var_and_cvar || {};
  const dd = metrics.drawdown || {};
  const bc = metrics.beta_and_correlation || {};
  const ra = metrics.risk_adjusted || {};
  const dr = metrics.downside_risk || {};
  const varEst = primaryConfidence === 99 ? vc.var_99 : vc.var_95;
  const confLabel = primaryConfidence === 99 ? '99%' : '95%';

  const cards = [
    {
      label: 'Volatility',
      techName: 'Annualized Volatility',
      value: vol.status === 'available' && vol.annualized_volatility_pct !== null
        ? `${vol.annualized_volatility_pct.toFixed(2)}%`
        : 'Unavailable',
      sub: vol.status === 'available' && vol.daily_volatility_pct !== null
        ? `Daily swing: ±${vol.daily_volatility_pct.toFixed(2)}% · 252 trading days`
        : vol.status_reason || 'Insufficient observations',
      plain: 'Measures how wildly the stock price swings over a typical year.',
      tip: 'Higher volatility means bigger day-to-day price jumps up and down. Below 20% is calm; above 35% is volatile.',
      status: vol.status,
    },
    {
      label: `Value at Risk (VaR ${confLabel})`,
      techName: `1-Day Historical VaR (${confLabel})`,
      value: vc.status === 'available' && varEst?.historical_var_pct !== null
        ? `${varEst.historical_var_pct.toFixed(2)}%`
        : 'Unavailable',
      sub: vc.status === 'available' && varEst?.parametric_var_pct !== null
        ? `Parametric: ${varEst.parametric_var_pct.toFixed(2)}%`
        : vc.status_reason || 'Insufficient observations',
      plain: `Estimated 1-day loss threshold exceeded only ${100 - primaryConfidence}% of days.`,
      tip: `At ${confLabel} confidence, ${100 - primaryConfidence}% of trading days had losses worse than this percentage.`,
      status: vc.status,
    },
    {
      label: `Conditional VaR (CVaR ${confLabel})`,
      techName: `Expected Shortfall (${confLabel})`,
      value: vc.status === 'available' && varEst?.cvar_expected_shortfall_pct !== null
        ? `${varEst.cvar_expected_shortfall_pct.toFixed(2)}%`
        : 'Unavailable',
      sub: vc.status === 'available'
        ? `Average across ${varEst?.tail_observations_count ?? 0} worst day(s)`
        : vc.status_reason || 'Insufficient observations',
      plain: 'Average loss on the truly bad days beyond the VaR cutoff.',
      tip: 'While VaR shows where bad days start, CVaR averages how severe those worst days actually were.',
      status: vc.status,
    },
    {
      label: 'Maximum Drawdown',
      techName: 'Peak-to-Trough Decline',
      value: dd.status === 'available' && dd.max_drawdown_pct !== null
        ? `${dd.max_drawdown_pct.toFixed(2)}%`
        : 'Unavailable',
      sub: dd.status === 'available'
        ? `${dd.peak_date || 'N/A'} → ${dd.trough_date || 'N/A'} (${dd.recovered ? 'Recovered' : 'Unrecovered'})`
        : dd.status_reason || 'Insufficient observations',
      plain: 'Biggest drop from a historical peak to the lowest point after it.',
      tip: 'Shows the worst pain an investor who bought at the peak would have experienced before recovery.',
      status: dd.status,
    },
    {
      label: 'Beta',
      techName: `Beta vs ${bc.benchmark_ticker || 'Benchmark'}`,
      value: bc.status === 'available' && bc.beta !== null
        ? bc.beta.toFixed(2)
        : 'Unavailable',
      sub: bc.status === 'available'
        ? `Aligned over ${bc.aligned_return_observations} trading days`
        : bc.status_reason || 'Benchmark unavailable',
      plain: 'How strongly this stock moves compared to the overall market.',
      tip: 'Beta = 1 moves with the market; < 1 is gentler; > 1 amplifies both market rallies and market drops.',
      status: bc.status,
    },
    {
      label: 'Sharpe Ratio',
      techName: 'Annualized Sharpe Ratio',
      value: ra.sharpe_status === 'available' && ra.sharpe_ratio !== null
        ? ra.sharpe_ratio.toFixed(2)
        : 'Unavailable',
      sub: ra.sharpe_status === 'available'
        ? `Ann. Return: ${ra.annualized_return_pct?.toFixed(2)}% | Rf: ${ra.risk_free_rate_annual_pct?.toFixed(2)}%`
        : ra.sharpe_status_reason || 'Undefined',
      plain: 'Return earned above a safe rate per unit of total price volatility.',
      tip: 'Above 1.0 means good reward for the risk taken; negative means it underperformed the safe risk-free rate.',
      status: ra.sharpe_status,
    },
    {
      label: 'Sortino Ratio',
      techName: 'Annualized Sortino Ratio',
      value: ra.sortino_status === 'available' && ra.sortino_ratio !== null
        ? ra.sortino_ratio.toFixed(2)
        : 'Unavailable',
      sub: ra.sortino_status === 'available'
        ? `Downside Dev: ${ra.annualized_downside_deviation_pct?.toFixed(2)}% (${ra.downside_observations_count} days)`
        : ra.sortino_status_reason || 'Undefined',
      plain: 'Reward earned per unit of harmful downside volatility only.',
      tip: 'Unlike Sharpe, Sortino ignores upside rallies and only penalizes drops below the minimum acceptable return.',
      status: ra.sortino_status,
    },
    {
      label: 'Correlation',
      techName: `Pearson Correlation vs ${bc.benchmark_ticker || 'Benchmark'}`,
      value: bc.status === 'available' && bc.pearson_correlation !== null
        ? bc.pearson_correlation.toFixed(2)
        : 'Unavailable',
      sub: bc.status === 'available' && bc.r_squared !== null
        ? `R² Market Link: ${(bc.r_squared * 100).toFixed(1)}%`
        : bc.status_reason || 'Benchmark unavailable',
      plain: 'How closely the stock’s daily moves track the broader market (-1 to +1).',
      tip: 'Near +1 means it usually rises and falls on the same days as the index; near 0 means independent moves.',
      status: bc.status,
    },
    {
      label: 'Downside Risk',
      techName: 'Annualized Downside Deviation',
      value: dr.status === 'available' && dr.annualized_downside_deviation_pct !== null
        ? `${dr.annualized_downside_deviation_pct.toFixed(2)}%`
        : 'Unavailable',
      sub: dr.status === 'available'
        ? `Neg days: ${dr.negative_day_ratio_pct?.toFixed(1) ?? 'N/A'}% · Worst 1D: ${dr.worst_1day_loss_pct?.toFixed(2) ?? 'N/A'}%`
        : dr.status_reason || 'Insufficient observations',
      plain: 'Focuses strictly on the size and frequency of negative losing days.',
      tip: 'Captures downside-only volatility alongside the worst single-day drop in the selected window.',
      status: dr.status,
    },
  ];

  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold uppercase tracking-wider text-slate-700 font-mono">
          Key Risk Metrics (9 Indicators)
        </h3>
        <span className="text-xs text-slate-600">Click any info icon for plain-English guidance</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((c) => {
          const isTipOpen = openTip === c.label;
          return (
            <div key={c.label} className="neu-card p-4 flex flex-col justify-between gap-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                    <span>{c.label}</span>
                    <button
                      type="button"
                      onClick={() => setOpenTip(isTipOpen ? null : c.label)}
                      className="text-slate-500 hover:text-blue-600 transition-colors"
                      title={c.tip}
                      aria-label={`Explain ${c.label}`}
                    >
                      <Info className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="text-[11px] font-mono text-slate-500">{c.techName}</div>
                </div>
                <StatusChip status={c.status} />
              </div>

              <div className={`text-2xl font-extrabold font-mono ${c.value === 'Unavailable' ? 'text-slate-500 text-lg' : 'text-slate-900'}`}>
                {c.value}
              </div>

              <div className="text-xs font-mono text-slate-600">{c.sub}</div>

              <p className="text-xs text-slate-700 border-t border-slate-300/60 pt-2 leading-snug">
                {c.plain}
              </p>

              {isTipOpen && (
                <div className="rounded-lg bg-blue-50 border border-blue-200 px-2.5 py-2 text-xs text-slate-800">
                  {c.tip}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
