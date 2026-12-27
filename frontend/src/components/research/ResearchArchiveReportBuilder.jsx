import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  FileText,
  Download,
  CheckSquare,
  Square,
  ExternalLink,
  AlertTriangle,
  HelpCircle,
  RefreshCw,
  Building2,
  TrendingUp,
  Activity,
  Newspaper,
  ShieldAlert,
  GitCompareArrows,
  Link2,
  AlertOctagon,
  ClipboardCheck,
} from 'lucide-react';
import Spinner from '../ui/Spinner';
import AlertBanner from '../ui/AlertBanner';
import PDFExportButton from '../ui/PDFExportButton';
import { listSupervisorTasks } from '../../services/supervisorService';
import {
  NINE_REPORT_SECTIONS,
  REPORT_TYPES,
  getStructuredResearchReport,
  refreshMissingReportAnalyses,
  buildNineSectionModel,
  downloadSelectedSectionsMarkdown,
  buildSelectedSectionsPdfPayload,
} from '../../services/reportService';

const SECTION_ICONS = {
  company_overview: Building2,
  fundamental_analysis: TrendingUp,
  technical_analysis: Activity,
  news_sentiment: Newspaper,
  risk_assessment: ShieldAlert,
  conflicting_findings: GitCompareArrows,
  supporting_sources: Link2,
  data_limitations: AlertOctagon,
  final_overview: ClipboardCheck,
};

function fmtVal(val) {
  if (val === null || val === undefined || val === '') return 'Unavailable';
  if (typeof val === 'boolean') return val ? 'Yes' : 'No';
  if (typeof val === 'number') return Number.isInteger(val) ? String(val) : val.toFixed(4).replace(/\.?0+$/, '');
  return String(val);
}

