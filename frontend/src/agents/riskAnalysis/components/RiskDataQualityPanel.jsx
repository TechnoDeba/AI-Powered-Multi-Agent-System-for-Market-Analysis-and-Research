import React from 'react';
import { ShieldCheck, AlertTriangle } from 'lucide-react';

export default function RiskDataQualityPanel({ analysis }) {
  if (!analysis) return null;
  const hygiene = analysis.metrics?.hygiene || {};
  const warnings = analysis.warnings || [];
  const disclosures = analysis.explanation?.missing_data_disclosures || [];

  const validReturns = hygiene.valid_return_observations ?? 0;
  const minReq = 30;
  const preferred = 60;
  const pct = Math.min(100, Math.round((validReturns / preferred) * 100));
  const meetsMin = validReturns >= minReq;
  const meetsPref = validReturns >= preferred;

  return (
    <section className="neu-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-teal-600" />
          <div>
            <h3 className="text-base font-bold text-slate-900">Data Quality &amp; Sample Reliability</h3>
            <p className="text-xs text-slate-600">
              Statistical risk metrics need at least 30 return days (60+ preferred for stable estimates).
            </p>
          </div>
        </div>
        <span className="text-xs font-mono font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
          {hygiene.start_date || 'N/A'} → {hygiene.end_date || 'N/A'}
        </span>
      </div>

      <div className="neu-inset p-4 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
          <span className="text-slate-700">
            Available Return Observations: <strong className="text-slate-900 text-sm">{validReturns}</strong>
          </span>
          <span className={`px-2 py-0.5 rounded border font-semibold ${
            meetsPref
              ? 'bg-teal-50 text-teal-800 border-teal-200'
              : meetsMin
              ? 'bg-amber-50 text-amber-800 border-amber-200'
              : 'bg-red-50 text-red-700 border-red-200'
          }`}>
            {meetsPref
              ? 'Preferred Sample Met (60+)'
              : meetsMin
              ? 'Minimum Sample Met (30–59)'
              : 'Below Minimum (< 30 Required)'}
          </span>
        </div>

        <div className="w-full h-2.5 rounded-full bg-slate-200 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              meetsPref ? 'bg-teal-600' : meetsMin ? 'bg-amber-500' : 'bg-red-600'
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>

        <div className="flex justify-between text-[11px] font-mono text-slate-600">
          <span>0</span>
          <span>Minimum: 30 observations</span>
          <span>Preferred: 60+ observations</span>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
        <div className="neu-inset p-3">
          <span className="text-slate-600 block">Raw Rows</span>
          <strong className="text-sm text-slate-900">{hygiene.raw_observations ?? 0}</strong>
        </div>
        <div className="neu-inset p-3">
          <span className="text-slate-600 block">Valid Prices</span>
          <strong className="text-sm text-slate-900">{hygiene.valid_price_observations ?? 0}</strong>
        </div>
        <div className="neu-inset p-3">
          <span className="text-slate-600 block">Valid Returns</span>
          <strong className="text-sm text-teal-700">{validReturns}</strong>
        </div>
        <div className="neu-inset p-3">
          <span className="text-slate-600 block">Rejected Rows</span>
          <strong className="text-sm text-slate-900">{hygiene.invalid_observations_removed ?? 0}</strong>
        </div>
        <div className="neu-inset p-3">
          <span className="text-slate-600 block">Duplicates</span>
          <strong className="text-sm text-slate-900">{hygiene.duplicate_dates_removed ?? 0}</strong>
        </div>
        <div className="neu-inset p-3">
          <span className="text-slate-600 block">Unbridged Gaps</span>
          <strong className="text-sm text-amber-700">{hygiene.unbridged_return_breaks ?? 0}</strong>
        </div>
      </div>

      {(warnings.length > 0 || disclosures.length > 0) && (
        <div className="space-y-2 pt-1">
          <h4 className="text-xs font-mono font-bold uppercase text-slate-700 flex items-center gap-1.5">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
            <span>Missing Data &amp; Reliability Warnings</span>
          </h4>
          <ul className="space-y-1.5 text-xs text-amber-900">
            {[...new Set([...warnings, ...disclosures])].map((msg, idx) => (
              <li key={idx} className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5">
                {msg}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
