/**
 * reportService.js
 * Frontend API client for Module 8: AI-Powered Research Report Generation.
 * Reuses the authenticated HTTP-only cookie pattern from supervisorService.js
 * and maps Module 8 StructuredResearchReport data for PDF & Markdown export.
 */

import {
  renderBarChartDataUrl,
  renderDualPanelMacdDataUrl,
  renderLineChartDataUrl,
  renderRiskGaugeAndPillarsDataUrl,
} from '../utils/pdfReportGenerator';

const REPORTS_API_BASE = '/api/reports';

export const REPORT_TYPES = [
  {
    id: 'complete',
    label: 'Complete AI Research Report',
    description: 'Comprehensive multi-agent equity report across all nine sections.',
    sections: [
      'company_overview',
      'fundamental_analysis',
      'technical_analysis',
      'news_sentiment',
      'risk_assessment',
      'conflicting_findings',
      'supporting_sources',
      'data_limitations',
      'final_overview',
    ],
  },
  {
    id: 'company_overview',
    label: 'Company Overview',
    description: 'Company profile, business description, market telemetry, and supporting sources.',
    sections: ['company_overview', 'supporting_sources', 'data_limitations', 'final_overview'],
  },
  {
    id: 'fundamental',
    label: 'Fundamental Analysis',
    description: 'Revenue, profitability, balance sheet stability, valuation ratios, and sources.',
    sections: [
      'company_overview',
      'fundamental_analysis',
      'supporting_sources',
      'data_limitations',
      'final_overview',
    ],
  },
  {
    id: 'technical',
    label: 'Technical Analysis',
    description: 'Historical price trend, moving averages, RSI/MACD indicators, and signals.',
    sections: [
      'company_overview',
      'technical_analysis',
      'supporting_sources',
      'data_limitations',
      'final_overview',
    ],
  },
  {
    id: 'news_sentiment',
    label: 'News and Sentiment',
    description: 'Financial news, sentiment classification, announcements, and filing conflicts.',
    sections: [
      'company_overview',
      'news_sentiment',
      'conflicting_findings',
      'supporting_sources',
      'data_limitations',
      'final_overview',
    ],
  },
  {
    id: 'risk',
    label: 'Risk Assessment',
    description: 'Risk score, volatility, VaR/CVaR, drawdown, stress tests, and conflicts.',
    sections: [
      'company_overview',
      'risk_assessment',
      'conflicting_findings',
      'supporting_sources',
      'data_limitations',
      'final_overview',
    ],
  },
];

function buildApiError(status, detail, fallback) {
  let message = detail || fallback;
  if (status === 401) {
    message = 'Your session has expired. Please sign in again.';
  } else if (status === 404 && !detail) {
    message = 'Structured research report not found for this task.';
  } else if (status === 409 && !detail) {
    message = 'Research report is not ready yet.';
  }
  const err = new Error(message);
  err.status = status;
  return err;
}

/**
 * Fetch structured three-tier research report from persisted Module 7 results.
 * Endpoint: GET /api/reports/{task_id}
 */
export async function getStructuredResearchReport(taskId, signal) {
  const res = await fetch(`${REPORTS_API_BASE}/${encodeURIComponent(taskId)}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    credentials: 'include',
    signal,
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw buildApiError(
      res.status,
      errBody.detail,
      `Failed to fetch structured research report (${res.status}).`
    );
  }

  return await res.json();
}

/**
 * Controlled recovery for incomplete historical research records:
 * Executes only missing/failed Modules 1–6 while reusing already-completed outputs.
 * Endpoint: POST /api/reports/{task_id}/refresh-missing
 */
export async function refreshMissingReportAnalyses(taskId, signal) {
  const res = await fetch(
    `${REPORTS_API_BASE}/${encodeURIComponent(taskId)}/refresh-missing`,
    {
      method: 'POST',
      headers: { Accept: 'application/json' },
      credentials: 'include',
      signal,
    }
  );

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw buildApiError(
      res.status,
      errBody.detail,
      `Failed to refresh missing analyses (${res.status}).`
    );
  }

  return await res.json();
}

/**
 * Download backend-generated Markdown (.md) research report.
 * Endpoint: GET /api/reports/{task_id}/markdown
 */
export async function downloadStructuredReportMarkdown(taskId, tickerHint = 'REPORT', signal) {
  const res = await fetch(`${REPORTS_API_BASE}/${encodeURIComponent(taskId)}/markdown`, {
    method: 'GET',
    headers: { Accept: 'text/markdown, text/plain' },
    credentials: 'include',
    signal,
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw buildApiError(
      res.status,
      errBody.detail,
      `Failed to download Markdown report (${res.status}).`
    );
  }

  const markdownText = await res.text();
  const disposition = res.headers.get('content-disposition') || '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const safeTicker = String(tickerHint || 'REPORT').replace(/[^A-Za-z0-9._-]/g, '_');
  const filename = match?.[1] || `${safeTicker}_research_report_${taskId}.md`;

  const blob = new Blob([markdownText], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.rel = 'noopener';
  link.style.display = 'none';
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    if (link.parentNode) document.body.removeChild(link);
    setTimeout(() => {
      try {
        URL.revokeObjectURL(url);
      } catch {
        // Ignore cleanup error
      }
    }, 60000);
  }

  return { filename, byteLength: blob.size };
}

/**
 * Converts a Module 8 StructuredResearchReport into the shared generatePDFReport() payload
 * while preserving the three evidence tiers, source URLs, timestamps, conflicts,
 * missing information, warnings, limitations, and agent statuses.
 */
export function buildModule8PdfPayload(report) {
  if (!report) return null;

  const factual = report.factual_data || {};
  const calc = report.calculated_metrics || {};
  const interp = report.ai_interpretations || {};
  const sources = Array.isArray(report.supporting_sources) ? report.supporting_sources : [];
  const conflicts = Array.isArray(report.conflicts) ? report.conflicts : [];
  const missing = Array.isArray(report.missing_information) ? report.missing_information : [];
  const warnings = Array.isArray(report.warnings) ? report.warnings : [];
  const limitations = Array.isArray(report.data_limitations) ? report.data_limitations : [];
  const statuses = Array.isArray(report.agent_statuses) ? report.agent_statuses : [];

  const profileRows = Object.entries(factual.company_profile || {}).map(([k, v]) => [
    k,
    v === null || v === undefined || v === '' ? 'Unavailable' : String(v),
  ]);
  const telemetryRows = Object.entries(factual.market_telemetry || {}).map(([k, v]) => [
    k,
    v === null || v === undefined || v === '' ? 'Unavailable' : String(v),
  ]);
  const factualRows = [
    ...(factual.fundamental_facts || []).map((item) => [
      item.label,
      item.value === null || item.value === undefined ? 'Unavailable' : String(item.value),
      item.unit || '-',
      item.source_provider || 'N/A',
      item.observed_at || 'Not provided',
    ]),
    ...(factual.raw_observations || []).map((item) => [
      item.label,
      item.value === null || item.value === undefined ? 'Unavailable' : String(item.value),
      item.unit || '-',
      item.source_provider || 'N/A',
      item.observed_at || 'Not provided',
    ]),
  ];

  const newsRows = deduplicateNewsEntries(factual.verified_news_and_developments || []).map((n) => [
    n.title || 'Item',
    n.source_type || 'news',
    n.published_at || 'Not provided',
    n.url || 'Not provided',
  ]);

  const allCalcMetrics = [
    ...(calc.dataset_quality || []),
    ...(calc.fundamental_metrics || []),
    ...(calc.technical_metrics || []),
    ...(calc.risk_metrics || []),
    ...(calc.stress_scenarios || []),
  ];
  const calcRows = allCalcMetrics.map((m) => [
    m.module_id || '-',
    m.name,
    m.value === null || m.value === undefined ? 'Unavailable' : String(m.value),
    m.unit || '-',
    String(m.status || 'available').toUpperCase(),
  ]);

  const interpRows = (interp.items || []).map((item) => [
    item.topic,
    item.module_id,
    item.classification_or_tier || (item.is_forecast ? 'Forecast Outlook' : 'Interpretation'),
    item.interpretation,
  ]);

  const safeTicker = String(report.ticker || 'MARKET').replace(/[^A-Za-z0-9_-]/g, '_');
  const chartsBySection = buildSectionChartsFromReport(report);
  const { positives, negatives } = derivePositiveAndNegativeFindings(report);

  return {
    includeCoverPage: true,
    reportType: 'Complete AI Research Report (Module 8)',
    taskId: report.task_id,
    title: 'Module 8 — Evidence-Backed Equity Research Report',
    subtitle: 'Three-Tier Financial Intelligence: Factual Data, Calculated Metrics & AI Interpretations',
    sectionName: `Task #${report.task_id ?? 'N/A'} • ${String(report.report_status || '').toUpperCase()}`,
    ticker: report.ticker,
    companyName: report.company_name || report.ticker,
    exchange: report.market,
    period: report.period,
    dataSource: report.factual_data?.market_telemetry?.data_source || 'Modules 1–7 Persisted Evidence',
    executiveOverview: {
      summary: `[AI-GENERATED INTERPRETATION — NOT VERIFIED FACT]\n${interp.executive_summary || ''}\n\nConclusion: ${interp.final_conclusion || ''}`.trim(),
      importantFindings: [
        { label: 'Task ID', value: report.task_id ?? 'N/A' },
        { label: 'Report Status', value: String(report.report_status || 'unknown').toUpperCase() },
        { label: 'Research Intent', value: String(report.research_intent || 'comprehensive').toUpperCase() },
        { label: 'Supporting Sources', value: String(sources.length) },
        { label: 'Detected Conflicts', value: String(conflicts.length) },
        { label: 'Missing Sections', value: String(missing.length) },
      ],
      positives,
      negatives,
    },
    charts: [
      ...chartsBySection.company_overview,
      ...chartsBySection.fundamental_analysis,
      ...chartsBySection.technical_analysis,
      ...chartsBySection.news_sentiment,
      ...chartsBySection.risk_assessment,
    ],
    sections: [
      {
        heading: 'A. Factual Data — Company Profile & Market Telemetry (Directly Observed)',
        columns: ['Attribute', 'Observed Value'],
        rows: [...profileRows, ...telemetryRows],
        emptyNote: 'No directly observed company profile or market telemetry recorded.',
      },
      {
        heading: 'A. Factual Data — Financial Figures & Observations (Directly Observed)',
        columns: ['Fact', 'Value', 'Unit', 'Provider', 'Observed At'],
        rows: factualRows,
        emptyNote: 'No directly observed financial figures recorded.',
      },
      {
        heading: 'A. Factual Data — Verified News & Developments',
        columns: ['Headline / Title', 'Type', 'Published At', 'Source URL'],
        rows: newsRows,
        columnStyles: {
          0: { cellWidth: 185 },
          1: { cellWidth: 85 },
          2: { cellWidth: 95 },
          3: { cellWidth: 150, overflow: 'anywhere' },
        },
        emptyNote: 'No verified news or corporate developments recorded.',
      },
      {
        heading: 'B. Calculated Metrics — Quantitative Engines (Deterministic)',
        columns: ['Module', 'Metric', 'Value', 'Unit', 'Status'],
        rows: calcRows,
        emptyNote: 'No calculated quantitative metrics available.',
      },
      {
        heading: 'C. AI-Generated Interpretations & Outlooks (Synthesized — Not Verified Facts)',
        text: [
          interp.fundamental_narrative && `Fundamental Narrative: ${interp.fundamental_narrative}`,
          interp.technical_and_ml_outlook && `Technical & ML Outlook: ${interp.technical_and_ml_outlook}`,
          interp.news_sentiment_interpretation && `News & Sentiment: ${interp.news_sentiment_interpretation}`,
          interp.risk_interpretation && `Risk Explanation: ${interp.risk_interpretation}`,
        ]
          .filter(Boolean)
          .join('\n\n'),
        columns: ['Topic', 'Module', 'Classification', 'Interpretation'],
        rows: interpRows,
        emptyNote: 'No module-level interpretations recorded.',
      },
      {
        heading: 'D. Conflicts & Uncertainty',
        columns: ['Title', 'Severity', 'Signal A', 'Signal B', 'Explanation'],
        rows: conflicts.map((c) => [
          c.title,
          String(c.severity || '').toUpperCase(),
          c.signal_a,
          c.signal_b,
          c.explanation,
        ]),
        emptyNote: 'No conflicting findings detected.',
      },
      {
        heading: 'D. Missing Information',
        columns: ['Section', 'Status', 'Reason'],
        rows: missing.map((m) => [m.section, String(m.status || '').toUpperCase(), m.reason]),
        emptyNote: 'No missing information recorded.',
      },
      {
        heading: 'D. Agent Execution Statuses',
        columns: ['Module', 'Status', 'Retries', 'Notes'],
        rows: statuses.map((s) => [
          s.module_name || s.agent_id,
          String(s.status || '').toUpperCase(),
          `${s.retry_count ?? 0}/${s.max_retries ?? 0}`,
          s.error_message || (s.is_available ? 'OK' : 'Unavailable'),
        ]),
      },
    ],
    sources: sources.map((s) => ({
      title: s.retrieved_at ? `${s.title} (Retrieved: ${s.retrieved_at})` : s.title,
      organization: s.provider_or_organization || 'N/A',
      published_at: s.published_at || 'Not provided',
      url: s.url || 'Not provided',
    })),
    warnings,
    limitations: limitations.join(' '),
    filename: `SAI_ANALYSIS_${safeTicker}_Module8_Report_${report.task_id ?? 'export'}.pdf`,
  };
}

