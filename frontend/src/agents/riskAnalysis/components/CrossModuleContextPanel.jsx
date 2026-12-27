import React from 'react';
import { Cpu } from 'lucide-react';

const STATUS_BADGE = {
  available: 'bg-teal-50 text-teal-800 border-teal-200',
  degraded: 'bg-amber-50 text-amber-800 border-amber-200',
  unavailable: 'bg-slate-100 text-slate-700 border-slate-300',
  skipped: 'bg-slate-100 text-slate-600 border-slate-300',
};

export default function CrossModuleContextPanel({ crossModuleContext }) {
  if (!crossModuleContext) return null;

  const modules = [
    crossModuleContext.dataset_validation,
    crossModuleContext.fundamental_analysis,
    crossModuleContext.technical_indicators,
    crossModuleContext.ml_forecast_context,
    crossModuleContext.news_and_sentiment,
  ].filter(Boolean);

  return (
    <section className="neu-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-3">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-blue-600" />
          <div>
            <h3 className="text-base font-bold text-slate-900">Additional Evidence (Modules 2–5)</h3>
            <p className="text-xs text-slate-600">
              Supporting context from other SAI ANALYSIS agents — ML forecasts stay strictly separated from historical risk scoring.
            </p>
          </div>
        </div>
      </div>

      <p className="text-xs text-slate-600 font-mono">
        {crossModuleContext.historical_vs_forecast_notice}
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
        {modules.map((m) => (
          <div key={m.module_id} className="neu-inset p-3.5 space-y-2">
            <div className="flex items-start justify-between gap-2">
              <span className="text-xs font-bold text-slate-900">{m.module_name}</span>
              <span className={`px-2 py-0.5 rounded border text-[10px] font-mono uppercase font-semibold shrink-0 ${STATUS_BADGE[m.status] || STATUS_BADGE.unavailable}`}>
                {m.status}
              </span>
            </div>

            {m.is_forecast && (
              <span className="inline-block text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-indigo-50 text-indigo-800 border border-indigo-200">
                ML Forecast · Excluded from Historical Risk
              </span>
            )}

            <p className="text-xs text-slate-700 leading-relaxed">
              {m.summary || m.warning || 'Information unavailable from this module.'}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}
