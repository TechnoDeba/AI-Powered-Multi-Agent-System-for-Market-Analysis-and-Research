import React from 'react';
import {
  Database,
  Calculator,
  Sparkles,
  ShieldCheck,
  ExternalLink,
  AlertTriangle,
  HelpCircle,
  CheckCircle2,
  Clock,
  Info,
} from 'lucide-react';
import Spinner from '../ui/Spinner';
import AlertBanner from '../ui/AlertBanner';

function formatVal(val) {
  if (val === null || val === undefined || val === '') return 'Unavailable';
  if (typeof val === 'boolean') return val ? 'Yes' : 'No';
  if (typeof val === 'number') return Number.isInteger(val) ? String(val) : val.toFixed(4).replace(/\.?0+$/, '');
  if (typeof val === 'object') return JSON.stringify(val);
  return String(val);
}

function MetricGroup({ title, items }) {
  if (!items || items.length === 0) return null;
  return (
    <div className="space-y-2">
      <h4 className="text-xs font-mono font-bold uppercase tracking-wide text-slate-700">{title}</h4>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
        {items.map((m, idx) => (
          <div key={`${title}-${idx}`} className="neu-inset p-3 space-y-1">
            <div className="flex items-start justify-between gap-2">
              <span className="text-xs font-semibold text-slate-800">{m.name}</span>
              <span
                className={`px-1.5 py-0.5 rounded text-[10px] font-mono uppercase font-bold border ${
                  m.status === 'available'
                    ? 'bg-teal-50 text-teal-800 border-teal-200'
                    : 'bg-amber-50 text-amber-800 border-amber-200'
                }`}
              >
                {m.status || 'available'}
              </span>
            </div>
            <div className="text-sm font-mono font-bold text-slate-900">
              {formatVal(m.value)}
              {m.unit ? <span className="text-xs font-normal text-slate-600 ml-1">{m.unit}</span> : null}
            </div>
            {m.notes && <p className="text-[11px] text-slate-600 leading-snug">{m.notes}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function StructuredReportSections({ report, loading, error, onRetry }) {
  if (loading) {
    return (
      <div className="neu-card p-6 flex items-center justify-center gap-3 text-sm text-slate-700">
        <Spinner className="h-5 w-5 text-blue-600" />
        <span>Loading Module 8 structured three-tier report...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="neu-card p-5 space-y-3">
        <AlertBanner variant="error" message={error} />
        {onRetry && (
          <button type="button" onClick={onRetry} className="btn-secondary text-xs px-3 py-1.5">
            Retry Loading Report
          </button>
        )}
      </div>
    );
  }

  if (!report) return null;

  const factual = report.factual_data || {};
  const calc = report.calculated_metrics || {};
  const interp = report.ai_interpretations || {};
  const sources = report.supporting_sources || [];
  const conflicts = report.conflicts || [];
  const missing = report.missing_information || [];
  const warnings = report.warnings || [];
  const limitations = report.data_limitations || [];
  const agentStatuses = report.agent_statuses || [];

  const profileEntries = Object.entries(factual.company_profile || {});
  const telemetryEntries = Object.entries(factual.market_telemetry || {});
  const newsItems = factual.verified_news_and_developments || [];
  const hasAnyCalc =
    (calc.dataset_quality?.length || 0) +
      (calc.fundamental_metrics?.length || 0) +
      (calc.technical_metrics?.length || 0) +
      (calc.risk_metrics?.length || 0) +
      (calc.stress_scenarios?.length || 0) >
    0;

  return (
    <div id="module8-structured-report" className="space-y-5">
      {/* Report Provenance Header */}
      <div className="neu-inset p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-blue-50 text-blue-800 border border-blue-200">
              MODULE 8 · STRUCTURED REPORT v{report.report_version || '1.0'}
            </span>
            <span className="text-sm font-bold text-slate-900">
              {report.company_name} ({report.ticker}) · {report.market} · {report.period}
            </span>
          </div>
          <p className="text-xs text-slate-600 mt-1">
            Generated from persisted Task #{report.task_id ?? 'N/A'} without rerunning analytical agents · {report.generated_at}
          </p>
        </div>
        <span
          className={`px-2.5 py-1 rounded-full text-xs font-mono font-bold uppercase border ${
            report.report_status === 'completed'
              ? 'bg-teal-50 text-teal-800 border-teal-200'
              : report.report_status === 'completed_with_gaps'
                ? 'bg-amber-50 text-amber-800 border-amber-200'
                : 'bg-red-50 text-red-800 border-red-200'
          }`}
        >
          {String(report.report_status || '').replace(/_/g, ' ')}
        </span>
      </div>

      {/* SECTION A: FACTUAL DATA */}
      <section className="neu-card p-5 space-y-4 border-l-4 border-l-blue-600">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-2.5">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-blue-700" />
            <h3 className="text-base font-bold text-slate-900">A. Factual Data</h3>
          </div>
          <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-blue-50 text-blue-800 border border-blue-200">
            DIRECTLY OBSERVED · NO TRANSFORMATION
          </span>
        </div>

        {(profileEntries.length > 0 || telemetryEntries.length > 0) && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="neu-inset p-3.5 space-y-2">
              <div className="text-xs font-mono font-bold uppercase text-slate-700">Company Overview</div>
              {profileEntries.length === 0 ? (
                <p className="text-xs text-slate-600">No company overview fields recorded.</p>
              ) : (
                <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
                  {profileEntries.map(([k, v]) => (
                    <React.Fragment key={k}>
                      <dt className="text-slate-600 capitalize">{k.replace(/_/g, ' ')}</dt>
                      <dd className="font-semibold text-slate-900 text-right break-words">{formatVal(v)}</dd>
                    </React.Fragment>
                  ))}
                </dl>
              )}
            </div>

            <div className="neu-inset p-3.5 space-y-2">
              <div className="text-xs font-mono font-bold uppercase text-slate-700">Market Prices & Telemetry</div>
              {telemetryEntries.length === 0 ? (
                <p className="text-xs text-slate-600">No market telemetry fields recorded.</p>
              ) : (
                <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
                  {telemetryEntries.map(([k, v]) => (
                    <React.Fragment key={k}>
                      <dt className="text-slate-600 capitalize">{k.replace(/_/g, ' ')}</dt>
                      <dd className="font-mono font-semibold text-slate-900 text-right break-words">{formatVal(v)}</dd>
                    </React.Fragment>
                  ))}
                </dl>
              )}
            </div>
          </div>
        )}

        {(factual.fundamental_facts?.length > 0 || factual.raw_observations?.length > 0) && (
          <div className="space-y-2">
            <h4 className="text-xs font-mono font-bold uppercase text-slate-700">Observed Financial Figures & Facts</h4>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-300 text-slate-600 font-mono uppercase">
                    <th className="py-2 pr-3">Fact</th>
                    <th className="py-2 pr-3">Observed Value</th>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2">Observed At</th>
                  </tr>
                </thead>
                <tbody>
                  {[...(factual.fundamental_facts || []), ...(factual.raw_observations || [])].map((f, i) => (
                    <tr key={`fact-${i}`} className="border-b border-slate-200/80 text-slate-800">
                      <td className="py-2 pr-3 font-semibold">{f.label}</td>
                      <td className="py-2 pr-3 font-mono font-bold text-slate-900">
                        {formatVal(f.value)} {f.unit || ''}
                      </td>
                      <td className="py-2 pr-3 text-slate-700">{f.source_provider || 'Persisted Module Output'}</td>
                      <td className="py-2 font-mono text-slate-600">{f.observed_at || 'Not provided'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div className="space-y-2">
          <h4 className="text-xs font-mono font-bold uppercase text-slate-700">Verified News & Official Developments</h4>
          {newsItems.length === 0 ? (
            <p className="text-xs text-slate-600">No verified news articles or corporate developments available for this task.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {newsItems.map((n, idx) => (
                <div key={`news-${idx}`} className="neu-inset p-3 space-y-1">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{n.title}</span>
                    {n.source_type && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-100 border border-slate-300 text-[10px] font-mono text-slate-700 shrink-0">
                        {n.source_type}
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600">
                    {n.published_at && <span className="font-mono">Published: {n.published_at}</span>}
                    {n.url && (
                      <a
                        href={n.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-blue-700 hover:text-blue-900 font-semibold underline"
                      >
                        <span>Source Link</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* SECTION B: CALCULATED METRICS */}
      <section className="neu-card p-5 space-y-4 border-l-4 border-l-teal-600">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-2.5">
          <div className="flex items-center gap-2">
            <Calculator className="h-4 w-4 text-teal-700" />
            <h3 className="text-base font-bold text-slate-900">B. Calculated Metrics</h3>
          </div>
          <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-teal-50 text-teal-800 border border-teal-200">
            DETERMINISTIC QUANTITATIVE ENGINES
          </span>
        </div>

        {!hasAnyCalc ? (
          <p className="text-xs text-slate-600">No calculated metrics were produced by the completed modules.</p>
        ) : (
          <div className="space-y-4">
            <MetricGroup title="Dataset Quality (Module 1)" items={calc.dataset_quality} />
            <MetricGroup title="Fundamental Ratios (Module 2)" items={calc.fundamental_metrics} />
            <MetricGroup title="Technical & ML Metrics (Modules 3–4)" items={calc.technical_metrics} />
            <MetricGroup title="Historical Risk Metrics (Module 6)" items={calc.risk_metrics} />
            <MetricGroup title="Hypothetical Stress Scenarios (Module 6)" items={calc.stress_scenarios} />
          </div>
        )}
      </section>

      {/* SECTION C: AI-GENERATED INTERPRETATIONS */}
      <section className="neu-card p-5 space-y-4 border-l-4 border-l-indigo-600">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-2.5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-700" />
            <h3 className="text-base font-bold text-slate-900">C. AI-Generated Interpretations</h3>
          </div>
          <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-indigo-50 text-indigo-800 border border-indigo-200">
            SYNTHESIZED INTERPRETATION · NOT VERIFIED FACT
          </span>
        </div>

        <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 px-3.5 py-2.5 flex items-start gap-2 text-xs text-indigo-950">
          <Info className="h-4 w-4 text-indigo-700 shrink-0 mt-0.5" />
          <span>
            Statements in this section are synthesized interpretations and outlooks derived from available evidence. They must not be treated as guaranteed future outcomes or directly observed facts.
          </span>
        </div>

        <div className="neu-inset p-4 space-y-2">
          <div className="text-xs font-mono font-bold uppercase text-slate-700">Executive Summary</div>
          <p className="text-sm text-slate-900 leading-relaxed">{interp.executive_summary}</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {interp.fundamental_narrative && (
            <div className="neu-inset p-3.5 space-y-1">
              <div className="text-xs font-bold text-slate-900">Fundamental Insight</div>
              <p className="text-xs text-slate-700 leading-relaxed">{interp.fundamental_narrative}</p>
            </div>
          )}
          {interp.technical_and_ml_outlook && (
            <div className="neu-inset p-3.5 space-y-1">
              <div className="text-xs font-bold text-slate-900">Technical & ML Forecast Outlook</div>
              <p className="text-xs text-slate-700 leading-relaxed">{interp.technical_and_ml_outlook}</p>
            </div>
          )}
          {interp.news_sentiment_interpretation && (
            <div className="neu-inset p-3.5 space-y-1">
              <div className="text-xs font-bold text-slate-900">News & Sentiment Interpretation</div>
              <p className="text-xs text-slate-700 leading-relaxed">{interp.news_sentiment_interpretation}</p>
            </div>
          )}
          {interp.risk_interpretation && (
            <div className="neu-inset p-3.5 space-y-1">
              <div className="text-xs font-bold text-slate-900">Risk Explanation</div>
              <p className="text-xs text-slate-700 leading-relaxed">{interp.risk_interpretation}</p>
            </div>
          )}
        </div>

        {interp.items?.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-xs font-mono font-bold uppercase text-slate-700">Module Interpretation Details</h4>
            <div className="space-y-2">
              {interp.items.map((item, idx) => (
                <div key={`interp-${idx}`} className="neu-inset p-3 space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{item.topic}</span>
                    <div className="flex items-center gap-1.5">
                      {item.classification_or_tier && (
                        <span className="px-2 py-0.5 rounded bg-slate-100 border border-slate-300 text-[10px] font-mono font-semibold text-slate-800">
                          {item.classification_or_tier}
                        </span>
                      )}
                      {item.is_forecast && (
                        <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-[10px] font-mono font-bold text-amber-800">
                          FORECAST OUTLOOK
                        </span>
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">{item.interpretation}</p>
                  {item.limitations?.length > 0 && (
                    <ul className="list-disc list-inside text-[11px] text-slate-600 pt-0.5">
                      {item.limitations.map((lim, li) => (
                        <li key={li}>{lim}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="neu-inset p-4 space-y-1.5 border border-indigo-200/70">
          <div className="text-xs font-mono font-bold uppercase text-indigo-900">Final Research Conclusion</div>
          <p className="text-sm font-medium text-slate-900 leading-relaxed">{interp.final_conclusion}</p>
        </div>
      </section>

      {/* SECTION D: EVIDENCE, SOURCES, CONFLICTS & RELIABILITY */}
      <section className="neu-card p-5 space-y-4 border-l-4 border-l-slate-700">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-2.5">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-slate-800" />
            <h3 className="text-base font-bold text-slate-900">D. Evidence, Sources & Reliability</h3>
          </div>
          <span className="text-xs font-mono text-slate-600">
            {sources.length} source(s) · {conflicts.length} conflict(s) · {missing.length} missing section(s)
          </span>
        </div>

        {/* Supporting Sources */}
        <div className="space-y-2">
          <h4 className="text-xs font-mono font-bold uppercase text-slate-700">Supporting Sources & Timestamps</h4>
          {sources.length === 0 ? (
            <p className="text-xs text-slate-600">No source attribution records available.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-300 text-slate-600 font-mono uppercase">
                    <th className="py-2 pr-3">Provider</th>
                    <th className="py-2 pr-3">Title / Feed</th>
                    <th className="py-2 pr-3">Published</th>
                    <th className="py-2 pr-3">Retrieved</th>
                    <th className="py-2">URL</th>
                  </tr>
                </thead>
                <tbody>
                  {sources.map((s) => (
                    <tr key={s.source_id} className="border-b border-slate-200/80 text-slate-800">
                      <td className="py-2 pr-3 font-semibold">{s.provider_or_organization}</td>
                      <td className="py-2 pr-3">{s.title}</td>
                      <td className="py-2 pr-3 font-mono text-slate-600">{s.published_at || 'Not provided'}</td>
                      <td className="py-2 pr-3 font-mono text-slate-600">{s.retrieved_at || 'Not provided'}</td>
                      <td className="py-2">
                        {s.url ? (
                          <a
                            href={s.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-blue-700 hover:text-blue-900 font-semibold underline break-all"
                          >
                            <span>Open</span>
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        ) : (
                          <span className="text-slate-500">Not provided</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Conflicts & Missing Info */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="space-y-2">
            <h4 className="text-xs font-mono font-bold uppercase text-slate-700 flex items-center gap-1.5">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
              <span>Conflicts & Uncertainty ({conflicts.length})</span>
            </h4>
            {conflicts.length === 0 ? (
              <p className="text-xs text-slate-600">No conflicting findings detected.</p>
            ) : (
              conflicts.map((c) => (
                <div key={c.conflict_id} className="neu-inset p-3 space-y-1 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{c.title}</span>
                    <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 text-[10px] font-mono uppercase font-bold">
                      {c.severity}
                    </span>
                  </div>
                  <p className="text-slate-700">{c.explanation}</p>
                  <div className="font-mono text-[11px] text-slate-600">
                    <div>A: {c.signal_a}</div>
                    <div>B: {c.signal_b}</div>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="space-y-2">
            <h4 className="text-xs font-mono font-bold uppercase text-slate-700 flex items-center gap-1.5">
              <HelpCircle className="h-3.5 w-3.5 text-red-600" />
              <span>Missing Information ({missing.length})</span>
            </h4>
            {missing.length === 0 ? (
              <p className="text-xs text-slate-600">All requested modules returned available outputs.</p>
            ) : (
              missing.map((m, i) => (
                <div key={`m8-miss-${i}`} className="neu-inset p-3 space-y-1 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{m.section}</span>
                    <span className="px-2 py-0.5 rounded bg-red-50 border border-red-200 text-red-800 text-[10px] font-mono uppercase font-bold">
                      {m.status}
                    </span>
                  </div>
                  <p className="text-slate-700">{m.reason}</p>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Agent Execution Statuses */}
        {agentStatuses.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-xs font-mono font-bold uppercase text-slate-700">Agent Execution Statuses</h4>
            <div className="flex flex-wrap gap-2">
              {agentStatuses.map((s) => (
                <span
                  key={s.agent_id}
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs font-mono ${
                    s.status === 'completed'
                      ? 'bg-teal-50 text-teal-800 border-teal-200'
                      : s.status === 'failed' || s.status === 'unavailable'
                        ? 'bg-red-50 text-red-800 border-red-200'
                        : 'bg-slate-100 text-slate-700 border-slate-300'
                  }`}
                >
                  {s.status === 'completed' ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <Clock className="h-3.5 w-3.5" />
                  )}
                  <span>
                    {s.module_name || s.agent_id}: {String(s.status).toUpperCase()}
                  </span>
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Warnings & Data Limitations */}
        {(warnings.length > 0 || limitations.length > 0) && (
          <div className="rounded-xl border border-slate-300 bg-slate-100/80 p-3.5 space-y-1 text-xs text-slate-700">
            <div className="font-mono font-bold uppercase text-slate-800">Warnings & Data Limitations</div>
            {warnings.map((w, i) => (
              <div key={`m8-w-${i}`}>• {w}</div>
            ))}
            {limitations.map((l, i) => (
              <div key={`m8-l-${i}`} className="text-slate-600">• {l}</div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
