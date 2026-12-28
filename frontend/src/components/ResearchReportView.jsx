import React, { useState } from 'react';
import {
  FileText,
  Download,
  FileCode2,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  ExternalLink,
  Scale,
  Database,
  Calculator,
  Sparkles,
  Clock,
  Info,
} from 'lucide-react';

const ResearchReportView = ({
  data,
  loading,
  ticker,
  market,
  period,
  isDark,
  onGenerate,
  onDownloadPdf,
  onDownloadMarkdown,
}) => {
  const [viewMode, setViewMode] = useState('structured'); // 'structured' | 'markdown'
  const [exportingPdf, setExportingPdf] = useState(false);
  const [exportingMd, setExportingMd] = useState(false);

  const handlePdfClick = async () => {
    setExportingPdf(true);
    try {
      await onDownloadPdf();
    } finally {
      setExportingPdf(false);
    }
  };

  const handleMdClick = async () => {
    setExportingMd(true);
    try {
      await onDownloadMarkdown();
    } finally {
      setExportingMd(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Report Command & Export Bar */}
      <div className={`p-5 sm:p-6 rounded-2xl border shadow-sm ${
        isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
      }`}>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/30">
              <FileText className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <h2 className={`text-sm font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                Consolidated AI Research Report // {ticker} ({market})
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Combines all 4 agents, conflicts, source citations, and limitations with downloadable PDF & Markdown export.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onGenerate}
              disabled={loading}
              className="px-3.5 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-60 text-white text-xs font-mono font-bold flex items-center space-x-1.5 cursor-pointer transition"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{loading ? 'Generating Report...' : data ? 'Regenerate Report' : 'Generate Report'}</span>
            </button>

            <button
              type="button"
              onClick={handlePdfClick}
              disabled={exportingPdf}
              className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white text-xs font-mono font-bold flex items-center space-x-1.5 cursor-pointer transition"
            >
              <Download className={`h-3.5 w-3.5 ${exportingPdf ? 'animate-bounce' : ''}`} />
              <span>{exportingPdf ? 'Exporting PDF...' : 'Download PDF'}</span>
            </button>

            <button
              type="button"
              onClick={handleMdClick}
              disabled={exportingMd}
              className={`px-3.5 py-2 rounded-xl border text-xs font-mono font-bold flex items-center space-x-1.5 cursor-pointer transition ${
                isDark
                  ? 'bg-slate-950 border-slate-700 text-slate-200 hover:border-sky-500'
                  : 'bg-slate-100 border-slate-300 text-slate-800 hover:border-sky-500'
              }`}
            >
              <FileCode2 className="h-3.5 w-3.5" />
              <span>{exportingMd ? 'Exporting...' : 'Download .MD'}</span>
            </button>
          </div>
        </div>

        {/* Epistemic Distinction Legend */}
        <div className={`mt-4 pt-4 border-t flex flex-wrap items-center justify-between gap-3 ${
          isDark ? 'border-slate-800' : 'border-slate-200'
        }`}>
          <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
            <span className="text-slate-400 mr-1">Report Audit Tags:</span>
            <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-400 border border-sky-500/30">
              <Database className="h-3 w-3" />
              <span>FACTUAL DATA</span>
            </span>
            <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
              <Calculator className="h-3 w-3" />
              <span>CALCULATED METRICS</span>
            </span>
            <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-400 border border-violet-500/30">
              <Sparkles className="h-3 w-3" />
              <span>AI INTERPRETATION</span>
            </span>
          </div>

          {data && (
            <div className={`inline-flex rounded-lg p-0.5 border ${
              isDark ? 'bg-slate-950 border-slate-800' : 'bg-slate-100 border-slate-200'
            }`}>
              <button
                type="button"
                onClick={() => setViewMode('structured')}
                className={`px-2.5 py-1 rounded-md text-[11px] font-mono font-semibold cursor-pointer ${
                  viewMode === 'structured' ? 'bg-sky-600 text-white' : 'text-slate-400'
                }`}
              >
                Structured View
              </button>
              <button
                type="button"
                onClick={() => setViewMode('markdown')}
                className={`px-2.5 py-1 rounded-md text-[11px] font-mono font-semibold cursor-pointer ${
                  viewMode === 'markdown' ? 'bg-sky-600 text-white' : 'text-slate-400'
                }`}
              >
                Markdown Source
              </button>
            </div>
          )}
        </div>
      </div>

      {!data && !loading && (
        <div className={`p-12 rounded-2xl border text-center space-y-3 ${
          isDark ? 'bg-slate-900 border-slate-800 text-slate-300' : 'bg-white border-slate-200 text-slate-600'
        }`}>
          <FileText className="h-9 w-9 text-emerald-400 mx-auto" />
          <h3 className="text-sm font-mono font-bold uppercase">Ready to Generate Report for {ticker} ({period})</h3>
          <p className="text-xs max-w-lg mx-auto text-slate-400">
            Click <strong>Generate Report</strong> above to combine Fundamental, Technical, News Sentiment, and Risk findings into a complete, citation-backed research report.
          </p>
        </div>
      )}

      {loading && !data && (
        <div className={`p-12 rounded-2xl border text-center font-mono text-xs ${
          isDark ? 'bg-slate-900 border-slate-800 text-slate-400' : 'bg-white border-slate-200 text-slate-500'
        }`}>
          <RefreshCw className="h-8 w-8 animate-spin mx-auto mb-3 text-emerald-500" />
          <p className="font-bold uppercase tracking-wider">Compiling Consolidated Research Report for {ticker}...</p>
          <p className="mt-1 opacity-75">Aggregating all 4 agents, conflicts, source citations, and limitations</p>
        </div>
      )}

      {data && viewMode === 'markdown' && (
        <div className={`p-5 rounded-2xl border shadow-sm ${
          isDark ? 'bg-slate-950 border-slate-800 text-slate-200' : 'bg-slate-50 border-slate-200 text-slate-800'
        }`}>
          <pre className="text-xs font-mono whitespace-pre-wrap leading-relaxed overflow-x-auto">
            {data.markdown_content}
          </pre>
        </div>
      )}

      {data && viewMode === 'structured' && (
        <>
          {/* Executive Summary Banner */}
          <div className={`p-5 rounded-2xl border shadow-sm space-y-3 ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-mono font-bold uppercase tracking-wider text-emerald-400">
                Executive Summary
              </span>
              <div className="flex items-center space-x-3 text-[11px] font-mono text-slate-400">
                <span className="text-emerald-400 font-bold">Completeness: {data.completeness_score}%</span>
                <span>•</span>
                <span>Sources Cited: {data.sources?.length || 0}</span>
              </div>
            </div>
            <p className={`text-sm leading-relaxed ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
              {data.executive_summary}
            </p>
          </div>

          {/* Analytical Sections (1 to 5) */}
          <div className="space-y-4">
            {(data.sections || []).map((sec) => (
              <div
                key={sec.section_id}
                className={`p-5 rounded-2xl border shadow-sm space-y-4 ${
                  isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
                }`}
              >
                <h3 className={`text-sm font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                  {sec.title}
                </h3>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {sec.factual_data?.length > 0 && (
                    <div className={`p-3.5 rounded-xl border-l-4 border-l-sky-500 border space-y-1.5 ${
                      isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'
                    }`}>
                      <div className="text-[10px] font-mono font-bold text-sky-400 uppercase flex items-center space-x-1">
                        <Database className="h-3 w-3" />
                        <span>Factual Data</span>
                      </div>
                      <ul className="space-y-1 text-xs leading-relaxed">
                        {sec.factual_data.map((f, i) => (
                          <li key={i} className={isDark ? 'text-slate-300' : 'text-slate-700'}>• {f}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {sec.calculated_metrics?.length > 0 && (
                    <div className={`p-3.5 rounded-xl border-l-4 border-l-emerald-500 border space-y-1.5 ${
                      isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'
                    }`}>
                      <div className="text-[10px] font-mono font-bold text-emerald-400 uppercase flex items-center space-x-1">
                        <Calculator className="h-3 w-3" />
                        <span>Calculated Metrics</span>
                      </div>
                      <ul className="space-y-1 text-xs leading-relaxed">
                        {sec.calculated_metrics.map((m, i) => (
                          <li key={i} className={isDark ? 'text-slate-300' : 'text-slate-700'}>• {m}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                {sec.ai_interpretation && (
                  <div className={`p-3.5 rounded-xl border-l-4 border-l-violet-500 border space-y-1 ${
                    isDark ? 'bg-violet-500/5 border-slate-800' : 'bg-violet-50/50 border-slate-200'
                  }`}>
                    <div className="text-[10px] font-mono font-bold text-violet-400 uppercase flex items-center space-x-1">
                      <Sparkles className="h-3 w-3" />
                      <span>AI Interpretation</span>
                    </div>
                    <p className={`text-xs leading-relaxed ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
                      {sec.ai_interpretation}
                    </p>
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Section 6: Conflicting Findings */}
          <div className={`p-5 rounded-2xl border shadow-sm ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex items-center space-x-2 mb-3">
              <Scale className="h-4 w-4 text-amber-400" />
              <h3 className={`text-sm font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                6. Conflicting Findings & Cross-Agent Audit
              </h3>
            </div>
            <ul className="space-y-2">
              {(data.conflicting_findings || []).map((c, idx) => (
                <li key={idx} className="p-3 rounded-xl border border-amber-500/25 bg-amber-500/10 text-xs flex items-start space-x-2">
                  <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                  <span className={isDark ? 'text-amber-100' : 'text-amber-900'}>{c}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Section 7: Supporting Source Links & Timestamps */}
          <div className={`p-5 rounded-2xl border shadow-sm ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex items-center space-x-2 mb-3">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <h3 className={`text-sm font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                7. Supporting Source Links & Timestamps ({data.sources?.length || 0})
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className={`border-b font-mono text-[10px] uppercase text-slate-400 ${
                    isDark ? 'border-slate-800' : 'border-slate-200'
                  }`}>
                    <th className="py-2 pr-3">Type</th>
                    <th className="py-2 pr-3">Title & Publisher</th>
                    <th className="py-2 pr-3">Published</th>
                    <th className="py-2">Citation</th>
                  </tr>
                </thead>
                <tbody className={`divide-y ${isDark ? 'divide-slate-800/70' : 'divide-slate-200'}`}>
                  {(data.sources || []).map((src, idx) => (
                    <tr key={idx}>
                      <td className="py-2.5 pr-3 font-mono text-[11px] text-sky-400 whitespace-nowrap">{src.source_type}</td>
                      <td className={`py-2.5 pr-3 ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>
                        <div className="font-medium">{src.title}</div>
                        <div className="text-[10px] font-mono text-slate-400">{src.publisher}</div>
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-400 whitespace-nowrap">
                        <span className="inline-flex items-center space-x-1">
                          <Clock className="h-3 w-3" />
                          <span>{src.published_at || 'Recent'}</span>
                        </span>
                      </td>
                      <td className="py-2.5 whitespace-nowrap">
                        <a
                          href={src.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center space-x-1 text-sky-400 hover:text-sky-300 font-mono text-[11px]"
                        >
                          <span>Verify</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Section 8: Limitations & Disclaimer */}
          <div className={`p-5 rounded-2xl border shadow-sm space-y-2 ${
            isDark ? 'bg-slate-900 border-slate-800 text-slate-300' : 'bg-white border-slate-200 text-slate-700'
          }`}>
            <div className="flex items-center space-x-2 text-xs font-mono font-bold uppercase text-amber-400">
              <Info className="h-4 w-4" />
              <span>8. Data Limitations & Uncertainty</span>
            </div>
            <p className="text-xs leading-relaxed">{data.limitations_and_uncertainty}</p>
            <p className="text-[11px] font-mono text-slate-400 pt-1">{data.disclaimer}</p>
          </div>
        </>
      )}
    </div>
  );
};

export default ResearchReportView;
