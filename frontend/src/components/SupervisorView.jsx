import React, { useState } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import {
  Cpu,
  Play,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
  ShieldCheck,
  Scale,
  ListChecks,
  Terminal,
  RefreshCw,
  ArrowRight,
  Sparkles,
} from 'lucide-react';

const Plot = createPlotlyComponent(Plotly);

const STATUS_BADGE = {
  Completed: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  Unavailable: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  Retrying: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  Failed: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  'Completed with Partial Data': 'bg-amber-500/15 text-amber-400 border-amber-500/30',
};

const SupervisorView = ({ data, loading, ticker, market, period, isDark, onRunSupervisor }) => {
  const [goalInput, setGoalInput] = useState('');

  const agentStatuses = data?.agent_statuses || {};
  const plan = data?.research_plan || [];
  const trace = data?.execution_trace || [];
  const conflicts = data?.conflicting_findings || [];

  const gridColor = isDark ? '#1e293b' : '#e2e8f0';
  const textColor = isDark ? '#94a3b8' : '#475569';
  const hoverLabel = {
    bgcolor: isDark ? '#0f172a' : '#ffffff',
    bordercolor: isDark ? '#38bdf8' : '#0284c7',
    font: { color: isDark ? '#f8fafc' : '#0f172a', family: 'monospace', size: 12 },
  };

  const agentKeys = ['fundamental', 'technical', 'news', 'risk'];
  const chartAgents = agentKeys
    .map((k) => agentStatuses[k])
    .filter(Boolean);

  return (
    <div className="space-y-6">
      {/* 1. Supervisor Command & Research Request Bar */}
      <div className={`p-5 sm:p-6 rounded-2xl border shadow-sm ${
        isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
      }`}>
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-xl bg-sky-500/15 border border-sky-500/30">
              <Cpu className="h-5 w-5 text-sky-400" />
            </div>
            <div>
              <h2 className={`text-sm font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                LangGraph Supervisor & Multi-Agent Orchestrator // {ticker}
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Plans research steps, routes tasks across 4 specialized agents, validates schemas, executes bounded retries, and detects conflicts.
              </p>
            </div>
          </div>

          {data && (
            <div className="flex flex-wrap items-center gap-2">
              <span className={`text-[11px] font-mono font-bold px-2.5 py-1 rounded-full border ${
                STATUS_BADGE[data.status] || STATUS_BADGE.Completed
              }`}>
                {data.status}
              </span>
              <span className={`text-[11px] font-mono font-bold px-2.5 py-1 rounded-full border ${
                data.ready_for_report
                  ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
                  : 'bg-rose-500/15 text-rose-400 border-rose-500/30'
              }`}>
                {data.ready_for_report ? 'Report Gate: READY' : 'Report Gate: BLOCKED'}
              </span>
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onRunSupervisor(goalInput.trim() || null);
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <input
            type="text"
            value={goalInput}
            onChange={(e) => setGoalInput(e.target.value)}
            placeholder={`Optional research goal (e.g., "Evaluate ${ticker} valuation vs technical momentum & news risk on ${market}")`}
            className={`flex-1 px-3.5 py-2.5 rounded-xl border text-xs font-mono outline-none transition ${
              isDark
                ? 'bg-slate-950 border-slate-800 text-white placeholder-slate-500 focus:border-sky-500'
                : 'bg-slate-50 border-slate-200 text-slate-900 placeholder-slate-400 focus:border-sky-500'
            }`}
          />
          <button
            type="submit"
            disabled={loading}
            className="px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-60 text-white text-xs font-mono font-bold flex items-center justify-center space-x-2 cursor-pointer transition shrink-0"
          >
            {loading ? (
              <>
                <RefreshCw className="h-4 w-4 animate-spin" />
                <span>Orchestrating LangGraph...</span>
              </>
            ) : (
              <>
                <Play className="h-4 w-4" />
                <span>Run LangGraph Supervisor</span>
              </>
            )}
          </button>
        </form>
      </div>

      {/* Empty / Loading prompt if not yet run */}
      {!data && !loading && (
        <div className={`p-10 rounded-2xl border text-center space-y-3 ${
          isDark ? 'bg-slate-900 border-slate-800 text-slate-300' : 'bg-white border-slate-200 text-slate-600'
        }`}>
          <Sparkles className="h-8 w-8 text-sky-400 mx-auto" />
          <h3 className="text-sm font-mono font-bold uppercase">Supervisor Ready for {ticker} ({market}, {period})</h3>
          <p className="text-xs max-w-lg mx-auto text-slate-400">
            Click <strong>Run LangGraph Supervisor</strong> above to execute the full state-graph workflow across Fundamental, Technical, News, and Risk agents with bounded retries and schema validation.
          </p>
        </div>
      )}

      {loading && !data && (
        <div className={`p-12 rounded-2xl border text-center font-mono text-xs ${
          isDark ? 'bg-slate-900 border-slate-800 text-slate-400' : 'bg-white border-slate-200 text-slate-500'
        }`}>
          <Cpu className="h-8 w-8 animate-pulse mx-auto mb-3 text-sky-500" />
          <p className="font-bold uppercase tracking-wider">Executing LangGraph StateGraph for {ticker}...</p>
          <p className="mt-1 opacity-75">Routing Fundamental → Technical → News → Risk → Conflict Audit</p>
        </div>
      )}

      {data && (
        <>
          {/* 2. Visual LangGraph StateGraph Topology + KPI Strip */}
          <div className={`p-5 rounded-2xl border shadow-sm space-y-5 ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-sky-400">
                Live LangGraph Execution Topology
              </span>
              <span className="text-[10px] font-mono text-slate-400">
                Conditional Edges • Bounded Retries • Schema Gate
              </span>
            </div>

            {/* Connected Graph Nodes */}
            <div className="flex flex-wrap items-center gap-2">
              {[
                { label: '1. Plan', st: 'Completed' },
                { label: '2. Fundamental', st: agentStatuses.fundamental?.status || 'Pending' },
                { label: '3. Technical', st: agentStatuses.technical?.status || 'Pending' },
                { label: '4. News', st: agentStatuses.news?.status || 'Pending' },
                { label: '5. Risk', st: agentStatuses.risk?.status || 'Pending' },
                { label: '6. Report Gate', st: data.ready_for_report ? 'Completed' : 'Failed' },
              ].map((node, i, arr) => {
                const badge = STATUS_BADGE[node.st] || STATUS_BADGE.Completed;
                return (
                  <React.Fragment key={node.label}>
                    <div className={`px-3 py-1.5 rounded-xl border text-[11px] font-mono font-bold flex items-center space-x-1.5 ${badge}`}>
                      <span>{node.label}</span>
                    </div>
                    {i < arr.length - 1 && (
                      <ArrowRight className="h-3.5 w-3.5 text-slate-500 shrink-0" />
                    )}
                  </React.Fragment>
                );
              })}
            </div>

            <p className={`text-sm leading-relaxed ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
              {data.supervisor_summary}
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className={`p-3 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
                <div className="text-[10px] font-mono uppercase text-slate-400">Total Workflow Time</div>
                <div className="text-xl font-mono font-bold text-sky-400 mt-0.5">
                  {(data.total_duration_ms / 1000).toFixed(2)}s
                </div>
              </div>
              <div className={`p-3 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
                <div className="text-[10px] font-mono uppercase text-slate-400">Agents Validated</div>
                <div className="text-xl font-mono font-bold text-emerald-400 mt-0.5">
                  {chartAgents.filter((a) => a.schema_valid).length} / {chartAgents.length}
                </div>
              </div>
              <div className={`p-3 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
                <div className="text-[10px] font-mono uppercase text-slate-400">Retry Budget</div>
                <div className={`text-xl font-mono font-bold mt-0.5 ${isDark ? 'text-white' : 'text-slate-900'}`}>
                  Max {data.max_retries ?? 2} / node
                </div>
              </div>
              <div className={`p-3 rounded-xl border ${isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'}`}>
                <div className="text-[10px] font-mono uppercase text-slate-400">Conflicts Flagged</div>
                <div className={`text-xl font-mono font-bold mt-0.5 ${conflicts.length > 0 ? 'text-amber-400' : 'text-emerald-400'}`}>
                  {conflicts.length}
                </div>
              </div>
            </div>
          </div>

          {/* 3. LangGraph Agent Pipeline Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {agentKeys.map((k, idx) => {
              const info = agentStatuses[k] || {};
              const st = info.status || 'Pending';
              const badge = STATUS_BADGE[st] || STATUS_BADGE.Completed;
              return (
                <div
                  key={k}
                  className={`p-4 rounded-2xl border flex flex-col justify-between gap-3 ${
                    isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-mono text-slate-400">NODE {idx + 1}</span>
                      <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-full border ${badge}`}>
                        {st}
                      </span>
                    </div>
                    <h4 className={`text-xs font-mono font-bold ${isDark ? 'text-white' : 'text-slate-900'}`}>
                      {info.agent_name || k.toUpperCase()}
                    </h4>
                  </div>

                  <div className="space-y-1.5 pt-2 border-t border-slate-800/40 text-[11px] font-mono">
                    <div className="flex justify-between text-slate-400">
                      <span>Latency:</span>
                      <span className={isDark ? 'text-slate-200' : 'text-slate-800'}>{info.duration_ms ?? 0} ms</span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Attempts:</span>
                      <span className={isDark ? 'text-slate-200' : 'text-slate-800'}>{info.attempts ?? 1}</span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Schema Check:</span>
                      <span className={info.schema_valid ? 'text-emerald-400' : 'text-rose-400'}>
                        {info.schema_valid ? 'Valid' : 'Invalid'}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* 4. Plotly Execution Latency Chart & Research Plan */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {chartAgents.length > 0 && (
              <div className={`p-4 sm:p-5 rounded-2xl border shadow-sm ${
                isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
              }`}>
                <div className="flex items-center justify-between mb-2">
                  <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                    Agent Node Execution Latency (ms)
                  </h3>
                  <span className="text-[10px] font-mono text-slate-400">LangGraph Telemetry</span>
                </div>
                <Plot
                  data={[
                    {
                      type: 'bar',
                      x: chartAgents.map((a) => a.agent_name.replace(' Analysis Agent', '')),
                      y: chartAgents.map((a) => a.duration_ms),
                      text: chartAgents.map((a) => `${a.duration_ms} ms`),
                      textposition: 'auto',
                      marker: {
                        color: chartAgents.map((a) =>
                          a.status === 'Completed' ? '#0ea5e9' : a.status === 'Unavailable' ? '#f59e0b' : '#f43f5e'
                        ),
                      },
                      hovertemplate: '<b>%{x}</b><br>Duration: %{y} ms<extra></extra>',
                    },
                  ]}
                  layout={{
                    autosize: true,
                    height: 240,
                    margin: { l: 50, r: 16, t: 12, b: 36 },
                    paper_bgcolor: 'rgba(0,0,0,0)',
                    plot_bgcolor: 'rgba(0,0,0,0)',
                    font: { color: textColor, family: 'monospace', size: 10 },
                    hoverlabel: hoverLabel,
                    xaxis: { gridcolor: gridColor },
                    yaxis: { gridcolor: gridColor, title: { text: 'Milliseconds', font: { size: 10 } } },
                  }}
                  config={{ responsive: true, displaylogo: false }}
                  style={{ width: '100%', height: '240px' }}
                  useResizeHandler={true}
                />
              </div>
            )}

            {/* Dynamic Research Plan & Conflicts */}
            <div className="space-y-6">
              <div className={`p-5 rounded-2xl border shadow-sm ${
                isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
              }`}>
                <div className="flex items-center space-x-2 mb-3">
                  <ListChecks className="h-4 w-4 text-sky-400" />
                  <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                    Supervisor Execution Plan
                  </h3>
                </div>
                <ul className="space-y-2">
                  {plan.map((step, idx) => (
                    <li
                      key={idx}
                      className={`p-2.5 rounded-xl border-l-4 border-l-sky-500 border text-xs font-mono flex items-start space-x-2.5 ${
                        isDark ? 'bg-slate-950/60 border-slate-800 text-slate-200' : 'bg-slate-50 border-slate-200 text-slate-700'
                      }`}
                    >
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-400 shrink-0">
                        STEP {idx + 1}
                      </span>
                      <span>{step.replace(/^\d+\.\s*/, '')}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className={`p-5 rounded-2xl border shadow-sm ${
                isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
              }`}>
                <div className="flex items-center space-x-2 mb-3">
                  <Scale className="h-4 w-4 text-amber-400" />
                  <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                    Aggregated Conflicting Findings
                  </h3>
                </div>
                {conflicts.length > 0 ? (
                  <ul className="space-y-2">
                    {conflicts.map((c, idx) => (
                      <li key={idx} className="p-2.5 rounded-xl border border-amber-500/25 bg-amber-500/10 text-xs flex items-start space-x-2">
                        <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                        <span className={isDark ? 'text-amber-100' : 'text-amber-900'}>{c}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <div className="p-3 rounded-xl border border-emerald-500/20 bg-emerald-500/5 text-xs flex items-center space-x-2">
                    <ShieldCheck className="h-4 w-4 text-emerald-500 shrink-0" />
                    <span className={isDark ? 'text-emerald-200' : 'text-emerald-800'}>
                      All specialized agents agree — no conflicting findings detected.
                    </span>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* 5. Chronological LangGraph Execution Trace */}
          <div className={`p-5 rounded-2xl border shadow-sm ${
            isDark ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'
          }`}>
            <div className="flex items-center space-x-2 mb-3">
              <Terminal className="h-4 w-4 text-sky-400" />
              <h3 className={`text-xs font-mono font-bold uppercase tracking-wider ${isDark ? 'text-white' : 'text-slate-900'}`}>
                LangGraph State Transition & Validation Trace ({trace.length} events)
              </h3>
            </div>
            <div className="space-y-2">
              {trace.map((ev, idx) => {
                const badge = STATUS_BADGE[ev.status] || STATUS_BADGE.Completed;
                return (
                  <div
                    key={idx}
                    className={`p-3 rounded-xl border text-xs flex flex-wrap items-start justify-between gap-2 ${
                      isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-slate-50 border-slate-200'
                    }`}
                  >
                    <div className="space-y-1 flex-1 min-w-[240px]">
                      <div className="flex items-center space-x-2">
                        <span className="font-mono font-bold text-sky-400">{ev.node}</span>
                        <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-full border ${badge}`}>
                          {ev.status}
                        </span>
                      </div>
                      <p className={isDark ? 'text-slate-300' : 'text-slate-700'}>{ev.detail}</p>
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 flex items-center space-x-1">
                      <Clock className="h-3 w-3" />
                      <span>{new Date(ev.timestamp).toLocaleTimeString()}</span>
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export default SupervisorView;