/**
 * Canonical 9-Section AI-Generated Report definitions for Research Archives.
 */
export const NINE_REPORT_SECTIONS = [
  {
    id: 'company_overview',
    number: 1,
    title: 'Company Overview',
    subtitle: 'Company profile, business description, and market information',
  },
  {
    id: 'fundamental_analysis',
    number: 2,
    title: 'Fundamental Analysis',
    subtitle: 'Financial performance, financial ratios, and fundamental findings',
  },
  {
    id: 'technical_analysis',
    number: 3,
    title: 'Technical Analysis',
    subtitle: 'Market trends, technical indicators, trading signals and patterns',
  },
  {
    id: 'news_sentiment',
    number: 4,
    title: 'News and Sentiment Summary',
    subtitle: 'Financial news, sentiment, corporate announcements, and developments',
  },
  {
    id: 'risk_assessment',
    number: 5,
    title: 'Risk Assessment',
    subtitle: 'Overall risk score, risk metrics, risk drivers, and stress testing results',
  },
  {
    id: 'conflicting_findings',
    number: 6,
    title: 'Conflicting Findings',
    subtitle: 'Conflicting signals between agents, differences, and uncertainty',
  },
  {
    id: 'supporting_sources',
    number: 7,
    title: 'Supporting Source Links and Timestamps',
    subtitle: 'Source URLs, providers, publication timestamps, and retrieval timestamps',
  },
  {
    id: 'data_limitations',
    number: 8,
    title: 'Data Limitations and Uncertainty',
    subtitle: 'Missing information, incomplete datasets, warnings, and model limitations',
  },
  {
    id: 'final_overview',
    number: 9,
    title: 'Final Overview',
    subtitle: 'Combined summary, positive/negative findings, outlook, and considerations',
  },
];

function fmtVal(val, decimals = 2) {
  if (val === null || val === undefined || val === '') return 'Unavailable';
  if (typeof val === 'boolean') return val ? 'Yes' : 'No';
  if (typeof val === 'number') {
    if (!Number.isFinite(val)) return 'Unavailable';
    if (Number.isInteger(val)) return String(val);
    return val.toFixed(decimals).replace(/\.?0+$/, '');
  }
  return String(val);
}

/**
 * Central formatter that attaches units/currency symbols without ever duplicating
 * existing %, x, /100, or currency symbols (₹, $, €, £, ¥, INR, USD).
 */
export function formatMetricWithUnit(value, unit = '', decimals = 2) {
  if (value === null || value === undefined || value === '') return 'Unavailable';
  const base = fmtVal(value, decimals);
  if (base === 'Unavailable') return base;
  const cleanUnit = String(unit || '').trim();
  if (!cleanUnit) return base;

  const baseLower = base.toLowerCase();
  const unitLower = cleanUnit.toLowerCase();

  if (['inr', 'usd', 'eur', 'gbp', 'jpy'].includes(unitLower)) {
    if (/^[+-]?\s*[₹$€£¥]/.test(base) || baseLower.endsWith(unitLower)) {
      return base;
    }
    const symMap = { inr: '₹', usd: '$', eur: '€', gbp: '£', jpy: '¥' };
    const sym = symMap[unitLower];
    if (sym) {
      return base.startsWith('-') ? `-${sym}${base.slice(1)}` : `${sym}${base}`;
    }
    return `${base} ${cleanUnit}`;
  }

  if (baseLower.endsWith(unitLower)) {
    return base;
  }
  if (cleanUnit === '%' || cleanUnit === 'x' || cleanUnit === '/100') {
    return `${base}${cleanUnit}`;
  }
  return `${base} ${cleanUnit}`;
}

function deduplicateNewsEntries(items = []) {
  const seen = new Set();
  const result = [];
  for (const item of items) {
    if (!item || typeof item !== 'object') continue;
    const url = String(item.url || '').trim().toLowerCase();
    const pub = String(item.published_at || '').trim();
    const title = String(item.title || '').trim().toLowerCase();
    const key = url ? `${url}|${pub}|${title}` : `nourl|${pub}|${title}`;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(item);
  }
  return result;
}

