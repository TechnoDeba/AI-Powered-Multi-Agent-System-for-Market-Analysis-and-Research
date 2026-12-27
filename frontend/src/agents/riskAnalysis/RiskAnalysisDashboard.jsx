import React, { useState, useEffect, useCallback, useRef } from 'react';
import { ShieldAlert, RefreshCw, Search, HelpCircle, ChevronDown, ChevronUp } from 'lucide-react';
import CompanyAutocompleteInput from '../../components/ui/CompanyAutocompleteInput';
import PDFExportButton from '../../components/ui/PDFExportButton';
import AlertBanner from '../../components/ui/AlertBanner';
import Spinner from '../../components/ui/Spinner';
import { fetchRiskAnalysis, fetchStressTest, cleanTicker } from './services/riskService';
import RiskScoreOverviewCard from './components/RiskScoreOverviewCard';
import RiskMetricCards from './components/RiskMetricCards';
import RiskPillarBreakdown from './components/RiskPillarBreakdown';
import DrawdownChart from './components/DrawdownChart';
import VaRDistributionChart from './components/VaRDistributionChart';
import RollingRiskChart from './components/RollingRiskChart';
import RiskDriversPanel from './components/RiskDriversPanel';
import StressTestPanel from './components/StressTestPanel';
import RiskDataQualityPanel from './components/RiskDataQualityPanel';
import CrossModuleContextPanel from './components/CrossModuleContextPanel';

const PERIODS = [
  { label: '1M', value: '1mo' },
  { label: '3M', value: '3mo' },
  { label: '6M', value: '6mo' },
  { label: '1Y', value: '1y' },
  { label: '2Y', value: '2y' },
  { label: '5Y', value: '5y' },
];

const QUICK_TICKERS = ['INFY.NS', 'TCS.NS', 'RELIANCE.NS', 'AAPL', 'MSFT', 'NVDA'];