export default function ResearchArchiveReportBuilder({
  externalTaskId = null,
  externalTriggerSeq = 0,
  researchHistory = [],
  onNavigateToSupervisor,
}) {
  const [supervisorTasks, setSupervisorTasks] = useState([]);
  const [loadingTasks, setLoadingTasks] = useState(false);
  const [selectedTaskId, setSelectedTaskId] = useState('');
  const [report, setReport] = useState(null);
  const [loadingReport, setLoadingReport] = useState(false);
  const [error, setError] = useState(null);

  const [reportTypeId, setReportTypeId] = useState('complete');
  const [isCustomized, setIsCustomized] = useState(false);
  const [selectedIds, setSelectedIds] = useState(() => NINE_REPORT_SECTIONS.map((s) => s.id));
  const [downloadingMd, setDownloadingMd] = useState(false);
  const [refreshingMissing, setRefreshingMissing] = useState(false);
  const [recoveryNotice, setRecoveryNotice] = useState(null);
  const [downloadStatus, setDownloadStatus] = useState(null);

  const sectionRef = useRef(null);
  const reportAbortRef = useRef(null);

  const activeReportType = useMemo(
    () => REPORT_TYPES.find((rt) => rt.id === reportTypeId) || REPORT_TYPES[0],
    [reportTypeId]
  );

  // Merge completed Supervisor tasks + completed Research Archive tasks without duplicating task_id.
  // Prioritize multi-agent Supervisor records first when sorting defaults, while preserving task selection.
  const readyTasks = useMemo(() => {
    const byId = new Map();
    for (const t of supervisorTasks || []) {
      if (t.report_status !== 'pending' && t.report_status !== 'running') {
        byId.set(String(t.task_id), {
          task_id: t.task_id,
          ticker: t.ticker,
          isSupervisor: true,
          statusLabel: `${String(t.report_status || 'completed').replace(/_/g, ' ')} · multi-agent`,
        });
      }
    }
    for (const h of researchHistory || []) {
      if (h.status === 'Completed' && !byId.has(String(h.task_id))) {
        byId.set(String(h.task_id), {
          task_id: h.task_id,
          ticker: h.ticker,
          isSupervisor: false,
          statusLabel: h.company_name ? `${h.company_name} · partial archive` : 'partial archive',
        });
      }
    }
    return Array.from(byId.values()).sort((a, b) => {
      if (a.isSupervisor !== b.isSupervisor) return a.isSupervisor ? -1 : 1;
      return Number(b.task_id) - Number(a.task_id);
    });
  }, [supervisorTasks, researchHistory]);

  const loadTasks = useCallback(async (signal) => {
    setLoadingTasks(true);
    setError(null);
    try {
      const items = await listSupervisorTasks(signal);
      const list = Array.isArray(items) ? items : [];
      setSupervisorTasks(list);
      const firstReady = list.find(
        (t) => t.report_status !== 'pending' && t.report_status !== 'running'
      );
      if (firstReady) {
        setSelectedTaskId((prev) => prev || String(firstReady.task_id));
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err.message || 'Failed to load persisted multi-agent research tasks.');
      }
    } finally {
      setLoadingTasks(false);
    }
  }, []);

  // Fallback default selection when only legacy archive tasks exist
  useEffect(() => {
    if (!selectedTaskId && readyTasks.length > 0) {
      const timer = setTimeout(() => {
        setSelectedTaskId(String(readyTasks[0].task_id));
      }, 0);
      return () => clearTimeout(timer);
    }
    return undefined;
  }, [selectedTaskId, readyTasks]);

  // Auto-select task and scroll when "Generate AI Report" is clicked on a research record
  useEffect(() => {
    if (!externalTaskId) return;
    const timer = setTimeout(() => {
      setSelectedTaskId(String(externalTaskId));
      sectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 0);
    return () => clearTimeout(timer);
  }, [externalTaskId, externalTriggerSeq]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      loadTasks(controller.signal);
    }, 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
      if (reportAbortRef.current) reportAbortRef.current.abort();
    };
  }, [loadTasks]);

  const fetchReport = useCallback(async (taskId) => {
    if (!taskId) {
      setReport(null);
      return;
    }
    if (reportAbortRef.current) reportAbortRef.current.abort();
    const controller = new AbortController();
    reportAbortRef.current = controller;

    setLoadingReport(true);
    setError(null);
    setRecoveryNotice(null);
    try {
      const data = await getStructuredResearchReport(taskId, controller.signal);
      setReport(data);
    } catch (err) {
      if (err.name !== 'AbortError') {
        setReport(null);
        setError(err.message || 'Failed to load Module 8 report data.');
      }
    } finally {
      setLoadingReport(false);
    }
  }, []);

  const missingOrFailedAgents = useMemo(() => {
    if (!report?.agent_statuses) return [];
    return report.agent_statuses.filter((a) => a.status !== 'completed');
  }, [report]);

  const handleRefreshMissingAnalyses = async () => {
    if (!report?.task_id || refreshingMissing) return;
    setRefreshingMissing(true);
    setError(null);
    setRecoveryNotice(null);
    try {
      const res = await refreshMissingReportAnalyses(report.task_id);
      if (res?.report) {
        setReport(res.report);
      }
      const reusedTxt = res.reused_agents?.length ? `Reused: ${res.reused_agents.join(', ')}` : 'Reused: none';
      const refreshedTxt = res.refreshed_agents?.length ? `Refreshed: ${res.refreshed_agents.join(', ')}` : 'Refreshed: none';
      const unavailTxt = res.still_unavailable_agents?.length ? `Still unavailable: ${res.still_unavailable_agents.join(', ')}` : '';
      setRecoveryNotice([reusedTxt, refreshedTxt, unavailTxt].filter(Boolean).join(' · '));
      loadTasks();
    } catch (err) {
      setError(err.message || 'Failed to refresh missing analyses.');
    } finally {
      setRefreshingMissing(false);
    }
  };

  useEffect(() => {
    if (!selectedTaskId) return;
    const timer = setTimeout(() => {
      fetchReport(selectedTaskId);
    }, 0);
    return () => clearTimeout(timer);
  }, [selectedTaskId, fetchReport]);

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds]);
  const sectionModel = useMemo(() => buildNineSectionModel(report), [report]);

  const handleSelectReportType = (typeId) => {
    const found = REPORT_TYPES.find((rt) => rt.id === typeId);
    if (!found) return;
    setReportTypeId(found.id);
    setSelectedIds([...found.sections]);
    setIsCustomized(false);
  };

  const toggleSection = (id) => {
    setIsCustomized(true);
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSelectAll = () => {
    setIsCustomized(false);
    setReportTypeId('complete');
    setSelectedIds(NINE_REPORT_SECTIONS.map((s) => s.id));
  };

  const handleClearAll = () => {
    setIsCustomized(true);
    setSelectedIds([]);
  };

  const reportTypeLabel = isCustomized
    ? `${activeReportType.label} (Custom)`
    : activeReportType.label;

  const handleDownloadMarkdown = () => {
    if (!report || selectedIds.length === 0 || downloadingMd) return;
    setDownloadingMd(true);
    setDownloadStatus(null);
    try {
      const res = downloadSelectedSectionsMarkdown(report, selectedIds, reportTypeLabel);
      if (res) {
        const kb = Math.max(1, Math.round((res.byteLength || 0) / 1024));
        setDownloadStatus({ variant: 'success', text: `Downloaded ${res.filename} (${kb} KB)` });
      }
    } catch (err) {
      setDownloadStatus({ variant: 'error', text: err?.message || 'Markdown download failed.' });
    } finally {
      setDownloadingMd(false);
    }
  };

  const handleBuildPdf = () => {
    if (!report || selectedIds.length === 0) return null;
    return buildSelectedSectionsPdfPayload(report, selectedIds, reportTypeLabel);
  };

  const hasSelection = selectedIds.length > 0;

  return (
    <section
      id="archive-ai-report-section"
      ref={sectionRef}
      className="neu-card p-5 sm:p-6 space-y-5"
      data-testid="archive-ai-report-section"
    >
      {/* Header & Persisted Task Selector */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-300/70 pb-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl neu-inset text-blue-600 shrink-0">
            <FileText className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-lg font-bold text-slate-900">AI-Generated Report</h2>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-blue-50 text-blue-800 border border-blue-200">
                MODULE 8 · 9-SECTION BUILDER
              </span>
            </div>
            <p className="text-xs text-slate-600 mt-0.5">
              Customize sections from persisted Module 8 reports, preview live, and export identical selected sections to PDF or Markdown without rerunning agents.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {readyTasks.length > 0 && (
            <select
              value={selectedTaskId}
              onChange={(e) => setSelectedTaskId(e.target.value)}
              aria-label="Select archived multi-agent report"
              className="input-base py-1.5 px-3 text-xs min-w-[230px]"
              data-testid="archive-report-task-select"
            >
              {readyTasks.map((t) => (
                <option key={t.task_id} value={String(t.task_id)}>
                  #{t.task_id} — {t.ticker} ({t.statusLabel})
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={() => loadTasks()}
            disabled={loadingTasks || loadingReport}
            className="btn-secondary text-xs px-3 py-1.5"
            title="Refresh persisted reports"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingTasks ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && <AlertBanner variant="error" message={error} />}

      {(loadingTasks && readyTasks.length === 0) || loadingReport ? (
        <div className="neu-inset p-8 flex items-center justify-center gap-3 text-sm text-slate-700">
          <Spinner className="h-5 w-5 text-blue-600" />
          <span>Loading persisted Module 8 research report...</span>
        </div>
      ) : readyTasks.length === 0 ? (
        <div className="neu-inset p-6 text-center space-y-2.5">
          <p className="text-sm font-semibold text-slate-900">
            No completed multi-agent Module 8 reports found in your archive yet.
          </p>
          <p className="text-xs text-slate-600 max-w-lg mx-auto">
            Run a multi-agent research workflow in the Supervisor Agent workspace to generate a persisted Module 8 report for 9-section customization and export.
          </p>
          {onNavigateToSupervisor && (
            <button
              type="button"
              onClick={onNavigateToSupervisor}
              className="btn-primary text-xs px-4 py-2 mt-1"
            >
              Open Supervisor Agent
            </button>
          )}
        </div>
      ) : report ? (
        <>
          {/* Selected Research Record Summary Strip */}
          <div className="neu-inset p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs" data-testid="selected-report-metadata-strip">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="px-2 py-0.5 rounded bg-blue-600 text-white font-mono font-bold">
                {report.ticker}
              </span>
              <span className="font-bold text-slate-900">{report.company_name}</span>
              <span className="text-slate-600 font-mono">
                Market: <strong className="text-slate-800">{report.market}</strong> · Period: <strong className="text-slate-800">{report.period}</strong> · Task #{report.task_id}
              </span>
            </div>
            <span className="text-[11px] font-mono text-slate-600">
              Generated: {report.generated_at}
            </span>
          </div>

          {/* Pipeline Coverage & Controlled Recovery Strip */}
          <div className="neu-inset p-3.5 space-y-2.5" data-testid="pipeline-coverage-strip">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-mono font-bold uppercase text-slate-700 mr-1">
                  Module Coverage:
                </span>
                {(report.agent_statuses || []).map((a) => (
                  <span
                    key={a.agent_id}
                    className={`px-2 py-0.5 rounded-md border text-[11px] font-mono font-semibold ${
                      a.status === 'completed'
                        ? 'bg-teal-50 text-teal-800 border-teal-200'
                        : 'bg-amber-50 text-amber-900 border-amber-300'
                    }`}
                    title={a.error_message || a.status}
                  >
                    {a.module_name || a.agent_id}: {String(a.status).toUpperCase()}
                  </span>
                ))}
              </div>
              {missingOrFailedAgents.length > 0 && (
                <button
                  type="button"
                  onClick={handleRefreshMissingAnalyses}
                  disabled={refreshingMissing}
                  className="btn-primary text-xs px-3 py-1.5 shrink-0"
                  data-testid="refresh-missing-analyses-btn"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${refreshingMissing ? 'animate-spin' : ''}`} />
                  <span>{refreshingMissing ? 'Refreshing Missing Modules...' : 'Refresh Missing Analyses'}</span>
                </button>
              )}
            </div>
            {missingOrFailedAgents.length > 0 && (
              <div className="text-[11px] text-amber-900 bg-amber-50/80 border border-amber-200 rounded-lg px-3 py-2 space-y-0.5">
                <div className="font-semibold">
                  {missingOrFailedAgents.length} module(s) missing or unavailable in this persisted record. Click &quot;Refresh Missing Analyses&quot; to run only missing agents while reusing completed outputs.
                </div>
                {(report.missing_information || []).map((m, idx) => (
                  <div key={idx}>• <strong>{m.section}:</strong> {m.reason}</div>
                ))}
              </div>
            )}
            {recoveryNotice && (
              <div className="text-xs text-teal-900 bg-teal-50 border border-teal-200 rounded-lg px-3 py-2 font-medium" data-testid="recovery-notice-banner">
                {recoveryNotice}
              </div>
            )}
          </div>

          {/* Report Type Selector (6 Report Types) */}
          <div className="neu-inset p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs font-mono font-bold uppercase text-slate-700">
                  Report Type Preset
                </div>
                <p className="text-[11px] text-slate-600">
                  Select a report type to auto-populate its relevant sections from persisted data, then customize checkboxes below if needed.
                </p>
              </div>
              <span
                className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-semibold bg-blue-50 text-blue-800 border border-blue-200"
                data-testid="active-report-type-badge"
              >
                {reportTypeLabel}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {REPORT_TYPES.map((rt) => {
                const isSelected = reportTypeId === rt.id;
                return (
                  <button
                    key={rt.id}
                    type="button"
                    onClick={() => handleSelectReportType(rt.id)}
                    className={`text-left p-2.5 rounded-xl border transition-all ${
                      isSelected
                        ? 'bg-blue-600 text-white border-blue-700 shadow-sm'
                        : 'bg-white/80 text-slate-800 border-slate-300 hover:border-blue-400'
                    }`}
                    data-testid={`report-type-btn-${rt.id}`}
                  >
                    <div className="text-xs font-bold">{rt.label}</div>
                    <div className={`text-[11px] mt-0.5 leading-snug ${isSelected ? 'text-blue-100' : 'text-slate-600'}`}>
                      {rt.description}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Section Checkboxes + Select All / Clear All + Downloads */}
          <div className="neu-inset p-4 space-y-3.5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-mono font-bold uppercase text-slate-700">
                  Select Report Sections
                </span>
                <span
                  className="px-2 py-0.5 rounded-full text-[11px] font-mono font-semibold bg-slate-200/80 text-slate-800"
                  data-testid="selected-section-count"
                >
                  {selectedIds.length} / 9 selected
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleSelectAll}
                  className="btn-secondary text-xs px-2.5 py-1"
                  data-testid="select-all-sections-btn"
                >
                  <CheckSquare className="h-3.5 w-3.5 text-blue-600" />
                  <span>Select All</span>
                </button>
                <button
                  type="button"
                  onClick={handleClearAll}
                  className="btn-secondary text-xs px-2.5 py-1"
                  data-testid="clear-all-sections-btn"
                >
                  <Square className="h-3.5 w-3.5 text-slate-600" />
                  <span>Clear All</span>
                </button>
                <button
                  type="button"
                  onClick={handleDownloadMarkdown}
                  disabled={!hasSelection || downloadingMd}
                  className="btn-secondary text-xs px-3 py-1.5"
                  data-testid="archive-download-md-btn"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Download Markdown (.md)</span>
                </button>
                <PDFExportButton
                  buildReport={handleBuildPdf}
                  disabled={!hasSelection}
                  label="Download PDF"
                  showInlineStatus={false}
                  onSuccess={(_, okText) => setDownloadStatus({ variant: 'success', text: okText })}
                  onError={(err) => setDownloadStatus({ variant: 'error', text: err?.message || 'PDF download failed.' })}
                />
              </div>
            </div>

            {downloadStatus && (
              <div
                className={`rounded-lg px-3 py-2 text-xs font-medium border ${
                  downloadStatus.variant === 'error'
                    ? 'bg-red-50 text-red-800 border-red-200'
                    : 'bg-teal-50 text-teal-900 border-teal-200'
                }`}
                data-testid="archive-download-feedback"
              >
                {downloadStatus.text}
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {NINE_REPORT_SECTIONS.map((sec) => {
                const checked = selectedSet.has(sec.id);
                const Icon = SECTION_ICONS[sec.id] || FileText;
                return (
                  <label
                    key={sec.id}
                    className={`flex items-start gap-2.5 p-3 rounded-xl border cursor-pointer transition-colors ${
                      checked
                        ? 'bg-white border-blue-300 shadow-sm'
                        : 'bg-slate-100/70 border-slate-300/70 hover:bg-white/70'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleSection(sec.id)}
                      className="mt-0.5 h-4 w-4 rounded border-slate-400 text-blue-600 focus:ring-blue-500"
                      data-testid={`section-checkbox-${sec.id}`}
                    />
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                        <Icon className="h-3.5 w-3.5 text-blue-600 shrink-0" />
                        <span>
                          {sec.number}. {sec.title}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-600 leading-snug mt-0.5">
                        {sec.subtitle}
                      </p>
                    </div>
                  </label>
                );
              })}
            </div>
          </div>

          {/* Live Preview of Selected Sections */}
          <div id="archive-report-live-preview" className="space-y-4" data-testid="archive-report-live-preview">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-slate-900">
                Live Preview — {report.company_name} ({report.ticker}) · Task #{report.task_id}
              </h3>
              <span className="text-[11px] font-mono text-slate-600">
                Market: {report.market} · Period: {report.period} · Generated: {report.generated_at}
              </span>
            </div>

            {!hasSelection ? (
              <div className="neu-inset p-6 text-center text-xs text-slate-600">
                No sections selected. Choose one or more checkboxes above (or click <strong>Select All</strong>) to preview and download.
              </div>
            ) : (
              <div className="space-y-4">
                {selectedSet.has('company_overview') && (
                  <article className="neu-inset p-4 space-y-3" data-testid="preview-section-company_overview">
                    <h4 className="text-sm font-bold text-slate-900">1. Company Overview</h4>
                    {sectionModel.company_overview.businessSummary && (
                      <div className="rounded-lg bg-white/80 border border-slate-200 p-3 text-xs text-slate-800 leading-relaxed">
                        <div className="font-mono font-bold uppercase text-[10px] text-slate-600 mb-1">
                          Business Description
                        </div>
                        {sectionModel.company_overview.businessSummary}
                      </div>
                    )}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-lg bg-white/70 border border-slate-200 p-3 space-y-1">
                        <div className="font-mono font-bold uppercase text-[10px] text-slate-600">Company Profile</div>
                        <dl className="grid grid-cols-2 gap-1.5">
                          {sectionModel.company_overview.profileItems.map((it) => (
                            <React.Fragment key={it.label}>
                              <dt className="text-slate-600 capitalize">{it.label}</dt>
                              <dd className="text-right font-semibold text-slate-900">{it.value}</dd>
                            </React.Fragment>
                          ))}
                        </dl>
                      </div>
                      <div className="rounded-lg bg-white/70 border border-slate-200 p-3 space-y-1">
                        <div className="font-mono font-bold uppercase text-[10px] text-slate-600">Market Information</div>
                        <dl className="grid grid-cols-2 gap-1.5">
                          {sectionModel.company_overview.marketItems.map((it) => (
                            <React.Fragment key={it.label}>
                              <dt className="text-slate-600 capitalize">{it.label}</dt>
                              <dd className="text-right font-mono font-semibold text-slate-900 break-words">{it.value}</dd>
                            </React.Fragment>
                          ))}
                        </dl>
                      </div>
                    </div>
                  </article>
                )}

                {selectedSet.has('fundamental_analysis') && (
                  <article className="neu-inset p-4 space-y-3" data-testid="preview-section-fundamental_analysis">
                    <h4 className="text-sm font-bold text-slate-900">2. Fundamental Analysis</h4>
                    {sectionModel.fundamental_analysis.findingsNarrative && (
                      <p className="text-xs text-slate-800 leading-relaxed">
                        {sectionModel.fundamental_analysis.findingsNarrative}
                      </p>
                    )}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-lg bg-white/70 border border-slate-200 p-3 space-y-1.5">
                        <div className="font-mono font-bold uppercase text-[10px] text-slate-600">Financial Performance</div>
                        {sectionModel.fundamental_analysis.performanceFacts.length === 0 ? (
                          <p className="text-slate-600">No financial performance figures recorded.</p>
                        ) : (
                          sectionModel.fundamental_analysis.performanceFacts.map((f, i) => (
                            <div key={i} className="flex justify-between gap-2">
                              <span className="text-slate-700">{f.label}</span>
                              <span className="font-mono font-bold text-slate-900">{fmtVal(f.value)} {f.unit || ''}</span>
                            </div>
                          ))
                        )}
                      </div>
                      <div className="rounded-lg bg-white/70 border border-slate-200 p-3 space-y-1.5">
                        <div className="font-mono font-bold uppercase text-[10px] text-slate-600">Financial Ratios</div>
                        {sectionModel.fundamental_analysis.ratios.length === 0 ? (
                          <p className="text-slate-600">No calculated financial ratios available.</p>
                        ) : (
                          sectionModel.fundamental_analysis.ratios.map((r, i) => (
                            <div key={i} className="flex justify-between gap-2">
                              <span className="text-slate-700">{r.name}</span>
                              <span className="font-mono font-bold text-slate-900">{fmtVal(r.value)}{r.unit || ''}</span>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  </article>
                )}

                {selectedSet.has('technical_analysis') && (
                  <article className="neu-inset p-4 space-y-3" data-testid="preview-section-technical_analysis">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-sm font-bold text-slate-900">3. Technical Analysis</h4>
                      {sectionModel.technical_analysis.trendTier && (
                        <span className="px-2 py-0.5 rounded bg-blue-50 border border-blue-200 text-[11px] font-mono font-bold text-blue-800">
                          {sectionModel.technical_analysis.trendTier}
                        </span>
                      )}
                    </div>
                    {sectionModel.technical_analysis.outlookNarrative && (
                      <p className="text-xs text-slate-800 leading-relaxed">
                        {sectionModel.technical_analysis.outlookNarrative}
                      </p>
                    )}
                    {sectionModel.technical_analysis.metrics.length === 0 ? (
                      <p className="text-xs text-slate-600">No technical indicators or trading signals available.</p>
                    ) : (
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                        {sectionModel.technical_analysis.metrics.map((m, i) => (
                          <div key={i} className="rounded-lg bg-white/75 border border-slate-200 p-2.5 text-xs space-y-0.5">
                            <div className="font-semibold text-slate-900">{m.name}</div>
                            <div className="font-mono font-bold text-slate-800">{fmtVal(m.value)}</div>
                            {m.notes && <div className="text-[11px] text-slate-600">{m.notes}</div>}
                          </div>
                        ))}
                      </div>
                    )}
                    {sectionModel.technical_analysis.mlForecast?.forecast_points?.length > 0 && (
                      <div className="rounded-lg bg-white/80 border border-slate-200 p-3 space-y-2">
                        <div className="text-xs font-bold text-slate-900">
                          ML Price Forecast ({sectionModel.technical_analysis.mlForecast.algorithm_name || 'ML Regressor'})
                        </div>
                        <div className="overflow-x-auto">
                          <table className="w-full text-xs text-left border-collapse">
                            <thead>
                              <tr className="border-b border-slate-300 text-slate-600 font-mono uppercase">
                                <th className="py-1.5 pr-3">Horizon</th>
                                <th className="py-1.5 pr-3">Date</th>
                                <th className="py-1.5 pr-3">Predicted Close</th>
                                <th className="py-1.5 pr-3">Expected Return</th>
                                <th className="py-1.5">Band</th>
                              </tr>
                            </thead>
                            <tbody>
                              {sectionModel.technical_analysis.mlForecast.forecast_points.map((fp) => (
                                <tr key={fp.horizon} className="border-b border-slate-200/80 text-slate-800">
                                  <td className="py-1.5 pr-3 font-mono font-bold">{fp.horizon}D</td>
                                  <td className="py-1.5 pr-3 font-mono">{fp.date}</td>
                                  <td className="py-1.5 pr-3 font-mono font-bold">{fmtVal(fp.predicted_close)}</td>
                                  <td className="py-1.5 pr-3 font-mono">{fmtVal(fp.predicted_return_pct)}%</td>
                                  <td className="py-1.5 font-mono text-slate-600">{fmtVal(fp.band_low)} – {fmtVal(fp.band_high)}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                  </article>
                )}

                {selectedSet.has('news_sentiment') && (
                  <article className="neu-inset p-4 space-y-3" data-testid="preview-section-news_sentiment">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-sm font-bold text-slate-900">4. News and Sentiment Summary</h4>
                      {sectionModel.news_sentiment.overallSentiment && (
                        <span className="px-2 py-0.5 rounded bg-teal-50 border border-teal-200 text-[11px] font-mono font-bold text-teal-800">
                          {sectionModel.news_sentiment.overallSentiment}
                        </span>
                      )}
                    </div>
                    {sectionModel.news_sentiment.sentimentNarrative && (
                      <p className="text-xs text-slate-800 leading-relaxed">
                        {sectionModel.news_sentiment.sentimentNarrative}
                      </p>
                    )}
                    {[
                      ['Important Financial News', sectionModel.news_sentiment.financialNews],
                      ['Corporate Announcements', sectionModel.news_sentiment.corporateAnnouncements],
                      ['Financial Developments', sectionModel.news_sentiment.financialDevelopments],
                    ].map(([label, list]) => (
                      <div key={label} className="space-y-1.5">
                        <div className="text-[11px] font-mono font-bold uppercase text-slate-700">{label}</div>
                        {list.length === 0 ? (
                          <p className="text-xs text-slate-600">None recorded.</p>
                        ) : (
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                            {list.map((item, idx) => (
                              <div key={idx} className="rounded-lg bg-white/80 border border-slate-200 p-2.5 text-xs space-y-1">
                                <div className="font-semibold text-slate-900">{item.title}</div>
                                <div className="flex flex-wrap items-center gap-2.5 text-[11px] text-slate-600">
                                  {item.published_at && <span className="font-mono">{item.published_at}</span>}
                                  {item.url && (
                                    <a
                                      href={item.url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="inline-flex items-center gap-1 text-blue-700 hover:text-blue-900 font-semibold underline"
                                    >
                                      <span>Source</span>
                                      <ExternalLink className="h-3 w-3" />
                                    </a>
                                  )}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </article>
                )}

                {selectedSet.has('risk_assessment') && (
                  <article className="neu-inset p-4 space-y-3" data-testid="preview-section-risk_assessment">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-sm font-bold text-slate-900">5. Risk Assessment</h4>
                      <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-[11px] font-mono font-bold text-amber-900">
                        Score: {sectionModel.risk_assessment.riskScore !== null ? `${sectionModel.risk_assessment.riskScore}/100` : 'Unavailable'}
                        {sectionModel.risk_assessment.riskTier ? ` (${sectionModel.risk_assessment.riskTier})` : ''}
                      </span>
                    </div>
                    {sectionModel.risk_assessment.riskDriversNarrative && (
                      <p className="text-xs text-slate-800 leading-relaxed">
                        {sectionModel.risk_assessment.riskDriversNarrative}
                      </p>
                    )}
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
                      {sectionModel.risk_assessment.riskMetrics.map((m, i) => (
                        <div key={`rm-${i}`} className="rounded-lg bg-white/75 border border-slate-200 p-2.5">
                          <div className="text-slate-700 font-semibold">{m.name}</div>
                          <div className="font-mono font-bold text-slate-900">{fmtVal(m.value)}{m.unit || ''}</div>
                        </div>
                      ))}
                    </div>
                    {sectionModel.risk_assessment.stressScenarios.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="text-[11px] font-mono font-bold uppercase text-slate-700">
                          Stress Testing Results (Hypothetical)
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
                          {sectionModel.risk_assessment.stressScenarios.map((sc, i) => (
                            <div key={`sc-${i}`} className="rounded-lg bg-white/75 border border-slate-200 p-2.5">
                              <div className="font-semibold text-slate-800">{sc.name}</div>
                              <div className="font-mono font-bold text-slate-900">{fmtVal(sc.value)}{sc.unit || ''}</div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </article>
                )}

                {selectedSet.has('conflicting_findings') && (
                  <article className="neu-inset p-4 space-y-2.5" data-testid="preview-section-conflicting_findings">
                    <h4 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                      <span>6. Conflicting Findings</span>
                    </h4>
                    {sectionModel.conflicting_findings.conflicts.length === 0 ? (
                      <p className="text-xs text-slate-600">No conflicting signals detected between agents.</p>
                    ) : (
                      <div className="space-y-2">
                        {sectionModel.conflicting_findings.conflicts.map((c) => (
                          <div key={c.conflict_id} className="rounded-lg bg-white/80 border border-slate-200 p-3 text-xs space-y-1">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-slate-900">{c.title}</span>
                              <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-900 font-mono text-[10px] uppercase font-bold">
                                {c.severity}
                              </span>
                            </div>
                            <p className="text-slate-700">{c.explanation}</p>
                            <div className="font-mono text-[11px] text-slate-600">
                              Signal A: {c.signal_a} | Signal B: {c.signal_b}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </article>
                )}

                {selectedSet.has('supporting_sources') && (
                  <article className="neu-inset p-4 space-y-2.5" data-testid="preview-section-supporting_sources">
                    <h4 className="text-sm font-bold text-slate-900">7. Supporting Source Links and Timestamps</h4>
                    {sectionModel.supporting_sources.sources.length === 0 ? (
                      <p className="text-xs text-slate-600">No supporting source records available.</p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-xs text-left border-collapse">
                          <thead>
                            <tr className="border-b border-slate-300 text-slate-600 font-mono uppercase">
                              <th className="py-2 pr-3">Provider</th>
                              <th className="py-2 pr-3">Title</th>
                              <th className="py-2 pr-3">Published</th>
                              <th className="py-2 pr-3">Retrieved</th>
                              <th className="py-2">URL</th>
                            </tr>
                          </thead>
                          <tbody>
                            {sectionModel.supporting_sources.sources.map((src) => (
                              <tr key={src.source_id} className="border-b border-slate-200/80 text-slate-800">
                                <td className="py-2 pr-3 font-semibold">{src.provider_or_organization}</td>
                                <td className="py-2 pr-3">{src.title}</td>
                                <td className="py-2 pr-3 font-mono text-slate-600">{src.published_at || 'Not provided'}</td>
                                <td className="py-2 pr-3 font-mono text-slate-600">{src.retrieved_at || 'Not provided'}</td>
                                <td className="py-2">
                                  {src.url ? (
                                    <a
                                      href={src.url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="inline-flex items-center gap-1 text-blue-700 hover:text-blue-900 font-semibold underline"
                                    >
                                      <span>Open</span>
                                      <ExternalLink className="h-3 w-3" />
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
                  </article>
                )}

                {selectedSet.has('data_limitations') && (
                  <article className="neu-inset p-4 space-y-2.5" data-testid="preview-section-data_limitations">
                    <h4 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                      <HelpCircle className="h-4 w-4 text-red-600" />
                      <span>8. Data Limitations and Uncertainty</span>
                    </h4>
                    <div className="space-y-1.5 text-xs text-slate-800">
                      {sectionModel.data_limitations.missing.map((m, i) => (
                        <div key={`miss-${i}`} className="rounded bg-white/80 border border-red-200 px-3 py-2">
                          <strong className="text-red-800">Missing ({m.section} — {m.status}):</strong> {m.reason}
                        </div>
                      ))}
                      {sectionModel.data_limitations.datasetQuality.map((dq, i) => (
                        <div key={`dq-${i}`}>• <strong>{dq.name}:</strong> {fmtVal(dq.value)}{dq.unit || ''} ({dq.notes || dq.status})</div>
                      ))}
                      {sectionModel.data_limitations.warnings.map((w, i) => (
                        <div key={`w-${i}`}>• <strong>Warning:</strong> {w}</div>
                      ))}
                      {sectionModel.data_limitations.modelLimitations.map((ml, i) => (
                        <div key={`ml-${i}`}>• <strong>Model Limitation:</strong> {ml}</div>
                      ))}
                      {sectionModel.data_limitations.uncertainties.map((u, i) => (
                        <div key={`u-${i}`} className="text-slate-700">• <strong>Uncertainty:</strong> {u}</div>
                      ))}
                    </div>
                  </article>
                )}

                {selectedSet.has('final_overview') && (
                  <article className="neu-inset p-4 space-y-3" data-testid="preview-section-final_overview">
                    <h4 className="text-sm font-bold text-slate-900">9. Final Overview</h4>
                    {sectionModel.final_overview.combinedSummary && (
                      <p className="text-xs sm:text-sm text-slate-900 leading-relaxed font-medium">
                        {sectionModel.final_overview.combinedSummary}
                      </p>
                    )}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-lg bg-teal-50/70 border border-teal-200 p-3 space-y-1">
                        <div className="font-mono font-bold uppercase text-[10px] text-teal-900">Key Positive Findings</div>
                        {sectionModel.final_overview.positives.length === 0 ? (
                          <p className="text-slate-700">No verified positive signals recorded in completed modules.</p>
                        ) : (
                          sectionModel.final_overview.positives.map((p, i) => <div key={i} className="text-slate-800">• {p}</div>)
                        )}
                      </div>
                      <div className="rounded-lg bg-rose-50/70 border border-rose-200 p-3 space-y-1">
                        <div className="font-mono font-bold uppercase text-[10px] text-rose-900">Key Negative Findings</div>
                        {sectionModel.final_overview.negatives.length === 0 ? (
                          <p className="text-slate-700">No verified negative or high-risk signals recorded.</p>
                        ) : (
                          sectionModel.final_overview.negatives.map((n, i) => <div key={i} className="text-slate-800">• {n}</div>)
                        )}
                      </div>
                    </div>
                    {sectionModel.final_overview.marketOutlook && (
                      <div className="rounded-lg bg-white/80 border border-slate-200 p-3 text-xs text-slate-800">
                        <strong>Overall Company & Market Outlook:</strong> {sectionModel.final_overview.marketOutlook}
                      </div>
                    )}
                    <div className="text-xs text-slate-700 space-y-0.5">
                      <div className="font-mono font-bold uppercase text-[10px] text-slate-600">Important Considerations</div>
                      {sectionModel.final_overview.considerations.map((c, i) => (
                        <div key={i}>• {c}</div>
                      ))}
                    </div>
                  </article>
                )}
              </div>
            )}
          </div>
        </>
      ) : null}
    </section>
  );
}