function computeReconciledStatus(report) {
  const statuses = Array.isArray(report?.agent_statuses) ? report.agent_statuses : [];
  const missing = Array.isArray(report?.missing_information) ? report.missing_information : [];
  const warnings = Array.isArray(report?.warnings) ? report.warnings : [];
  const calc = report?.calculated_metrics || {};
  const mlTasks = Array.isArray(report?.chart_data?.ml_summary_tasks) ? report.chart_data.ml_summary_tasks : [];

  const getStatus = (id) => statuses.find((s) => s.agent_id === id)?.status || 'unavailable';
  const mdOk = getStatus('market_data') === 'completed';
  const fundOk = getStatus('fundamental') === 'completed';
  const techOk = getStatus('technical_ml') === 'completed';
  const newsOk = getStatus('news_sentiment') === 'completed';
  const riskOk = getStatus('risk') === 'completed';

  const mlForecast = report?.chart_data?.ml_forecast;
  const mlTrainedList = [];
  const mlNoEdgeList = [];
  const mlInsufficientList = [];
  const mlUnavailableList = [];

  if (mlForecast?.model_status === 'trained_and_evaluated' && (mlForecast?.forecast_points?.length || 0) > 0) {
    mlTrainedList.push(`Price Forecast (${mlForecast.algorithm_name || 'RandomForestRegressor'})`);
  } else if (mlForecast?.model_status === 'insufficient_data') {
    mlInsufficientList.push('Price Forecast');
  } else if (mlForecast) {
    mlUnavailableList.push('Price Forecast');
  }

  for (const t of mlTasks) {
    const label = String(t.task_key || '').toUpperCase();
    const st = String(t.model_status || '').toLowerCase();
    if (st === 'trained_and_evaluated') mlTrainedList.push(label);
    else if (st === 'no_predictive_edge_over_baseline') mlNoEdgeList.push(label);
    else if (st === 'insufficient_data') mlInsufficientList.push(label);
    else mlUnavailableList.push(label);
  }

  const mlTrained = mlTrainedList.length > 0;
  const noEdgeTasks = mlNoEdgeList;

  const moduleStatuses = [
    { module: 'Module 1: Market Data & Validation', status: mdOk ? 'Completed' : getStatus('market_data') },
    { module: 'Module 2: Fundamental Analysis', status: fundOk ? 'Completed' : getStatus('fundamental') },
    { module: 'Module 3: Technical Analysis', status: techOk ? 'Completed' : getStatus('technical_ml') },
    {
      module: 'Module 4: ML Forecast',
      status: !techOk
        ? getStatus('technical_ml')
        : mlTrained && (mlNoEdgeList.length > 0 || mlInsufficientList.length > 0)
        ? `Partial (${mlTrainedList.length} trained; ${mlNoEdgeList.length} no edge; ${mlInsufficientList.length} insufficient data)`
        : mlTrained
        ? 'Completed'
        : 'No Predictive Edge',
    },
    { module: 'Module 5: News & Sentiment', status: newsOk ? 'Completed' : getStatus('news_sentiment') },
    { module: 'Module 6: Risk Analysis', status: riskOk ? 'Completed' : getStatus('risk') },
    {
      module: 'Module 7: Supervisor Orchestration',
      status: report?.report_status ? `Orchestrated (${String(report.report_status).replace(/_/g, ' ')})` : 'Orchestrated',
    },
    {
      module: 'Module 8: Research Report Generation',
      status: `Generated (v${report?.report_version || '1.5'})`,
    },
  ];

  const analyticalModules = moduleStatuses.slice(0, 6);
  const completedCapabilities = analyticalModules.filter(
    (c) => c.status === 'Completed' || c.status.startsWith('Partial')
  ).length;
  const failedAgents = statuses.filter((s) => s.status === 'failed').length;
  const unavailableAgents = statuses.filter((s) => s.status === 'unavailable').length;

  const allCalcItems = [
    ...(calc.fundamental_metrics || []),
    ...(calc.technical_metrics || []),
    ...(calc.risk_metrics || []),
  ];
  const unavailableOptionalMetrics = allCalcItems.filter((m) => m.value === null || m.value === undefined).length;

  let statusClassification = 'Completed';
  if (failedAgents > 0 || report?.report_status === 'failed') {
    statusClassification = 'Failed / Incomplete';
  } else if (missing.length > 0 || unavailableAgents > 0 || report?.report_status === 'completed_with_gaps') {
    statusClassification = 'Completed with Missing Sections';
  } else if (warnings.length > 0 || noEdgeTasks.length > 0 || unavailableOptionalMetrics > 0) {
    statusClassification = 'Completed with Advisory Warnings';
  }

  return {
    moduleStatuses,
    completedCapabilities,
    totalCapabilities: analyticalModules.length,
    orchestratedCompleted: statuses.filter((s) => s.status === 'completed').length,
    orchestratedTotal: statuses.length,
    mlTrainedList,
    mlNoEdgeList,
    mlInsufficientList,
    mlUnavailableList,
    missingSectionsCount: missing.length,
    failedAgents,
    unavailableAgents,
    noEdgeTasks,
    unavailableOptionalMetrics,
    warningsCount: warnings.length,
    statusClassification,
  };
}

function derivePositiveAndNegativeFindings(report) {
  const positives = [];
  const negatives = [];

  const calc = report?.calculated_metrics || {};
  const interp = report?.ai_interpretations || {};
  const factual = report?.factual_data || {};
  const conflicts = Array.isArray(report?.conflicts) ? report.conflicts : [];
  const missing = Array.isArray(report?.missing_information) ? report.missing_information : [];

  for (const dq of calc.dataset_quality || []) {
    const score = Number(dq.value);
    if (Number.isFinite(score) && score >= 80) {
      positives.push(`High dataset quality score (${score}/100) verified by Module 1.`);
    } else if (Number.isFinite(score) && score < 60) {
      negatives.push(`Reduced dataset quality score (${score}/100) noted in Module 1.`);
    }
  }

  for (const fm of calc.fundamental_metrics || []) {
    if (fm.name === 'Return on Equity (ROE)' && fm.value !== null && fm.value !== undefined) {
      const n = parseFloat(String(fm.value));
      if (Number.isFinite(n) && n >= 15) positives.push(`Healthy Return on Equity (${fm.value}).`);
      else if (Number.isFinite(n) && n < 0) negatives.push(`Negative Return on Equity (${fm.value}).`);
    }
    if (fm.name === 'Net Profit Margin' && fm.value !== null && fm.value !== undefined) {
      const n = parseFloat(String(fm.value));
      if (Number.isFinite(n) && n > 10) positives.push(`Positive Net Profit Margin (${fm.value}).`);
      else if (Number.isFinite(n) && n < 0) negatives.push(`Negative Net Profit Margin (${fm.value}).`);
    }
  }

  const techItem = (interp.items || []).find((i) => i.module_id === 'technical_ml');
  if (techItem?.classification_or_tier) {
    const cls = String(techItem.classification_or_tier);
    if (/upward|bullish/i.test(cls)) positives.push(`Technical trend classified as ${cls}.`);
    else if (/downward|bearish/i.test(cls)) negatives.push(`Technical trend classified as ${cls}.`);
  }

  const newsItem = (interp.items || []).find((i) => i.module_id === 'news_sentiment');
  if (newsItem?.classification_or_tier) {
    const sent = String(newsItem.classification_or_tier);
    if (/positive/i.test(sent)) positives.push(`Overall news sentiment classified as ${sent}.`);
    else if (/negative/i.test(sent)) negatives.push(`Overall news sentiment classified as ${sent}.`);
  }

  const riskScoreItem = (calc.risk_metrics || []).find((m) => m.name === 'Composite Risk Score');
  const riskItem = (interp.items || []).find((i) => i.module_id === 'risk');
  if (riskScoreItem?.value !== null && riskScoreItem?.value !== undefined) {
    const rs = Number(riskScoreItem.value);
    const tier = riskItem?.classification_or_tier || '';
    if (Number.isFinite(rs) && rs <= 40) {
      positives.push(`Historical risk score ${rs}/100 (${tier || 'Low Risk'}).`);
    } else if (Number.isFinite(rs) && rs > 60) {
      negatives.push(`Elevated historical risk score ${rs}/100 (${tier || 'High Risk'}).`);
    }
  }

  if (conflicts.length > 0) {
    negatives.push(`${conflicts.length} cross-module or filing conflict(s) detected requiring caution.`);
  }
  if (missing.length > 0) {
    negatives.push(`${missing.length} planned analytical section(s) unavailable or incomplete.`);
  }
  if (factual.fundamental_facts?.length > 0 && positives.length === 0 && negatives.length === 0) {
    positives.push(`${factual.fundamental_facts.length} verified financial fact(s) persisted from filings.`);
  }

  return { positives, negatives };
}