export default function RiskAnalysisDashboard({
  ticker: propTicker,
  period: propPeriod,
} = {}) {
  const defaultTicker = cleanTicker(propTicker) || 'AAPL';
  const defaultPeriod = propPeriod && ['3mo', '6mo', '1y', '2y', '5y'].includes(propPeriod) ? propPeriod : '1y';

  const [tickerInput, setTickerInput] = useState(defaultTicker);
  const [activeTicker, setActiveTicker] = useState(defaultTicker);
  const [period, setPeriod] = useState(defaultPeriod);
  const [confidence, setConfidence] = useState(95);
  const [benchmarkInput, setBenchmarkInput] = useState('');
  const [activeBenchmark, setActiveBenchmark] = useState('');
  const [riskFreeRate, setRiskFreeRate] = useState('');
  const [includeContext, setIncludeContext] = useState(true);
  const [showGuide, setShowGuide] = useState(false);

  const [analysis, setAnalysis] = useState(null);
  const [stressTest, setStressTest] = useState(null);
  const [loading, setLoading] = useState(false);
  const [stressLoading, setStressLoading] = useState(false);
  const [error, setError] = useState(null);
  const [stressError, setStressError] = useState(null);

  const abortRef = useRef(null);
  const reqSeqRef = useRef(0);

  const loadRiskWorkspace = useCallback(async (sym, opts) => {
    const clean = cleanTicker(sym);
    if (!clean) {
      setError('Please enter a valid stock ticker symbol.');
      return;
    }

    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const seq = ++reqSeqRef.current;

    setLoading(true);
    setStressLoading(true);
    setError(null);
    setStressError(null);
    setAnalysis(null);
    setStressTest(null);

    const reqOpts = { ...opts, signal: controller.signal };

    const [analyzeRes, stressRes] = await Promise.allSettled([
      fetchRiskAnalysis(clean, reqOpts),
      fetchStressTest(clean, reqOpts),
    ]);

    if (seq !== reqSeqRef.current) return;

    if (analyzeRes.status === 'fulfilled') {
      setAnalysis(analyzeRes.value);
    } else if (analyzeRes.reason?.name !== 'AbortError') {
      setError(analyzeRes.reason?.message || 'Failed to retrieve risk analysis.');
    }

    if (stressRes.status === 'fulfilled') {
      setStressTest(stressRes.value);
    } else if (stressRes.reason?.name !== 'AbortError') {
      setStressError(stressRes.reason?.message || 'Failed to compute stress test.');
    }

    setLoading(false);
    setStressLoading(false);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadRiskWorkspace(activeTicker, {
        period,
        benchmark: activeBenchmark,
        confidence,
        riskFreeRate,
        includeContext,
      });
    }, 0);
    return () => {
      clearTimeout(timer);
      if (abortRef.current) abortRef.current.abort();
    };
  }, [activeTicker, period, activeBenchmark, confidence, riskFreeRate, includeContext, loadRiskWorkspace]);

  const handleSubmit = (e) => {
    if (e?.preventDefault) e.preventDefault();
    const clean = cleanTicker(tickerInput);
    if (!clean) return;
    setActiveTicker(clean);
    setActiveBenchmark(benchmarkInput.trim().toUpperCase());
  };

  const buildRiskPdfReport = () => {
    if (!analysis) return null;
    const m = analysis.metrics || {};
    const vc = m.var_and_cvar || {};
    const est = confidence === 99 ? vc.var_99 : vc.var_95;
    const dd = m.drawdown || {};
    const bc = m.beta_and_correlation || {};
    const ra = m.risk_adjusted || {};
    const dr = m.downside_risk || {};
    const exp = analysis.explanation || {};
    const hy = m.hygiene || {};
    const ctx = analysis.cross_module_context || {};

    return {
      title: 'Quantitative Equity Risk Analysis Report',
      sectionName: 'Module 6 — Risk Analysis Agent',
      ticker: analysis.ticker,
      companyName: analysis.company_name,
      exchange: analysis.exchange,
      period: analysis.period,
      dataSource: analysis.data_source || 'yfinance',
      executiveSummary: `${exp.executive_summary || ''}\n\n${exp.overall_risk_interpretation || ''}`.trim(),
      kpis: [
        {
          label: 'Composite Risk Score & Tier',
          value:
            analysis.score?.overall_risk_score !== null && analysis.score?.overall_risk_score !== undefined
              ? `${analysis.score.overall_risk_score.toFixed(2)} / 100 (${analysis.score.risk_classification})`
              : 'Unavailable',
        },
        { label: 'Benchmark & Alignment', value: `${analysis.benchmark_ticker} (${bc.aligned_return_observations ?? 0} sessions)` },
        {
          label: 'Annualized Volatility (Daily)',
          value:
            m.volatility?.annualized_volatility_pct != null
              ? `${m.volatility.annualized_volatility_pct.toFixed(2)}% (${m.volatility.daily_volatility_pct?.toFixed(2)}% daily)`
              : 'Unavailable',
        },
        {
          label: `Historical / Parametric VaR (${confidence}%, 1D)`,
          value: est?.historical_var_pct != null ? `${est.historical_var_pct.toFixed(2)}% / ${est.parametric_var_pct?.toFixed(2)}%` : 'Unavailable',
        },
        {
          label: `CVaR / Expected Shortfall (${confidence}%)`,
          value: est?.cvar_expected_shortfall_pct != null ? `${est.cvar_expected_shortfall_pct.toFixed(2)}%` : 'Unavailable',
        },
        {
          label: 'Maximum Drawdown',
          value: dd.max_drawdown_pct != null ? `${dd.max_drawdown_pct.toFixed(2)}% (${dd.peak_date || 'N/A'} to ${dd.trough_date || 'N/A'})` : 'Unavailable',
        },
        {
          label: 'Beta / Correlation (R²)',
          value: bc.beta != null ? `${bc.beta.toFixed(2)} / ${bc.pearson_correlation?.toFixed(2) ?? 'N/A'} (${bc.r_squared != null ? `${(bc.r_squared * 100).toFixed(1)}%` : 'N/A'})` : 'Unavailable',
        },
        {
          label: 'Sharpe / Sortino Ratio',
          value: `${ra.sharpe_ratio != null ? ra.sharpe_ratio.toFixed(2) : 'Unavailable'} / ${ra.sortino_ratio != null ? ra.sortino_ratio.toFixed(2) : 'Unavailable'} (Rf: ${analysis.risk_free_rate_annual_pct}%)`,
        },
        {
          label: 'Downside Deviation (Ann.)',
          value: dr.annualized_downside_deviation_pct != null ? `${dr.annualized_downside_deviation_pct.toFixed(2)}%` : 'Unavailable',
        },
        {
          label: 'Worst 1D / 5D Historical Loss',
          value: `${dr.worst_1day_loss_pct != null ? `${dr.worst_1day_loss_pct.toFixed(2)}%` : 'Unavailable'} / ${dr.worst_5day_loss_pct != null ? `${dr.worst_5day_loss_pct.toFixed(2)}%` : 'Unavailable'}`,
        },
      ],
      chartSelectors: [{ selector: '#risk-analysis-root svg.risk-pdf-chart', all: true, title: 'Risk Visualization' }],
      sections: [
        {
          heading: `Six-Pillar Risk Breakdown (Coverage: ${analysis.score?.coverage_pct?.toFixed?.(1) ?? 0}%)`,
          columns: ['Pillar', 'Status', 'Score (0-100)', 'Base Wt', 'Applied Wt', 'Contribution'],
          rows: (analysis.score?.pillars || []).map((p) => [
            p.pillar_name,
            p.status,
            p.raw_score != null ? p.raw_score.toFixed(1) : 'Unavailable',
            `${(p.base_weight * 100).toFixed(0)}%`,
            `${(p.applied_weight * 100).toFixed(1)}%`,
            p.weighted_contribution != null ? p.weighted_contribution.toFixed(2) : 'Unavailable',
          ]),
        },
        {
          heading: 'Major Risk Drivers & Favorable Signals (Evidence-Grounded)',
          columns: ['Factor', 'Type', 'Severity', 'Observed Metric', 'Explanation'],
          rows: [...(exp.primary_risk_drivers || []), ...(exp.positive_signals || [])].map((d) => [
            d.factor,
            d.category,
            d.severity,
            d.metric_value,
            d.explanation,
          ]),
          emptyNote: 'No specific drivers recorded.',
        },
        {
          heading: 'Hypothetical Market Stress Scenarios (Not Forecasts)',
          columns: ['Scenario', 'Benchmark Shock', 'Status', 'Beta Used', 'Est. Impact (%)'],
          rows: (stressTest?.scenarios || []).map((s) => [
            s.label,
            `${s.market_shock_pct}%`,
            s.status,
            s.beta_used != null ? s.beta_used.toFixed(2) : 'Unavailable',
            s.estimated_stock_impact_pct != null ? `${s.estimated_stock_impact_pct.toFixed(2)}%` : 'Unavailable',
          ]),
          emptyNote: 'Stress test data unavailable.',
        },
        {
          heading: 'Data Quality & Cross-Module Context Summary',
          columns: ['Component / Check', 'Status', 'Details'],
          rows: [
            ['Price Hygiene', 'available', `Raw: ${hy.raw_observations ?? 0}, Valid Prices: ${hy.valid_price_observations ?? 0}, Valid Returns: ${hy.valid_return_observations ?? 0}, Rejected: ${hy.invalid_observations_removed ?? 0}`],
            ctx.dataset_validation && ['Module 2 — Validation', ctx.dataset_validation.status, ctx.dataset_validation.summary || 'Unavailable'],
            ctx.fundamental_analysis && ['Module 3 — Fundamental', ctx.fundamental_analysis.status, ctx.fundamental_analysis.summary || ctx.fundamental_analysis.warning || 'Unavailable'],
            ctx.technical_indicators && ['Module 4 — Technical', ctx.technical_indicators.status, ctx.technical_indicators.summary || ctx.technical_indicators.warning || 'Unavailable'],
            ctx.ml_forecast_context && ['Module 4 — ML Context (Excluded from Hist. Risk)', ctx.ml_forecast_context.status, ctx.ml_forecast_context.summary || 'Unavailable'],
            ctx.news_and_sentiment && ['Module 5 — News & Sentiment', ctx.news_and_sentiment.status, ctx.news_and_sentiment.summary || ctx.news_and_sentiment.warning || 'Unavailable'],
          ].filter(Boolean),
        },
        {
          heading: 'Methodology, Assumptions & Disclaimers',
          columns: ['Category', 'Statement'],
          rows: [
            ...(exp.assumptions || []).map((a) => ['Assumption', a]),
            ...(exp.limitations || []).map((l) => ['Limitation', l]),
          ],
        },
      ],
      sources: [
        {
          title: `Historical OHLCV & Equity Overview (${analysis.ticker})`,
          organization: analysis.data_source || 'yfinance',
          published_at: analysis.retrieved_at || 'Recent',
          url: 'https://finance.yahoo.com/',
        },
        {
          title: `Benchmark Index Telemetry (${analysis.benchmark_ticker})`,
          organization: 'yfinance Benchmark Feed',
          published_at: analysis.retrieved_at || 'Recent',
          url: 'https://finance.yahoo.com/',
        },
      ],
      warnings: [...new Set([...(analysis.warnings || []), ...(exp.missing_data_disclosures || [])])],
      limitations: exp.financial_disclaimer || 'Educational & analytical research purposes only.',
      filename: `SAI_ANALYSIS_${analysis.ticker.replace(/[^A-Za-z0-9_-]/g, '_')}_Risk_Analysis_Report.pdf`,
    };
  };

  return (
    <div id="risk-analysis-root" className="space-y-6">
      {/* Control Header */}
      <section className="neu-card p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl neu-inset text-blue-600 shrink-0">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-xl sm:text-2xl font-bold text-slate-900">Risk Analysis Agent</h1>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-teal-50 text-teal-800 border border-teal-200">
                  MODULE 6 · ACTIVE
                </span>
              </div>
              <p className="text-xs sm:text-sm text-slate-600 mt-0.5">
                Beginner-friendly equity risk intelligence — understand volatility, worst-case losses, drawdowns &amp; stress sensitivity in under 30 seconds.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            <button
              type="button"
              onClick={() => setShowGuide((v) => !v)}
              className="btn-secondary text-xs px-3 py-1.5"
            >
              <HelpCircle className="h-3.5 w-3.5 text-blue-600" />
              <span>How to understand this dashboard</span>
              {showGuide ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() =>
                loadRiskWorkspace(activeTicker, {
                  period,
                  benchmark: activeBenchmark,
                  confidence,
                  riskFreeRate,
                  includeContext,
                })
              }
              disabled={loading}
              className="btn-secondary text-xs px-3 py-1.5"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
            <PDFExportButton
              buildReport={buildRiskPdfReport}
              disabled={!analysis || loading}
              label="Export PDF"
            />
          </div>
        </div>

        {showGuide && (
          <div className="neu-inset p-4 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-slate-700">
            <div>
              <div className="font-bold text-blue-700 mb-1">1. Start with the Risk Score (0–100)</div>
              <p>Lower scores (0–40, green) mean calmer price moves. Moderate (40–60, amber) is typical equity risk. High/Very High (60–100, red) means sharp swings or deep past drops.</p>
            </div>
            <div>
              <div className="font-bold text-blue-700 mb-1">2. Check Losses &amp; Market Sensitivity</div>
              <p>VaR/CVaR estimate bad-day losses, Max Drawdown shows the steepest peak-to-bottom drop, and Beta shows if the stock moves faster (&gt;1) or slower (&lt;1) than the market.</p>
            </div>
            <div>
              <div className="font-bold text-blue-700 mb-1">3. Review Drivers &amp; Stress Tests</div>
              <p>The 6 Risk Pillars show what drives the score, while Stress Tests simulate hypothetical market drops (-5%, -10%, -20%) — always historical math, not forecasts.</p>
            </div>
          </div>
        )}

        {/* Search, Period, Confidence & Benchmark Controls */}
        <form onSubmit={handleSubmit} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-4">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Stock Ticker / Company</label>
            <CompanyAutocompleteInput
              value={tickerInput}
              onChange={(val) => setTickerInput(val)}
              onSelect={(item) => {
                const sym = cleanTicker(item?.ticker || item);
                if (sym) {
                  setTickerInput(sym);
                  setActiveTicker(sym);
                }
              }}
              placeholder="Search ticker (INFY.NS, AAPL...)"
            />
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Period</label>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="input-base py-2 text-xs"
              aria-label="Analysis Period"
            >
              {PERIODS.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">VaR Confidence</label>
            <select
              value={confidence}
              onChange={(e) => setConfidence(Number(e.target.value))}
              className="input-base py-2 text-xs"
              aria-label="VaR Confidence"
            >
              <option value={95}>95% (1-Day)</option>
              <option value={99}>99% (1-Day)</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Benchmark Override</label>
            <input
              type="text"
              value={benchmarkInput}
              onChange={(e) => setBenchmarkInput(e.target.value)}
              placeholder="Auto (^NSEI / ^GSPC)"
              className="input-base py-2 text-xs font-mono"
            />
          </div>

          <div className="md:col-span-2 flex gap-2">
            <button type="submit" disabled={loading} className="btn-primary w-full py-2 text-xs">
              <Search className="h-3.5 w-3.5" />
              <span>Analyze Risk</span>
            </button>
          </div>
        </form>

        {/* Secondary Options + Quick Tickers */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-300/60 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono text-slate-600 mr-1">QUICK:</span>
            {QUICK_TICKERS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => {
                  setTickerInput(q);
                  setActiveTicker(q);
                }}
                className={`px-2.5 py-1 rounded-lg font-mono font-semibold transition-all ${
                  activeTicker === q
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'bg-slate-200/70 text-slate-700 hover:bg-white'
                }`}
              >
                {q}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <label className="inline-flex items-center gap-1.5 text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={includeContext}
                onChange={(e) => setIncludeContext(e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
              <span>Include Modules 2–5 Context</span>
            </label>
            <div className="inline-flex items-center gap-1.5">
              <span className="text-slate-600">Rf Override:</span>
              <select
                value={riskFreeRate}
                onChange={(e) => setRiskFreeRate(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-mono text-slate-800"
                aria-label="Risk-free rate override"
              >
                <option value="">Auto (4% USD / 6% INR)</option>
                <option value="0.04">4.0%</option>
                <option value="0.05">5.0%</option>
                <option value="0.06">6.0%</option>
                <option value="0.07">7.0%</option>
              </select>
            </div>
          </div>
        </div>
      </section>

      {error && <AlertBanner type="error" message={error} onClose={() => setError(null)} />}

      {loading && (
        <div className="neu-card p-10 flex items-center justify-center gap-3">
          <Spinner className="h-5 w-5 text-blue-600" />
          <span className="text-sm font-mono text-slate-700">
            Computing historical volatility, VaR/CVaR, Beta alignment &amp; composite risk score for{' '}
            <strong>{activeTicker}</strong>...
          </span>
        </div>
      )}

      {!loading && analysis && (
        <>
          <RiskScoreOverviewCard analysis={analysis} />
          <RiskMetricCards metrics={analysis.metrics} primaryConfidence={confidence} />

          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <DrawdownChart drawdown={analysis.metrics?.drawdown} />
              <VaRDistributionChart
                varAndCvar={analysis.metrics?.var_and_cvar}
                underwaterSeries={analysis.metrics?.drawdown?.underwater_series}
                primaryConfidence={confidence}
              />
            </div>
            <RollingRiskChart
              volatility={analysis.metrics?.volatility}
              betaAndCorrelation={analysis.metrics?.beta_and_correlation}
            />
          </div>

          <RiskPillarBreakdown score={analysis.score} />
          <RiskDriversPanel explanation={analysis.explanation} />
          <StressTestPanel stressTest={stressTest} loading={stressLoading} error={stressError} />
          <RiskDataQualityPanel analysis={analysis} />
          <CrossModuleContextPanel crossModuleContext={analysis.cross_module_context} />
        </>
      )}
    </div>
  );
}
