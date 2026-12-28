import React from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import {
  ShieldAlert,
  Activity,
  TrendingDown,
  TrendingUp,
  AlertTriangle,
  CheckCircle2,
  Scale,
  Clock,
  Building2,
  BarChart2,
  RefreshCw,
  Info,
  Target,
} from 'lucide-react';

const Plot = createPlotlyComponent(Plotly);

const RISK_BADGE_MAP = {
  HIGH: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  MODERATE: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  LOW: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  UNVERIFIED: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
};

const RiskAnalysisView = ({ data, loading, ticker, currency = 'INR', isDark, onRefresh }) => {
  const currSym = currency === 'USD' ? '$' : '₹';

  if (loading && !data) {
    return (
      <div className={`p-12 rounded-2xl border text-center font-mono text-xs ${
        isDark ? 'bg-slate-900 border-slate-800 text-slate-400' : 'bg-white border-slate-200 text-slate-500'
      }`}>
        <ShieldAlert className="h-8 w-8 animate-pulse mx-auto mb-3 text-amber-500" />
        <p className="font-bold uppercase tracking-wider">Running Risk & Cross-Agent Reliability Audit for {ticker}...</p>
        <p className="mt-1 opacity-75">Computing volatility, max drawdown, sector risks, conflicts & Bull/Base/Bear scenarios</p>
      </div>
    );
  }

  if (!data) return null;

  const ddSeries = data.drawdown_series || {};
  const scenarios = data.scenarios || [];
  const conflicts = data.conflicting_findings || [];
  const missingInfo = data.missing_or_outdated_info || [];
  const financialRisks = data.financial_risks || [];
  const sectorRisks = data.sector_risks || [];

  const gridColor = isDark ? '#1e293b' : '#e2e8f0';
  const textColor = isDark ? '#94a3b8' : '#475569';
  const hoverLabel = {
    bgcolor: isDark ? '#0f172a' : '#ffffff',
    bordercolor: isDark ? '#f59e0b' : '#d97706',
    font: { color: isDark ? '#f8fafc' : '#0f172a', family: 'monospace', size: 12 },
  };

  const riskBadge = RISK_BADGE_MAP[data.risk_level] || RISK_BADGE_MAP.MODERATE;
  const relScore = data.reliability_score ?? 75;
  const relColor =
    relScore >= 80 ? 'text-emerald-400' : relScore >= 55 ? 'text-amber-400' : 'text-rose-400';

  const hasActualConflicts = conflicts.some((c) => !c.includes('CONVERGENT EVIDENCE'));

  return (
    <div className="space-y-6">
      {/* 1. Risk & Reliability Hero Banner */}
      <div className={`p-5 sm:p-6 rounded-2xl border shadow-sm ${
        isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
      }`}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2 max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-mono font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-amber-500/15 text-amber-400 border border-amber-500/30">
                Risk & Reliability Audit // {data.ticker}
              </span>
              <span className={`text-[11px] font-mono font-bold px-2.5 py-0.5 rounded-full border ${riskBadge}`}>
                RISK LEVEL: {data.risk_level}
              </span>
              {data.sector && (
                <span className={`text-[11px] font-mono px-2.5 py-0.5 rounded-full border ${
                  isDark ? 'bg-slate-950 border-slate-800 text-slate-300' : 'bg-slate-100 border-slate-200 text-slate-700'
                }`}>
                  {data.sector}
                </span>
              )}
              <span className="text-[11px] font-mono text-slate-400">Window: {data.period}</span>
            </div>
            <p className={`text-sm leading-relaxed ${isDark ? 'text-slate-300' : 'text-slate-600'}`}>
              Evaluates historical price dispersion, peak-to-trough drawdown, financial & sector vulnerabilities, cross-agent contradictions, and volatility-adjusted forward scenarios.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className={`px-4 py-3 rounded-xl border text-center min-w-[165px] ${
              isDark ? 'bg-slate-950/80 border-slate-800' : 'bg-slate-50 border-slate-200'
            }`}>
              <div className="text-[10px] font-mono uppercase text-slate-400">Research Reliability</div>
              <div className={`text-2xl font-mono font-bold ${relColor}`}>{relScore}/100</div>
              <div className="w-full h-1.5 rounded-full bg-slate-800/70 overflow-hidden my-1.5">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    relScore >= 80 ? 'bg-emerald-500' : relScore >= 55 ? 'bg-amber-500' : 'bg-rose-500'
                  }`}
                  style={{ width: `${relScore}%` }}
                />
              </div>
              <div className="text-[10px] font-mono text-slate-400">{data.reliability_label}</div>
            </div>

            {onRefresh && (
              <button
                type="button"
                onClick={onRefresh}
                disabled={loading}
                className={`p-2.5 rounded-xl border transition cursor-pointer ${
                  isDark
                    ? 'bg-slate-950 border-slate-800 text-slate-300 hover:border-amber-500/50 hover:text-amber-400'
                    : 'bg-white border-slate-200 text-slate-700 hover:border-amber-500 hover:text-amber-600'
                }`}
                title="Re-run Risk & Reliability Audit"
              >
                <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              </button>
            )}
          </div>
        </div>

        {/* 4 Core Risk Metrics */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mt-5">
          <div className={`p-3.5 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
            <div className="flex items-center justify-between text-[10px] font-mono uppercase text-slate-400">
              <span>Annualized Volatility</span>
              <Activity className="h-3.5 w-3.5 text-amber-400" />
            </div>
            <div className="text-xl font-mono font-bold text-amber-400 mt-1">{data.historical_volatility}</div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">Daily Std: {data.daily_volatility || 'N/A'}</div>
          </div>

          <div className={`p-3.5 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
            <div className="flex items-center justify-between text-[10px] font-mono uppercase text-slate-400">
              <span>Max Drawdown</span>
              <TrendingDown className="h-3.5 w-3.5 text-rose-400" />
            </div>
            <div className="text-xl font-mono font-bold text-rose-400 mt-1">{data.max_drawdown}</div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">Peak-to-trough decline</div>
          </div>

          <div className={`p-3.5 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
            <div className="flex items-center justify-between text-[10px] font-mono uppercase text-slate-400">
              <span>Period Range & Return</span>
              <BarChart2 className="h-3.5 w-3.5 text-sky-400" />
            </div>
            <div className={`text-xl font-mono font-bold mt-1 ${
              String(data.period_return).startsWith('+') ? 'text-emerald-400' : 'text-rose-400'
            }`}>
              {data.period_return}
            </div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">
              {currSym}{data.period_low} – {currSym}{data.period_high}
            </div>
          </div>

          <div className={`p-3.5 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
            <div className="flex items-center justify-between text-[10px] font-mono uppercase text-slate-400">
              <span>Market Beta</span>
              <Target className="h-3.5 w-3.5 text-sky-400" />
            </div>
            <div className={`text-xl font-mono font-bold mt-1 ${isDark ? 'text-white' : 'text-slate-900'}`}>
              {data.beta !== null && data.beta !== undefined ? `${data.beta}x` : 'N/A'}
            </div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">
              {data.current_price ? `Spot: ${currSym}${data.current_price}` : 'Live quote'}
            </div>
          </div>
        </div>
      </div>

      {/* 2. Interactive Plotly Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Underwater Drawdown Chart */}
        {ddSeries.dates?.length > 0 && (
          <div className={`p-4 sm:p-5 rounded-2xl border shadow-sm ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex items-center justify-between mb-2">
              <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                Historical Drawdown Underwater Curve (%)
              </h3>
              <span className="text-[10px] font-mono text-rose-400">Max: {data.max_drawdown}</span>
            </div>
            <Plot
              data={[
                {
                  type: 'scatter',
                  mode: 'lines',
                  x: ddSeries.dates,
                  y: ddSeries.drawdown_pct,
                  name: 'Drawdown %',
                  line: { color: '#f43f5e', width: 2 },
                  fill: 'tozeroy',
                  fillcolor: 'rgba(244, 63, 94, 0.18)',
                  hovertemplate: '<b>%{x}</b><br>Drawdown: %{y:.2f}%<extra></extra>',
                },
              ]}
              layout={{
                autosize: true,
                height: 260,
                margin: { l: 48, r: 16, t: 10, b: 32 },
                paper_bgcolor: 'rgba(0,0,0,0)',
                plot_bgcolor: 'rgba(0,0,0,0)',
                font: { color: textColor, family: 'monospace', size: 10 },
                hoverlabel: hoverLabel,
                xaxis: { gridcolor: gridColor, zeroline: false },
                yaxis: {
                  gridcolor: gridColor,
                  zeroline: true,
                  zerolinecolor: '#64748b',
                  title: { text: 'Drawdown (%)', font: { size: 10 } },
                },
              }}
              config={{ responsive: true, displaylogo: false }}
              style={{ width: '100%', height: '260px' }}
              useResizeHandler={true}
            />
          </div>
        )}

        {/* Scenario Price Target Comparison */}
        {scenarios.length > 0 && (
          <div className={`p-4 sm:p-5 rounded-2xl border shadow-sm ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex items-center justify-between mb-2">
              <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                Volatility-Calibrated Scenario Targets ({currSym})
              </h3>
              <span className="text-[10px] font-mono text-slate-400">Bull / Base / Bear</span>
            </div>
            <Plot
              data={[
                {
                  type: 'bar',
                  x: scenarios.map((s) => s.scenario_name.split(' (')[0]),
                  y: scenarios.map((s) => s.target_price),
                  text: scenarios.map((s) => `${currSym}${s.target_price} (${s.implied_change})`),
                  textposition: 'auto',
                  marker: {
                    color: ['#10b981', '#0ea5e9', '#f43f5e'],
                  },
                  hovertemplate: '<b>%{x}</b><br>Target: ' + currSym + '%{y:,.2f}<extra></extra>',
                },
              ]}
              layout={{
                autosize: true,
                height: 260,
                margin: { l: 55, r: 16, t: 16, b: 32 },
                paper_bgcolor: 'rgba(0,0,0,0)',
                plot_bgcolor: 'rgba(0,0,0,0)',
                font: { color: textColor, family: 'monospace', size: 10 },
                hoverlabel: hoverLabel,
                xaxis: { gridcolor: gridColor },
                yaxis: {
                  gridcolor: gridColor,
                  title: { text: `Price (${currSym})`, font: { size: 10 } },
                },
              }}
              config={{ responsive: true, displaylogo: false }}
              style={{ width: '100%', height: '260px' }}
              useResizeHandler={true}
            />
          </div>
        )}
      </div>

      {/* 3. Cross-Agent Conflicts & Missing/Outdated Information Audit */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className={`p-5 rounded-2xl border shadow-sm ${
          isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
        }`}>
          <div className="flex items-center space-x-2 mb-3">
            <Scale className="h-4 w-4 text-amber-500" />
            <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
              Cross-Agent Conflicting Findings
            </h3>
          </div>
          <ul className="space-y-2.5">
            {conflicts.map((item, idx) => (
              <li
                key={idx}
                className={`p-3 rounded-xl border text-xs leading-relaxed flex items-start space-x-2 ${
                  hasActualConflicts
                    ? 'border-amber-500/30 bg-amber-500/10'
                    : 'border-emerald-500/25 bg-emerald-500/5'
                }`}
              >
                {hasActualConflicts ? (
                  <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />
                )}
                <span className={isDark ? 'text-slate-200' : 'text-slate-800'}>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className={`p-5 rounded-2xl border shadow-sm ${
          isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
        }`}>
          <div className="flex items-center space-x-2 mb-3">
            <Clock className="h-4 w-4 text-sky-500" />
            <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
              Missing or Outdated Information Audit
            </h3>
          </div>
          {missingInfo.length > 0 ? (
            <ul className="space-y-2.5">
              {missingInfo.map((item, idx) => (
                <li
                  key={idx}
                  className="p-3 rounded-xl border border-sky-500/25 bg-sky-500/10 text-xs leading-relaxed flex items-start space-x-2"
                >
                  <AlertTriangle className="h-4 w-4 text-sky-400 shrink-0 mt-0.5" />
                  <span className={isDark ? 'text-sky-100' : 'text-sky-900'}>{item}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="p-3.5 rounded-xl border border-emerald-500/20 bg-emerald-500/5 text-xs flex items-center space-x-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
              <span className={isDark ? 'text-emerald-200' : 'text-emerald-800'}>
                All market, fundamental, and news feeds are fresh and complete.
              </span>
            </div>
          )}
        </div>
      </div>

      {/* 4. Financial Risks & Sector-Related Risks */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className={`p-5 rounded-2xl border shadow-sm ${
          isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
        }`}>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center space-x-2">
              <TrendingDown className="h-4 w-4 text-rose-400" />
              <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                Financial & Valuation Risks
              </h3>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20">
              Balance Sheet & Multiples
            </span>
          </div>
          <ul className="space-y-2.5">
            {financialRisks.map((r, idx) => (
              <li
                key={idx}
                className={`p-3.5 rounded-xl border-l-4 border-l-rose-500 border text-xs leading-relaxed flex items-start space-x-2.5 ${
                  isDark ? 'bg-slate-950/70 border-slate-800 text-slate-200' : 'bg-slate-50 border-slate-200 text-slate-700'
                }`}
              >
                <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-400 shrink-0 mt-0.5">
                  FIN-{idx + 1}
                </span>
                <span>{r}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className={`p-5 rounded-2xl border shadow-sm ${
          isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
        }`}>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center space-x-2">
              <Building2 className="h-4 w-4 text-sky-400" />
              <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                Sector-Related Risks ({data.sector || 'General'})
              </h3>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-sky-500/10 text-sky-400 border border-sky-500/20">
              Industry Macro
            </span>
          </div>
          <ul className="space-y-2.5">
            {sectorRisks.map((r, idx) => (
              <li
                key={idx}
                className={`p-3.5 rounded-xl border-l-4 border-l-sky-500 border text-xs leading-relaxed flex items-start space-x-2.5 ${
                  isDark ? 'bg-slate-950/70 border-slate-800 text-slate-200' : 'bg-slate-50 border-slate-200 text-slate-700'
                }`}
              >
                <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-400 shrink-0 mt-0.5">
                  SEC-{idx + 1}
                </span>
                <span>{r}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* 5. Alternative Scenarios Cards + Visual Price Ladder */}
      <div className={`p-5 rounded-2xl border shadow-sm space-y-5 ${
        isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
      }`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center space-x-2">
            <TrendingUp className="h-4 w-4 text-emerald-400" />
            <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
              Alternative Scenario Stress-Testing
            </h3>
          </div>
          <span className="text-[10px] font-mono text-slate-400">
            Calibrated from {data.historical_volatility} Annualized Volatility (±0.75σ / +0.25σ)
          </span>
        </div>

        {/* Visual Price Spectrum Bar */}
        {scenarios.length === 3 && data.current_price && (
          <div className={`p-4 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
            <div className="flex items-center justify-between text-[11px] font-mono mb-2">
              <span className="text-rose-400 font-bold">Bear: {currSym}{scenarios[2].target_price}</span>
              <span className="text-sky-400 font-bold">Current Spot: {currSym}{data.current_price}</span>
              <span className="text-emerald-400 font-bold">Bull: {currSym}{scenarios[0].target_price}</span>
            </div>
            <div className="relative h-2.5 rounded-full bg-gradient-to-r from-rose-500/70 via-sky-500/70 to-emerald-500/70">
              <div
                className="absolute top-1/2 -translate-y-1/2 w-3.5 h-3.5 rounded-full bg-white border-2 border-sky-500 shadow"
                style={{ left: '50%', transform: 'translate(-50%, -50%)' }}
                title={`Current Price: ${currSym}${data.current_price}`}
              />
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {scenarios.map((s, idx) => {
            const isBull = s.implied_change.startsWith('+') && idx === 0;
            const isBear = s.implied_change.startsWith('-');
            const tone = isBull
              ? 'border-emerald-500/35 bg-gradient-to-b from-emerald-500/10 to-transparent'
              : isBear
              ? 'border-rose-500/35 bg-gradient-to-b from-rose-500/10 to-transparent'
              : 'border-sky-500/35 bg-gradient-to-b from-sky-500/10 to-transparent';
            const textTone = isBull ? 'text-emerald-400' : isBear ? 'text-rose-400' : 'text-sky-400';
            const sigmaTag = isBull ? '+0.75σ Upside' : isBear ? '-0.75σ Stress' : '+0.25σ Drift';

            return (
              <div key={idx} className={`p-4 rounded-xl border transition hover:scale-[1.01] ${tone}`}>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-mono font-bold uppercase text-slate-400">{s.scenario_name}</span>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full border border-current/25 ${textTone}`}>
                    {sigmaTag}
                  </span>
                </div>
                <div className="flex items-baseline justify-between mt-2.5">
                  <span className={`text-2xl font-mono font-bold ${isDark ? 'text-white' : 'text-slate-900'}`}>
                    {currSym}{s.target_price}
                  </span>
                  <span className={`text-sm font-mono font-bold ${textTone}`}>{s.implied_change}</span>
                </div>
                <p className={`text-xs leading-relaxed mt-2.5 ${isDark ? 'text-slate-300' : 'text-slate-600'}`}>
                  {s.rationale}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* 6. Uncertainty, Limitations & Disclaimer */}
      <div className={`p-4 rounded-xl border text-xs space-y-1.5 ${
        isDark ? 'bg-slate-900/70 border-slate-800 text-slate-300' : 'bg-slate-50 border-slate-200 text-slate-600'
      }`}>
        <div className="flex items-center space-x-2 font-mono font-bold text-amber-400 uppercase text-[11px]">
          <Info className="h-4 w-4" />
          <span>Uncertainty & Model Limitations</span>
        </div>
        <p className="leading-relaxed">{data.limitations_and_uncertainty}</p>
        <p className="text-[11px] font-mono text-slate-400 pt-1">{data.disclaimer}</p>
      </div>
    </div>
  );
};

export default RiskAnalysisView;