/**
 * Extracts normalized data for each of the 9 sections from an existing Module 8
 * StructuredResearchReport without inventing missing facts, metrics, or sources.
 */
export function buildNineSectionModel(report) {
  if (!report) return {};

  const factual = report.factual_data || {};
  const calc = report.calculated_metrics || {};
  const interp = report.ai_interpretations || {};
  const sources = Array.isArray(report.supporting_sources) ? report.supporting_sources : [];
  const conflicts = Array.isArray(report.conflicts) ? report.conflicts : [];
  const missing = Array.isArray(report.missing_information) ? report.missing_information : [];
  const warnings = Array.isArray(report.warnings) ? report.warnings : [];
  const limitations = Array.isArray(report.data_limitations) ? report.data_limitations : [];

  const profile = factual.company_profile || {};
  const telemetry = factual.market_telemetry || {};
  const businessSummary = profile.business_summary || null;
  const profileItems = Object.entries(profile)
    .filter(([k]) => k !== 'business_summary')
    .map(([k, v]) => ({ label: k.replace(/_/g, ' '), value: fmtVal(v) }));
  const marketItems = Object.entries(telemetry).map(([k, v]) => ({
    label: k.replace(/_/g, ' '),
    value: fmtVal(v),
  }));

  const techItem = (interp.items || []).find((i) => i.module_id === 'technical_ml');
  const newsItem = (interp.items || []).find((i) => i.module_id === 'news_sentiment');
  const riskItem = (interp.items || []).find((i) => i.module_id === 'risk');
  const fundItem = (interp.items || []).find((i) => i.module_id === 'fundamental');

  const allNews = deduplicateNewsEntries(
    Array.isArray(factual.verified_news_and_developments)
      ? factual.verified_news_and_developments
      : []
  );
  const financialNews = allNews.filter(
    (n) => n.entry_kind !== 'financial_development' && n.source_type !== 'official_announcement'
  );
  const corporateAnnouncements = allNews.filter(
    (n) => n.entry_kind !== 'financial_development' && n.source_type === 'official_announcement'
  );
  const financialDevelopments = allNews.filter((n) => n.entry_kind === 'financial_development');

  const sentimentItemsCount = (report?.chart_data?.sentiment_counts?.total ?? null) !== null
    ? Number(report.chart_data.sentiment_counts.total)
    : allNews.filter((n) => Boolean(n.sentiment)).length;
  const rawNewsTier = newsItem?.classification_or_tier || null;
  const effectiveSentimentTier =
    sentimentItemsCount > 0 ? rawNewsTier : 'Unclassified (0 sentiment-classified articles)';
  let effectiveNewsNarrative = interp.news_sentiment_interpretation || newsItem?.interpretation || null;
  if (sentimentItemsCount === 0 && (corporateAnnouncements.length > 0 || financialDevelopments.length > 0)) {
    effectiveNewsNarrative = `0 news articles were classified for sentiment. ${corporateAnnouncements.length} official corporate announcement(s) and ${financialDevelopments.length} distinct financial development(s) were retrieved from exchange filings without fabricated sentiment scores.`;
  }

  const modelLimitations = (interp.items || []).flatMap((i) => i.limitations || []);
  const { positives, negatives } = derivePositiveAndNegativeFindings(report);
  const reconciled = computeReconciledStatus(report);

  return {
    company_overview: {
      profileItems,
      businessSummary,
      marketItems,
    },
    fundamental_analysis: {
      performanceFacts: factual.fundamental_facts || [],
      ratios: calc.fundamental_metrics || [],
      findingsNarrative: interp.fundamental_narrative || fundItem?.interpretation || null,
    },
    technical_analysis: {
      metrics: calc.technical_metrics || [],
      outlookNarrative: interp.technical_and_ml_outlook || techItem?.interpretation || null,
      trendTier: techItem?.classification_or_tier || null,
      mlForecast: report.chart_data?.ml_forecast || null,
      mlSummaryTasks: report.chart_data?.ml_summary_tasks || [],
    },
    news_sentiment: {
      overallSentiment: effectiveSentimentTier,
      sentimentClassifiedCount: sentimentItemsCount,
      sentimentNarrative: effectiveNewsNarrative,
      financialNews,
      corporateAnnouncements,
      financialDevelopments,
    },
    risk_assessment: {
      riskTier: riskItem?.classification_or_tier || null,
      riskScore: (calc.risk_metrics || []).find((m) => m.name === 'Composite Risk Score')?.value ?? null,
      riskMetrics: calc.risk_metrics || [],
      riskDriversNarrative: interp.risk_interpretation || riskItem?.interpretation || null,
      stressScenarios: calc.stress_scenarios || [],
    },
    conflicting_findings: {
      conflicts,
    },
    supporting_sources: {
      sources,
    },
    data_limitations: {
      missing,
      datasetQuality: calc.dataset_quality || [],
      warnings,
      modelLimitations,
      uncertainties: limitations,
    },
    final_overview: {
      combinedSummary: interp.executive_summary || null,
      positives,
      negatives,
      marketOutlook: interp.final_conclusion || null,
      considerations: [
        `Reconciled report status: ${reconciled.statusClassification}.`,
        ...reconciled.moduleStatuses.map((ms) => `${ms.module}: ${ms.status}`),
        `Missing sections: ${reconciled.missingSectionsCount} | Failed agents: ${reconciled.failedAgents} | Unavailable optional metrics: ${reconciled.unavailableOptionalMetrics} | ML no-edge: ${reconciled.mlNoEdgeList.length > 0 ? reconciled.mlNoEdgeList.join(', ') : 'None'} | ML insufficient data: ${reconciled.mlInsufficientList.length > 0 ? reconciled.mlInsufficientList.join(', ') : 'None'} | Active warnings: ${reconciled.warningsCount}.`,
        `Detected cross-module conflicts: ${conflicts.length}.`,
        ...limitations,
      ].filter(Boolean),
    },
    reconciled,
  };
}

/**
 * Generates Markdown containing ONLY the selected sections in canonical 1–9 order.
 */
