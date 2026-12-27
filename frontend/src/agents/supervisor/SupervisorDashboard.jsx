import React, { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import {
  Cpu,
  Play,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  HelpCircle,
  SkipForward,
  History,
  FileText,
  ShieldAlert,
  TrendingUp,
  Newspaper,
  Database,
  Download,
  BookOpenCheck,
} from 'lucide-react';
import CompanyAutocompleteInput from '../../components/ui/CompanyAutocompleteInput';
import PDFExportButton from '../../components/ui/PDFExportButton';
import AlertBanner from '../../components/ui/AlertBanner';
import Spinner from '../../components/ui/Spinner';
import StructuredReportSections from '../../components/research/StructuredReportSections';
import {
  submitSupervisorResearch,
  listSupervisorTasks,
  getSupervisorTaskProgress,
  getSupervisorTaskReport,
} from '../../services/supervisorService';
import {
  getStructuredResearchReport,
  downloadStructuredReportMarkdown,
  buildModule8PdfPayload,
} from '../../services/reportService';

const PERIODS = [
  { label: '1M', value: '1mo' },
  { label: '3M', value: '3mo' },
  { label: '6M', value: '6mo' },
  { label: '1Y', value: '1y' },
  { label: '2Y', value: '2y' },
  { label: '5Y', value: '5y' },
  { label: 'MAX', value: 'max' },
];

const MARKETS = [
  { label: 'Auto Detect', value: '' },
  { label: 'NSE (India)', value: 'NSE' },
  { label: 'BSE (India)', value: 'BSE' },
  { label: 'NASDAQ (US)', value: 'NASDAQ' },
  { label: 'NYSE (US)', value: 'NYSE' },
];

const INTENTS = [
  { label: 'Comprehensive (All Modules 1–6)', value: 'comprehensive' },
  { label: 'Fundamental Focused', value: 'fundamental' },
  { label: 'Technical & ML Focused', value: 'technical' },
  { label: 'News & Sentiment Focused', value: 'sentiment' },
  { label: 'Risk Focused', value: 'risk' },
  { label: 'Custom Agent Selection', value: 'custom' },
];

const AGENT_OPTIONS = [
  { id: 'market_data', label: 'Market Data & Validation (M1–2)' },
  { id: 'fundamental', label: 'Fundamental Analysis (M3)' },
  { id: 'technical_ml', label: 'Technical & ML Forecast (M4)' },
  { id: 'news_sentiment', label: 'News & Sentiment (M5)' },
  { id: 'risk', label: 'Risk Analysis (M6)' },
];

const STATUS_CONFIG = {
  pending: {
    label: 'Pending',
    badge: 'bg-slate-100 text-slate-700 border-slate-300',
    bar: '#94A3B8',
    Icon: Clock,
  },
  running: {
    label: 'Running',
    badge: 'bg-blue-50 text-blue-700 border-blue-200',
    bar: '#2563EB',
    Icon: RefreshCw,
  },
  completed: {
    label: 'Completed',
    badge: 'bg-teal-50 text-teal-800 border-teal-200',
    bar: '#0D9488',
    Icon: CheckCircle2,
  },
  retrying: {
    label: 'Retrying',
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    bar: '#D97706',
    Icon: RefreshCw,
  },
  failed: {
    label: 'Failed',
    badge: 'bg-red-50 text-red-800 border-red-200',
    bar: '#DC2626',
    Icon: XCircle,
  },
  unavailable: {
    label: 'Unavailable',
    badge: 'bg-orange-50 text-orange-800 border-orange-200',
    bar: '#EA580C',
    Icon: HelpCircle,
  },
  skipped: {
    label: 'Skipped',
    badge: 'bg-zinc-100 text-zinc-700 border-zinc-300',
    bar: '#71717A',
    Icon: SkipForward,
  },
};

const REPORT_STATUS_BADGE = {
  completed: 'bg-teal-50 text-teal-800 border-teal-200',
  completed_with_gaps: 'bg-amber-50 text-amber-800 border-amber-200',
  failed: 'bg-red-50 text-red-800 border-red-200',
  running: 'bg-blue-50 text-blue-700 border-blue-200',
  pending: 'bg-slate-100 text-slate-700 border-slate-300',
};

const SEVERITY_BADGE = {
  critical: 'bg-red-100 text-red-900 border-red-300',
  high: 'bg-orange-50 text-orange-800 border-orange-200',
  moderate: 'bg-amber-50 text-amber-800 border-amber-200',
  low: 'bg-slate-100 text-slate-700 border-slate-300',
};

const TICKER_REGEX = /^[A-Z0-9]{1,10}(\.[A-Z]{1,4}|-[A-Z]{1,2})?$/;

export default function SupervisorDashboard({ ticker: propTicker } = {}) {
  const initialTicker = (propTicker || '').trim().toUpperCase() || 'INFY.NS';

  const [tickerInput, setTickerInput] = useState(initialTicker);
  const [market, setMarket] = useState('');
  const [period, setPeriod] = useState('1y');
  const [researchIntent, setResearchIntent] = useState('comprehensive');
  const [rawQuery, setRawQuery] = useState('');
  const [selectedAgents, setSelectedAgents] = useState(AGENT_OPTIONS.map((a) => a.id));

  const [submitting, setSubmitting] = useState(false);
  const [loadingTasks, setLoadingTasks] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState(null);

  const [taskHistory, setTaskHistory] = useState([]);
  const [activeProgress, setActiveProgress] = useState(null);
  const [activeReport, setActiveReport] = useState(null);

  const [structuredReport, setStructuredReport] = useState(null);
  const [loadingStructured, setLoadingStructured] = useState(false);
  const [structuredError, setStructuredError] = useState(null);
  const [downloadingMd, setDownloadingMd] = useState(false);
  const [mdError, setMdError] = useState(null);

  const submitAbortRef = useRef(null);
  const detailAbortRef = useRef(null);
  const structuredAbortRef = useRef(null);

  const refreshTaskHistory = useCallback(async (signal) => {
    setLoadingTasks(true);
    try {
      const items = await listSupervisorTasks(signal);
      setTaskHistory(Array.isArray(items) ? items : []);
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err.message || 'Failed to load supervisor task history.');
      }
    } finally {
      setLoadingTasks(false);
    }
  }, []);

  const loadTaskById = useCallback(async (taskId) => {
    if (!taskId) return;
    if (detailAbortRef.current) detailAbortRef.current.abort();
    if (structuredAbortRef.current) structuredAbortRef.current.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;

    setLoadingDetail(true);
    setError(null);
    setStructuredReport(null);
    setStructuredError(null);
    setMdError(null);
    try {
      const [prog, rep] = await Promise.all([
        getSupervisorTaskProgress(taskId, controller.signal),
        getSupervisorTaskReport(taskId, controller.signal),
      ]);
      setActiveProgress(prog);
      setActiveReport(rep);
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err.message || 'Failed to load supervisor task details.');
      }
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      refreshTaskHistory(controller.signal);
    }, 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
      if (submitAbortRef.current) submitAbortRef.current.abort();
      if (detailAbortRef.current) detailAbortRef.current.abort();
      if (structuredAbortRef.current) structuredAbortRef.current.abort();
    };
  }, [refreshTaskHistory]);

  // Poll backend progress endpoint while a task is pending or running
  const activeTaskId = activeProgress?.task_id;
  const activeStatus = activeProgress?.report_status;
  useEffect(() => {
    if (!activeTaskId || (activeStatus !== 'pending' && activeStatus !== 'running')) {
      return undefined;
    }
    const controller = new AbortController();
    const interval = setInterval(async () => {
      try {
        const prog = await getSupervisorTaskProgress(activeTaskId, controller.signal);
        setActiveProgress(prog);
        if (prog.report_status !== 'pending' && prog.report_status !== 'running') {
          const rep = await getSupervisorTaskReport(activeTaskId, controller.signal);
          setActiveReport(rep);
          refreshTaskHistory(controller.signal);
        }
      } catch {
        // Ignore transient polling abort/network glitches
      }
    }, 2500);
    return () => {
      clearInterval(interval);
      controller.abort();
    };
  }, [activeTaskId, activeStatus, refreshTaskHistory]);

  const handleIntentChange = (newIntent) => {
    setResearchIntent(newIntent);
    if (newIntent === 'comprehensive') setSelectedAgents(AGENT_OPTIONS.map((a) => a.id));
    else if (newIntent === 'fundamental') setSelectedAgents(['market_data', 'fundamental']);
    else if (newIntent === 'technical') setSelectedAgents(['market_data', 'technical_ml']);
    else if (newIntent === 'sentiment') setSelectedAgents(['news_sentiment']);
    else if (newIntent === 'risk') setSelectedAgents(['market_data', 'risk']);
  };

  const toggleAgent = (agentId) => {
    setResearchIntent('custom');
    setSelectedAgents((prev) =>
      prev.includes(agentId) ? prev.filter((id) => id !== agentId) : [...prev, agentId]
    );
  };

  const handleSubmit = async (e) => {
    if (e?.preventDefault) e.preventDefault();
    if (submitting) return;

    const cleanTicker = (tickerInput || '').trim().toUpperCase();
    if (!cleanTicker || !TICKER_REGEX.test(cleanTicker)) {
      setError("Please enter a valid stock ticker symbol (e.g. 'AAPL', 'INFY.NS', 'TCS.BO').");
      return;
    }
    if (selectedAgents.length === 0) {
      setError('Please select at least one analytical agent to orchestrate.');
      return;
    }

    if (submitAbortRef.current) submitAbortRef.current.abort();
    if (structuredAbortRef.current) structuredAbortRef.current.abort();
    const controller = new AbortController();
    submitAbortRef.current = controller;

    setSubmitting(true);
    setError(null);
    setStructuredReport(null);
    setStructuredError(null);
    setMdError(null);

    try {
      const payload = {
        ticker: cleanTicker,
        period,
        research_intent: researchIntent,
        ...(market ? { market } : {}),
        ...(rawQuery.trim() ? { raw_query: rawQuery.trim() } : {}),
        ...(researchIntent === 'custom' ? { selected_agents: selectedAgents } : {}),
      };

      const resp = await submitSupervisorResearch(payload, controller.signal);
      setActiveReport(resp);

      if (resp?.task_id) {
        try {
          const prog = await getSupervisorTaskProgress(resp.task_id, controller.signal);
          setActiveProgress(prog);
        } catch {
          // Derive progress snapshot strictly from returned backend agent_statuses
          const total = resp.agent_statuses?.length || 0;
          const completed = (resp.agent_statuses || []).filter((a) => a.status === 'completed').length;
          setActiveProgress({
            task_id: resp.task_id,
            ticker: resp.ticker,
            report_status: resp.report_status,
            completed_agents: completed,
            total_agents: total,
            progress_pct: total > 0 ? 100 : 0,
            agent_statuses: resp.agent_statuses || [],
            updated_at: resp.generated_at,
          });
        }
        refreshTaskHistory(controller.signal);
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err.message || 'Supervised research execution failed.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const statusCounts = useMemo(() => {
    const statuses = activeProgress?.agent_statuses || activeReport?.agent_statuses || [];
    const counts = {
      total: activeProgress?.total_agents ?? statuses.length,
      completed: activeProgress?.completed_agents ?? 0,
      running: 0,
      failed: 0,
      pending: 0,
      retrying: 0,
      unavailable: 0,
      skipped: 0,
    };
    for (const s of statuses) {
      if (s.status in counts && s.status !== 'completed') {
        counts[s.status] += 1;
      }
    }
    return counts;
  }, [activeProgress, activeReport]);

  const displayedReport = activeReport;
  const displayedStatuses = activeProgress?.agent_statuses || displayedReport?.agent_statuses || [];
  const overallReportStatus = activeProgress?.report_status || displayedReport?.report_status || 'pending';
  const progressPct = activeProgress?.progress_pct ?? (displayedReport ? 100 : 0);

  const isReportReady =
    Boolean(displayedReport?.task_id) &&
    overallReportStatus !== 'pending' &&
    overallReportStatus !== 'running';

  const handleLoadStructuredReport = useCallback(async () => {
    const taskId = displayedReport?.task_id;
    if (!taskId || loadingStructured) return;
    if (structuredReport?.task_id === taskId) return;

    if (structuredAbortRef.current) structuredAbortRef.current.abort();
    const controller = new AbortController();
    structuredAbortRef.current = controller;

    setLoadingStructured(true);
    setStructuredError(null);
    try {
      const data = await getStructuredResearchReport(taskId, controller.signal);
      setStructuredReport(data);
    } catch (err) {
      if (err.name !== 'AbortError') {
        setStructuredError(err.message || 'Failed to load structured research report.');
      }
    } finally {
      setLoadingStructured(false);
    }
  }, [displayedReport?.task_id, loadingStructured, structuredReport?.task_id]);

  const handleDownloadMarkdown = useCallback(async () => {
    const taskId = displayedReport?.task_id;
    if (!taskId || downloadingMd) return;

    setDownloadingMd(true);
    setMdError(null);
    try {
      await downloadStructuredReportMarkdown(taskId, displayedReport?.ticker || 'REPORT');
    } catch (err) {
      if (err.name !== 'AbortError') {
        setMdError(err.message || 'Failed to download Markdown report.');
      }
    } finally {
      setDownloadingMd(false);
    }
  }, [displayedReport?.task_id, displayedReport?.ticker, downloadingMd]);

  const buildModule8PdfReport = useCallback(async () => {
    const taskId = displayedReport?.task_id;
    if (!taskId) return null;
    let rep = structuredReport;
    if (!rep || rep.task_id !== taskId) {
      rep = await getStructuredResearchReport(taskId);
      setStructuredReport(rep);
    }
    return buildModule8PdfPayload(rep);
  }, [displayedReport?.task_id, structuredReport]);

  const buildSupervisorPdfReport = () => {
    if (!displayedReport) return null;
    const outputs = displayedReport.agent_outputs || {};
    const md = outputs.market_data?.data;
    const fund = outputs.fundamental?.data;
    const tech = outputs.technical_ml?.data;
    const news = outputs.news_sentiment?.data;
    const risk = outputs.risk?.data;

    const conclusionText =
      displayedReport.report_status === 'completed'
        ? `All ${displayedReport.agent_statuses?.length || 0} planned modules completed cleanly for ${displayedReport.ticker}.`
        : displayedReport.report_status === 'completed_with_gaps'
          ? `Workflow completed with gaps: ${displayedReport.missing_information?.length || 0} unavailable/failed section(s) disclosed explicitly.`
          : `Supervised research failed for ${displayedReport.ticker}; no fabricated findings were generated.`;

    return {
      title: 'Supervised Multi-Agent Equity Research Report',
      sectionName: 'Module 7 — LangGraph Supervisor Agent',
      ticker: displayedReport.ticker,
      companyName: displayedReport.company_name || displayedReport.ticker,
      exchange: displayedReport.market,
      period: displayedReport.period,
      dataSource: md?.data_source || 'Multi-Agent Orchestration',
      executiveSummary: `${conclusionText}\n\n${fund?.executive_summary || md?.executive_summary || ''}`.trim(),
      kpis: [
        { label: 'Workflow Status', value: String(displayedReport.report_status || 'unknown').toUpperCase() },
        { label: 'Research Intent', value: String(displayedReport.research_intent || 'comprehensive').toUpperCase() },
        { label: 'Modules Completed', value: `${statusCounts.completed} / ${statusCounts.total}` },
        { label: 'Risk Classification', value: risk ? `${risk.overall_risk_score?.toFixed?.(1) ?? 'N/A'}/100 (${risk.risk_classification})` : 'Unavailable' },
        { label: 'Technical Trend', value: tech?.trend_classification || 'Unavailable' },
        { label: 'News Sentiment', value: news?.overall_sentiment ? String(news.overall_sentiment).toUpperCase() : 'Unavailable' },
        { label: 'Detected Conflicts', value: String(displayedReport.conflicts?.length || 0) },
        { label: 'Missing / Failed Sections', value: String(displayedReport.missing_information?.length || 0) },
      ],
      chartSelectors: [
        { selector: '#supervisor-root svg.supervisor-pdf-chart', all: true, title: 'Multi-Agent Execution Status' },
      ],
      sections: [
        {
          heading: 'Agent Execution & Retry Summary',
          columns: ['Module', 'Status', 'Retries', 'Error / Notes'],
          rows: (displayedReport.agent_statuses || []).map((a) => [
            a.module_name,
            a.status.toUpperCase(),
            `${a.retry_count}/${a.max_retries}`,
            a.error_message || (a.is_available ? 'OK' : 'Unavailable'),
          ]),
        },
        {
          heading: 'Research Plan Steps',
          columns: ['Step', 'Agent', 'Dependencies', 'Objective'],
          rows: (displayedReport.research_plan?.steps || []).map((s) => [
            String(s.step_order),
            s.module_name,
            s.depends_on?.length ? s.depends_on.join(', ') : 'None',
            s.objective,
          ]),
          emptyNote: 'No research plan recorded.',
        },
        {
          heading: 'Cross-Module Findings Summary',
          columns: ['Domain', 'Status', 'Evidence Summary'],
          rows: [
            ['Market Data & Validation', outputs.market_data?.status || 'unavailable', outputs.market_data?.summary || 'Unavailable'],
            ['Fundamental Analysis', outputs.fundamental?.status || 'unavailable', outputs.fundamental?.summary || 'Unavailable'],
            ['Technical & ML Forecast', outputs.technical_ml?.status || 'unavailable', outputs.technical_ml?.summary || 'Unavailable'],
            ['News & Sentiment', outputs.news_sentiment?.status || 'unavailable', outputs.news_sentiment?.summary || 'Unavailable'],
            ['Risk Analysis', outputs.risk?.status || 'unavailable', outputs.risk?.summary || 'Unavailable'],
          ],
        },
        {
          heading: 'Detected Conflicts & Uncertainty',
          columns: ['Title', 'Severity', 'Signal A', 'Signal B', 'Explanation'],
          rows: (displayedReport.conflicts || []).map((c) => [
            c.title,
            String(c.severity).toUpperCase(),
            c.signal_a,
            c.signal_b,
            c.explanation,
          ]),
          emptyNote: 'No cross-module or filing conflicts detected.',
        },
        {
          heading: 'Missing Information & Validation Issues',
          columns: ['Section / Agent', 'Status', 'Reason'],
          rows: [
            ...(displayedReport.missing_information || []).map((m) => [m.section, String(m.status).toUpperCase(), m.reason]),
            ...(displayedReport.validation_errors || []).map((v) => [v.agent_id, v.code, v.message]),
          ],
          emptyNote: 'No missing information or validation errors recorded.',
        },
      ],
      warnings: displayedReport.warnings || [],
      limitations: [
        conclusionText,
        ...((displayedReport.final_report?.research_limitations) || []),
      ].join(' '),
      filename: `SAI_ANALYSIS_${displayedReport.ticker.replace(/[^A-Za-z0-9_-]/g, '_')}_Supervisor_Report.pdf`,
    };
  };

  const outputs = displayedReport?.agent_outputs || {};
  const mdData = outputs.market_data?.data;
  const fundData = outputs.fundamental?.data;
  const techData = outputs.technical_ml?.data;
  const newsData = outputs.news_sentiment?.data;
  const riskData = outputs.risk?.data;

  return (
    <div id="supervisor-root" className="space-y-6">
      {/* Header & Controls */}
      <section className="neu-card p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl neu-inset text-blue-600 shrink-0">
              <Cpu className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-xl sm:text-2xl font-bold text-slate-900">Supervisor Agent</h1>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-teal-50 text-teal-800 border border-teal-200">
                  MODULE 7 · ACTIVE
                </span>
              </div>
              <p className="text-xs sm:text-sm text-slate-600 mt-0.5">
                LangGraph multi-agent orchestration across Modules 1–6: deterministic planning, parallel execution, conflict detection & unified reporting.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            <button
              type="button"
              onClick={() => refreshTaskHistory()}
              disabled={loadingTasks || submitting}
              className="btn-secondary text-xs px-3 py-1.5"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingTasks ? 'animate-spin' : ''}`} />
              <span>Refresh Tasks</span>
            </button>
            <PDFExportButton
              buildReport={buildSupervisorPdfReport}
              disabled={!displayedReport || submitting}
              label="Export PDF"
            />
          </div>
        </div>

        {/* 1. Research Request Form */}
        <form onSubmit={handleSubmit} className="space-y-3 pt-2 border-t border-slate-300/60">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-4">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Stock Ticker / Company</label>
              <CompanyAutocompleteInput
                value={tickerInput}
                onChange={(val) => setTickerInput(val)}
                onSelect={(item) => {
                  const sym = (item?.ticker || item || '').trim().toUpperCase();
                  if (sym) setTickerInput(sym);
                }}
                placeholder="e.g. INFY.NS, AAPL"
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Market</label>
              <select
                value={market}
                onChange={(e) => setMarket(e.target.value)}
                className="input-base py-2 text-xs"
                aria-label="Exchange Market"
              >
                {MARKETS.map((m) => (
                  <option key={m.value || 'auto'} value={m.value}>{m.label}</option>
                ))}
              </select>
            </div>

            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Research Period</label>
              <select
                value={period}
                onChange={(e) => setPeriod(e.target.value)}
                className="input-base py-2 text-xs"
                aria-label="Research Period"
              >
                {PERIODS.map((p) => (
                  <option key={p.value} value={p.value}>{p.label}</option>
                ))}
              </select>
            </div>

            <div className="md:col-span-4">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Research Intent</label>
              <select
                value={researchIntent}
                onChange={(e) => handleIntentChange(e.target.value)}
                className="input-base py-2 text-xs"
                aria-label="Research Intent"
              >
                {INTENTS.map((i) => (
                  <option key={i.value} value={i.value}>{i.label}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
            <div className="md:col-span-9">
              <input
                type="text"
                value={rawQuery}
                onChange={(e) => setRawQuery(e.target.value)}
                placeholder="Optional research question (e.g. Evaluate earnings risk and momentum)..."
                className="input-base py-2 text-xs"
                aria-label="Research Question"
              />
            </div>
            <div className="md:col-span-3">
              <button type="submit" disabled={submitting} className="btn-primary w-full py-2 text-xs">
                {submitting ? <Spinner className="h-3.5 w-3.5 text-white" /> : <Play className="h-3.5 w-3.5" />}
                <span>{submitting ? 'Orchestrating...' : 'Run Research'}</span>
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs pt-1">
            <span className="font-mono text-slate-600 font-semibold">AGENTS:</span>
            {AGENT_OPTIONS.map((opt) => (
              <label key={opt.id} className="inline-flex items-center gap-1.5 text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedAgents.includes(opt.id)}
                  onChange={() => toggleAgent(opt.id)}
                  className="rounded border-slate-300 text-blue-600"
                />
                <span>{opt.label}</span>
              </label>
            ))}
          </div>
        </form>
      </section>

      {error && <AlertBanner type="error" message={error} onClose={() => setError(null)} />}

      {/* Previous Research Tasks Selector */}
      <section className="neu-card p-4 space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-blue-600" />
            <h2 className="text-sm font-bold text-slate-900">Supervisor Task History</h2>
          </div>
          <span className="text-xs font-mono text-slate-600">
            {loadingTasks ? 'Loading...' : `${taskHistory.length} saved task(s)`}
          </span>
        </div>

        {taskHistory.length === 0 ? (
          <p className="text-xs text-slate-600">
            No previous supervisor research tasks found. Submit a ticker above to orchestrate Modules 1–6.
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {taskHistory.slice(0, 10).map((t) => {
              const isSelected = displayedReport?.task_id === t.task_id || activeProgress?.task_id === t.task_id;
              const badgeCls = REPORT_STATUS_BADGE[t.report_status] || REPORT_STATUS_BADGE.pending;
              return (
                <button
                  key={t.task_id}
                  type="button"
                  onClick={() => loadTaskById(t.task_id)}
                  className={`px-3 py-1.5 rounded-xl border text-xs font-mono flex items-center gap-2 transition-all ${
                    isSelected
                      ? 'bg-blue-600 text-white border-blue-600 shadow-sm'
                      : 'bg-white/80 text-slate-800 border-slate-300 hover:bg-white'
                  }`}
                >
                  <span className="font-bold">#{t.task_id} {t.ticker}</span>
                  <span className={`px-1.5 py-0.5 rounded text-[10px] border ${isSelected ? 'bg-blue-700 text-white border-blue-400' : badgeCls}`}>
                    {t.report_status}
                  </span>
                  <span className="text-[11px] opacity-85">
                    {t.completed_agents}/{t.total_agents} ({t.progress_pct}%)
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {(submitting || loadingDetail) && (
        <div className="neu-card p-8 flex items-center justify-center gap-3">
          <Spinner className="h-5 w-5 text-blue-600" />
          <span className="text-sm font-mono text-slate-700">
            {submitting
              ? `Supervisor orchestrating Modules 1–6 for ${tickerInput.trim().toUpperCase()}...`
              : 'Loading persisted supervisor task and unified report...'}
          </span>
        </div>
      )}

      {!submitting && !loadingDetail && (activeProgress || displayedReport) && (
        <>
          {/* 2. Research Progress Tracker */}
          <section className="neu-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-300/70 pb-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Execution Progress — {displayedReport?.company_name || activeProgress?.ticker} ({displayedReport?.ticker || activeProgress?.ticker})
                </h2>
                <p className="text-xs font-mono text-slate-600">
                  Task #{displayedReport?.task_id ?? activeProgress?.task_id} · Intent: {displayedReport?.research_intent || 'comprehensive'} · Period: {displayedReport?.period || period}
                </p>
              </div>
              <span className={`px-3 py-1 rounded-xl border text-xs font-mono font-bold uppercase ${REPORT_STATUS_BADGE[overallReportStatus] || REPORT_STATUS_BADGE.pending}`}>
                {overallReportStatus.replace(/_/g, ' ')} · {progressPct.toFixed(1)}%
              </span>
            </div>

            <div className="w-full h-3 rounded-full bg-slate-200 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  overallReportStatus === 'failed'
                    ? 'bg-red-600'
                    : overallReportStatus === 'completed_with_gaps'
                      ? 'bg-amber-500'
                      : 'bg-blue-600'
                }`}
                style={{ width: `${Math.min(100, Math.max(0, progressPct))}%` }}
              />
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {[
                { label: 'Total Agents', val: statusCounts.total, cls: 'text-slate-900' },
                { label: 'Completed', val: statusCounts.completed, cls: 'text-teal-700' },
                { label: 'Running', val: statusCounts.running, cls: 'text-blue-700' },
                { label: 'Failed', val: statusCounts.failed, cls: 'text-red-700' },
                { label: 'Pending', val: statusCounts.pending, cls: 'text-slate-600' },
              ].map((kpi) => (
                <div key={kpi.label} className="neu-inset p-3">
                  <div className="text-[11px] font-mono uppercase text-slate-600">{kpi.label}</div>
                  <div className={`text-xl font-extrabold font-mono mt-0.5 ${kpi.cls}`}>{kpi.val}</div>
                </div>
              ))}
            </div>

            {/* 3. Agent Status Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5 pt-1">
              {displayedStatuses.map((item) => {
                const cfg = STATUS_CONFIG[item.status] || STATUS_CONFIG.unavailable;
                const IconComp = cfg.Icon;
                return (
                  <div key={item.agent_id} className="neu-inset p-3.5 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-xs font-bold text-slate-900">{item.module_name}</span>
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10px] font-mono font-bold uppercase shrink-0 ${cfg.badge}`}>
                        <IconComp className="h-3 w-3" />
                        <span>{cfg.label}</span>
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-mono text-slate-600">
                      <span>Retries: <strong className="text-slate-900">{item.retry_count}/{item.max_retries}</strong></span>
                      <span>Output: <strong className="text-slate-900">{item.is_available ? 'Available' : 'Missing'}</strong></span>
                    </div>
                    {item.error_message && (
                      <p className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg px-2.5 py-1.5">
                        {item.error_message}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Compact SVG Execution Status Chart (also captured into PDF) */}
            {displayedStatuses.length > 0 && (
              <div className="neu-inset p-3.5">
                <h4 className="text-xs font-semibold text-slate-700 mb-2">Module Execution & Retry Telemetry</h4>
                <svg viewBox="0 0 840 160" className="supervisor-pdf-chart w-full h-auto block">
                  {displayedStatuses.map((item, idx) => {
                    const cfg = STATUS_CONFIG[item.status] || STATUS_CONFIG.unavailable;
                    const y = 14 + idx * 28;
                    const barW = item.status === 'completed' ? 420 : item.status === 'running' ? 240 : 140;
                    return (
                      <g key={item.agent_id}>
                        <text x="8" y={y + 14} fontSize="11" fill="#1E293B" fontFamily="sans-serif" fontWeight="600">
                          {item.agent_id.toUpperCase()}
                        </text>
                        <rect x="160" y={y + 2} width="420" height="16" rx="4" fill="#E2E8F0" />
                        <rect x="160" y={y + 2} width={barW} height="16" rx="4" fill={cfg.bar} />
                        <text x="595" y={y + 14} fontSize="11" fill="#334155" fontFamily="monospace">
                          {cfg.label} (retries: {item.retry_count}/{item.max_retries})
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>
            )}
          </section>

          {/* 4. Conflicts & Missing Information */}
          {displayedReport && (
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Detected Conflicts */}
              <div className="neu-card p-5 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-300/70 pb-2.5">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                    <h3 className="text-base font-bold text-slate-900">Conflicts & Uncertainty</h3>
                  </div>
                  <span className="text-xs font-mono text-slate-600">
                    {displayedReport.conflicts?.length || 0} conflict(s)
                  </span>
                </div>

                {(!displayedReport.conflicts || displayedReport.conflicts.length === 0) ? (
                  <p className="text-xs text-slate-600">No cross-module or filing conflicts detected across completed analyses.</p>
                ) : (
                  <div className="space-y-3">
                    {displayedReport.conflicts.map((c) => (
                      <div key={c.conflict_id} className="neu-inset p-3.5 space-y-1.5">
                        <div className="flex items-start justify-between gap-2">
                          <span className="text-xs font-bold text-slate-900">{c.title}</span>
                          <span className={`px-2 py-0.5 rounded border text-[10px] font-mono uppercase font-bold ${SEVERITY_BADGE[c.severity] || SEVERITY_BADGE.moderate}`}>
                            {c.severity}
                          </span>
                        </div>
                        <p className="text-xs text-slate-700">{c.explanation}</p>
                        <div className="text-[11px] font-mono text-slate-600 space-y-0.5 pt-1">
                          <div>Signal A: <strong className="text-slate-900">{c.signal_a}</strong></div>
                          <div>Signal B: <strong className="text-slate-900">{c.signal_b}</strong></div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Missing Information & Validation Issues */}
              <div className="neu-card p-5 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-300/70 pb-2.5">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="h-4 w-4 text-red-600" />
                    <h3 className="text-base font-bold text-slate-900">Missing Information & Validation Issues</h3>
                  </div>
                  <span className="text-xs font-mono text-slate-600">
                    {(displayedReport.missing_information?.length || 0) + (displayedReport.validation_errors?.length || 0)} item(s)
                  </span>
                </div>

                {(!displayedReport.missing_information?.length && !displayedReport.validation_errors?.length) ? (
                  <p className="text-xs text-slate-600">All planned analyses returned validated outputs with zero missing sections.</p>
                ) : (
                  <div className="space-y-2.5">
                    {(displayedReport.missing_information || []).map((m, idx) => (
                      <div key={`miss-${idx}`} className="neu-inset p-3 space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-slate-900">{m.section}</span>
                          <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 text-[10px] font-mono uppercase font-bold">
                            {m.status}
                          </span>
                        </div>
                        <p className="text-xs text-slate-700">{m.reason}</p>
                        <p className="text-[11px] font-mono text-slate-500">{m.impact_on_report}</p>
                      </div>
                    ))}
                    {(displayedReport.validation_errors || []).map((v, idx) => (
                      <div key={`val-${idx}`} className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900">
                        <strong className="font-mono uppercase">{v.agent_id}</strong> ({v.code}): {v.message}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>
          )}

          {/* 5. Unified Research Report */}
          {displayedReport && (
            <section className="neu-card p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-300/70 pb-3">
                <div className="flex items-center gap-2">
                  <FileText className="h-5 w-5 text-blue-600" />
                  <h2 className="text-lg font-bold text-slate-900">Unified Multi-Agent Research Report</h2>
                </div>
                <span className="text-xs font-mono text-slate-600">
                  Generated: {displayedReport.generated_at}
                </span>
              </div>

              {/* Executive Summary & Final Conclusion */}
              <div className="neu-inset p-4 space-y-2">
                <div className="text-xs font-mono uppercase font-semibold text-slate-600">Executive Summary & Final Conclusion</div>
                <p className="text-sm font-medium text-slate-900 leading-relaxed">
                  {displayedReport.report_status === 'completed'
                    ? `Supervised research for ${displayedReport.company_name} (${displayedReport.ticker}) completed across all ${displayedReport.agent_statuses.length} modules.`
                    : displayedReport.report_status === 'completed_with_gaps'
                      ? `Supervised research for ${displayedReport.company_name} (${displayedReport.ticker}) completed with gaps (${displayedReport.missing_information?.length || 0} missing/unavailable section(s) disclosed below).`
                      : `Supervised research for ${displayedReport.ticker} failed to produce complete findings.`}
                </p>
                {fundData?.executive_summary && (
                  <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">{fundData.executive_summary}</p>
                )}
              </div>

              {/* Research Plan */}
              {displayedReport.research_plan?.steps?.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-sm font-bold text-slate-900">Execution Plan</h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left border-collapse">
                      <thead>
                        <tr className="border-b border-slate-300 text-slate-600 font-mono uppercase">
                          <th className="py-2 pr-3">#</th>
                          <th className="py-2 pr-3">Module</th>
                          <th className="py-2 pr-3">Dependencies</th>
                          <th className="py-2">Objective</th>
                        </tr>
                      </thead>
                      <tbody>
                        {displayedReport.research_plan.steps.map((s) => (
                          <tr key={s.agent_id} className="border-b border-slate-200/80 text-slate-800">
                            <td className="py-2 pr-3 font-mono font-bold">{s.step_order}</td>
                            <td className="py-2 pr-3 font-semibold">{s.module_name}</td>
                            <td className="py-2 pr-3 font-mono text-slate-600">{s.depends_on?.length ? s.depends_on.join(', ') : 'None'}</td>
                            <td className="py-2 text-slate-700">{s.objective}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Domain Findings Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Market Data & Validation */}
                <div className="neu-inset p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                    <Database className="h-4 w-4 text-blue-600" />
                    <span>Market Data & Dataset Validation (M1–2)</span>
                  </div>
                  {mdData ? (
                    <>
                      <p className="text-xs text-slate-700">{mdData.executive_summary}</p>
                      <p className="text-[11px] font-mono text-slate-600">
                        Source: {mdData.data_source} · Candles: {mdData.candles_count} · Quality: {mdData.data_quality_score}/100 ({mdData.validation_status})
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-slate-600">{outputs.market_data?.summary || 'Unavailable'}</p>
                  )}
                </div>

                {/* Fundamental Analysis */}
                <div className="neu-inset p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                    <TrendingUp className="h-4 w-4 text-teal-600" />
                    <span>Fundamental Analysis (M3)</span>
                  </div>
                  {fundData ? (
                    <>
                      <p className="text-xs text-slate-700">{fundData.executive_summary}</p>
                      <p className="text-[11px] font-mono text-slate-600">
                        P/E: {fundData.valuation_ratios?.trailing_pe?.formatted || 'N/A'} · ROE: {fundData.profitability?.return_on_equity?.formatted || 'N/A'} · Stability: {fundData.debt_and_stability?.stability_rating || 'N/A'}
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-slate-600">{outputs.fundamental?.summary || 'Unavailable'}</p>
                  )}
                </div>

                {/* Technical Analysis & ML Forecast */}
                <div className="neu-inset p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                    <TrendingUp className="h-4 w-4 text-indigo-600" />
                    <span>Technical Analysis & ML Forecast (M4)</span>
                  </div>
                  {techData ? (
                    <>
                      <p className="text-xs text-slate-700">{outputs.technical_ml?.summary}</p>
                      <p className="text-[11px] font-mono text-slate-600">
                        Trend: {techData.trend_classification} · ML Forecast Status: {techData.ml_price_forecast?.status || 'unavailable'}
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-slate-600">{outputs.technical_ml?.summary || 'Unavailable'}</p>
                  )}
                </div>

                {/* News & Sentiment */}
                <div className="neu-inset p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                    <Newspaper className="h-4 w-4 text-sky-600" />
                    <span>News & Sentiment Analysis (M5)</span>
                  </div>
                  {newsData ? (
                    <>
                      <p className="text-xs text-slate-700">{outputs.news_sentiment?.summary}</p>
                      <p className="text-[11px] font-mono text-slate-600">
                        Overall: {String(newsData.overall_sentiment).toUpperCase()} · Developments: {newsData.developments?.total_developments ?? 0} · Filing Conflicts: {newsData.conflicts_and_uncertainty?.conflicts_count ?? 0}
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-slate-600">{outputs.news_sentiment?.summary || 'Unavailable'}</p>
                  )}
                </div>
              </div>

              {/* Risk Analysis */}
              <div className="neu-inset p-4 space-y-1.5">
                <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                  <ShieldAlert className="h-4 w-4 text-amber-600" />
                  <span>Quantitative Risk Analysis (M6)</span>
                </div>
                {riskData ? (
                  <>
                    <p className="text-xs text-slate-700">{outputs.risk?.summary}</p>
                    <p className="text-[11px] font-mono text-slate-600">
                      Risk Score: {riskData.overall_risk_score?.toFixed?.(1) ?? 'N/A'}/100 ({riskData.risk_classification}) · Benchmark: {riskData.analysis?.benchmark_ticker} · Stress Scenarios: {riskData.stress_test?.scenarios?.length ?? 0} (Hypothetical)
                    </p>
                  </>
                ) : (
                  <p className="text-xs text-slate-600">{outputs.risk?.summary || 'Unavailable'}</p>
                )}
              </div>

              {/* Warnings & Limitations */}
              {(displayedReport.warnings?.length > 0 || displayedReport.final_report?.research_limitations?.length > 0) && (
                <div className="rounded-xl border border-slate-300 bg-slate-100/80 p-3.5 space-y-1.5 text-xs text-slate-700">
                  <div className="font-mono font-bold uppercase text-slate-800">Warnings & Research Limitations</div>
                  {(displayedReport.warnings || []).map((w, i) => (
                    <div key={`warn-${i}`}>• {w}</div>
                  ))}
                  {(displayedReport.final_report?.research_limitations || []).map((l, i) => (
                    <div key={`lim-${i}`} className="text-slate-600">• {l}</div>
                  ))}
                </div>
              )}

              {/* Module 8: Structured Evidence-Backed Report Actions */}
              <div className="neu-inset p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-mono font-bold uppercase text-slate-700">
                    Module 8 · Evidence-Backed Report Generation
                  </div>
                  <p className="text-xs text-slate-600 mt-0.5">
                    View strictly separated Factual Data, Calculated Metrics, AI Interpretations, source links, and export to Markdown or PDF without rerunning agents.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={handleLoadStructuredReport}
                    disabled={!isReportReady || loadingStructured}
                    className="btn-primary text-xs px-3 py-1.5"
                    data-testid="view-structured-report-btn"
                  >
                    {loadingStructured ? <Spinner className="h-3.5 w-3.5 text-white" /> : <BookOpenCheck className="h-3.5 w-3.5" />}
                    <span>
                      {structuredReport?.task_id === displayedReport.task_id
                        ? 'Structured Report Loaded'
                        : 'View Structured Report'}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadMarkdown}
                    disabled={!isReportReady || downloadingMd}
                    className="btn-secondary text-xs px-3 py-1.5"
                    data-testid="download-markdown-btn"
                  >
                    {downloadingMd ? <Spinner className="h-3.5 w-3.5" /> : <Download className="h-3.5 w-3.5" />}
                    <span>{downloadingMd ? 'Downloading...' : 'Download Markdown'}</span>
                  </button>
                  <PDFExportButton
                    buildReport={buildModule8PdfReport}
                    disabled={!isReportReady || submitting}
                    label="Export Structured PDF"
                  />
                </div>
              </div>
              {mdError && <AlertBanner variant="error" message={mdError} />}
            </section>
          )}

          {/* 6. Module 8 Structured Research Report Viewer */}
          {(loadingStructured || structuredError || structuredReport) && (
            <StructuredReportSections
              report={structuredReport}
              loading={loadingStructured}
              error={structuredError}
              onRetry={handleLoadStructuredReport}
            />
          )}
        </>
      )}
    </div>
  );
}
