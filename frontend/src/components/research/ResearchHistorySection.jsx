import React from 'react';
import {
  History,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Clock,
  Sparkles,
} from 'lucide-react';
import Spinner from '../ui/Spinner';
import AlertBanner from '../ui/AlertBanner';
import PDFExportButton from '../ui/PDFExportButton';

/**
 * ResearchHistorySection
 * Activity list of user-specific research tasks with status tracking and report modal trigger.
 */
export default function ResearchHistorySection({
  history = [],
  loading = false,
  error = null,
  onRefresh = () => {},
  onSelectReport = () => {},
  onGenerateAIReport = null,
  userEmail = '',
}) {
  return (
    <section id="history-section" className="neu-card p-5 flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3.5 border-b border-slate-200/80">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 border border-blue-200 text-blue-600 shrink-0">
            <History className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-slate-900 tracking-tight">
                Recent Research Tasks
              </h3>
              <span className="px-2 py-0.5 text-[11px] font-mono font-semibold rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                {history.length}
              </span>
            </div>
            <p className="text-xs text-slate-600 truncate">
              Persisted tasks for <span className="text-slate-900 font-mono font-medium">{userEmail}</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <PDFExportButton
            disabled={history.length === 0}
            buildReport={() => ({
              title: 'Research Archive & Task History Report',
              sectionName: 'Module 9 — Research History',
              ticker: 'ARCHIVE',
              kpis: [
                { label: 'Total Executed Tasks', value: history.length },
                { label: 'Completed Tasks', value: history.filter((t) => t.status === 'Completed').length },
              ],
              sections: [
                {
                  heading: 'Executed Research Tasks',
                  columns: ['Task ID', 'Ticker', 'Company', 'Market', 'Period', 'Status', 'Created'],
                  rows: history.map((t) => [
                    t.task_id,
                    t.ticker,
                    t.company_name || t.ticker,
                    t.market || 'N/A',
                    t.requested_period || 'N/A',
                    t.status || 'N/A',
                    t.created_at ? new Date(t.created_at).toLocaleDateString() : 'N/A',
                  ]),
                },
              ],
            })}
          />
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="btn-secondary py-1.5 px-2.5 text-xs"
            title="Refresh history"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-blue-600' : 'text-slate-600'}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </div>

      {error && <AlertBanner message={error} variant="error" />}

      {/* Loading */}
      {loading && history.length === 0 && (
        <div className="flex items-center justify-center py-10">
          <div className="flex flex-col items-center gap-2">
            <Spinner className="h-5 w-5 text-blue-600" />
            <span className="text-xs text-slate-600">Loading research history…</span>
          </div>
        </div>
      )}

      {/* Empty */}
      {!loading && history.length === 0 && (
        <div className="text-center py-8 px-4 neu-inset rounded-xl">
          <History className="h-7 w-7 text-slate-400 mx-auto mb-2" />
          <h4 className="text-xs font-bold text-slate-800">No Research Tasks Yet</h4>
          <p className="text-xs text-slate-600 mt-0.5 max-w-xs mx-auto">
            Search for any ticker above and click <strong>"Run Research"</strong> to run your first analysis.
          </p>
        </div>
      )}

      {/* Activity List */}
      {history.length > 0 && (
        <div className="space-y-2 max-h-[28rem] overflow-y-auto pr-1">
          {history.map((taskItem) => {
            const isCompleted = taskItem.status === 'Completed';
            const isFailed = taskItem.status === 'Failed';

            return (
              <div
                key={taskItem.task_id}
                className="p-3 rounded-xl bg-white/80 border border-slate-200/80 hover:border-blue-300/70 hover:bg-white transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  {/* Status Icon */}
                  <div className="shrink-0">
                    {isCompleted ? (
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700">
                        <CheckCircle2 className="h-4 w-4" />
                      </div>
                    ) : isFailed ? (
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-rose-50 border border-rose-200 text-rose-700">
                        <AlertCircle className="h-4 w-4" />
                      </div>
                    ) : (
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-50 border border-amber-200 text-amber-700">
                        <Clock className="h-4 w-4" />
                      </div>
                    )}
                  </div>

                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-xs font-bold text-slate-900 bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
                        {taskItem.ticker}
                      </span>
                      <span className="text-[11px] font-mono font-semibold text-blue-700">
                        #{taskItem.task_id}
                      </span>
                      <span className="text-[11px] font-mono text-slate-500">
                        {taskItem.market} • {taskItem.requested_period}
                      </span>
                      <span
                        className={`text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded border ${
                          isCompleted
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : isFailed
                            ? 'bg-rose-50 text-rose-700 border-rose-200'
                            : 'bg-amber-50 text-amber-700 border-amber-200'
                        }`}
                      >
                        {taskItem.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-700 font-medium truncate mt-0.5" title={taskItem.company_name}>
                      {taskItem.company_name || taskItem.ticker}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0 flex-wrap justify-end">
                  <span className="text-[11px] text-slate-500 font-mono">
                    {taskItem.created_at ? new Date(taskItem.created_at).toLocaleDateString() : 'N/A'}
                  </span>

                  {isCompleted ? (
                    <>
                      <button
                        type="button"
                        onClick={() => onSelectReport(taskItem.task_id)}
                        className="btn-primary py-1.5 px-3 text-xs"
                        data-testid={`view-record-report-btn-${taskItem.task_id}`}
                      >
                        View Report
                      </button>
                      {typeof onGenerateAIReport === 'function' && (
                        <button
                          type="button"
                          onClick={() => onGenerateAIReport(taskItem.task_id)}
                          className="btn-secondary py-1.5 px-2.5 text-xs font-semibold text-blue-700 hover:text-blue-900 inline-flex items-center gap-1"
                          data-testid={`generate-ai-report-btn-${taskItem.task_id}`}
                          title="Open AI-Generated Report builder for this task"
                        >
                          <Sparkles className="h-3.5 w-3.5 text-blue-600" />
                          <span>Generate AI Report</span>
                        </button>
                      )}
                    </>
                  ) : (
                    <span className="text-xs font-mono text-slate-600">
                      {isFailed ? 'Report unavailable' : 'In progress'}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