export function renderSelectedSectionsMarkdown(
  report,
  selectedIds = [],
  reportTypeLabel = 'Complete AI Research Report'
) {
  if (!report) return '';
  const selectedSet = new Set(selectedIds);
  const model = buildNineSectionModel(report);

  const lines = [
    `# SAI ANALYSIS — ${reportTypeLabel}: ${report.company_name} (${report.ticker})`,
    '',
    `- **Report Type:** ${reportTypeLabel}`,
    `- **Task ID:** ${report.task_id ?? 'N/A'}`,
    `- **Market / Period:** ${report.market} / \`${report.period}\``,
    `- **Workflow Status:** \`${report.report_status}\``,
    `- **Generated At:** \`${report.generated_at}\``,
    `- **Selected Sections:** ${NINE_REPORT_SECTIONS.filter((s) => selectedSet.has(s.id)).length} / 9`,
    '',
  ];

  for (const def of NINE_REPORT_SECTIONS) {
    if (!selectedSet.has(def.id)) continue;
    lines.push('---', '', `## ${def.number}. ${def.title}`, '');

    if (def.id === 'company_overview') {
      const s = model.company_overview;
      lines.push('### Company Profile');
      for (const item of s.profileItems) lines.push(`- **${item.label}:** ${item.value}`);
      lines.push('', '### Business Description');
      lines.push(s.businessSummary || 'Unavailable in persisted company overview.');
      lines.push('', '### Market Information');
      for (const item of s.marketItems) lines.push(`- **${item.label}:** ${item.value}`);
      lines.push('');
    } else if (def.id === 'fundamental_analysis') {
      const s = model.fundamental_analysis;
      lines.push('### Financial Performance');
      if (s.performanceFacts.length === 0) lines.push('- No financial performance facts recorded.');
      for (const f of s.performanceFacts) {
        lines.push(`- **${f.label}:** ${formatMetricWithUnit(f.value, f.unit)}`);
      }
      lines.push('', '### Financial Ratios');
      if (s.ratios.length === 0) lines.push('- No calculated fundamental ratios available.');
      else {
        lines.push('| Ratio | Value | Status |', '|---|---|---|');
        for (const r of s.ratios) lines.push(`| ${r.name} | ${formatMetricWithUnit(r.value, r.unit)} | ${r.status} |`);
      }
      lines.push('', '### Fundamental Findings');
      lines.push(s.findingsNarrative || 'No fundamental narrative recorded.');
      lines.push('');
    } else if (def.id === 'technical_analysis') {
      const s = model.technical_analysis;
      if (s.trendTier) lines.push(`- **Trend Classification:** ${s.trendTier}`);
      lines.push('', '### Technical Indicators & Signals');
      if (s.metrics.length === 0) lines.push('- Technical indicators unavailable.');
      else {
        lines.push('| Indicator / Signal | Value | Status | Notes |', '|---|---|---|---|');
        for (const m of s.metrics) lines.push(`| ${m.name} | ${fmtVal(m.value)} | ${m.status} | ${m.notes || '—'} |`);
      }
      lines.push('', '### Technical & ML Outlook');
      lines.push(s.outlookNarrative || 'No technical or ML outlook recorded.');
      if (s.mlForecast?.forecast_points?.length > 0) {
        lines.push('', `### ML Price Forecast (${s.mlForecast.algorithm_name || 'ML Regressor'})`);
        lines.push('| Horizon | Target Date | Predicted Close | Expected Return | Confidence Band |', '|---|---|---|---|---|');
        for (const fp of s.mlForecast.forecast_points) {
          lines.push(
            `| ${fp.horizon}D | ${fp.date} | ${fmtVal(fp.predicted_close)} | ${fmtVal(fp.predicted_return_pct)}% | ${fmtVal(fp.band_low)} – ${fmtVal(fp.band_high)} |`
          );
        }
      }
      lines.push('');
    } else if (def.id === 'news_sentiment') {
      const s = model.news_sentiment;
      if (s.overallSentiment) lines.push(`- **Overall Sentiment:** ${s.overallSentiment}`);
      if (s.sentimentNarrative) lines.push(`- **Sentiment Summary:** ${s.sentimentNarrative}`);
      const emitList = (heading, arr) => {
        lines.push('', `### ${heading}`);
        if (arr.length === 0) lines.push('- None recorded.');
        for (const item of arr) {
          const dt = item.published_at ? ` (${item.published_at})` : '';
          const url = item.url ? ` — ${item.url}` : '';
          lines.push(`- **${item.title}**${dt}${url}`);
        }
      };
      emitList('Important Financial News', s.financialNews);
      emitList('Corporate Announcements', s.corporateAnnouncements);
      emitList('Financial Developments', s.financialDevelopments);
      lines.push('');
    } else if (def.id === 'risk_assessment') {
      const s = model.risk_assessment;
      lines.push(`- **Overall Risk Score:** ${s.riskScore !== null ? `${s.riskScore}/100` : 'Unavailable'}${s.riskTier ? ` (${s.riskTier})` : ''}`);
      lines.push('', '### Risk Drivers & Explanation');
      lines.push(s.riskDriversNarrative || 'Risk drivers unavailable.');
      lines.push('', '### Risk Metrics');
      if (s.riskMetrics.length === 0) lines.push('- Quantitative risk metrics unavailable.');
      else {
        lines.push('| Metric | Value | Status |', '|---|---|---|');
        for (const m of s.riskMetrics) lines.push(`| ${m.name} | ${formatMetricWithUnit(m.value, m.unit)} | ${m.status} |`);
      }
      lines.push('', '### Stress Testing Results (Hypothetical)');
      if (s.stressScenarios.length === 0) lines.push('- Stress testing scenarios unavailable.');
      else {
        lines.push('| Scenario | Estimated Impact | Status |', '|---|---|---|');
        for (const sc of s.stressScenarios) lines.push(`| ${sc.name} | ${formatMetricWithUnit(sc.value, sc.unit)} | ${sc.status} |`);
      }
      lines.push('');
    } else if (def.id === 'conflicting_findings') {
      const s = model.conflicting_findings;
      if (s.conflicts.length === 0) lines.push('No conflicting findings detected between agents.');
      for (const c of s.conflicts) {
        lines.push(`- **[${String(c.severity || '').toUpperCase()}] ${c.title}:** ${c.explanation} (\`${c.signal_a}\` vs \`${c.signal_b}\`)`);
      }
      lines.push('');
    } else if (def.id === 'supporting_sources') {
      const s = model.supporting_sources;
      if (s.sources.length === 0) lines.push('No supporting sources recorded.');
      else {
        lines.push('| ID | Provider / Organization | Title | Published | Retrieved | Quality | URL |', '|---|---|---|---|---|---|---|');
        for (const src of s.sources) {
          lines.push(
            `| ${src.source_id} | ${src.provider_or_organization} | ${src.title} | ${src.published_at || 'Not provided'} | ${src.retrieved_at || 'Not provided'} | ${src.source_quality || (src.url ? 'Verified URL' : 'URL Unavailable')} | ${src.url || 'Not provided'} |`
          );
        }
      }
      lines.push('');
    } else if (def.id === 'data_limitations') {
      const s = model.data_limitations;
      lines.push('### Missing Information');
      if (s.missing.length === 0) lines.push('- None reported.');
      for (const m of s.missing) lines.push(`- **${m.section} (${m.status}):** ${m.reason}`);
      lines.push('', '### Dataset Quality');
      if (s.datasetQuality.length === 0) lines.push('- Dataset quality metrics unavailable.');
      for (const dq of s.datasetQuality) lines.push(`- **${dq.name}:** ${fmtVal(dq.value)}${dq.unit || ''} (${dq.notes || dq.status})`);
      lines.push('', '### Data Quality Warnings & Model Limitations');
      for (const w of s.warnings) lines.push(`- **Warning:** ${w}`);
      for (const ml of s.modelLimitations) lines.push(`- **Model Limitation:** ${ml}`);
      for (const u of s.uncertainties) lines.push(`- **Uncertainty:** ${u}`);
      if (s.warnings.length + s.modelLimitations.length + s.uncertainties.length === 0) lines.push('- None reported.');
      lines.push('');
    } else if (def.id === 'final_overview') {
      const s = model.final_overview;
      lines.push('### Combined Research Summary');
      lines.push(s.combinedSummary || 'Unavailable.');
      lines.push('', '### Key Positive Findings');
      if (s.positives.length === 0) lines.push('- No verified positive signals recorded.');
      for (const p of s.positives) lines.push(`- ${p}`);
      lines.push('', '### Key Negative Findings');
      if (s.negatives.length === 0) lines.push('- No verified negative or high-risk signals recorded.');
      for (const n of s.negatives) lines.push(`- ${n}`);
      lines.push('', '### Overall Company & Market Outlook');
      lines.push(s.marketOutlook || 'Unavailable.');
      lines.push('', '### Important Considerations');
      for (const c of s.considerations) lines.push(`- ${c}`);
      lines.push('');
    }
  }

  return lines.join('\n');
}

/**
 * Triggers browser download of a selected-sections Markdown file matching the preview & PDF.
 */
export function downloadSelectedSectionsMarkdown(
  report,
  selectedIds = [],
  reportTypeLabel = 'Complete AI Research Report'
) {
  if (!report || !selectedIds.length) return null;
  const md = renderSelectedSectionsMarkdown(report, selectedIds, reportTypeLabel);
  const safeTicker = String(report.ticker || 'REPORT').replace(/[^A-Za-z0-9._-]/g, '_');
  const safeTypeSlug = String(reportTypeLabel || 'Report')
    .replace(/[^A-Za-z0-9]+/g, '_')
    .replace(/^_|_$/g, '')
    .slice(0, 32);
  const filename = `SAI_ANALYSIS_${safeTicker}_${safeTypeSlug}_${report.task_id ?? 'custom'}.md`;

  const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.rel = 'noopener';
  link.style.display = 'none';
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    if (link.parentNode) document.body.removeChild(link);
    setTimeout(() => {
      try {
        URL.revokeObjectURL(url);
      } catch {
        // Ignore cleanup error
      }
    }, 60000);
  }

  return { filename, byteLength: blob.size };
}

function computeSMA(values, windowSize) {
  return values.map((_, idx) => {
    if (idx + 1 < windowSize) return null;
    let sum = 0;
    for (let j = idx - windowSize + 1; j <= idx; j++) sum += values[j];
    return sum / windowSize;
  });
}

function computeEMA(values, period) {
  const k = 2 / (period + 1);
  const out = [];
  let prev = null;
  for (let i = 0; i < values.length; i++) {
    if (i < period - 1) {
      out.push(null);
    } else if (i === period - 1) {
      const sma = values.slice(0, period).reduce((a, b) => a + b, 0) / period;
      prev = sma;
      out.push(sma);
    } else {
      prev = values[i] * k + prev * (1 - k);
      out.push(prev);
    }
  }
  return out;
}

function computeRSI14(values) {
  const period = 14;
  if (values.length < period + 1) return [];
  const rsi = new Array(values.length).fill(null);
  let gainSum = 0;
  let lossSum = 0;
  for (let i = 1; i <= period; i++) {
    const diff = values[i] - values[i - 1];
    if (diff >= 0) gainSum += diff;
    else lossSum += -diff;
  }
  let avgGain = gainSum / period;
  let avgLoss = lossSum / period;
  rsi[period] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  for (let i = period + 1; i < values.length; i++) {
    const diff = values[i] - values[i - 1];
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? -diff : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
    rsi[i] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  }
  return rsi;
}

