import React from 'react';
import { ShieldAlert, ShieldCheck, Info } from 'lucide-react';

const CLASSIFICATION_STYLES = {
  'Very Low Risk': {
    badge: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    stroke: '#059669',
    text: 'text-emerald-700',
    guide: 'Price moves have been unusually calm with minimal historical drops compared to typical equities.',
  },
  'Low Risk': {
    badge: 'bg-teal-50 text-teal-800 border-teal-200',
    stroke: '#0D9488',
    text: 'text-teal-700',
    guide: 'Relatively steady historical behavior with controlled drawdowns and moderate market sensitivity.',
  },
  'Moderate Risk': {
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    stroke: '#D97706',
    text: 'text-amber-700',
    guide: 'Normal stock-market risk: expect noticeable ups and downs, periodic pullbacks, and market sensitivity.',
  },
  'High Risk': {
    badge: 'bg-orange-50 text-orange-800 border-orange-200',
    stroke: '#EA580C',
    text: 'text-orange-700',
    guide: 'Elevated risk: larger daily swings, deeper historical drops, or sharper tail losses than average.',
  },
  'Very High Risk': {
    badge: 'bg-red-50 text-red-800 border-red-200',
    stroke: '#DC2626',
    text: 'text-red-700',
    guide: 'Severe historical volatility and drawdown risk; position sizing and downside protection matter.',
  },
  Unavailable: {
    badge: 'bg-slate-100 text-slate-700 border-slate-300',
    stroke: '#94A3B8',
    text: 'text-slate-600',
    guide: 'Not enough valid trading days to calculate a reliable risk score (minimum 30 observations required).',
  },
};

export default function RiskScoreOverviewCard({ analysis }) {
  if (!analysis) return null;
  const {
    score,
    explanation,
    ticker,
    company_name,
    exchange,
    currency,
    period,
    benchmark_ticker,
    risk_free_rate_annual_pct,
  } = analysis;

  const isAvailable = score?.status === 'available' && typeof score?.overall_risk_score === 'number';
  const classification = score?.risk_classification || 'Unavailable';
  const style = CLASSIFICATION_STYLES[classification] || CLASSIFICATION_STYLES.Unavailable;
  const availableCount = score?.available_factors?.length || 0;
  const totalCount = score?.pillars?.length || 6;

  const numericScore = isAvailable ? Math.min(100, Math.max(0, score.overall_risk_score)) : 0;
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (numericScore / 100) * circumference;

  return (
    <section className="neu-card p-5 sm:p-6 space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-300/70 pb-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg sm:text-xl font-bold text-slate-900">
              {company_name || ticker} ({ticker})
            </h2>
            <span className="px-2 py-0.5 rounded-lg text-xs font-mono font-semibold bg-blue-50 text-blue-700 border border-blue-200">
              {exchange || 'EQUITY'} · {currency || 'USD'}
            </span>
            <span className="px-2 py-0.5 rounded-lg text-xs font-mono font-semibold bg-slate-100 text-slate-700 border border-slate-300">
              Historical Only · Excludes ML Forecasts
            </span>
          </div>
          <p className="text-xs font-mono text-slate-600">
            Analysis Period: <strong className="text-slate-900">{period?.toUpperCase()}</strong> · Benchmark:{' '}
            <strong className="text-slate-900">{benchmark_ticker}</strong> · Risk-Free Rate:{' '}
            <strong className="text-slate-900">{risk_free_rate_annual_pct}%</strong>
          </p>
        </div>

        <span className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border text-xs font-bold self-start lg:self-auto ${style.badge}`}>
          {isAvailable && score.overall_risk_score <= 40 ? (
            <ShieldCheck className="h-4 w-4" />
          ) : (
            <ShieldAlert className="h-4 w-4" />
          )}
          <span>{classification}</span>
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        <div className="lg:col-span-4 neu-inset p-4 flex items-center gap-4">
          <div className="relative h-32 w-32 shrink-0 flex items-center justify-center">
            <svg viewBox="0 0 128 128" className="h-32 w-32 -rotate-90">
              <circle cx="64" cy="64" r={radius} fill="none" stroke="#CBD5E1" strokeWidth="10" />
              {isAvailable && (
                <circle
                  cx="64"
                  cy="64"
                  r={radius}
                  fill="none"
                  stroke={style.stroke}
                  strokeWidth="10"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={dashOffset}
                  className="transition-all duration-500"
                />
              )}
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
              <span className={`text-2xl font-extrabold font-mono ${style.text}`}>
                {isAvailable ? numericScore.toFixed(1) : 'N/A'}
              </span>
              <span className="text-[10px] font-mono uppercase text-slate-600">
                {isAvailable ? 'of 100' : 'Unavailable'}
              </span>
            </div>
          </div>

          <div className="space-y-1 text-xs">
            <div className="font-mono uppercase tracking-wider text-slate-600 font-semibold">
              Overall Risk Score
            </div>
            <div className={`text-sm font-bold ${style.text}`}>{classification}</div>
            <div className="text-slate-600 font-mono">
              Coverage: <strong className="text-slate-900">{score?.coverage_pct?.toFixed?.(1) ?? 0}%</strong>
            </div>
            <div className="text-slate-600 font-mono">
              Pillars: <strong className="text-slate-900">{availableCount}/{totalCount}</strong>
            </div>
          </div>
        </div>

        <div className="lg:col-span-8 space-y-2.5">
          <div className="rounded-xl bg-blue-50/80 border border-blue-200 px-3.5 py-2.5 text-xs sm:text-sm text-slate-800">
            <strong className="text-blue-700">Quick Takeaway: </strong>
            {style.guide}
          </div>
          <p className="text-sm font-medium text-slate-900 leading-relaxed">
            {explanation?.executive_summary || score?.status_reason || 'No executive summary available.'}
          </p>
          {explanation?.overall_risk_interpretation && (
            <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
              {explanation.overall_risk_interpretation}
            </p>
          )}
          {score?.reduced_coverage && score?.coverage_disclosure && (
            <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <Info className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
              <span>{score.coverage_disclosure}</span>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
