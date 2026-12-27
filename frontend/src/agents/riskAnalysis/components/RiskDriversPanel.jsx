import React from 'react';
import { AlertTriangle, CheckCircle2, FileText, HelpCircle } from 'lucide-react';

export default function RiskDriversPanel({ explanation }) {
  if (!explanation) return null;

  const drivers = explanation.primary_risk_drivers || [];
  const positives = explanation.positive_signals || [];
  const missing = explanation.missing_data_disclosures || [];

  return (
    <section className="neu-card p-5 space-y-5">
      <div className="flex items-center gap-2 border-b border-slate-300/70 pb-3">
        <FileText className="h-4 w-4 text-blue-600" />
        <div>
          <h3 className="text-base font-bold text-slate-900">Main Risk Drivers</h3>
          <p className="text-xs text-slate-600">
            Plain-language breakdown of what raises risk, what lowers risk, and what could not be measured.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Higher-Risk Factors */}
        <div className="space-y-3">
          <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-red-700 flex items-center gap-1.5">
            <AlertTriangle className="h-3.5 w-3.5" />
            <span>Higher-Risk Factors</span>
          </h4>
          {drivers.length > 0 ? (
            drivers.map((d, idx) => (
              <div key={idx} className="neu-inset p-3.5 space-y-1.5 border border-red-200/70">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900">{d.factor}</span>
                  <span className="text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200 shrink-0">
                    {d.severity} · {d.metric_value}
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{d.explanation}</p>
              </div>
            ))
          ) : (
            <div className="neu-inset p-4 text-xs text-slate-600">
              No elevated quantitative risk drivers detected in this lookback window.
            </div>
          )}
        </div>

        {/* Lower-Risk Factors */}
        <div className="space-y-3">
          <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-teal-700 flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5" />
            <span>Lower-Risk Factors</span>
          </h4>
          {positives.length > 0 ? (
            positives.map((p, idx) => (
              <div key={idx} className="neu-inset p-3.5 space-y-1.5 border border-teal-200/70">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900">{p.factor}</span>
                  <span className="text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-200 shrink-0">
                    {p.metric_value}
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{p.explanation}</p>
              </div>
            ))
          ) : (
            <div className="neu-inset p-4 text-xs text-slate-600">
              No metrics fell into low-risk bands for this lookback window.
            </div>
          )}
        </div>

        {/* Insufficient or Unavailable Information */}
        <div className="space-y-3">
          <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-amber-700 flex items-center gap-1.5">
            <HelpCircle className="h-3.5 w-3.5" />
            <span>Insufficient / Unavailable</span>
          </h4>
          {missing.length > 0 ? (
            missing.map((msg, idx) => (
              <div key={idx} className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 leading-relaxed">
                {msg}
              </div>
            ))
          ) : (
            <div className="neu-inset p-4 text-xs text-slate-600">
              All core statistical risk factors had sufficient data in this window.
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-3 border-t border-slate-300/70 text-xs">
        <div className="space-y-1.5">
          <h5 className="font-mono font-bold uppercase text-slate-700">Methodology Assumptions</h5>
          <ul className="list-disc pl-4 space-y-1 text-slate-600">
            {(explanation.assumptions || []).map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </div>
        <div className="space-y-1.5">
          <h5 className="font-mono font-bold uppercase text-slate-700">Limitations &amp; Disclosures</h5>
          <ul className="list-disc pl-4 space-y-1 text-slate-600">
            {(explanation.limitations || []).map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        </div>
      </div>

      {explanation.financial_disclaimer && (
        <div className="rounded-xl border border-slate-300 bg-slate-100/80 px-4 py-2.5 text-xs text-slate-700 font-medium">
          {explanation.financial_disclaimer}
        </div>
      )}
    </section>
  );
}