function computeMACD(values) {
  if (values.length < 35) return null;
  const ema12 = computeEMA(values, 12);
  const ema26 = computeEMA(values, 26);
  const macdLine = values.map((_, i) =>
    ema12[i] !== null && ema26[i] !== null ? ema12[i] - ema26[i] : null
  );
  const validStart = macdLine.findIndex((v) => v !== null);
  if (validStart < 0) return null;
  const validMacd = macdLine.slice(validStart);
  const sigTail = computeEMA(validMacd, 9);
  const signalLine = new Array(validStart).fill(null).concat(sigTail);
  const histogram = macdLine.map((m, i) =>
    m !== null && signalLine[i] !== null ? m - signalLine[i] : null
  );
  return { macdLine, signalLine, histogram };
}

function computeRollingVolatility20(values) {
  const windowSize = 20;
  if (values.length < windowSize + 5) return [];
  const logRets = values.map((v, i) => (i > 0 && values[i - 1] > 0 && v > 0 ? Math.log(v / values[i - 1]) : null));
  return values.map((_, idx) => {
    if (idx < windowSize) return null;
    const slice = logRets.slice(idx - windowSize + 1, idx + 1).filter((x) => x !== null);
    if (slice.length < windowSize) return null;
    const mean = slice.reduce((a, b) => a + b, 0) / slice.length;
    const variance = slice.reduce((a, b) => a + (b - mean) ** 2, 0) / (slice.length - 1);
    return Math.sqrt(variance) * Math.sqrt(252) * 100;
  });
}

function buildSectionChartsFromReport(report) {
  const cd = report?.chart_data || {};
  const priceSeries = Array.isArray(cd.price_series) ? cd.price_series : [];
  const validPrices = priceSeries.filter((p) => Number.isFinite(Number(p.close)));
  const labels = validPrices.map((p) => String(p.date));
  const closes = validPrices.map((p) => Number(p.close));
  const currency = report?.factual_data?.company_profile?.currency || '';

  const chartsBySection = {
    company_overview: [],
    fundamental_analysis: [],
    technical_analysis: [],
    news_sentiment: [],
    risk_assessment: [],
  };

  // 1. Historical Price Line Chart (Section 1)
  if (closes.length >= 2) {
    const priceUrl = renderLineChartDataUrl({
      title: `${report.ticker} — Historical Closing Price (${report.period})`,
      subtitle: `${closes.length} persisted trading sessions (${labels[0]} to ${labels[labels.length - 1]})`,
      labels,
      series: [{ name: `Close (${currency || 'Price'})`, values: closes, color: '#2563eb' }],
      fillArea: true,
    });
    if (priceUrl) chartsBySection.company_overview.push({ title: 'Historical Stock Price Trend', dataUrl: priceUrl });
  }

  // 2. Fundamental Financial Comparison Charts (Section 2)
  const years = Array.isArray(cd.fundamental_years) ? cd.fundamental_years : [];
  if (years.length >= 2) {
    const yrLabels = years.map((y) => String(y.period).slice(0, 7));
    const revIncomeUrl = renderBarChartDataUrl({
      title: `${report.ticker} — Annual Revenue & Net Income`,
      labels: yrLabels,
      series: [
        { name: 'Revenue', values: years.map((y) => y.revenue), color: '#2563eb' },
        { name: 'Operating Income', values: years.map((y) => y.operating_income), color: '#0ea5e9' },
        { name: 'Net Income', values: years.map((y) => y.net_income), color: '#0d9488' },
      ],
    });
    if (revIncomeUrl) chartsBySection.fundamental_analysis.push({ title: 'Historical Financial Performance Comparison', dataUrl: revIncomeUrl });

    const marginsUrl = renderBarChartDataUrl({
      title: `${report.ticker} — Profitability Margin Trajectory (%)`,
      labels: yrLabels,
      series: [
        { name: 'Gross Margin %', values: years.map((y) => y.gross_margin_pct), color: '#2563eb' },
        { name: 'Operating Margin %', values: years.map((y) => y.operating_margin_pct), color: '#d97706' },
        { name: 'Net Margin %', values: years.map((y) => y.net_margin_pct), color: '#0d9488' },
      ],
    });
    if (marginsUrl) chartsBySection.fundamental_analysis.push({ title: 'Historical Margin Comparison (%)', dataUrl: marginsUrl });
  }

  const peers = Array.isArray(cd.peer_comparison) ? cd.peer_comparison : [];
  const validPeers = peers.filter((p) => Number.isFinite(Number(p.pe_ratio)) || Number.isFinite(Number(p.net_margin)));
  if (validPeers.length >= 2) {
    const peerUrl = renderBarChartDataUrl({
      title: `${report.ticker} — Peer Valuation & Net Margin Comparison`,
      labels: validPeers.map((p) => p.ticker),
      series: [
        { name: 'Trailing P/E (x)', values: validPeers.map((p) => p.pe_ratio), color: '#2563eb' },
        { name: 'Net Margin (%)', values: validPeers.map((p) => p.net_margin), color: '#0d9488' },
      ],
    });
    if (peerUrl) chartsBySection.fundamental_analysis.push({ title: 'Peer Valuation & Margin Benchmark', dataUrl: peerUrl });
  }

  // 3. Technical Charts: Price + SMA20/50, RSI-14, MACD (Section 3)
  if (closes.length >= 20) {
    const sma20 = computeSMA(closes, 20);
    const maSeries = [
      { name: 'Close', values: closes, color: '#0f172a', lineWidth: 2 },
      { name: 'SMA 20', values: sma20, color: '#2563eb', lineWidth: 1.8 },
    ];
    if (closes.length >= 50) {
      maSeries.push({ name: 'SMA 50', values: computeSMA(closes, 50), color: '#d97706', lineWidth: 1.8 });
    }
    const maUrl = renderLineChartDataUrl({
      title: `${report.ticker} — Price & Moving Average Trend`,
      subtitle: 'Computed deterministically from persisted closing prices',
      labels,
      series: maSeries,
    });
    if (maUrl) chartsBySection.technical_analysis.push({ title: 'Moving Average & Technical Trend Chart', dataUrl: maUrl });
  }

  if (closes.length >= 16) {
    const rsi = computeRSI14(closes);
    const rsiUrl = renderLineChartDataUrl({
      title: `${report.ticker} — Relative Strength Index (RSI 14)`,
      subtitle: 'Momentum oscillator (70 = Overbought, 30 = Oversold)',
      labels,
      series: [{ name: 'RSI (14)', values: rsi, color: '#7c3aed' }],
      referenceLines: [
        { value: 70, color: '#dc2626', label: 'Overbought (70)' },
        { value: 30, color: '#0d9488', label: 'Oversold (30)' },
      ],
      yFormatter: (v) => v.toFixed(0),
    });
    if (rsiUrl) chartsBySection.technical_analysis.push({ title: 'RSI (14-Period) Momentum Chart', dataUrl: rsiUrl });
  }

  const macdObj = computeMACD(closes);
  if (macdObj) {
    const macdUrl = renderDualPanelMacdDataUrl({
      title: `${report.ticker} — MACD (12, 26, 9)`,
      labels,
      macd: macdObj.macdLine,
      signal: macdObj.signalLine,
      histogram: macdObj.histogram,
    });
    if (macdUrl) chartsBySection.technical_analysis.push({ title: 'MACD (12, 26, 9) Visualization', dataUrl: macdUrl });
  }

  // 3B. ML Price Forecast Visualization (when forecast_points + actual_series exist)
  const mlf = cd.ml_forecast;
  if (mlf && Array.isArray(mlf.forecast_points) && mlf.forecast_points.length > 0) {
    const act = Array.isArray(mlf.actual_series) ? mlf.actual_series.slice(-40) : [];
    const fc = mlf.forecast_points;
    if (act.length >= 2) {
      const allLabels = [...act.map((p) => String(p.date)), ...fc.map((p) => String(p.date))];
      const actualVals = [...act.map((p) => Number(p.close)), ...fc.map(() => null)];
      const lastActClose = Number(act[act.length - 1].close);
      const bridgeNulls = new Array(Math.max(0, act.length - 1)).fill(null);
      const forecastVals = [...bridgeNulls, lastActClose, ...fc.map((p) => Number(p.predicted_close))];
      const bandHighVals = [...bridgeNulls, lastActClose, ...fc.map((p) => Number(p.band_high))];
      const bandLowVals = [...bridgeNulls, lastActClose, ...fc.map((p) => Number(p.band_low))];

      const mlUrl = renderLineChartDataUrl({
        title: `${report.ticker} — ML Price Forecast (${mlf.algorithm_name || 'RandomForestRegressor'})`,
        subtitle: mlf.message || 'Experimental multi-horizon forecast vs recent actual closes',
        labels: allLabels,
        series: [
          { name: 'Actual Close', values: actualVals, color: '#0f172a', lineWidth: 2.2 },
          { name: 'ML Forecast', values: forecastVals, color: '#2563eb', lineWidth: 2.4 },
          { name: 'Upper Band', values: bandHighVals, color: '#93c5fd', lineWidth: 1.4 },
          { name: 'Lower Band', values: bandLowVals, color: '#93c5fd', lineWidth: 1.4 },
        ],
      });
      if (mlUrl) {
        chartsBySection.ml_forecast = [{ title: 'ML Price Forecast & Confidence Band Visualization', dataUrl: mlUrl }];
      }
    }
  }

  // 4. News Sentiment Distribution Chart (Section 4)
  const sc = cd.sentiment_counts;
  if (sc && sc.total > 0) {
    const sentUrl = renderBarChartDataUrl({
      title: `${report.ticker} — News & Announcement Sentiment Distribution (${sc.total} items)`,
      labels: ['Positive', 'Neutral', 'Negative'],
      series: [{ name: 'Classified Articles & Filings', values: [sc.positive, sc.neutral, sc.negative], color: '#2563eb' }],
    });
    if (sentUrl) chartsBySection.news_sentiment.push({ title: 'News Sentiment Distribution Chart', dataUrl: sentUrl });
  }

  // 5. Risk Charts: Composite Score + Pillars, Drawdown, Rolling Volatility, Stress Testing (Section 5)
  if (cd.overall_risk_score !== null && cd.overall_risk_score !== undefined) {
    const riskGaugeUrl = renderRiskGaugeAndPillarsDataUrl({
      score: cd.overall_risk_score,
      classification: cd.risk_classification,
      pillars: cd.risk_pillars || [],
    });
    if (riskGaugeUrl) chartsBySection.risk_assessment.push({ title: 'Risk Score & Pillar Breakdown', dataUrl: riskGaugeUrl });
  }

  const ddSeries = Array.isArray(cd.drawdown_series) ? cd.drawdown_series : [];
  if (ddSeries.length >= 2) {
    const ddUrl = renderLineChartDataUrl({
      title: `${report.ticker} — Historical Underwater Drawdown (%)`,
      subtitle: 'Peak-to-trough decline across observed sessions',
      labels: ddSeries.map((d) => String(d.date)),
      series: [
        {
          name: 'Drawdown (%)',
          values: ddSeries.map((d) => Number(d.drawdown_pct)),
          color: '#dc2626',
          fillColor: 'rgba(220, 38, 38, 0.14)',
        },
      ],
      fillArea: true,
      referenceLines: [{ value: 0, color: '#64748b', label: 'Peak (0%)' }],
      yFormatter: (v) => `${v.toFixed(1)}%`,
    });
    if (ddUrl) chartsBySection.risk_assessment.push({ title: 'Historical Drawdown Chart', dataUrl: ddUrl });
  }

  if (closes.length >= 25 && (cd.overall_risk_score !== null && cd.overall_risk_score !== undefined)) {
    const rv20 = computeRollingVolatility20(closes);
    const rvUrl = renderLineChartDataUrl({
      title: `${report.ticker} — 20-Day Rolling Annualized Volatility (%)`,
      subtitle: 'Annualized sample standard deviation of log returns (252 trading days)',
      labels,
      series: [{ name: 'Rolling Ann. Volatility (%)', values: rv20, color: '#d97706', fillColor: 'rgba(217, 119, 6, 0.10)' }],
      fillArea: true,
      yFormatter: (v) => `${v.toFixed(1)}%`,
    });
    if (rvUrl) chartsBySection.risk_assessment.push({ title: 'Rolling Annualized Volatility Chart', dataUrl: rvUrl });
  }

  const stress = (Array.isArray(cd.stress_scenarios) ? cd.stress_scenarios : []).filter(
    (s) => s.estimated_stock_impact_pct !== null && s.estimated_stock_impact_pct !== undefined
  );
  if (stress.length > 0) {
    const stressUrl = renderBarChartDataUrl({
      title: `${report.ticker} — Hypothetical Market Shock Stress Testing (%)`,
      labels: stress.map((s) => `${s.market_shock_pct}% Market`),
      series: [
        {
          name: 'Estimated Stock Impact (%)',
          values: stress.map((s) => Number(s.estimated_stock_impact_pct)),
          color: '#dc2626',
        },
      ],
    });
    if (stressUrl) chartsBySection.risk_assessment.push({ title: 'Stress Testing Comparison Chart', dataUrl: stressUrl });
  }

  return chartsBySection;
}

/**
 * Builds a redesigned, cover-page + executive-overview + high-res-chart generatePDFReport() payload
 * containing ONLY the selected sections from 1–9 so PDF and Markdown downloads maintain strict parity.
 */
export function buildSelectedSectionsPdfPayload(
  report,
  selectedIds = [],
  reportTypeLabel = 'Complete AI Research Report'
) {
  if (!report || !selectedIds.length) return null;
  const selectedSet = new Set(selectedIds);
  const model = buildNineSectionModel(report);
  const chartsBySection = buildSectionChartsFromReport(report);
  const sections = [];

  for (const def of NINE_REPORT_SECTIONS) {
    if (!selectedSet.has(def.id)) continue;
    const heading = `${def.number}. ${def.title}`;

    if (def.id === 'company_overview') {
      const s = model.company_overview;
      sections.push({
        heading,
        text: s.businessSummary ? `Business Description: ${s.businessSummary}` : 'Business Description: Unavailable in persisted overview.',
        columns: ['Attribute', 'Value'],
        rows: [
          ...s.profileItems.map((i) => [i.label, i.value]),
          ...s.marketItems.map((i) => [i.label, i.value]),
        ],
        charts: chartsBySection.company_overview,
      });
    } else if (def.id === 'fundamental_analysis') {
      const s = model.fundamental_analysis;
      sections.push({
        heading,
        text: s.findingsNarrative || 'No fundamental narrative recorded.',
        columns: ['Metric / Fact', 'Value', 'Category / Status'],
        rows: [
          ...s.performanceFacts.map((f) => [f.label, formatMetricWithUnit(f.value, f.unit), 'Observed Performance']),
          ...s.ratios.map((r) => [r.name, formatMetricWithUnit(r.value, r.unit), String(r.status || 'available').toUpperCase()]),
        ],
        emptyNote: 'No fundamental performance or ratio data available.',
        charts: chartsBySection.fundamental_analysis,
      });
    } else if (def.id === 'technical_analysis') {
      const s = model.technical_analysis;
      sections.push({
        heading,
        text: [s.trendTier ? `Trend Classification: ${s.trendTier}` : null, s.outlookNarrative].filter(Boolean).join('\n'),
        columns: ['Indicator / Signal', 'Value', 'Status', 'Notes'],
        rows: s.metrics
          .filter((m) => !String(m.name).startsWith('ML '))
          .map((m) => [m.name, fmtVal(m.value), String(m.status || '').toUpperCase(), m.notes || '-']),
        emptyNote: 'Technical analysis metrics unavailable.',
        charts: chartsBySection.technical_analysis,
      });

      const mlRows = [];
      if (s.mlForecast?.forecast_points?.length > 0) {
        const evals = s.mlForecast.evaluations || {};
        for (const fp of s.mlForecast.forecast_points) {
          const ev = evals[String(fp.horizon)] || evals[fp.horizon] || {};
          const em = ev.metrics || {};
          mlRows.push([
            `${fp.horizon}D Price Forecast (${s.mlForecast.algorithm_name || 'ML'})`,
            fmtVal(fp.predicted_close),
            `${fmtVal(fp.predicted_return_pct)}%`,
            `Date: ${fp.date} | Band: ${fmtVal(fp.band_low)}–${fmtVal(fp.band_high)} | RMSE: ${em.rmse ?? 'N/A'}`,
          ]);
        }
      }
      for (const mt of s.mlSummaryTasks || []) {
        const em = mt.evaluation_metrics || {};
        mlRows.push([
          `ML Task: ${String(mt.task_key || '').toUpperCase()} (${mt.algorithm_name || 'Model'})`,
          fmtVal(mt.prediction),
          String(mt.model_status || '').toUpperCase(),
          em.rmse !== undefined ? `RMSE: ${em.rmse}, MAE: ${em.mae}, R²: ${em.r_squared}` : (mt.limitation_note || '-'),
        ]);
      }
      if (mlRows.length > 0 || (chartsBySection.ml_forecast && chartsBySection.ml_forecast.length > 0)) {
        const rec = model.reconciled;
        const mlSummaryLines = [
          s.mlForecast?.message || 'Experimental ML forecasts trained on persisted historical returns. Not guaranteed future outcomes.',
          `Model Evaluation Summary — Trained & Evaluated: ${rec.mlTrainedList.length > 0 ? rec.mlTrainedList.join(', ') : 'None'} | No Predictive Edge: ${rec.mlNoEdgeList.length > 0 ? rec.mlNoEdgeList.join(', ') : 'None'} | Insufficient Data: ${rec.mlInsufficientList.length > 0 ? rec.mlInsufficientList.join(', ') : 'None'} | Unavailable: ${rec.mlUnavailableList.length > 0 ? rec.mlUnavailableList.join(', ') : 'None'}.`,
        ].filter(Boolean);
        sections.push({
          heading: '3B. ML Forecast & Predictive Modeling',
          text: mlSummaryLines.join('\n'),
          columns: ['Model / Horizon', 'Prediction', 'Return / Status', 'Evaluation & Band'],
          rows: mlRows,
          charts: chartsBySection.ml_forecast || [],
        });
      }
    } else if (def.id === 'news_sentiment') {
      const s = model.news_sentiment;
      const allItems = [
        ...s.financialNews.map((n) => ['Financial News', n.title, n.published_at || 'Not provided', n.url || 'Not provided']),
        ...s.corporateAnnouncements.map((n) => ['Corporate Announcement', n.title, n.published_at || 'Not provided', n.url || 'Not provided']),
        ...s.financialDevelopments.map((n) => ['Financial Development', n.title, n.published_at || 'Not provided', n.url || 'Not provided']),
      ];
      sections.push({
        heading,
        text: [
          `Sentiment Status: ${s.overallSentiment || 'Unclassified'} (${s.sentimentClassifiedCount} sentiment-classified record(s))`,
          `Retrieved Records: ${s.financialNews.length} news article(s), ${s.corporateAnnouncements.length} official corporate announcement(s), ${s.financialDevelopments.length} distinct financial development(s).`,
          s.sentimentNarrative,
        ].filter(Boolean).join('\n'),
        columns: ['Category', 'Headline / Development', 'Published', 'URL'],
        rows: allItems,
        columnStyles: {
          0: { cellWidth: 85 },
          1: { cellWidth: 165 },
          2: { cellWidth: 75 },
          3: { cellWidth: 190, overflow: 'anywhere' },
        },
        emptyNote: 'No news, announcements, or financial developments recorded.',
        charts: chartsBySection.news_sentiment,
      });
    } else if (def.id === 'risk_assessment') {
      const s = model.risk_assessment;
      sections.push({
        heading,
        text: [
          `Overall Risk Score: ${s.riskScore !== null ? `${s.riskScore}/100` : 'Unavailable'}${s.riskTier ? ` (${s.riskTier})` : ''}`,
          s.riskDriversNarrative,
        ].filter(Boolean).join('\n'),
        columns: ['Risk Metric / Scenario', 'Value', 'Status'],
        rows: [
          ...s.riskMetrics.map((m) => [m.name, formatMetricWithUnit(m.value, m.unit), String(m.status || '').toUpperCase()]),
          ...s.stressScenarios.map((sc) => [`Stress: ${sc.name}`, formatMetricWithUnit(sc.value, sc.unit), String(sc.status || '').toUpperCase()]),
        ],
        emptyNote: 'Risk assessment metrics unavailable.',
        charts: chartsBySection.risk_assessment,
      });
    } else if (def.id === 'conflicting_findings') {
      const s = model.conflicting_findings;
      sections.push({
        heading,
        columns: ['Title', 'Severity', 'Signal A', 'Signal B', 'Explanation'],
        rows: s.conflicts.map((c) => [c.title, String(c.severity || '').toUpperCase(), c.signal_a, c.signal_b, c.explanation]),
        emptyNote: 'No conflicting findings detected between agents.',
      });
    } else if (def.id === 'supporting_sources') {
      const s = model.supporting_sources;
      sections.push({
        heading,
        columns: ['Provider', 'Title', 'Published / Retrieved', 'Quality', 'URL'],
        rows: s.sources.map((src) => [
          src.provider_or_organization || 'N/A',
          src.title,
          `Pub: ${src.published_at || 'Not provided'}\nRet: ${src.retrieved_at || 'Not provided'}`,
          src.source_quality || (src.url ? 'Provided URL (Unvalidated)' : 'URL Unavailable'),
          src.url || 'Not provided',
        ]),
        columnStyles: {
          0: { cellWidth: 65 },
          1: { cellWidth: 100 },
          2: { cellWidth: 95 },
          3: { cellWidth: 65 },
          4: { cellWidth: 190, overflow: 'anywhere' },
        },
        emptyNote: 'No supporting sources recorded.',
      });
    } else if (def.id === 'data_limitations') {
      const s = model.data_limitations;
      const rows = [
        ...s.missing.map((m) => ['Missing Section', m.section, `${m.status}: ${m.reason}`]),
        ...s.datasetQuality.map((dq) => ['Dataset Quality', dq.name, `${fmtVal(dq.value)}${dq.unit || ''} (${dq.notes || dq.status})`]),
        ...s.warnings.map((w) => ['Warning', 'Data / Agent Warning', w]),
        ...s.modelLimitations.map((ml) => ['Model Limitation', 'Analytical Scope', ml]),
        ...s.uncertainties.map((u) => ['Uncertainty', 'Research Scope', u]),
      ];
      sections.push({
        heading,
        columns: ['Type', 'Area', 'Details'],
        rows,
        emptyNote: 'No missing information, warnings, or limitations recorded.',
      });
    } else if (def.id === 'final_overview') {
      const s = model.final_overview;
      sections.push({
        heading,
        text: [
          s.combinedSummary ? `Combined Summary: ${s.combinedSummary}` : null,
          s.marketOutlook ? `Company & Market Outlook: ${s.marketOutlook}` : null,
        ].filter(Boolean).join('\n\n'),
        columns: ['Finding Type', 'Details'],
        rows: [
          ...s.positives.map((p) => ['Key Positive Finding', p]),
          ...s.negatives.map((n) => ['Key Negative Finding', n]),
          ...s.considerations.map((c) => ['Important Consideration', c]),
        ],
      });
    }
  }

  const fo = model.final_overview;
  const co = model.company_overview;
  const rec = model.reconciled;
  const currencyCode = report?.factual_data?.company_profile?.currency || '';
  const priceItem = co.profileItems.find((i) => i.label === 'current price');
  const importantFindings = [
    { label: 'Validated Report Status', value: rec.statusClassification },
    ...rec.moduleStatuses.map((ms) => ({ label: ms.module, value: ms.status })),
    { label: 'Current Price', value: priceItem ? formatMetricWithUnit(priceItem.value, currencyCode) : 'Unavailable' },
    { label: 'Technical Trend', value: model.technical_analysis.trendTier || 'Unavailable' },
    { label: 'News Sentiment', value: model.news_sentiment.overallSentiment || 'Unavailable' },
    {
      label: 'Risk Assessment',
      value:
        model.risk_assessment.riskScore !== null
          ? `${model.risk_assessment.riskScore}/100 (${model.risk_assessment.riskTier || 'Classified'})`
          : 'Unavailable',
    },
    { label: 'Supporting Sources', value: `${model.supporting_sources.sources.length} source(s)` },
  ];

  const canonicalSelectedCount = NINE_REPORT_SECTIONS.filter((s) => selectedSet.has(s.id)).length;
  const safeTicker = String(report.ticker || 'MARKET').replace(/[^A-Za-z0-9_-]/g, '_');
  const safeTypeSlug = String(reportTypeLabel || 'Report')
    .replace(/[^A-Za-z0-9]+/g, '_')
    .replace(/^_|_$/g, '')
    .slice(0, 32);

  return {
    includeCoverPage: true,
    reportType: reportTypeLabel,
    taskId: report.task_id,
    selectedSectionsCount: canonicalSelectedCount,
    title: reportTypeLabel,
    subtitle: 'SAI ANALYSIS — Persisted Multi-Agent Evidence & Quantitative Visualizations',
    sectionName: `Task #${report.task_id ?? 'N/A'} • ${canonicalSelectedCount}/9 Sections`,
    ticker: report.ticker,
    companyName: report.company_name || report.ticker,
    exchange: report.market,
    period: report.period,
    dataSource: report.factual_data?.market_telemetry?.data_source || 'Module 8 Persisted Evidence',
    executiveOverview: {
      summary: fo.combinedSummary || `Structured research overview for ${report.company_name} (${report.ticker}).`,
      importantFindings,
      positives: fo.positives,
      negatives: fo.negatives,
    },
    sections,
    filename: `SAI_ANALYSIS_${safeTicker}_${safeTypeSlug}_${report.task_id ?? 'custom'}.pdf`,
  };
}

