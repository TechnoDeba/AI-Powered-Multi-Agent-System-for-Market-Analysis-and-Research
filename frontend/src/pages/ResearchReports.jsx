import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { jsPDF } from "jspdf";
import API from "../services/api";
import "../styles/research-report/ResearchReports.css";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
} from "recharts";

// --------------------------------------------------
// REPORT SECTION CONFIGURATION
// --------------------------------------------------

const REPORT_SECTIONS = [
  { key: "executive_summary", label: "Executive Summary" },
  { key: "company_overview", label: "Company Overview" },
  { key: "fundamental_analysis", label: "Fundamental Analysis" },
  { key: "technical_analysis", label: "Technical Analysis" },
  { key: "news_and_sentiment", label: "News & Sentiment" },
  { key: "peer_comparison", label: "Peer Comparison" },
  { key: "prediction_analysis", label: "Prediction Analysis" },
  { key: "risk_assessment", label: "Risk Assessment" },
  {
    key: "experimental_ml_volatility_forecast",
    label: "Experimental ML Volatility Forecast",
  },
  { key: "conflicting_findings", label: "Conflicting Findings" },
  {
    key: "data_limitations_and_uncertainty",
    label: "Data Limitations & Uncertainty",
  },
  { key: "research_conclusion", label: "Research Conclusion" },
  { key: "disclaimer", label: "Disclaimer" },
];

// --------------------------------------------------
// SAFE JSON PARSER
// --------------------------------------------------

function parseReportContent(content) {
  if (!content) return null;

  if (typeof content === "object") return content;

  try {
    return JSON.parse(content);
  } catch (error) {
    console.error("Unable to parse research report:", error);
    return null;
  }
}

// --------------------------------------------------
// FORMAT HELPERS
// --------------------------------------------------

function formatLabel(value) {
  return String(value)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function isUrl(value) {
  if (typeof value !== "string") return false;

  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

function formatNumber(value, maximumFractionDigits = 4) {
  if (value === null || value === undefined || value === "") {
    return "Unavailable";
  }

  if (typeof value !== "number" || !Number.isFinite(value)) {
    return String(value);
  }

  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits,
  }).format(value);
}

// --------------------------------------------------
// GENERIC REPORT DATA RENDERER
// --------------------------------------------------

function ReportValue({ value, depth = 0 }) {
  if (value === null || value === undefined || value === "") {
    return <span className="report-unavailable">Unavailable</span>;
  }

  if (typeof value === "boolean") {
    return (
      <span className={value ? "report-positive" : "report-warning"}>
        {value ? "Yes" : "No"}
      </span>
    );
  }

  if (typeof value === "string" || typeof value === "number") {
    if (isUrl(value)) {
      return (
        <a href={value} target="_blank" rel="noopener noreferrer">
          Open source
        </a>
      );
    }

    return <span>{String(value)}</span>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <span className="report-unavailable">No records available</span>;
    }

    return (
      <div className="report-array">
        {value.slice(0, 30).map((item, index) => (
          <div className="report-array-item" key={index}>
            <ReportValue value={item} depth={depth + 1} />
          </div>
        ))}

        {value.length > 30 && (
          <p className="report-muted">Showing 30 of {value.length} records.</p>
        )}
      </div>
    );
  }

  if (typeof value === "object") {
    return (
      <div className={depth === 0 ? "report-object" : "report-nested-object"}>
        {Object.entries(value).map(([key, item]) => (
          <div className="report-data-row" key={key}>
            <div className="report-data-label">{formatLabel(key)}</div>
            <div className="report-data-value">
              <ReportValue value={item} depth={depth + 1} />
            </div>
          </div>
        ))}
      </div>
    );
  }

  return <span>{String(value)}</span>;
}

// --------------------------------------------------
// EXECUTIVE SUMMARY
// --------------------------------------------------

function ExecutiveSummary({ data }) {
  if (!data || typeof data !== "object") {
    return <p className="report-muted">Summary unavailable.</p>;
  }

  const fundamentalCategories = [
    "Revenue",
    "Profitability",
    "Financial Stability",
    "Cash Flow",
    "Valuation",
  ];

  function parseFundamentalAssessment(value) {
    if (typeof value !== "string" || !value.trim()) {
      return [];
    }

    const pattern =
      /(?:^|;\s*)(Revenue|Profitability|Financial Stability|Cash Flow|Valuation):\s*/gi;

    const matches = [...value.matchAll(pattern)];

    if (!matches.length) {
      return [{ category: "Fundamental Assessment", details: value }];
    }

    return matches.map((match, index) => {
      const start = match.index + match[0].length;
      const end =
        index + 1 < matches.length ? matches[index + 1].index : value.length;

      return {
        category: match[1],
        details: value.slice(start, end).trim().replace(/;$/, ""),
      };
    });
  }

  const metrics = [
    {
      label: "Company Name",
      value: data.company_name,
    },
    {
      label: "Ticker",
      value: data.ticker,
    },
    {
      label: "Technical Signal",
      value: data.technical_signal,
    },
    {
      label: "Forecast Direction",
      value: data.forecast_direction,
    },
    {
      label: "Predicted Return",
      value:
        data.predicted_return_percentage !== null &&
        data.predicted_return_percentage !== undefined
          ? `${data.predicted_return_percentage}%`
          : "Unavailable",
    },
    {
      label: "ML Predicted Risk",
      value: data.ml_predicted_risk,
    },
  ];

  const fundamentalItems = parseFundamentalAssessment(
    data.fundamental_assessment,
  );

  return (
    <div className="executive-summary">
      {/* KEY RESEARCH METRICS */}

      <div className="executive-summary-grid">
        {metrics.map((metric) => (
          <div className="executive-summary-metric" key={metric.label}>
            <span className="executive-summary-label">{metric.label}</span>

            <strong className="executive-summary-value">
              {metric.value !== null &&
              metric.value !== undefined &&
              metric.value !== ""
                ? String(metric.value)
                : "Unavailable"}
            </strong>
          </div>
        ))}
      </div>

      {/* FUNDAMENTAL ASSESSMENT */}

      <div className="executive-summary-fundamental">
        <h3>Fundamental Assessment</h3>

        {fundamentalItems.length > 0 ? (
          <div className="executive-summary-fundamental-grid">
            {fundamentalItems.map((item, index) => (
              <div
                className="executive-summary-fundamental-card"
                key={`${item.category}-${index}`}
              >
                <h4>{item.category}</h4>
                <p>{item.details || "Unavailable"}</p>
              </div>
            ))}
          </div>
        ) : (
          <p className="report-muted">Assessment unavailable.</p>
        )}
      </div>

      {/* RISK STATUS */}

      <div className="executive-summary-status">
        <span>Risk Analysis Status</span>
        <strong>{data.risk_analysis_status || "Unavailable"}</strong>
      </div>
    </div>
  );
}

// --------------------------------------------------
// REUSABLE FINANCIAL DATA TABLE
// --------------------------------------------------

function FinancialTable({ title, rows, columns, currency = "" }) {
  const formatMoney = (value) =>
    value === null || value === undefined
      ? "Unavailable"
      : `${currency} ${formatNumber(value, 2)}`;

  const formatPercent = (value) =>
    value === null || value === undefined
      ? "Unavailable"
      : `${formatNumber(value, 2)}%`;

  return (
    <div className="fundamental-table-block">
      <h3>{title}</h3>

      {!Array.isArray(rows) || rows.length === 0 ? (
        <p className="report-muted">No records available.</p>
      ) : (
        <div className="fundamental-table-scroll">
          <table className="fundamental-table">
            <thead>
              <tr>
                {columns.map((column) => (
                  <th key={column.key}>{column.label}</th>
                ))}
              </tr>
            </thead>

            <tbody>
              {rows.map((row, index) => (
                <tr key={`${row.year ?? "record"}-${index}`}>
                  {columns.map((column) => {
                    const value = row[column.key];

                    let displayValue = formatNumber(value);

                    if (column.type === "money") {
                      displayValue = formatMoney(value);
                    } else if (column.type === "percent") {
                      displayValue = formatPercent(value);
                    }

                    return <td key={column.key}>{displayValue}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// --------------------------------------------------
// FUNDAMENTAL ANALYSIS
// --------------------------------------------------

function FundamentalAnalysis({ data }) {
  if (!data || typeof data !== "object") {
    return <ReportValue value={data} />;
  }

  const company = data.company || {};
  const currency = company.currency || "";

  const dataQuality = data.data_quality || {};

  const overviewItems = [
    ["Company", company.company_name],
    ["Ticker", company.ticker],
    ["Sector", company.sector],
    ["Industry", company.industry],
    ["Currency", currency],
    [
      "Market Capitalization",
      company.market_cap == null
        ? "Unavailable"
        : `${currency} ${formatNumber(company.market_cap, 2)}`,
    ],
  ];

  return (
    <div className="fundamental-analysis">
      <div className="fundamental-subsection">
        <h3>Company Overview</h3>

        <div className="fundamental-overview-grid">
          {overviewItems.map(([label, value]) => (
            <div className="fundamental-overview-item" key={label}>
              <span>{label}</span>
              <strong>{value ?? "Unavailable"}</strong>
            </div>
          ))}
        </div>
      </div>

      <FinancialTable
        title="Revenue Analysis"
        rows={data.revenue_analysis}
        currency={currency}
        columns={[
          { key: "year", label: "Year" },
          { key: "revenue", label: "Revenue", type: "money" },
          {
            key: "revenue_growth",
            label: "Revenue Growth",
            type: "percent",
          },
        ]}
      />

      <FinancialTable
        title="Profitability Analysis"
        rows={data.profitability_analysis}
        currency={currency}
        columns={[
          { key: "year", label: "Year" },
          { key: "gross_profit", label: "Gross Profit", type: "money" },
          { key: "net_income", label: "Net Income", type: "money" },
          { key: "ebitda", label: "EBITDA", type: "money" },
          {
            key: "gross_profit_margin",
            label: "Gross Margin",
            type: "percent",
          },
          {
            key: "net_profit_margin",
            label: "Net Margin",
            type: "percent",
          },
          {
            key: "ebitda_margin",
            label: "EBITDA Margin",
            type: "percent",
          },
        ]}
      />

      <FinancialTable
        title="Financial Stability"
        rows={data.financial_stability}
        currency={currency}
        columns={[
          { key: "year", label: "Year" },
          { key: "total_debt", label: "Total Debt", type: "money" },
          { key: "total_assets", label: "Total Assets", type: "money" },
          {
            key: "stockholders_equity",
            label: "Shareholders' Equity",
            type: "money",
          },
          { key: "debt_to_equity_ratio", label: "Debt / Equity" },
          { key: "current_ratio", label: "Current Ratio" },
        ]}
      />

      <FinancialTable
        title="Cash Flow Analysis"
        rows={data.cash_flow_analysis}
        currency={currency}
        columns={[
          { key: "year", label: "Year" },
          {
            key: "operating_cash_flow",
            label: "Operating Cash Flow",
            type: "money",
          },
          {
            key: "investing_cash_flow",
            label: "Investing Cash Flow",
            type: "money",
          },
          {
            key: "financing_cash_flow",
            label: "Financing Cash Flow",
            type: "money",
          },
          {
            key: "free_cash_flow",
            label: "Free Cash Flow",
            type: "money",
          },
        ]}
      />

      <div className="fundamental-subsection">
        <h3>Valuation Analysis</h3>

        <div className="fundamental-overview-grid">
          {[
            ["P/E Ratio", data.valuation_analysis?.pe_ratio],
            ["P/B Ratio", data.valuation_analysis?.pb_ratio],
            [
              "Return on Equity",
              data.valuation_analysis?.roe_percentage == null
                ? "Unavailable"
                : `${formatNumber(data.valuation_analysis.roe_percentage, 2)}%`,
            ],
          ].map(([label, value]) => (
            <div className="fundamental-overview-item" key={label}>
              <span>{label}</span>
              <strong>{value ?? "Unavailable"}</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="fundamental-subsection">
        <h3>Historical Performance</h3>

        {Object.entries(data.historical_performance || {}).map(
          ([key, value]) => (
            <div className="fundamental-interpretation-row" key={key}>
              <strong>{formatLabel(key)}</strong>
              <span>
                {value && typeof value === "object"
                  ? JSON.stringify(value)
                  : (value ?? "Unavailable")}
              </span>
            </div>
          ),
        )}
      </div>

      <div className="fundamental-subsection">
        <h3>Fundamental Assessment</h3>

        {Object.entries(data.interpretation || {}).map(([key, value]) => (
          <div className="fundamental-interpretation-group" key={key}>
            <h4>{formatLabel(key)}</h4>

            {Array.isArray(value) ? (
              <ul>
                {value.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            ) : (
              <p>{value ?? "Unavailable"}</p>
            )}
          </div>
        ))}
      </div>

      <div className="fundamental-subsection">
        <h3>Data Quality</h3>

        {Object.entries(dataQuality).map(([key, value]) => (
          <div className="fundamental-quality-card" key={key}>
            <h4>{formatLabel(key)}</h4>

            <div className="fundamental-quality-summary">
              <span>Status: {value.status ?? "Unavailable"}</span>
              <span>
                Missing Values: {formatNumber(value.total_missing_values)}
              </span>
              <span>Total Values: {formatNumber(value.total_values)}</span>
            </div>

            <h5>Missing Values by Year</h5>

            <div className="fundamental-year-grid">
              {Object.entries(value.missing_values_by_year || {}).map(
                ([year, count]) => (
                  <div key={year}>
                    <span>{year}</span>
                    <strong>{count}</strong>
                  </div>
                ),
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="fundamental-source-metadata">
        <p>
          <strong>Data Source:</strong> {data.data_source || "Unavailable"}
        </p>
        <p>
          <strong>Retrieval Timestamp (UTC):</strong>{" "}
          {data.retrieval_timestamp_utc || "Unavailable"}
        </p>
      </div>
    </div>
  );
}

// --------------------------------------------------
// TECHNICAL ANALYSIS
// --------------------------------------------------

function TechnicalAnalysis({ data }) {
  if (!data || typeof data !== "object") {
    return <ReportValue value={data} />;
  }

  // Read the existing technical analysis groups.
  const market = data.market_overview || {};
  const trend = data.trend_indicators || {};
  const momentum = data.momentum_indicators || {};
  const conditions = data.technical_conditions || [];
  const signal = data.technical_signal || {};
  const risk = data.risk_and_trading_activity || {};

  const history =
    data.historical_chart_data || data.chart_data || data.historical_data || [];

  const MetricGrid = ({ title, items }) => (
    <div className="technical-subsection">
      <h3>{title}</h3>

      <div className="technical-metric-grid">
        {items.map(([label, value]) => (
          <div className="technical-metric-card" key={label}>
            <span>{label}</span>
            <strong>{value ?? "Unavailable"}</strong>
          </div>
        ))}
      </div>
    </div>
  );

  const historyColumns = [
    ["date", "Date"],
    ["close", "Close"],
    ["sma_20", "SMA 20"],
    ["sma_50", "SMA 50"],
    ["ema_20", "EMA 20"],
    ["ema_50", "EMA 50"],
    ["rsi_14", "RSI 14"],
    ["macd", "MACD"],
    ["macd_signal", "MACD Signal"],
    ["macd_histogram", "MACD Histogram"],
  ];

  const conditionList = Array.isArray(conditions) ? conditions : [];

  return (
    <div className="technical-analysis">
      <MetricGrid
        title="Market Overview"
        items={[
          ["Ticker", market.ticker],
          ["Company Name", market.company_name],
          ["Currency", market.currency],
          ["Current Price", formatNumber(market.current_price)],
          ["Period Return", formatNumber(market.period_return)],
          ["Average Price", formatNumber(market.average_price)],
          ["Highest Price", formatNumber(market.highest_price)],
          ["Lowest Price", formatNumber(market.lowest_price)],
        ]}
      />

      <MetricGrid
        title="Trend Indicators"
        items={[
          ["SMA 20", formatNumber(trend.sma_20)],
          ["SMA 50", formatNumber(trend.sma_50)],
          ["EMA 20", formatNumber(trend.ema_20)],
          ["EMA 50", formatNumber(trend.ema_50)],
          ["Trend", trend.trend],
        ]}
      />

      <MetricGrid
        title="Momentum Indicators"
        items={[
          ["RSI 14", formatNumber(momentum.rsi_14)],
          ["MACD", formatNumber(momentum.macd)],
          ["MACD Signal", formatNumber(momentum.macd_signal)],
          ["MACD Histogram", formatNumber(momentum.macd_histogram)],
        ]}
      />

      <div className="technical-subsection">
        <h3>Technical Conditions</h3>

        {conditionList.length === 0 ? (
          <p className="report-muted">Technical conditions are unavailable.</p>
        ) : (
          <div className="technical-conditions-list">
            {conditionList.map((condition, index) => (
              <div className="technical-condition-card" key={index}>
                <div className="technical-condition-heading">
                  <strong>
                    {condition.condition ?? "Condition unavailable"}
                  </strong>

                  <span className="technical-condition-status">
                    {condition.status ?? "Unavailable"}
                  </span>
                </div>

                <p>{condition.description ?? "Description unavailable."}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="technical-subsection">
        <h3>Technical Signal</h3>

        <div className="technical-signal-card">
          {[
            ["Signal", signal.signal],
            ["Interpretation", signal.interpretation],
            ["Bullish Conditions", formatNumber(signal.bullish_conditions)],
            ["Bearish Conditions", formatNumber(signal.bearish_conditions)],
          ].map(([label, value]) => (
            <div key={label}>
              <span>{label}</span>
              <strong>{value ?? "Unavailable"}</strong>
            </div>
          ))}
        </div>
      </div>

      <MetricGrid
        title="Risk and Trading Activity"
        items={[
          ["Volatility", formatNumber(risk.volatility)],
          ["Risk Level", risk.risk_level],
          ["Average Volume", formatNumber(risk.average_volume)],
        ]}
      />

      <div className="technical-subsection">
        <h3>Historical Chart Data</h3>

        {!Array.isArray(history) || history.length === 0 ? (
          <p className="report-muted">
            Historical chart records are unavailable.
          </p>
        ) : (
          <>
            <div className="technical-table-scroll">
              <table className="technical-table">
                <thead>
                  <tr>
                    {historyColumns.map(([key, label]) => (
                      <th key={key}>{label}</th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {history.slice(0, 100).map((record, index) => (
                    <tr key={`${record.date ?? "record"}-${index}`}>
                      {historyColumns.map(([key]) => (
                        <td key={key}>
                          {record[key] === null || record[key] === undefined
                            ? "Unavailable"
                            : key === "date"
                              ? record[key]
                              : formatNumber(record[key])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {history.length > 100 && (
              <p className="report-muted">
                Showing 100 of {history.length} historical records.
              </p>
            )}
          </>
        )}

        <p className="technical-history-note">
          Missing historical indicator values are displayed as unavailable.
          Original chart records are preserved.
        </p>
      </div>

      <div className="technical-source-metadata">
        <p>
          <strong>Data Source:</strong> {data.data_source || "Unavailable"}
        </p>

        <p>
          <strong>Retrieval Timestamp (UTC):</strong>{" "}
          {data.retrieval_timestamp_utc || "Unavailable"}
        </p>
      </div>
    </div>
  );
}

function PeerComparison({ data }) {
  const metrics = [
    { key: "revenue_growth", label: "Revenue Growth", suffix: "%" },
    { key: "gross_profit_margin", label: "Gross Profit Margin", suffix: "%" },
    { key: "net_profit_margin", label: "Net Profit Margin", suffix: "%" },
    { key: "ebitda_margin", label: "EBITDA Margin", suffix: "%" },
    { key: "debt_to_equity_ratio", label: "Debt-to-Equity", suffix: "x" },
    { key: "current_ratio", label: "Current Ratio", suffix: "x" },
    { key: "pe_ratio", label: "P/E Ratio", suffix: "x" },
    { key: "pb_ratio", label: "P/B Ratio", suffix: "x" },
    { key: "roe_percentage", label: "Return on Equity", suffix: "%" },
  ];

  const available = data?.peer_comparison_available === true;
  const company = data?.company || {};
  const companyMetrics = company?.metrics || {};
  const peers = Array.isArray(data?.peers) ? data.peers : [];
  const discovery = data?.peer_discovery_details || {};
  const directPeers = peers.filter((peer) => peer.peer_tier === "direct");

  const extendedPeers = peers.filter((peer) => peer.peer_tier === "extended");

  const internationalPeers = peers.filter(
    (peer) => peer.peer_tier === "international",
  );

  const formatMetric = (value, suffix = "") => {
    if (value === null || value === undefined || value === "") {
      return "N/A";
    }

    const number = Number(value);

    if (!Number.isFinite(number)) return "N/A";

    return `${number.toFixed(2)}${suffix}`;
  };

  if (!available) {
    return (
      <div className="peer-comparison">
        <div className="peer-comparison-unavailable">
          <h3>Peer Comparison Unavailable</h3>
          <p>
            {data?.message ||
              "Reliable peer comparison data is not available for this report."}
          </p>
          {company?.ticker && <span>Company: {company.ticker}</span>}
        </div>
      </div>
    );
  }

  const strongestPeer = [...peers].sort(
    (a, b) =>
      (Number(b.financial_similarity) || 0) -
      (Number(a.financial_similarity) || 0),
  )[0];

  return (
    <div className="peer-comparison">
      <div className="peer-comparison-overview">
        <div className="peer-comparison-card">
          <span>Company</span>
          <strong>{company.company_name || company.ticker || "N/A"}</strong>
          <small>{company.ticker || "N/A"}</small>
        </div>

        <div className="peer-comparison-card">
          <span>Industry</span>
          <strong>{data.category || discovery.industry || "N/A"}</strong>
          <small>{discovery.sector || "Sector unavailable"}</small>
        </div>

        <div className="peer-comparison-card">
          <span>Peers Compared</span>
          <strong>{peers.length}</strong>
          <small>
            {directPeers.length} Direct · {extendedPeers.length} Extended ·{" "}
            {internationalPeers.length} International
          </small>
        </div>

        <div className="peer-comparison-card">
          <span>Discovery Method</span>
          <strong>Dynamic</strong>
          <small>{discovery.exchange || "Exchange unavailable"}</small>
        </div>
      </div>

      <div className="peer-comparison-panel">
        <h3>Peer Discovery Details</h3>

        <div className="peer-comparison-details">
          <div>
            <span>Sector</span>
            <strong>{discovery.sector || "N/A"}</strong>
          </div>
          <div>
            <span>Industry</span>
            <strong>{discovery.industry || data.category || "N/A"}</strong>
          </div>
          <div>
            <span>Exchange</span>
            <strong>{discovery.exchange || "N/A"}</strong>
          </div>
          <div>
            <span>Currency</span>
            <strong>{discovery.currency || "N/A"}</strong>
          </div>
          <div>
            <span>Candidates Discovered</span>
            <strong>{discovery.candidates_discovered ?? "N/A"}</strong>
          </div>
          <div>
            <span>New Profiles Checked</span>
            <strong>{discovery.new_profiles_checked ?? "N/A"}</strong>
          </div>
          <div>
            <span>International Peers</span>
            <strong>{internationalPeers.length}</strong>
          </div>

          <div>
            <span>International Profiles Checked</span>
            <strong>{discovery.international_profiles_checked ?? 0}</strong>
          </div>

          <div>
            <span>International Searches</span>
            <strong>{discovery.international_searches_performed ?? 0}</strong>
          </div>
        </div>
      </div>

      <div className="peer-comparison-panel">
        <h3>Financial Comparison</h3>

        <div className="peer-comparison-table-scroll">
          <table className="peer-comparison-table">
            <thead>
              <tr>
                <th>Financial Metric</th>
                <th>{company.ticker || "Company"}</th>
                {peers.map((peer) => (
                  <th key={peer.ticker}>{peer.ticker}</th>
                ))}
              </tr>
            </thead>

            <tbody>
              {metrics.map((metric) => (
                <tr key={metric.key}>
                  <td>{metric.label}</td>
                  <td className="peer-comparison-company-value">
                    {formatMetric(companyMetrics[metric.key], metric.suffix)}
                  </td>
                  {peers.map((peer) => (
                    <td key={peer.ticker}>
                      {formatMetric(peer.metrics?.[metric.key], metric.suffix)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="peer-comparison-panel">
        <h3>Peer Similarity Analysis</h3>

        <div className="peer-similarity-list">
          {peers.map((peer) => {
            const score = Number(peer.financial_similarity) || 0;

            return (
              <div className="peer-similarity-item" key={peer.ticker}>
                <div className="peer-similarity-heading">
                  <div>
                    <strong>{peer.company_name || peer.ticker}</strong>
                    <span>{peer.ticker}</span>

                    <div className="peer-similarity-meta">
                      <span>
                        {peer.peer_tier === "international"
                          ? "International Peer"
                          : peer.peer_tier === "extended"
                            ? "Extended Peer"
                            : "Direct Peer"}
                      </span>

                      {peer.exchange && <span>Exchange: {peer.exchange}</span>}

                      {peer.currency && <span>Currency: {peer.currency}</span>}
                    </div>
                  </div>

                  <strong>{score.toFixed(2)}%</strong>
                </div>

                <div className="peer-similarity-track">
                  <div
                    className="peer-similarity-fill"
                    style={{
                      width: `${Math.max(0, Math.min(100, score))}%`,
                    }}
                  />
                </div>

                <div className="peer-similarity-meta">
                  <span>
                    Market-cap similarity:{" "}
                    {formatMetric(peer.market_cap_similarity, "%")}
                  </span>
                  <span>
                    Comparable metrics: {peer.comparable_metrics ?? "N/A"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {strongestPeer && (
        <div className="peer-comparison-highlight">
          <span>Closest Financial Match</span>
          <strong>{strongestPeer.company_name || strongestPeer.ticker}</strong>
          <small>
            Financial similarity:{" "}
            {formatMetric(strongestPeer.financial_similarity, "%")}
          </small>
        </div>
      )}
    </div>
  );
}

// --------------------------------------------------
// NEWS AND SENTIMENT
// --------------------------------------------------

function NewsSentiment({ data }) {
  if (!data || typeof data !== "object") {
    return <p className="report-muted">News analysis unavailable.</p>;
  }

  const sentiment = data.sentiment_distribution || {};
  const allSentiment = data.all_articles_sentiment_distribution || {};
  const relevance = data.company_relevance_distribution || {};
  const events = data.corporate_event_distribution || {};
  const classification = data.article_classification || {};
  const feeds = data.feed_status || {};

  const formatLabel = (value) =>
    String(value)
      .replace(/_/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase());

  const Metric = ({ label, value }) => (
    <div className="news-metric-card">
      <span>{label}</span>
      <strong>{value ?? "Unavailable"}</strong>
    </div>
  );

  const Distribution = ({ title, values }) => {
    const entries = Object.entries(values || {});
    const total = entries.reduce(
      (sum, [, value]) => sum + (Number(value) || 0),
      0,
    );

    return (
      <div className="news-distribution">
        <h4>{title}</h4>

        {entries.length === 0 ? (
          <p className="report-muted">No distribution data available.</p>
        ) : (
          <>
            <div className="news-distribution-bar">
              {entries.map(([label, value]) => (
                <div
                  key={label}
                  className={`news-bar-segment news-${label.toLowerCase()}`}
                  style={{
                    width: `${total ? (Number(value) / total) * 100 : 0}%`,
                  }}
                  title={`${formatLabel(label)}: ${value}`}
                />
              ))}
            </div>

            <div className="news-distribution-legend">
              {entries.map(([label, value]) => (
                <div key={label} className="news-legend-item">
                  <span>{formatLabel(label)}</span>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    );
  };

  const articles = Array.isArray(data.articles) ? data.articles : [];
  const warnings = [
    ...(Array.isArray(data.analysis_warnings) ? data.analysis_warnings : []),
    ...(Array.isArray(data.analysis_limitations)
      ? data.analysis_limitations
      : []),
  ];

  return (
    <div className="news-sentiment">
      {/* COMPANY AND COLLECTION OVERVIEW */}

      <section className="news-subsection">
        <h3>Collection Overview</h3>

        <div className="news-metric-grid">
          <Metric label="Company" value={data.company_name} />
          <Metric label="Ticker" value={data.ticker} />
          <Metric label="Market" value={data.market} />
          <Metric
            label="Articles Received"
            value={data.total_articles_received}
          />
          <Metric
            label="Articles Analyzed"
            value={data.total_articles_analyzed}
          />
          <Metric label="Failed Articles" value={data.failed_articles} />
          <Metric
            label="Relevant Articles"
            value={data.relevant_articles_count}
          />
          <Metric
            label="Uncertain Articles"
            value={data.uncertain_articles_count}
          />
          <Metric
            label="Not Relevant"
            value={data.not_relevant_articles_count}
          />
        </div>
      </section>

      {/* SENTIMENT DISTRIBUTION */}

      <section className="news-subsection">
        <h3>Sentiment Analysis</h3>

        <Distribution title="Confirmed Relevant Articles" values={sentiment} />

        <Distribution title="All Analyzed Articles" values={allSentiment} />

        <p className="news-scope-note">
          Sentiment scope:{" "}
          {formatLabel(data.sentiment_distribution_scope || "Unavailable")}
        </p>
      </section>

      {/* COMPANY RELEVANCE */}

      <section className="news-subsection">
        <h3>Company Relevance Distribution</h3>
        <Distribution title="Article Relevance" values={relevance} />
      </section>

      {/* CORPORATE EVENTS */}

      <section className="news-subsection">
        <h3>Corporate Event Distribution</h3>
        <Distribution title="Confirmed Relevant Articles" values={events} />
        <p className="news-scope-note">
          Scope:{" "}
          {formatLabel(
            data.corporate_event_distribution_scope || "Unavailable",
          )}
        </p>
      </section>

      {/* ARTICLE CLASSIFICATION */}

      <section className="news-subsection">
        <h3>Article Classification</h3>

        <div className="news-metric-grid">
          <Metric
            label="Total Classified"
            value={classification.total_articles}
          />
          <Metric
            label="Direct Company News"
            value={classification.direct_company_news_count}
          />
          <Metric
            label="Sector Context"
            value={classification.sector_context_count}
          />
          <Metric
            label="Excluded Articles"
            value={classification.excluded_articles_count}
          />
        </div>
      </section>

      {/* ARTICLE RECORDS */}

      <section className="news-subsection">
        <h3>Articles</h3>

        {articles.length === 0 ? (
          <div className="news-empty-state">
            <strong>Article records unavailable</strong>
            <p>
              {data.total_articles_received || 0} articles were received, but no
              individual article records were included in this report.
            </p>
          </div>
        ) : (
          <div className="news-article-list">
            {articles.map((article, index) => (
              <article className="news-article-card" key={article.url || index}>
                <h4>{article.title || "Title unavailable"}</h4>

                <p>
                  {article.summary ||
                    article.description ||
                    "Summary unavailable"}
                </p>

                <div className="news-article-metadata">
                  <span>Source: {article.source || "Unavailable"}</span>
                  <span>Sentiment: {article.sentiment || "Unavailable"}</span>
                  <span>Relevance: {article.relevance || "Unavailable"}</span>
                  <span>
                    Published: {article.published_at || "Unavailable"}
                  </span>
                </div>

                {isUrl(article.url) && (
                  <a
                    href={article.url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Read original article
                  </a>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* COLLECTION STATUS */}

      <section className="news-subsection">
        <h3>Feed Status</h3>

        <div className="news-feed-grid">
          {Object.entries(feeds).map(([feedName, feed]) => (
            <div className="news-feed-card" key={feedName}>
              <h4>{formatLabel(feedName)}</h4>
              <p>Status: {feed.status || "Unavailable"}</p>
              <p>Records Received: {feed.records_received ?? "Unavailable"}</p>
              <p>
                Records Extracted: {feed.records_extracted ?? "Unavailable"}
              </p>
              {feed.error && <p>Error: {feed.error}</p>}
            </div>
          ))}
        </div>

        <p className="news-collection-message">
          {data.news_collection_message || "Collection message unavailable."}
        </p>

        <p className="news-timestamp">
          Collection Timestamp (UTC):{" "}
          {data.collection_timestamp_utc || "Unavailable"}
        </p>
      </section>

      {/* METHOD AND LIMITATIONS */}

      <section className="news-subsection">
        <h3>Analysis Method</h3>
        <p className="news-method">{data.analysis_method || "Unavailable"}</p>

        {warnings.length > 0 && (
          <div className="news-warning-list">
            <h4>Analysis Warnings and Limitations</h4>
            {warnings.map((warning, index) => (
              <p key={index}>{warning}</p>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

// --------------------------------------------------
// PREDICTION ANALYSIS
// --------------------------------------------------

function PredictionAnalysis({ data }) {
  if (!data || typeof data !== "object") {
    return <p className="report-muted">Prediction analysis unavailable.</p>;
  }

  const historical = Array.isArray(data.historical_chart_data)
    ? data.historical_chart_data
    : [];

  const volatility = Array.isArray(data.historical_volatility_data)
    ? data.historical_volatility_data
    : [];

  const predictions = Array.isArray(data.future_predictions)
    ? data.future_predictions
    : [];

  const backtesting = data.backtesting || {};

  const formatPrice = (value) =>
    Number.isFinite(Number(value))
      ? `${data.currency || ""} ${Number(value).toFixed(2)}`
      : "Unavailable";

  const formatPercent = (value) =>
    Number.isFinite(Number(value))
      ? `${Number(value).toFixed(2)}%`
      : "Unavailable";

  const metrics = [
    { label: "Current Price", value: formatPrice(data.current_price) },
    { label: "Predicted Price", value: formatPrice(data.predicted_price) },
    {
      label: "Predicted Return",
      value: formatPercent(data.predicted_return_percentage),
    },
    {
      label: "Forecast Direction",
      value: data.forecast_direction || "Unavailable",
    },
    {
      label: "Estimated Lower Price",
      value: formatPrice(data.estimated_lower_price),
    },
    {
      label: "Estimated Upper Price",
      value: formatPrice(data.estimated_upper_price),
    },
    {
      label: "Selected Model",
      value: data.selected_model || "Unavailable",
    },
    {
      label: "Forecast Horizon",
      value: data.forecast_horizon_trading_days
        ? `${data.forecast_horizon_trading_days} trading days`
        : "Unavailable",
    },
  ];

  // Keep the historical chart readable while retaining recent data.
  const recentHistory = historical.slice(-120);

  const priceChartData = [
    ...recentHistory.map((item) => ({
      date: item.date,
      actualPrice: Number(item.actual_price),
      forecastPrice: null,
    })),
    ...predictions.map((item) => ({
      date: item.date,
      actualPrice: null,
      forecastPrice: Number(item.predicted_price),
    })),
  ].filter(
    (item) =>
      (item.actualPrice !== null && Number.isFinite(item.actualPrice)) ||
      (item.forecastPrice !== null && Number.isFinite(item.forecastPrice)),
  );

  const volatilityChartData = volatility.slice(-180).map((item) => ({
    date: item.date,
    volatility20: Number.isFinite(Number(item.volatility_20))
      ? Number(item.volatility_20)
      : null,
    volatility60: Number.isFinite(Number(item.volatility_60))
      ? Number(item.volatility_60)
      : null,
  }));

  const prediction21 = predictions.find((item) => item.session === 21);
  const prediction100 = predictions[predictions.length - 1];

  const backtestMetrics = [
    { label: "Model MAE", value: backtesting.mae },
    { label: "Baseline MAE", value: backtesting.baseline_mae },
    { label: "Model RMSE", value: backtesting.rmse },
    { label: "Baseline RMSE", value: backtesting.baseline_rmse },
    {
      label: "Model Directional Accuracy",
      value: formatPercent(backtesting.directional_accuracy_percentage),
    },
    {
      label: "Baseline Directional Accuracy",
      value: formatPercent(
        backtesting.baseline_directional_accuracy_percentage,
      ),
    },
    { label: "Training Samples", value: backtesting.training_samples },
    { label: "Testing Samples", value: backtesting.test_samples },
  ];

  return (
    <div className="prediction-analysis">
      {/* FORECAST OVERVIEW */}

      <section className="prediction-subsection">
        <div className="prediction-heading">
          <div>
            <span className="prediction-eyebrow">
              MACHINE LEARNING FORECAST
            </span>
            <h3>
              {data.company_name || "Company"} ({data.ticker || "N/A"})
            </h3>
          </div>

          <span
            className={`prediction-direction ${String(
              data.forecast_direction,
            ).toLowerCase()}`}
          >
            {data.forecast_direction || "Unavailable"}
          </span>
        </div>

        <div className="prediction-metric-grid">
          {metrics.map((metric) => (
            <div className="prediction-metric-card" key={metric.label}>
              <span>{metric.label}</span>
              <strong>{metric.value}</strong>
            </div>
          ))}
        </div>
      </section>

      {/* RELIABILITY WARNING */}

      <section className="prediction-warning">
        <h3>Forecast Reliability</h3>
        <p>
          {data.reliability_status ||
            "Forecast reliability information unavailable."}
        </p>
        <p>Model selection: {data.selected_model || "Unavailable"}</p>
        <p>Baseline: {backtesting.baseline_name || "Unavailable"}</p>
      </section>

      {/* HISTORICAL PRICE AND FORECAST */}

      <section className="prediction-subsection">
        <h3>Historical Price and Forecast Path</h3>

        <p className="prediction-description">
          Recent historical prices are shown separately from the model's
          100-session forecast horizon curve.
        </p>

        {priceChartData.length > 0 ? (
          <div className="prediction-chart">
            <ResponsiveContainer width="100%" height={360}>
              <LineChart data={priceChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#303030" />
                <XAxis
                  dataKey="date"
                  tick={{ fill: "#999", fontSize: 10 }}
                  minTickGap={35}
                />
                <YAxis
                  tick={{ fill: "#999", fontSize: 11 }}
                  domain={["auto", "auto"]}
                />
                <Tooltip
                  contentStyle={{
                    background: "#171717",
                    border: "1px solid #b99a42",
                    borderRadius: "8px",
                    color: "#fff",
                  }}
                  formatter={(value, name) => [
                    formatPrice(value),
                    name === "actualPrice" ? "Historical Actual" : "Forecast",
                  ]}
                />
                <Legend />
                <ReferenceLine
                  y={Number(data.current_price)}
                  stroke="#b99a42"
                  strokeDasharray="5 5"
                  label={{
                    value: "Current Price",
                    fill: "#d4af37",
                    fontSize: 11,
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="actualPrice"
                  name="Historical Actual"
                  stroke="#d4af37"
                  strokeWidth={2}
                  dot={false}
                  connectNulls={false}
                />
                <Line
                  type="monotone"
                  dataKey="forecastPrice"
                  name="Forecast Horizon Curve"
                  stroke="#55a8d5"
                  strokeWidth={2}
                  strokeDasharray="6 4"
                  dot={false}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="report-muted">Price chart data unavailable.</p>
        )}

        <div className="prediction-horizon-grid">
          <div>
            <span>21-Session Forecast</span>
            <strong>
              {prediction21
                ? formatPrice(prediction21.predicted_price)
                : "Unavailable"}
            </strong>
          </div>

          <div>
            <span>100-Session Forecast</span>
            <strong>
              {prediction100
                ? formatPrice(prediction100.predicted_price)
                : "Unavailable"}
            </strong>
          </div>
        </div>

        <p className="prediction-description">
          {data.forecast_path_method ||
            "Forecast path methodology unavailable."}
        </p>
      </section>

      {/* HISTORICAL VOLATILITY */}

      <section className="prediction-subsection">
        <h3>Historical Volatility</h3>

        <p className="prediction-description">
          Historical 20-session and 60-session volatility measurements.
        </p>

        {volatilityChartData.length > 0 ? (
          <div className="prediction-chart">
            <ResponsiveContainer width="100%" height={320}>
              <LineChart data={volatilityChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#303030" />
                <XAxis
                  dataKey="date"
                  tick={{ fill: "#999", fontSize: 10 }}
                  minTickGap={35}
                />
                <YAxis tick={{ fill: "#999", fontSize: 11 }} unit="%" />
                <Tooltip
                  contentStyle={{
                    background: "#171717",
                    border: "1px solid #b99a42",
                    borderRadius: "8px",
                    color: "#fff",
                  }}
                  formatter={(value) =>
                    value === null
                      ? "Unavailable"
                      : `${Number(value).toFixed(2)}%`
                  }
                />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="volatility20"
                  name="20-Session Volatility"
                  stroke="#d4af37"
                  strokeWidth={2}
                  dot={false}
                  connectNulls={false}
                />
                <Line
                  type="monotone"
                  dataKey="volatility60"
                  name="60-Session Volatility"
                  stroke="#55a8d5"
                  strokeWidth={2}
                  dot={false}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="report-muted">Volatility data unavailable.</p>
        )}
      </section>

      {/* MODEL BACKTESTING */}

      <section className="prediction-subsection">
        <h3>Model Backtesting and Baseline Comparison</h3>

        <div className="prediction-metric-grid">
          {backtestMetrics.map((metric) => (
            <div className="prediction-metric-card" key={metric.label}>
              <span>{metric.label}</span>
              <strong>
                {typeof metric.value === "number"
                  ? metric.value.toFixed(4)
                  : (metric.value ?? "Unavailable")}
              </strong>
            </div>
          ))}
        </div>

        <p className="prediction-description">
          The model is evaluated against the historical baseline using
          chronological holdout results. Lower MAE and RMSE indicate smaller
          prediction errors.
        </p>
      </section>

      {/* DISCLAIMER */}

      <section className="prediction-disclaimer">
        <h3>Forecast Disclaimer</h3>
        <p>{data.disclaimer || "Forecast disclaimer unavailable."}</p>
      </section>
    </div>
  );
}

// --------------------------------------------------
// RISK ASSESSMENT
// --------------------------------------------------

function RiskAssessment({ data }) {
  if (!data || typeof data !== "object") {
    return <p className="report-muted">Risk assessment unavailable.</p>;
  }

  const analyses = data.analyses || {};

  const volatility = analyses.historical_volatility || {};
  const windows = volatility.volatility_windows || {};
  const drawdown = analyses.maximum_drawdown || {};
  const financial = analyses.financial_risks || {};
  const sector = analyses.sector_risks || {};
  const conflicts = analyses.agent_conflicts || {};
  const quality = analyses.data_quality || {};
  const scenarios = analyses.alternative_scenarios || {};
  const mlRisk = analyses.ml_risk_prediction || {};

  const formatNumber = (value, digits = 2) =>
    value !== null &&
    value !== undefined &&
    value !== "" &&
    Number.isFinite(Number(value))
      ? Number(value).toFixed(digits)
      : "Unavailable";

  const formatPercent = (value) =>
    value !== null && value !== undefined
      ? `${formatNumber(value)}%`
      : "Unavailable";

  const formatPrice = (value) =>
    value !== null && value !== undefined
      ? `$${formatNumber(value)}`
      : "Unavailable";

  const severityClass = (severity) =>
    String(severity || "unknown").toLowerCase();

  const classScores = mlRisk.class_scores || {};

  const scenarioList = Array.isArray(scenarios.scenarios)
    ? scenarios.scenarios
    : [];

  const financialRisks = Array.isArray(financial.financial_risks)
    ? financial.financial_risks
    : [];

  const sectorRisks = Array.isArray(sector.sector_risks)
    ? sector.sector_risks
    : [];

  const conflictList = Array.isArray(conflicts.conflicts)
    ? conflicts.conflicts
    : [];

  const qualityIssues = Array.isArray(quality.issues) ? quality.issues : [];

  const getScoreWidth = (value) => {
    const number = Number(value);
    return Number.isFinite(number)
      ? `${Math.max(0, Math.min(100, number * 100))}%`
      : "0%";
  };

  const metrics = [
    {
      label: "Annualized Volatility",
      value: formatPercent(volatility.annualized_volatility),
    },
    {
      label: "Beta",
      value: formatNumber(volatility.beta),
    },
    {
      label: "Maximum Drawdown",
      value: formatPercent(drawdown.maximum_drawdown),
    },
    {
      label: "ML Predicted Risk",
      value: mlRisk.predicted_risk || "Unavailable",
    },
    {
      label: "Financial Risk Count",
      value: financial.risk_count ?? "Unavailable",
    },
    {
      label: "Sector Risk Count",
      value: sector.risk_count ?? "Unavailable",
    },
  ];

  return (
    <div className="risk-assessment">
      {/* RISK OVERVIEW */}

      <section className="risk-subsection">
        <div className="risk-main-heading">
          <div>
            <span className="risk-eyebrow">COMPREHENSIVE RISK ANALYSIS</span>
            <h3>Risk Assessment Overview</h3>
            <p>Sector: {data.sector || sector.sector || "Unavailable"}</p>
          </div>

          <span
            className={`risk-status ${String(
              data.analysis_status || "unknown",
            ).toLowerCase()}`}
          >
            {data.analysis_status || "Unavailable"}
          </span>
        </div>

        <div className="risk-metric-grid">
          {metrics.map((metric) => (
            <div className="risk-metric-card" key={metric.label}>
              <span>{metric.label}</span>
              <strong>{metric.value}</strong>
            </div>
          ))}
        </div>
      </section>

      {/* HISTORICAL VOLATILITY */}

      <section className="risk-subsection">
        <h3>Historical Volatility and Beta</h3>

        <div className="risk-metric-grid">
          <div className="risk-metric-card">
            <span>Daily Volatility</span>
            <strong>{formatPercent(volatility.daily_volatility)}</strong>
          </div>

          <div className="risk-metric-card">
            <span>Annualized Volatility</span>
            <strong>{formatPercent(volatility.annualized_volatility)}</strong>
          </div>

          <div className="risk-metric-card">
            <span>20-Day Volatility</span>
            <strong>
              {formatPercent(windows["20_day"]?.annualized_volatility)}
            </strong>
          </div>

          <div className="risk-metric-card">
            <span>60-Day Volatility</span>
            <strong>
              {formatPercent(windows["60_day"]?.annualized_volatility)}
            </strong>
          </div>

          <div className="risk-metric-card">
            <span>1-Year Volatility</span>
            <strong>
              {formatPercent(windows["1_year"]?.annualized_volatility)}
            </strong>
          </div>

          <div className="risk-metric-card">
            <span>Beta</span>
            <strong>{formatNumber(volatility.beta)}</strong>
          </div>
        </div>

        <div className="risk-information">
          <strong>
            Risk Classification:{" "}
            {volatility.risk_classification?.risk_level || "Unavailable"}
          </strong>

          <p>
            {volatility.interpretation ||
              "Volatility interpretation unavailable."}
          </p>

          <p>
            Benchmark: {volatility.benchmark?.benchmark_ticker || "Unavailable"}
            {" · "}
            Matched trading days:{" "}
            {volatility.benchmark?.matched_trading_days ?? "Unavailable"}
          </p>

          {windows["1_year"]?.status === "insufficient_data" && (
            <p className="risk-warning-text">
              One-year volatility is unavailable.{" "}
              {windows["1_year"].observations} observations are available, while{" "}
              {windows["1_year"].required_observations} are required.
            </p>
          )}

          <p className="risk-muted-text">
            Classification basis:{" "}
            {volatility.risk_classification?.classification_basis ||
              "Unavailable"}
          </p>
        </div>
      </section>

      {/* MAXIMUM DRAWDOWN */}

      <section className="risk-subsection">
        <h3>Maximum Drawdown</h3>

        <div className="risk-drawdown-highlight">
          <span>Maximum Historical Drawdown</span>
          <strong>{formatPercent(drawdown.maximum_drawdown)}</strong>
        </div>

        <div className="risk-metric-grid">
          <div className="risk-metric-card">
            <span>Peak Price</span>
            <strong>{formatPrice(drawdown.peak_price)}</strong>
          </div>

          <div className="risk-metric-card">
            <span>Trough Price</span>
            <strong>{formatPrice(drawdown.trough_price)}</strong>
          </div>

          <div className="risk-metric-card">
            <span>Closing Price Observations</span>
            <strong>
              {drawdown.number_of_closing_prices ?? "Unavailable"}
            </strong>
          </div>
        </div>

        <p className="risk-description">
          {drawdown.interpretation ||
            "Maximum drawdown interpretation unavailable."}
        </p>
      </section>

      {/* FINANCIAL RISKS */}

      <section className="risk-subsection">
        <h3>Financial Risks</h3>

        <div className="risk-summary-row">
          <span>Total Risks: {financial.risk_count ?? 0}</span>
          <span>High: {financial.high_risk_count ?? 0}</span>
          <span>Medium: {financial.medium_risk_count ?? 0}</span>
          <span>Low: {financial.low_risk_count ?? 0}</span>
        </div>

        {financialRisks.length > 0 ? (
          <div className="risk-card-list">
            {financialRisks.map((item, index) => (
              <div
                className="risk-detail-card"
                key={`${item.category}-${index}`}
              >
                <div className="risk-card-heading">
                  <strong>{item.category || "Financial Risk"}</strong>
                  <span
                    className={`risk-severity ${severityClass(item.severity)}`}
                  >
                    {item.severity || "Unknown"}
                  </span>
                </div>

                <p>{item.message || "No description available."}</p>

                <div className="risk-value-comparison">
                  <div>
                    <span>Previous Value</span>
                    <strong>{formatNumber(item.previous_value, 4)}</strong>
                  </div>

                  <div>
                    <span>Latest Value</span>
                    <strong>{formatNumber(item.latest_value, 4)}</strong>
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="risk-muted-text">
            No financial risk records available.
          </p>
        )}

        <p className="risk-description">
          {financial.interpretation ||
            "Financial risk interpretation unavailable."}
        </p>

        <p className="risk-muted-text">
          Data Completeness: {financial.data_completeness || "Unavailable"}
        </p>
      </section>

      {/* SECTOR RISKS */}

      <section className="risk-subsection">
        <h3>Sector Risk Exposure</h3>

        <div className="risk-summary-row">
          <span>Total: {sector.risk_count ?? 0}</span>
          <span>High: {sector.high_risk_count ?? 0}</span>
          <span>Medium: {sector.medium_risk_count ?? 0}</span>
        </div>

        <div className="risk-card-list">
          {sectorRisks.map((item, index) => (
            <div className="risk-detail-card" key={`${item.risk}-${index}`}>
              <div className="risk-card-heading">
                <strong>{item.risk || "Sector Risk"}</strong>
                <span
                  className={`risk-severity ${severityClass(item.severity)}`}
                >
                  {item.severity || "Unknown"}
                </span>
              </div>

              <p>{item.description || "No description available."}</p>
            </div>
          ))}
        </div>

        <p className="risk-description">
          {sector.interpretation || "Sector risk interpretation unavailable."}
        </p>

        <p className="risk-muted-text">
          Source: {sector.source_type || "Unavailable"}
        </p>
      </section>

      {/* AGENT CONFLICTS */}

      <section className="risk-subsection">
        <h3>Agent Conflicts</h3>

        <div className="risk-drawdown-highlight">
          <span>Detected Conflicts</span>
          <strong>{conflicts.conflict_count ?? 0}</strong>
        </div>

        {conflictList.map((item, index) => (
          <div
            className="risk-detail-card"
            key={`${item.conflict_type}-${index}`}
          >
            <div className="risk-card-heading">
              <strong>
                {(item.conflict_type || "Conflict").replaceAll("_", " ")}
              </strong>
              <span className={`risk-severity ${severityClass(item.severity)}`}>
                {item.severity || "Unknown"}
              </span>
            </div>

            <div className="risk-conflict-comparison">
              <div>
                <span>Technical Finding</span>
                <p>{item.technical_finding || "Unavailable"}</p>
              </div>

              <div>
                <span>Prediction Finding</span>
                <p>{item.prediction_finding || "Unavailable"}</p>
              </div>
            </div>

            <p>{item.explanation || "No explanation available."}</p>
          </div>
        ))}

        <div className="risk-information">
          <strong>Technical vs Fundamental Alignment</strong>
          <p>
            Technical:{" "}
            {conflicts.technical_fundamental_analysis?.technical_direction ||
              "Unavailable"}
          </p>
          <p>
            Fundamental:{" "}
            {conflicts.technical_fundamental_analysis?.fundamental_direction ||
              "Unavailable"}
          </p>
          {(conflicts.technical_fundamental_analysis?.observations || []).map(
            (item, index) => (
              <p key={index}>{item}</p>
            ),
          )}
        </div>

        {(conflicts.observations || []).map((item, index) => (
          <p className="risk-description" key={index}>
            {item}
          </p>
        ))}
      </section>

      {/* DATA QUALITY */}

      <section className="risk-subsection">
        <h3>Data Quality Assessment</h3>

        <div className="risk-quality-heading">
          <span
            className={`risk-severity ${severityClass(quality.data_quality_status)}`}
          >
            {quality.data_quality_status || "Unavailable"}
          </span>
          <strong>{quality.total_issues ?? 0} Total Issues</strong>
        </div>

        <div className="risk-summary-row">
          <span>High: {quality.high_severity_issues ?? 0}</span>
          <span>Medium: {quality.medium_severity_issues ?? 0}</span>
          <span>Low: {quality.low_severity_issues ?? 0}</span>
        </div>

        {qualityIssues.map((item, index) => (
          <div className="risk-detail-card" key={`${item.category}-${index}`}>
            <div className="risk-card-heading">
              <strong>
                {(item.category || "Data Issue").replaceAll("_", " ")}
              </strong>
              <span className={`risk-severity ${severityClass(item.severity)}`}>
                {item.severity || "Unknown"}
              </span>
            </div>
            <p>{item.message || "No description available."}</p>
          </div>
        ))}

        <div className="risk-information">
          <p>Missing Sections: {(quality.missing_sections || []).length}</p>
          <p>Outdated Sections: {(quality.outdated_sections || []).length}</p>

          {(quality.observations || []).map((item, index) => (
            <p key={index}>{item}</p>
          ))}
        </div>
      </section>

      {/* ALTERNATIVE SCENARIOS */}

      <section className="risk-subsection">
        <h3>Alternative Market Scenarios</h3>

        <div className="risk-scenario-overview">
          <span>Overall Direction</span>
          <strong>{scenarios.overall_direction || "Unavailable"}</strong>
        </div>

        <div className="risk-scenario-grid">
          {scenarioList.map((item, index) => (
            <div
              className={`risk-scenario-card ${severityClass(item.scenario)}`}
              key={`${item.scenario}-${index}`}
            >
              <h4>{item.scenario || "Scenario"}</h4>

              <p>{item.description || "No description available."}</p>

              <strong>Supporting Evidence</strong>
              {(item.supporting_evidence || []).length > 0 ? (
                <ul>
                  {item.supporting_evidence.map((evidence, i) => (
                    <li key={i}>{evidence}</li>
                  ))}
                </ul>
              ) : (
                <p className="risk-muted-text">
                  No supporting evidence recorded.
                </p>
              )}

              <strong>Potential Outcome</strong>
              <p>{item.potential_outcome || "Unavailable"}</p>

              <strong>Key Risks</strong>
              {(item.key_risks || []).length > 0 ? (
                <ul>
                  {item.key_risks.map((risk, i) => (
                    <li key={i}>{risk}</li>
                  ))}
                </ul>
              ) : (
                <p className="risk-muted-text">No key risks recorded.</p>
              )}
            </div>
          ))}
        </div>

        <p className="risk-description">
          {scenarios.disclaimer || "Scenario disclaimer unavailable."}
        </p>
      </section>

      {/* ML RISK PREDICTION */}

      <section className="risk-subsection">
        <h3>Machine Learning Risk Prediction</h3>

        <div className="risk-ml-heading">
          <div>
            <span>Predicted Risk Classification</span>
            <strong
              className={`risk-ml-level ${severityClass(mlRisk.predicted_risk)}`}
            >
              {mlRisk.predicted_risk || "Unavailable"}
            </strong>
          </div>

          <div>
            <span>Prediction Horizon</span>
            <strong>
              {mlRisk.prediction_horizon_trading_sessions
                ? `${mlRisk.prediction_horizon_trading_sessions} sessions`
                : "Unavailable"}
            </strong>
          </div>
        </div>

        <p className="risk-muted-text">
          {mlRisk.model_name || "Unavailable"} ·{" "}
          {mlRisk.algorithm || "Unavailable"}
        </p>

        <div className="risk-score-list">
          {Object.entries(classScores).map(([label, value]) => (
            <div className="risk-score-item" key={label}>
              <div className="risk-card-heading">
                <strong>{label} Risk</strong>
                <span>{formatPercent(Number(value) * 100)}</span>
              </div>

              <div className="risk-score-track">
                <div
                  className={`risk-score-fill ${severityClass(label)}`}
                  style={{ width: getScoreWidth(value) }}
                />
              </div>
            </div>
          ))}
        </div>

        <p className="risk-description">
          {mlRisk.score_interpretation || "Score interpretation unavailable."}
        </p>

        <div className="risk-information">
          <strong>Risk Label Thresholds</strong>

          {Object.entries(mlRisk.risk_label_thresholds || {}).map(
            ([label, value]) => (
              <p key={label}>
                {label}: {value}
              </p>
            ),
          )}

          <p>Feature Date: {mlRisk.feature_date || "Unavailable"}</p>
        </div>

        <details className="risk-details">
          <summary>Model Input Features</summary>

          <div className="risk-feature-grid">
            {Object.entries(mlRisk.input_features || {}).map(
              ([label, value]) => (
                <div key={label}>
                  <span>{label.replaceAll("_", " ")}</span>
                  <strong>{formatNumber(value, 4)}</strong>
                </div>
              ),
            )}
          </div>
        </details>

        <details className="risk-details">
          <summary>Features Used by the Model</summary>

          <ul>
            {(mlRisk.features_used || []).map((item) => (
              <li key={item}>{item.replaceAll("_", " ")}</li>
            ))}
          </ul>
        </details>

        {(mlRisk.limitations || []).length > 0 && (
          <div className="risk-warning">
            <strong>Model Limitations</strong>
            <ul>
              {mlRisk.limitations.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </div>
  );
}

// --------------------------------------------------
// CONFLICTING FINDINGS
// --------------------------------------------------

function ConflictingFindings({ data }) {
  if (!data || typeof data !== "object") {
    return <p className="report-muted">Conflicting findings unavailable.</p>;
  }

  const conflicts = Array.isArray(data.conflicts) ? data.conflicts : [];

  const technicalFundamental = data.technical_fundamental_analysis || {};

  const technicalPrediction = data.technical_prediction_analysis || {};

  const fundamentalFindings = technicalFundamental.fundamental_findings || {};

  const positiveFindings = Array.isArray(fundamentalFindings.positive_findings)
    ? fundamentalFindings.positive_findings
    : [];

  const negativeFindings = Array.isArray(fundamentalFindings.negative_findings)
    ? fundamentalFindings.negative_findings
    : [];

  const observations = Array.isArray(data.observations)
    ? data.observations
    : [];

  const missingData = Array.isArray(data.missing_data) ? data.missing_data : [];

  const nestedConflicts = Array.isArray(technicalPrediction.conflicts)
    ? technicalPrediction.conflicts
    : [];

  const allConflicts = [...conflicts, ...nestedConflicts];

  const uniqueConflicts = allConflicts.filter(
    (conflict, index, array) =>
      index ===
      array.findIndex(
        (item) =>
          item.conflict_type === conflict.conflict_type &&
          item.technical_finding === conflict.technical_finding &&
          item.prediction_finding === conflict.prediction_finding,
      ),
  );

  const formatDirection = (value) => {
    if (!value) return "Unavailable";

    return String(value)
      .replaceAll("_", " ")
      .replace(/\b\w/g, (char) => char.toUpperCase());
  };

  const severityClass = (severity) => {
    const value = String(severity || "unknown").toLowerCase();

    if (value === "high") return "high";
    if (value === "medium" || value === "moderate") {
      return "medium";
    }
    if (value === "low") return "low";

    return "unknown";
  };

  const renderList = (items, emptyMessage) => {
    if (!items.length) {
      return <p className="report-muted">{emptyMessage}</p>;
    }

    return (
      <ul className="conflict-finding-list">
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    );
  };

  return (
    <div className="conflicting-findings">
      {/* OVERALL SUMMARY */}
      <section className="conflict-section">
        <div className="conflict-section-heading">
          <div>
            <span className="conflict-eyebrow">CROSS-AGENT ANALYSIS</span>
            <h3>Overall Conflict Summary</h3>
          </div>

          <span
            className={`conflict-status ${
              data.conflict_detected ? "detected" : "clear"
            }`}
          >
            {data.conflict_detected
              ? "Conflict Detected"
              : "No Conflict Detected"}
          </span>
        </div>

        <div className="conflict-metric-grid">
          <div className="conflict-metric-card">
            <span>Conflict Count</span>
            <strong>{data.conflict_count ?? 0}</strong>
          </div>

          <div className="conflict-metric-card">
            <span>Analysis Status</span>
            <strong className="conflict-status-value">
              {formatDirection(data.analysis_status)}
            </strong>
          </div>

          <div className="conflict-metric-card">
            <span>Service Status</span>
            <strong className="conflict-status-value">
              {formatDirection(data.service_status)}
            </strong>
          </div>
        </div>

        <div className="conflict-card-list">
          {uniqueConflicts.length ? (
            uniqueConflicts.map((conflict, index) => (
              <article
                className="conflict-detail-card"
                key={`${conflict.conflict_type || "conflict"}-${index}`}
              >
                <div className="conflict-card-heading">
                  <h4>{formatDirection(conflict.conflict_type)}</h4>

                  <span
                    className={`conflict-severity ${severityClass(
                      conflict.severity,
                    )}`}
                  >
                    {formatDirection(conflict.severity)}
                  </span>
                </div>

                <div className="conflict-comparison">
                  <div className="conflict-finding technical">
                    <span>Technical Finding</span>
                    <p>{conflict.technical_finding || "Unavailable"}</p>
                  </div>

                  <div className="conflict-finding prediction">
                    <span>Prediction Finding</span>
                    <p>{conflict.prediction_finding || "Unavailable"}</p>
                  </div>
                </div>

                {conflict.explanation && (
                  <p className="conflict-explanation">{conflict.explanation}</p>
                )}
              </article>
            ))
          ) : (
            <p className="report-muted">
              No conflicting findings were identified.
            </p>
          )}
        </div>
      </section>

      {/* TECHNICAL VS FUNDAMENTAL */}
      <section className="conflict-section">
        <div className="conflict-section-heading">
          <div>
            <span className="conflict-eyebrow">CROSS-AGENT CONSISTENCY</span>
            <h3>Technical vs Fundamental Analysis</h3>
          </div>
        </div>

        <div className="conflict-direction-grid">
          <div className="conflict-direction-card">
            <span>Technical Direction</span>
            <strong>
              {formatDirection(technicalFundamental.technical_direction)}
            </strong>
          </div>

          <div className="conflict-direction-card">
            <span>Fundamental Direction</span>
            <strong>
              {formatDirection(technicalFundamental.fundamental_direction)}
            </strong>
          </div>
        </div>

        <div className="conflict-alignment">
          <span
            className={`conflict-status ${
              technicalFundamental.conflict_detected ? "detected" : "clear"
            }`}
          >
            {technicalFundamental.conflict_detected
              ? "Conflict Detected"
              : "Broadly Aligned"}
          </span>

          <span className="conflict-count">
            {technicalFundamental.conflict_count ?? 0} conflicts
          </span>
        </div>

        <div className="conflict-findings-grid">
          <div className="conflict-findings-panel positive">
            <h4>
              Positive Findings
              <span>{positiveFindings.length}</span>
            </h4>

            {renderList(positiveFindings, "No positive findings available.")}
          </div>

          <div className="conflict-findings-panel negative">
            <h4>
              Negative Findings
              <span>{negativeFindings.length}</span>
            </h4>

            {renderList(negativeFindings, "No negative findings available.")}
          </div>
        </div>

        {technicalFundamental.observations?.length > 0 && (
          <div className="conflict-observation">
            <h4>Analysis Observations</h4>
            {renderList(
              technicalFundamental.observations,
              "No observations available.",
            )}
          </div>
        )}

        {fundamentalFindings.missing_data?.length > 0 && (
          <div className="conflict-observation">
            <h4>Fundamental Missing Data</h4>
            {renderList(fundamentalFindings.missing_data, "No missing data.")}
          </div>
        )}
      </section>

      {/* TECHNICAL VS PREDICTION */}
      <section className="conflict-section">
        <div className="conflict-section-heading">
          <div>
            <span className="conflict-eyebrow">MODEL AGREEMENT</span>
            <h3>Technical vs Prediction Analysis</h3>
          </div>
        </div>

        <div className="conflict-direction-grid">
          <div className="conflict-direction-card">
            <span>Technical Direction</span>
            <strong>
              {formatDirection(technicalPrediction.technical_direction)}
            </strong>
          </div>

          <div className="conflict-direction-card">
            <span>Prediction Direction</span>
            <strong>
              {formatDirection(technicalPrediction.prediction_direction)}
            </strong>
          </div>
        </div>

        <div className="conflict-model-summary">
          <div>
            <span>Prediction Model Beats Baseline</span>
            <strong>
              {technicalPrediction.prediction_model_beats_baseline
                ? "Yes"
                : "No"}
            </strong>
          </div>

          <div>
            <span>Conflict Count</span>
            <strong>{technicalPrediction.conflict_count ?? 0}</strong>
          </div>

          <div>
            <span>Analysis Status</span>
            <strong>
              {formatDirection(technicalPrediction.analysis_status)}
            </strong>
          </div>
        </div>

        {technicalPrediction.observations?.length > 0 && (
          <div className="conflict-observation">
            <h4>Prediction Reliability Observations</h4>
            {renderList(
              technicalPrediction.observations,
              "No observations available.",
            )}
          </div>
        )}

        {nestedConflicts.length > 0 && (
          <p className="conflict-muted-note">
            Detailed conflict records are displayed in the Overall Conflict
            Summary above.
          </p>
        )}
      </section>

      {/* GENERAL OBSERVATIONS */}
      <section className="conflict-section">
        <h3>Overall Observations</h3>

        {renderList(observations, "No overall observations available.")}

        {missingData.length > 0 && (
          <>
            <h4 className="conflict-subheading">Missing Data</h4>

            {renderList(missingData, "No missing data.")}
          </>
        )}
      </section>
    </div>
  );
}

// --------------------------------------------------
// MANDATORY SOURCES AND TIMESTAMPS
// --------------------------------------------------

function SourcesAndTimestamps({ data }) {
  const sources = Array.isArray(data?.sources) ? data.sources : [];

  return (
    <section className="report-section-card mandatory-sources">
      <div className="report-section-heading">
        <div>
          <span className="report-eyebrow">MANDATORY SECTION</span>
          <h2>Sources & Timestamps</h2>
          <p>
            Supporting source links, publication timestamps and retrieval
            timestamps for this research report.
          </p>
        </div>

        <span className="mandatory-label">Always included</span>
      </div>

      <div className="source-count">{sources.length} source records</div>

      {sources.length === 0 ? (
        <div className="report-warning-panel">
          Source records are unavailable. The system has not invented
          replacement sources or timestamps.
        </div>
      ) : (
        <div className="source-list">
          {sources.map((source, index) => (
            <article className="source-card" key={index}>
              <div className="source-card-top">
                <span className="source-section-name">
                  {source.section || "Unspecified section"}
                </span>

                <span
                  className={
                    source.source_link_status === "available"
                      ? "source-status available"
                      : "source-status unavailable"
                  }
                >
                  {source.source_link_status === "available"
                    ? "Link available"
                    : "Link unavailable"}
                </span>
              </div>

              <h3>
                {source.headline || source.source || "Source title unavailable"}
              </h3>

              <p className="source-publisher">
                Publisher: {source.source || "Unavailable"}
              </p>

              <div className="source-metadata">
                <div>
                  <span>Publication timestamp</span>
                  <strong>
                    {source.publication_timestamp_utc || "Unavailable"}
                  </strong>
                </div>

                <div>
                  <span>Retrieval timestamp</span>
                  <strong>
                    {source.retrieval_timestamp_utc || "Unavailable"}
                  </strong>
                </div>
              </div>

              {isUrl(source.url) ? (
                <a
                  className="source-link"
                  href={source.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open supporting source ↗
                </a>
              ) : (
                <p className="report-unavailable">Supporting URL unavailable</p>
              )}
            </article>
          ))}
        </div>
      )}

      <p className="source-policy-note">
        This section is mandatory and cannot be deselected. Missing source
        metadata is explicitly identified rather than fabricated.
      </p>
    </section>
  );
}

// --------------------------------------------------
// MAIN PAGE
// --------------------------------------------------

function ResearchReports() {
  const navigate = useNavigate();

  const [tasks, setTasks] = useState([]);
  const [selectedTaskId, setSelectedTaskId] = useState("");

  const [selectedSections, setSelectedSections] = useState(
    REPORT_SECTIONS.map((section) => section.key),
  );

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // LOAD SAVED RESEARCH TASKS

  useEffect(() => {
    let cancelled = false;

    async function loadReports() {
      try {
        setLoading(true);
        setError("");

        const response = await API.get("/research/tasks");

        const allTasks = Array.isArray(response.data) ? response.data : [];

        const completedReports = allTasks.filter((task) => {
          if (task.status !== "Completed") return false;

          const parsed = parseReportContent(task.report_content);

          return (
            parsed &&
            typeof parsed.generated_research_report === "object" &&
            parsed.generated_research_report !== null
          );
        });

        if (cancelled) return;

        setTasks(completedReports);

        if (completedReports.length > 0) {
          setSelectedTaskId(String(completedReports[0].research_id));
        }
      } catch (requestError) {
        console.error("Report loading failed:", requestError);

        if (!cancelled) {
          setError(
            requestError.response?.data?.detail ||
              "Unable to load saved research reports.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadReports();

    return () => {
      cancelled = true;
    };
  }, []);

  // SELECTED TASK

  const selectedTask = useMemo(
    () => tasks.find((task) => String(task.research_id) === selectedTaskId),
    [tasks, selectedTaskId],
  );

  // PARSE CENTRAL REPORT

  const report = useMemo(() => {
    if (!selectedTask) return null;

    const completeReport = parseReportContent(selectedTask.report_content);
    const generatedReport = completeReport?.generated_research_report;
    if (!generatedReport || typeof generatedReport !== "object") return null;

    return {
      ...generatedReport,
      volatility_forecast:
        completeReport.volatility_forecast ??
        generatedReport.volatility_forecast ??
        null,
      technical_analysis_data:
        completeReport.technical_analysis_data ??
        generatedReport.technical_analysis_data ??
        null,
    };
  }, [selectedTask]);

  // SECTION SELECTION

  function toggleSection(sectionKey) {
    setSelectedSections((previous) =>
      previous.includes(sectionKey)
        ? previous.filter((key) => key !== sectionKey)
        : [...previous, sectionKey],
    );
  }

  function selectAllSections() {
    setSelectedSections(REPORT_SECTIONS.map((section) => section.key));
  }

  function clearSections() {
    setSelectedSections([]);
  }

  // MARKDOWN EXPORT
  // Sources and timestamps are always included.

  function exportMarkdown() {
    if (!report) return;

    const lines = [];

    lines.push("# MarketMind AI Research Report");
    lines.push("");
    const metadata = report.report_metadata || {};

    lines.push(`Report Version: ${metadata.report_version || "Unavailable"}`);

    lines.push(
      `Generated At (IST): ${
        metadata.generated_at_utc
          ? new Date(metadata.generated_at_utc).toLocaleString("en-IN", {
              timeZone: "Asia/Kolkata",
              day: "2-digit",
              month: "long",
              year: "numeric",
              hour: "2-digit",
              minute: "2-digit",
              second: "2-digit",
              hour12: true,
            })
          : "Unavailable"
      }`,
    );

    lines.push("");

    lines.push(`Company: ${selectedTask.company_name}`);
    lines.push(`Ticker: ${selectedTask.ticker}`);
    lines.push(`Market: ${selectedTask.market}`);
    lines.push(`Research Period: ${selectedTask.analysis_period}`);
    lines.push("");

    lines.push("# Selected Report Sections");
    lines.push("");

    REPORT_SECTIONS.forEach((section) => {
      if (!selectedSections.includes(section.key)) return;

      lines.push(`## ${section.label}`);
      lines.push("");

      lines.push(
        "```json\n" +
          JSON.stringify(report[section.key] ?? "Unavailable", null, 2) +
          "\n```",
      );

      lines.push("");
    });

    // ALWAYS EXPORT MANDATORY SOURCES

    const sourceData = report.sources_and_references || {};

    lines.push("## Sources and Timestamps (Mandatory)");
    lines.push("");

    lines.push(`Total sources: ${sourceData.source_count ?? 0}`);
    lines.push("");

    const sources = Array.isArray(sourceData.sources) ? sourceData.sources : [];

    sources.forEach((source, index) => {
      lines.push(`### Source ${index + 1}`);
      lines.push(`- Section: ${source.section || "Unavailable"}`);
      lines.push(
        `- Title: ${source.headline || source.source || "Unavailable"}`,
      );
      lines.push(`- Publisher: ${source.source || "Unavailable"}`);
      lines.push(`- URL: ${source.url || "Unavailable"}`);

      lines.push(
        `- Publication timestamp: ${
          source.publication_timestamp_utc || "Unavailable"
        }`,
      );

      lines.push(
        `- Retrieval timestamp: ${
          source.retrieval_timestamp_utc || "Unavailable"
        }`,
      );

      lines.push("");
    });

    lines.push("## Disclaimer");
    lines.push("");
    lines.push(String(report.disclaimer || "Unavailable"));

    const blob = new Blob([lines.join("\n")], {
      type: "text/markdown;charset=utf-8",
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = `MarketMind_Report_${selectedTask.ticker}.md`;
    link.click();

    URL.revokeObjectURL(url);
  }

  // PDF EXPORT
  // Sources and timestamps are always included.

  // PDF EXPORT - PREMIUM BLACK AND GOLD THEME
  // Sources, timestamps and disclaimer are always included.

  function exportPDF() {
    if (!report || !selectedTask) return;

    const doc = new jsPDF({
      orientation: "portrait",
      unit: "mm",
      format: "a4",
    });
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const margin = 18;
    const contentWidth = pageWidth - margin * 2;
    const navy = [20, 29, 43];
    const gold = [139, 96, 25];
    const ink = [12, 16, 22];
    const muted = [30, 35, 42];
    const pale = [246, 247, 249];
    const line = [220, 224, 229];
    let y = 22;
    const sectionPages = [];
    const skippedKeys = new Set([
      "historical_chart_data",
      "chart_data",
      "historical_data",
      "historical_volatility_data",
      "benchmark_matched_dates",
      "matched_dates",
      "raw_data",
      "ohlcv",
      "records_raw",
      // The technical-analysis object may contain a preformatted plain-text
      // report. The structured fields above it are already rendered; printing
      // this string again creates an unformatted duplicate and can overflow.
      "report",
      "raw_report",
      "technical_report",
      "stock_research_report",
    ]);

    const plain = (value) => {
      if (value === null || value === undefined || value === "")
        return "Unavailable";
      if (typeof value === "object")
        return Array.isArray(value)
          ? `${value.length} records`
          : "Details available";
      return String(value);
    };

    const numberText = (value, digits = 2) => {
      const number = Number(value);
      if (
        value === null ||
        value === undefined ||
        value === "" ||
        !Number.isFinite(number)
      )
        return plain(value);
      if (Number.isInteger(number) && number >= 1900 && number <= 2100)
        return String(number);
      return new Intl.NumberFormat("en-IN", {
        maximumFractionDigits: digits,
      }).format(number);
    };

    const setBody = (size = 9, bold = false) => {
      doc.setFont("helvetica", bold ? "bold" : "normal");
      doc.setFontSize(size);
      doc.setTextColor(...ink);
    };

    const drawRunningHeader = () => {
      doc.setFillColor(...navy);
      doc.rect(0, 0, pageWidth, 12, "F");
      doc.setFont("helvetica", "bold");
      doc.setFontSize(8);
      doc.setTextColor(255, 255, 255);
      doc.text("MARKETMIND AI", margin, 8);
      doc.setFont("helvetica", "normal");
      doc.setFontSize(7);
      doc.setTextColor(225, 229, 235);
      doc.text(
        `${selectedTask.ticker || "Equity Research"} | Research Report`,
        pageWidth - margin,
        8,
        { align: "right" },
      );
      doc.setDrawColor(...gold);
      doc.setLineWidth(0.35);
      doc.line(margin, 15, pageWidth - margin, 15);
    };

    const startContentPage = () => {
      doc.addPage();
      drawRunningHeader();
      y = 23;
    };

    const ensureSpace = (height = 7) => {
      if (y + height > pageHeight - 19) startContentPage();
    };

    const writeText = (value, options = {}) => {
      const {
        size = 10.2,
        bold = false,
        color = ink,
        indent = 0,
        leading = 5.6,
        link = null,
      } = options;
      const textValue = String(value ?? "Unavailable");
      doc.setFont("helvetica", bold ? "bold" : "normal");
      doc.setFontSize(size);
      doc.setTextColor(...color);
      const lines = doc.splitTextToSize(textValue, contentWidth - indent);
      lines.forEach((textLine) => {
        ensureSpace(leading + 1);
        if (link && isUrl(link)) {
          doc.setTextColor(...gold);
          doc.textWithLink(textLine, margin + indent, y, { url: link });
          doc.setTextColor(...color);
        } else {
          doc.text(textLine, margin + indent, y);
        }
        y += leading;
      });
      y += 1.2;
    };

    const writeParagraph = (value) => {
      if (value === null || value === undefined || value === "") return;
      writeText(String(value), { size: 10.8, leading: 6.2 });
    };

    const writeLearningNote = (heading, body) => {
      if (!body) return;

      // Set the exact font BEFORE measuring/wrapping. jsPDF measures text using
      // its current font settings, so measuring first can produce lines that
      // do not fit the final box when the active font differs.
      const bodyFontSize = 9.4;
      const textX = margin + 6;
      const innerWidth = contentWidth - 12;
      doc.setFont("helvetica", "normal");
      doc.setFontSize(bodyFontSize);
      const lines = doc.splitTextToSize(String(body), innerWidth);
      const lineHeight = 4.8;
      const boxHeight = Math.max(17, 14 + lines.length * lineHeight);

      ensureSpace(boxHeight + 3);
      doc.setFillColor(245, 247, 250);
      doc.setDrawColor(205, 213, 223);
      doc.setLineWidth(0.35);
      doc.roundedRect(margin, y - 2, contentWidth, boxHeight, 2, 2, "FD");

      doc.setFont("helvetica", "bold");
      doc.setFontSize(9.4);
      doc.setTextColor(...navy);
      doc.text(String(heading), textX, y + 4.2);

      doc.setFont("helvetica", "normal");
      doc.setFontSize(bodyFontSize);
      doc.setTextColor(...ink);
      doc.text(lines, textX, y + 9.5, { lineHeightFactor: 1.2 });
      y += boxHeight + 3;
    };

    const fieldGuides = {
      revenue:
        "Revenue is the money a company earns from providing goods or services before operating costs are deducted. It shows business scale, not how much profit the company keeps.",
      revenue_growth:
        "Revenue growth measures how much sales increased or decreased compared with an earlier period. Formula: (Current-period revenue − Previous-period revenue) ÷ Previous-period revenue × 100.",
      gross_profit:
        "Gross profit is revenue minus the direct cost of delivering the product or service. Gross profit margin = Gross profit ÷ Revenue × 100.",
      gross_profit_margin:
        "Gross profit margin is the share of revenue remaining after direct delivery costs. A higher margin can indicate better pricing or delivery efficiency, but comparisons should be made with similar businesses.",
      net_income:
        "Net income is the profit remaining after operating costs, interest, taxes and other expenses. It is an accounting measure and is not the same as cash generated.",
      net_profit_margin:
        "Net profit margin shows how much of each unit of revenue remains as profit. Formula: Net income ÷ Revenue × 100.",
      ebitda:
        "EBITDA means earnings before interest, taxes, depreciation and amortization. It is often used to compare operating performance, but it is not cash flow and excludes important costs.",
      operating_cash_flow:
        "Operating cash flow is cash generated by the company's normal business activities. Positive operating cash flow means core operations brought in more cash than they used during the period.",
      free_cash_flow:
        "Free cash flow is generally operating cash flow minus capital expenditure. It estimates cash left after maintaining or expanding the business; check the report's exact calculation method before comparing companies.",
      total_debt:
        "Total debt represents borrowings and other debt obligations included by the data provider. Debt should be considered alongside cash, assets, interest costs and repayment dates.",
      debt_to_equity_ratio:
        "Debt-to-equity compares debt with shareholders' equity. Formula: Total debt ÷ Shareholders' equity. A higher ratio indicates greater use of borrowing relative to owners' capital; sector context matters.",
      pe_ratio:
        "The price-to-earnings (P/E) ratio compares a share price with earnings per share. A higher P/E can reflect higher growth expectations, but may also mean a more expensive valuation. Compare with peers and the company's own history.",
      pb_ratio:
        "The price-to-book (P/B) ratio compares market value with the accounting value of net assets. It is more useful for some asset-heavy businesses than for companies whose value mainly comes from intangible capabilities.",
      roe_percentage:
        "Return on equity (ROE) measures net income relative to shareholders' equity. Formula: Net income ÷ Average shareholders' equity × 100. It indicates how effectively equity capital generated accounting profit.",
      rsi: "The Relative Strength Index (RSI) is a momentum indicator, usually measured on a 0–100 scale. Readings above 70 are often called overbought and below 30 oversold, but these are not automatic buy or sell signals.",
      macd: "Moving Average Convergence Divergence (MACD) compares two moving averages to describe momentum and possible trend changes. Crossovers can be useful observations, but signals may be late or produce false alarms.",
      sma_20:
        "The 20-session simple moving average (SMA) is the average closing price over the latest 20 trading sessions. It smooths daily noise and is often used to study short-term trend direction.",
      sma_50:
        "The 50-session simple moving average is the average closing price over the latest 50 trading sessions. It provides a slower trend reference than the 20-session average.",
      beta: "Beta estimates how strongly a share's returns have moved in relation to a benchmark. A beta above 1 indicates greater historical sensitivity than the benchmark; below 1 indicates lower sensitivity. It can change over time.",
      historical_volatility:
        "Historical volatility measures how widely past returns fluctuated over a selected period. It describes the size of past price movements, not whether the next movement will be up or down.",
      max_drawdown:
        "Maximum drawdown describes the largest percentage fall from a previous peak to a later trough during the measured period. It describes the worst peak-to-trough decline in that sample, not the maximum possible future loss.",
      maximum_drawdown:
        "Maximum drawdown is the largest percentage fall from a previous peak to a later trough during the measured period. It describes the worst peak-to-trough decline in that sample, not the maximum possible future loss.",
      mae: "Mean Absolute Error (MAE) is the average absolute difference between model predictions and actual outcomes. Lower is better when models are tested on the same target, unit and dataset.",
      rmse: "Root Mean Squared Error (RMSE) is an error measure that penalizes large misses more heavily than MAE. Lower is generally better when comparing models on the same test set.",
      r2: "R-squared (R²) compares a model with a simple average-based benchmark on the test data. A value closer to 1 indicates better fit; 0 is roughly no improvement over that baseline, and a negative value means worse performance than the baseline.",
      directional_accuracy:
        "Directional accuracy is the percentage of test cases where the model correctly predicted whether the target moved up or down. It does not measure the size of the prediction error.",
    };
    const printedGuides = new Set();
    const writeFieldGuide = (key) => {
      const normalized = String(key)
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_|_$/g, "");
      const guide = fieldGuides[normalized];
      if (guide && !printedGuides.has(normalized)) {
        printedGuides.add(normalized);
        writeLearningNote(`Understanding ${formatLabel(key)}`, guide);
      }
    };

    const writeSectionHeading = (heading, level = 1) => {
      const size = level === 1 ? 16 : level === 2 ? 11.5 : 10;
      ensureSpace(level === 1 ? 17 : 12);
      if (level === 1) {
        y += 2;
        doc.setFont("helvetica", "bold");
        doc.setFontSize(size);
        doc.setTextColor(...navy);
        const headingLines = doc.splitTextToSize(String(heading), contentWidth);
        headingLines.forEach((headingLine) => {
          ensureSpace(8);
          doc.text(headingLine, margin, y);
          y += 7;
        });
        doc.setDrawColor(...gold);
        doc.setLineWidth(0.7);
        doc.line(margin, y - 1, margin + 24, y - 1);
        y += 4;
      } else {
        doc.setFont("helvetica", "bold");
        doc.setFontSize(size);
        doc.setTextColor(...gold);
        doc.text(String(heading), margin, y);
        y += level === 2 ? 6 : 5;
      }
    };

    const drawTable = (title, rows, columns) => {
      if (!Array.isArray(rows) || rows.length === 0) return;
      writeSectionHeading(title, 2);
      const usableColumns = columns.slice(0, 5);
      const widths = usableColumns.map(
        () => contentWidth / usableColumns.length,
      );
      const fontSize = usableColumns.length > 4 ? 8.6 : 9.2;
      const drawHeader = () => {
        const headers = usableColumns.map((column, index) =>
          doc.splitTextToSize(column.label, widths[index] - 4),
        );
        const headerHeight = Math.max(
          7,
          Math.max(...headers.map((v) => v.length)) * 3.4 + 4,
        );
        ensureSpace(headerHeight + 2);
        doc.setFillColor(...navy);
        doc.rect(margin, y, contentWidth, headerHeight, "F");
        let x = margin;
        headers.forEach((headerLines, index) => {
          doc.setFont("helvetica", "bold");
          doc.setFontSize(fontSize);
          doc.setTextColor(255, 255, 255);
          doc.text(headerLines, x + 2, y + 3.8);
          x += widths[index];
        });
        y += headerHeight;
      };
      drawHeader();
      rows.forEach((row, rowIndex) => {
        const cells = usableColumns.map((column, index) => {
          const value = row?.[column.key];
          let rendered = plain(value);
          if (typeof value === "number")
            rendered = numberText(value, column.type === "year" ? 0 : 2);
          if (
            column.type === "percent" &&
            value !== null &&
            value !== undefined
          )
            rendered = `${numberText(value, 2)}%`;
          if (column.type === "money" && value !== null && value !== undefined)
            rendered = `${row.currency || ""} ${numberText(value, 2)}`.trim();
          return doc.splitTextToSize(rendered, widths[index] - 4);
        });
        const rowHeight = Math.max(
          7,
          Math.max(...cells.map((v) => v.length)) * 3.5 + 3,
        );
        if (y + rowHeight > pageHeight - 19) {
          startContentPage();
          drawHeader();
        }
        doc.setFillColor(...(rowIndex % 2 === 0 ? pale : [255, 255, 255]));
        doc.rect(margin, y, contentWidth, rowHeight, "F");
        doc.setDrawColor(...line);
        doc.rect(margin, y, contentWidth, rowHeight);
        let x = margin;
        cells.forEach((cellLines, index) => {
          doc.setFont("helvetica", "normal");
          doc.setFontSize(fontSize);
          doc.setTextColor(...ink);
          doc.text(cellLines, x + 2, y + 3.8);
          x += widths[index];
          if (index < cells.length - 1) doc.line(x, y, x, y + rowHeight);
        });
        y += rowHeight;
      });
      y += 4;
    };

    const renderValue = (key, value, depth = 0) => {
      if (skippedKeys.has(key)) return;
      if (value === null || value === undefined || value === "") {
        writeText(`${formatLabel(key)}: Unavailable`, {
          size: 9.2,
          color: muted,
          indent: depth * 3,
        });
        return;
      }
      if (
        typeof value === "string" ||
        typeof value === "number" ||
        typeof value === "boolean"
      ) {
        const display =
          typeof value === "number"
            ? numberText(value, 4)
            : typeof value === "boolean"
              ? value
                ? "Yes"
                : "No"
              : value;
        const prominentTechnicalMetric =
          depth === 0 &&
          [
            "sma_20",
            "sma_50",
            "ema_20",
            "ema_50",
            "rsi_14",
            "macd",
            "macd_signal",
            "macd_histogram",
            "trend",
            "trend_classification",
            "risk_level",
            "risk_classification",
            "signal",
            "average_volume",
            "average_trading_volume",
            "daily_return_volatility",
            "overall_interpretation",
            "analytical_signal",
          ].includes(String(key).toLowerCase());
        writeText(`${formatLabel(key)}: ${display}`, {
          size: prominentTechnicalMetric ? 10.2 : 9.8,
          bold: prominentTechnicalMetric,
          color: ink,
          indent: depth * 3,
        });
        writeFieldGuide(key);
        return;
      }
      if (Array.isArray(value)) {
        if (value.length === 0) {
          writeText(`${formatLabel(key)}: No records available.`, {
            size: 9.2,
            color: muted,
            indent: depth * 3,
          });
          return;
        }
        const objectRows = value.filter(
          (item) => item && typeof item === "object" && !Array.isArray(item),
        );
        if (objectRows.length && objectRows.length === value.length) {
          const keys = Object.keys(objectRows[0])
            .filter((field) => !skippedKeys.has(field))
            .slice(0, 5);
          if (keys.length) {
            drawTable(
              formatLabel(key),
              objectRows.slice(0, 12),
              keys.map((field) => ({ key: field, label: formatLabel(field) })),
            );
            keys.forEach(writeFieldGuide);
            if (value.length > 12)
              writeText(
                `Showing 12 of ${value.length} records to keep the report readable.`,
                { size: 8.8, color: muted },
              );
          }
          return;
        }
        writeSectionHeading(formatLabel(key), 2);
        value.slice(0, 10).forEach((item) => {
          if (item && typeof item === "object") {
            Object.entries(item)
              .slice(0, 6)
              .forEach(([childKey, childValue]) =>
                renderValue(childKey, childValue, depth + 1),
              );
          } else {
            writeText(`- ${plain(item)}`, { size: 9.2, indent: 2 });
          }
        });
        if (value.length > 10)
          writeText(`Showing 10 of ${value.length} items.`, {
            size: 8.8,
            color: muted,
          });
        return;
      }
      if (typeof value === "object") {
        const entries = Object.entries(value).filter(
          ([childKey]) => !skippedKeys.has(childKey),
        );
        if (!entries.length) return;
        if (depth > 0)
          writeSectionHeading(formatLabel(key), depth === 1 ? 2 : 3);
        entries.forEach(([childKey, childValue]) =>
          renderValue(childKey, childValue, depth + 1),
        );
      }
    };

    const findHistoricalRecords = (value, depth = 0) => {
      if (!value || typeof value !== "object" || depth > 5) return null;
      if (
        Array.isArray(value) &&
        value.length > 1 &&
        value.some(
          (item) => item && item.date && Number.isFinite(Number(item.close)),
        )
      )
        return value;
      if (Array.isArray(value)) return null;
      for (const [key, child] of Object.entries(value)) {
        if (
          ["historical_chart_data", "chart_data", "historical_data"].includes(
            key,
          ) &&
          Array.isArray(child)
        )
          return child;
        const found = findHistoricalRecords(child, depth + 1);
        if (found) return found;
      }
      return null;
    };

    const drawPriceChart = (records) => {
      if (!Array.isArray(records)) return;
      const valid = records.filter(
        (item) => Number.isFinite(Number(item.close)) && Number(item.close) > 0,
      );
      if (valid.length < 2) return;
      const sample =
        valid.length > 90
          ? valid.filter(
              (_, index) =>
                index % Math.ceil(valid.length / 90) === 0 ||
                index === valid.length - 1,
            )
          : valid;
      const series = [
        { key: "close", label: "Closing price", color: gold, width: 0.85 },
        {
          key: "sma_20",
          label: "20-session average",
          color: [69, 108, 151],
          width: 0.55,
        },
        {
          key: "sma_50",
          label: "50-session average",
          color: [104, 117, 130],
          width: 0.55,
        },
      ];
      const values = sample.flatMap((record) =>
        series
          .map((item) => Number(record[item.key]))
          .filter((number) => Number.isFinite(number) && number > 0),
      );
      if (!values.length) return;
      ensureSpace(100);
      writeSectionHeading("Historical share-price trend", 2);
      const top = y + 3;
      const left = margin + 10;
      const width = contentWidth - 15;
      const height = 52;
      const bottom = top + height;
      const min = Math.min(...values);
      const max = Math.max(...values);
      const range = max - min || 1;
      const xAt = (index) => left + (index / (sample.length - 1)) * width;
      const yAt = (value) => bottom - ((value - min) / range) * height;
      doc.setDrawColor(...line);
      doc.setLineWidth(0.15);
      for (let grid = 0; grid <= 4; grid++) {
        const gy = top + (height / 4) * grid;
        doc.line(left, gy, left + width, gy);
      }
      series.forEach((item) => {
        doc.setDrawColor(...item.color);
        doc.setLineWidth(item.width);
        let previous = null;
        sample.forEach((record, index) => {
          const value = Number(record[item.key]);
          if (!Number.isFinite(value) || value <= 0) {
            previous = null;
            return;
          }
          const point = { x: xAt(index), y: yAt(value) };
          if (previous) doc.line(previous.x, previous.y, point.x, point.y);
          previous = point;
        });
      });
      doc.setDrawColor(...line);
      doc.rect(left, top, width, height);
      doc.setFont("helvetica", "normal");
      doc.setFontSize(8);
      doc.setTextColor(...muted);
      doc.text(String(sample[0].date || "Start"), left, bottom + 5);
      doc.text(
        String(sample[sample.length - 1].date || "Latest"),
        left + width,
        bottom + 5,
        { align: "right" },
      );
      let legendX = left;
      series.forEach((item) => {
        doc.setDrawColor(...item.color);
        doc.setLineWidth(1);
        doc.line(legendX, bottom + 12, legendX + 6, bottom + 12);
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8);
        doc.setTextColor(...ink);
        doc.text(item.label, legendX + 8, bottom + 13);
        legendX += 52;
      });
      y = bottom + 20;
      writeParagraph(
        "How to read this chart: the closing-price line shows the share price recorded in the historical data. The 20-session and 50-session averages smooth short-term price movements. They can help describe trend direction, but they do not guarantee future performance.",
      );
    };

    const drawVolatilityChart = (forecast) => {
      const predicted = Number(
        forecast?.predicted_annualized_volatility_percent,
      );
      const historical = Number(forecast?.historical_20d_volatility_percent);
      if (!Number.isFinite(predicted) || !Number.isFinite(historical)) return;
      ensureSpace(86);
      writeSectionHeading(
        "Recent volatility compared with the model estimate",
        2,
      );
      const top = y + 7;
      const base = top + 42;
      const chartLeft = margin + 24;
      const maxValue = Math.max(predicted, historical, 1) * 1.25;
      const scale = 38 / maxValue;
      const barWidth = 42;
      const bars = [
        {
          x: chartLeft + 12,
          value: historical,
          label: "Recent historical",
          color: [91, 119, 151],
        },
        {
          x: chartLeft + 92,
          value: predicted,
          label: "Model estimate",
          color: gold,
        },
      ];
      doc.setDrawColor(...line);
      doc.line(chartLeft, base, chartLeft + 145, base);
      bars.forEach((bar) => {
        const height = bar.value * scale;
        doc.setFillColor(...bar.color);
        doc.rect(bar.x, base - height, barWidth, height, "F");
        doc.setFont("helvetica", "bold");
        doc.setFontSize(9);
        doc.setTextColor(...ink);
        doc.text(
          `${bar.value.toFixed(2)}%`,
          bar.x + barWidth / 2,
          base - height - 3,
          { align: "center" },
        );
        doc.setFont("helvetica", "normal");
        doc.setFontSize(7.5);
        doc.text(bar.label, bar.x + barWidth / 2, base + 5, {
          align: "center",
        });
      });
      y = base + 14;
      writeParagraph(
        `The model estimate is ${Math.abs(predicted - historical).toFixed(2)} percentage points ${predicted >= historical ? "above" : "below"} the recent historical 20-session measure. Volatility describes how widely returns have moved; it is not a forecast of whether the share price will rise or fall.`,
      );
    };

    const explanations = {
      executive_summary:
        "This section is the plain-language overview of the research. It brings together what the business does, what the financial statements suggest, what the price indicators show, what the models estimate and what risks or data gaps deserve attention. A signal is evidence to investigate, not an instruction to buy or sell.",
      company_overview:
        "A company overview explains how the business earns money, what services or products it provides, which customers it serves and which industry forces may affect demand. Understanding the business model first makes the financial ratios much easier to interpret.",
      fundamental_analysis:
        "Fundamental analysis asks whether the underlying business appears financially healthy and how its market valuation compares with its earnings, assets and cash generation. Read revenue and growth for business scale, margins for profitability, cash flow for cash generation, debt and liquidity for financial resilience, and valuation ratios for the price investors are paying.",
      technical_analysis:
        "Technical analysis studies the share's historical price and trading activity. A moving average smooths daily price changes; RSI and MACD summarize momentum; support and resistance describe areas where price has previously struggled or found demand. These are tools for describing market behaviour, not explanations of the company's intrinsic value.",
      news_and_sentiment:
        "News analysis examines reported events and classifies the language used in articles. Always distinguish direct company news from broader sector news. A positive or negative sentiment label is an automated text classification; it does not establish that the event is accurate, material or already reflected in the share price.",
      peer_comparison:
        "Peer comparison asks how the company performs against businesses with similar services, customers and economics. Revenue growth, margins, returns and valuation can differ because of company size, service mix, geography, accounting periods and currency. Treat peer groups as context rather than a perfect like-for-like ranking.",
      prediction_analysis:
        "A prediction model learns patterns from historical observations and applies them to a future period. Its output is only useful when the test data resembles the intended use, the model is compared with simple baselines and its errors are understood. A forecast is an estimate, not a promise or a probability unless it has been explicitly calibrated.",
      risk_assessment:
        "Risk analysis describes how the share and business could be affected by adverse conditions. Volatility measures the size of past price movements; drawdown measures a peak-to-trough fall; beta measures historical sensitivity to a benchmark. These measures describe different risks and should not be collapsed into a single guarantee of safety.",
      experimental_ml_volatility_forecast:
        "This experimental model estimates the possible scale of future price fluctuations over its stated horizon. Volatility is about the size of price movements, not their direction. A forecast of higher volatility does not mean the share must fall, and a lower estimate does not mean the share is safe.",
      conflicting_findings:
        "Different research methods can disagree because they use different inputs, assumptions and time horizons. A technical signal may be positive while a forecast is neutral, for example. The disagreement is useful information: it shows where the evidence is uncertain and where a reader should avoid overconfidence.",
      data_limitations_and_uncertainty:
        "This section explains what the analysis cannot establish. Missing values, short histories, stale data, currency mismatches, model error and differences between reporting periods can all change the interpretation. Unavailable information is not the same as zero.",
      research_conclusion:
        "The conclusion should connect the business fundamentals, market behaviour, model estimates and risks into one balanced reading. It should identify which findings are supported, which remain uncertain and what evidence should be checked next. It is not a personalized investment recommendation.",
    };

    const isWipro = /wipro/i.test(String(selectedTask.company_name || ""));
    const wiproBusinessProfile =
        "Wipro Limited is a global technology services and consulting company. It helps organizations plan, build, modernize and operate technology systems rather than primarily selling a single consumer product. Its published service portfolio includes technology and cloud services, infrastructure and cybersecurity, enterprise applications, data and analytics, artificial intelligence, engineering and research, consulting, and business-process services. In practical terms, a client may hire Wipro to modernize software, move systems to cloud infrastructure, improve cyber defences, build digital products, analyse data or operate business processes. Revenue therefore depends on winning and retaining enterprise clients, staffing and delivering projects effectively, pricing, utilization, and demand for technology transformation. This description is based on Wipro's own corporate and annual-report materials; the saved research dataset should be used separately to assess current financial performance.",
      wiproSegments = [
        [
          "Technology services",
          "Cloud, infrastructure, cybersecurity, enterprise applications, data, analytics and AI services that help clients build and operate digital systems.",
        ],
        [
          "Business process services",
          "Technology-enabled support for business operations and workflows that clients choose to outsource or transform.",
        ],
        [
          "Engineering",
          "Product engineering, research and development, hardware/software design and connected-product capabilities.",
        ],
        [
          "Consulting",
          "Advisory work that helps clients define business and technology changes before or alongside implementation.",
        ],
      ];

    const reportDate = report.report_metadata?.generated_at_utc
      ? new Date(report.report_metadata.generated_at_utc).toLocaleString(
          "en-IN",
          {
            timeZone: "Asia/Kolkata",
            day: "2-digit",
            month: "long",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            hour12: true,
          },
        )
      : "Unavailable";

    // COVER PAGE
    doc.setFillColor(...navy);
    doc.rect(0, 0, pageWidth, pageHeight, "F");
    doc.setFillColor(...gold);
    doc.rect(margin, 35, 2, 76, "F");
    doc.setFont("helvetica", "bold");
    doc.setFontSize(10);
    doc.setTextColor(222, 190, 124);
    doc.text("MARKETMIND AI  /  EQUITY RESEARCH", margin + 8, 42);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(29);
    doc.setTextColor(255, 255, 255);
    const companyLines = doc.splitTextToSize(
      String(selectedTask.company_name || "Company Research"),
      contentWidth - 18,
    );
    doc.text(companyLines, margin + 8, 65);
    let coverY = 65 + companyLines.length * 12 + 8;
    doc.setFont("helvetica", "normal");
    doc.setFontSize(13);
    doc.setTextColor(222, 226, 232);
    doc.text("Research Report", margin + 8, coverY);
    coverY += 18;
    const coverFields = [
      ["TICKER", selectedTask.ticker],
      ["MARKET", selectedTask.market],
      ["RESEARCH PERIOD", selectedTask.analysis_period],
      ["GENERATED", reportDate],
      [
        "REPORT VERSION",
        report.report_metadata?.report_version || "Unavailable",
      ],
    ];
    coverFields.forEach(([label, value]) => {
      doc.setFont("helvetica", "bold");
      doc.setFontSize(7);
      doc.setTextColor(222, 190, 124);
      doc.text(label, margin + 8, coverY);
      doc.setFont("helvetica", "normal");
      doc.setFontSize(11);
      doc.setTextColor(255, 255, 255);
      doc.text(String(value || "Unavailable"), margin + 52, coverY);
      coverY += 10;
    });
    doc.setDrawColor(91, 103, 120);
    doc.line(margin + 8, pageHeight - 39, pageWidth - margin, pageHeight - 39);
    doc.setFont("helvetica", "italic");
    doc.setFontSize(9);
    doc.setTextColor(218, 223, 231);
    doc.text(
      "Prepared using the saved MarketMind AI research analysis.",
      margin + 8,
      pageHeight - 29,
    );
    doc.setFont("helvetica", "normal");
    doc.setFontSize(7);
    doc.setTextColor(172, 181, 193);
    doc.text(
      "For research and educational purposes. Not investment advice.",
      margin + 8,
      pageHeight - 20,
    );

    // TABLE OF CONTENTS PAGE (filled after pagination is known)
    doc.addPage();
    drawRunningHeader();
    y = 25;
    doc.setFont("helvetica", "bold");
    doc.setFontSize(20);
    doc.setTextColor(...navy);
    doc.text("Contents", margin, y);
    y += 12;

    // MAIN REPORT BODY
    startContentPage();
    const selected = REPORT_SECTIONS.filter(
      (section) =>
        selectedSections.includes(section.key) && section.key !== "disclaimer",
    );
    selected.forEach((section) => {
      let sectionData;
      if (section.key === "experimental_ml_volatility_forecast") {
        sectionData = report.volatility_forecast;
      } else if (section.key === "company_overview") {
        sectionData =
          report.company_overview || report.fundamental_analysis?.company;
      } else if (section.key === "technical_analysis") {
        sectionData =
          report.technical_analysis_data || report.technical_analysis;
      } else if (section.key === "risk_assessment") {
        sectionData = report.risk_assessment || report.risk_analysis;
      } else if (section.key === "news_and_sentiment") {
        sectionData =
          report.news_and_sentiment || report.news_sentiment_analysis;
      } else if (section.key === "conflicting_findings") {
        sectionData = report.conflicting_findings || report.conflicts;
      } else if (section.key === "data_limitations_and_uncertainty") {
        sectionData =
          report.data_limitations_and_uncertainty || report.missing_information;
      } else {
        sectionData = report[section.key];
      }

      writeSectionHeading(section.label, 1);
      sectionPages.push({
        label: section.label,
        page: doc.internal.getCurrentPageInfo().pageNumber,
      });
      writeParagraph(
        explanations[section.key] ||
          "The following information is included from the saved research report. Values that were not available in the source data are identified as unavailable.",
      );

      if (section.key === "company_overview" && isWipro) {
        writeSectionHeading("What Wipro does", 2);
        writeParagraph(wiproBusinessProfile);
        writeSectionHeading("How its major service areas work", 2);
        wiproSegments.forEach(([name, description]) => {
          writeText(name, { bold: true, size: 9.8, color: navy });
          writeParagraph(description);
        });
        writeText(
          "Official company context: Wipro Investor FAQs and FY2025–26 Annual Report.",
          {
            size: 9.2,
            color: gold,
            link: "https://www.wipro.com/investors/faqs/",
          },
        );
        writeText("Annual report business overview", {
          size: 9.2,
          color: gold,
          link: "https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2025-2026/20-f-fy25-26.pdf",
        });
      }
      if (section.key === "company_overview" && !isWipro) {
        writeLearningNote(
          "Company profile note",
          "The saved report contains the company name, sector and industry fields shown below. A detailed description of products, services, customers and operating segments is included only when those facts are present in the saved company profile or verified company references; this report does not invent them.",
        );
      }
      if (section.key === "fundamental_analysis") {
        const fundamental = sectionData || {};
        const revenueRows =
          fundamental.revenue_analysis || fundamental.revenue || [];
        const largeReportedRevenue =
          Array.isArray(revenueRows) &&
          revenueRows.some((row) => Number(row?.revenue) > 100000000000);
        if (
          isWipro &&
          String(
            fundamental.currency ||
              fundamental.company?.currency ||
              report.currency ||
              "",
          ).toUpperCase() === "USD" &&
          largeReportedRevenue
        ) {
          writeLearningNote(
            "Data-quality warning: currency and scale require verification",
            "The saved metadata labels the financial currency as USD, while the revenue figures are unusually large for a company of Wipro's scale and may reflect a different reporting currency or unit. This export deliberately does not convert or relabel those amounts. Verify the original statement currency and scale before relying on the figures or comparing them with peers.",
          );
        }
        writeSectionHeading("How to read the financial statements", 2);
        writeParagraph(
          "Start with revenue to understand the scale of sales. Then compare gross profit and operating or net profit to see how much of those sales remains after costs. Finally, examine operating cash flow and free cash flow: a profitable company can still face cash pressure if customers pay slowly or it needs heavy investment. Debt and liquidity ratios add context about the ability to meet obligations.",
        );
        writeLearningNote(
          "Important unit check",
          "Financial statements may be reported in rupees, dollars, thousands or millions. Confirm both currency and scale before comparing amounts. The share listing currency is not necessarily the same as the currency used in the company's consolidated financial statements.",
        );
      }
      if (section.key === "technical_analysis") {
        writeSectionHeading("A beginner's guide to price indicators", 2);
        writeParagraph(
          "A moving average is the average closing price over a chosen number of trading sessions. RSI is a momentum oscillator that is commonly read on a 0–100 scale. MACD compares moving averages to highlight changes in momentum. No single indicator is reliable in every market condition; check whether several independent observations agree and always compare them with the business evidence.",
        );
      }
      if (section.key === "news_and_sentiment") {
        writeLearningNote(
          "Check whether the news is about this company",
          "A story about another company in the same sector may provide industry context, but it is not direct evidence about this company's operations or results. The headline, named company, publication date and event should be checked before assigning company-specific significance.",
        );
        if (
          isWipro &&
          JSON.stringify(sectionData || {})
            .toLowerCase()
            .includes("tcs")
        ) {
          writeLearningNote(
            "Wipro news relevance warning",
            "The saved news material includes a headline naming TCS. Treat that item as broader Indian IT-sector context unless the article itself explicitly discusses Wipro. It should not be presented as direct Wipro company news.",
          );
        }
      }
      if (section.key === "peer_comparison") {
        writeParagraph(
          "A fair comparison uses the same financial period, currency, accounting basis and ratio definition for every company. For example, a higher P/E ratio is not automatically worse: investors may be paying more because they expect faster growth, or the share may simply be expensive. Business mix and geographic exposure can also explain differences.",
        );
      }
      if (section.key === "prediction_analysis") {
        writeSectionHeading("Understanding model validation", 2);
        writeParagraph(
          "MAE is the average size of prediction errors; RMSE penalizes large misses more heavily; R-squared compares the model with a simple average-based benchmark; directional accuracy measures how often the model gets the direction right. Lower MAE and RMSE are generally better, while R-squared closer to 1 is better. These metrics must be read on the same test set and in the same units. A model should also be compared with simple baselines, not judged by its score alone.",
        );
      }
      if (section.key === "risk_assessment") {
        writeSectionHeading("Four risk concepts to keep separate", 2);
        writeParagraph(
          "Volatility describes how widely returns move. Maximum drawdown describes the largest peak-to-trough decline in the measured sample. Beta describes historical sensitivity to a chosen market benchmark. Liquidity risk concerns how easily an asset can be traded without materially affecting its price. These concepts are related but are not interchangeable.",
        );
      }
      if (section.key === "experimental_ml_volatility_forecast") {
        writeLearningNote(
          "What this forecast does not say",
          "It does not predict whether the share price will rise or fall, does not estimate a guaranteed loss and is not a calibrated confidence interval. The deployment status and model limitations shown below should be treated as central information, not footnotes.",
        );
      }
      if (section.key === "technical_analysis") {
        const history =
          findHistoricalRecords(report.technical_analysis_data) ||
          findHistoricalRecords(report.technical_analysis) ||
          findHistoricalRecords(sectionData);
        if (history) drawPriceChart(history);
      }
      if (section.key === "experimental_ml_volatility_forecast")
        drawVolatilityChart(sectionData);

      if (
        section.key === "executive_summary" &&
        sectionData &&
        typeof sectionData === "object"
      ) {
        const metrics = [
          ["Company", sectionData.company_name],
          ["Ticker", sectionData.ticker],
          ["Technical signal", sectionData.technical_signal],
          ["Forecast direction", sectionData.forecast_direction],
          [
            "Predicted return",
            sectionData.predicted_return_percentage == null
              ? null
              : `${numberText(sectionData.predicted_return_percentage, 2)}%`,
          ],
          ["ML risk category", sectionData.ml_predicted_risk],
        ].filter(
          ([, value]) => value !== null && value !== undefined && value !== "",
        );
        if (metrics.length) {
          drawTable(
            "Key research indicators",
            metrics.map(([label, value]) => ({ label, value: plain(value) })),
            [
              { key: "label", label: "Indicator" },
              { key: "value", label: "Reported result" },
            ],
          );
        }
      }

      if (
        sectionData === null ||
        sectionData === undefined ||
        sectionData === ""
      ) {
        writeText("This section was not available in the saved report data.", {
          size: 9.5,
          color: muted,
        });
      } else if (typeof sectionData === "string") {
        writeParagraph(sectionData);
      } else if (typeof sectionData === "object") {
        Object.entries(sectionData).forEach(([key, value]) => {
          if (
            section.key === "executive_summary" &&
            [
              "company_name",
              "ticker",
              "technical_signal",
              "forecast_direction",
              "predicted_return_percentage",
              "ml_predicted_risk",
            ].includes(key)
          )
            return;
          renderValue(key, value, 0);
        });
      } else {
        writeText(plain(sectionData));
      }
      y += 3;
    });

    // SOURCES AND TIMESTAMPS ARE ALWAYS INCLUDED
    writeSectionHeading("Sources and Timestamps", 1);
    sectionPages.push({
      label: "Sources and Timestamps",
      page: doc.internal.getCurrentPageInfo().pageNumber,
    });
    writeParagraph(
      "This reference list identifies the supporting material recorded by the research workflow. Publication and retrieval times are shown as supplied. Missing details are marked unavailable rather than guessed.",
    );
    const sourceData = report.sources_and_references || {};
    const sources = Array.isArray(sourceData.sources) ? sourceData.sources : [];
    writeText(
      `Recorded source count: ${sourceData.source_count ?? sources.length}`,
      { bold: true },
    );
    if (!sources.length)
      writeText("No source records were available in the saved report.", {
        color: muted,
      });
    sources.forEach((source, index) => {
      writeSectionHeading(
        `Source ${index + 1}: ${source.headline || source.source || "Title unavailable"}`,
        2,
      );
      writeText(`Research section: ${source.section || "Unavailable"}`, {
        size: 9.1,
      });
      writeText(`Publisher: ${source.source || "Unavailable"}`, { size: 9.1 });
      writeText(
        `Publication timestamp (UTC): ${source.publication_timestamp_utc || "Unavailable"}`,
        { size: 9.1 },
      );
      writeText(
        `Retrieved timestamp (UTC): ${source.retrieval_timestamp_utc || "Unavailable"}`,
        { size: 9.1 },
      );
      if (isUrl(source.url))
        writeText("Open supporting source", {
          size: 8.5,
          color: gold,
          link: source.url,
        });
      else
        writeText(`Source URL: ${source.url || "Unavailable"}`, {
          size: 8.5,
          color: muted,
        });
    });

    // DISCLAIMER ALWAYS INCLUDED ONCE
    writeSectionHeading("Disclaimer", 1);
    sectionPages.push({
      label: "Disclaimer",
      page: doc.internal.getCurrentPageInfo().pageNumber,
    });
    writeParagraph(
      report.disclaimer ||
        "The saved report did not contain a disclaimer. Please independently verify all information before making financial decisions.",
    );

    // FILL TABLE OF CONTENTS AFTER ALL SECTION PAGE NUMBERS ARE KNOWN
    doc.setPage(2);
    let tocY = 39;
    const tocEntries = sectionPages;
    tocEntries.forEach((entry, index) => {
      if (tocY > pageHeight - 25) return;
      doc.setFont("helvetica", "normal");
      doc.setFontSize(10);
      doc.setTextColor(...ink);
      doc.text(entry.label, margin, tocY);
      doc.setDrawColor(...line);
      doc.line(margin + 65, tocY - 1, pageWidth - margin - 12, tocY - 1);
      doc.setFont("helvetica", "bold");
      doc.text(String(entry.page), pageWidth - margin, tocY, {
        align: "right",
      });
      doc.link(margin, tocY - 4, contentWidth, 6, {
        pageNumber: entry.page,
        top: 0,
      });
      tocY += 9;
    });
    doc.setFont("helvetica", "italic");
    doc.setFontSize(8.5);
    doc.setTextColor(...muted);
    doc.text("How to use this report", margin, pageHeight - 38);
    const note = doc.splitTextToSize(
      "Start with the executive summary, then review the detailed evidence. Technical indicators and model outputs are estimates; compare them with company fundamentals, risks, data quality and source references.",
      contentWidth,
    );
    doc.text(note, margin, pageHeight - 32);

    // PAGE FOOTERS
    const totalPages = doc.internal.getNumberOfPages();
    for (let page = 2; page <= totalPages; page++) {
      doc.setPage(page);
      doc.setDrawColor(...line);
      doc.setLineWidth(0.25);
      doc.line(margin, pageHeight - 15, pageWidth - margin, pageHeight - 15);
      doc.setFont("helvetica", "bold");
      doc.setFontSize(7);
      doc.setTextColor(...gold);
      doc.text("MARKETMIND AI  |  RESEARCH REPORT", margin, pageHeight - 9);
      doc.setFont("helvetica", "normal");
      doc.setTextColor(...muted);
      doc.text(
        `Page ${page} of ${totalPages}`,
        pageWidth - margin,
        pageHeight - 9,
        { align: "right" },
      );
    }

    const safeTicker = String(selectedTask.ticker || "Research").replace(
      /[^a-zA-Z0-9._-]/g,
      "_",
    );
    doc.save(`MarketMind_Research_Report_${safeTicker}.pdf`);
  }
  // LOADING STATE

  if (loading) {
    return (
      <div className="research-reports-page">
        <div className="report-loading">Loading saved research reports...</div>
      </div>
    );
  }

  // ERROR STATE

  if (error) {
    return (
      <div className="research-reports-page">
        <button
          className="report-back-button"
          onClick={() => navigate("/dashboard")}
        >
          ← Back to Dashboard
        </button>

        <div className="report-warning-panel">{error}</div>
      </div>
    );
  }

  // EMPTY STATE

  if (tasks.length === 0) {
    return (
      <div className="research-reports-page">
        <header className="reports-header">
          <button
            className="report-back-button"
            onClick={() => navigate("/dashboard")}
          >
            ← Dashboard
          </button>

          <span className="report-eyebrow">MARKETMIND AI</span>
          <h1>AI Research Reports</h1>
          <p>Your generated Module 8 research reports.</p>
        </header>

        <div className="report-empty-state">
          <h2>No generated research reports found</h2>

          <p>
            Completed supervisor research tasks containing a generated Module 8
            report will appear here.
          </p>

          <button
            className="report-primary-button"
            onClick={() => navigate("/dashboard")}
          >
            Go to Dashboard
          </button>
        </div>
      </div>
    );
  }

  // MAIN REPORT PAGE

  return (
    <div className="research-reports-page">
      <header className="reports-header">
        <button
          className="report-back-button"
          onClick={() => navigate("/dashboard")}
        >
          ← Dashboard
        </button>

        <div className="reports-title-area">
          <span className="report-eyebrow">
            MARKETMIND AI · INTELLIGENCE PLATFORM
          </span>

          <h1>AI Research Reports</h1>

          <p>
            Structured research generated from your saved AI supervisor
            analysis.
          </p>
        </div>
      </header>

      {/* REPORT SELECTOR */}

      <section className="report-selector-panel">
        <div>
          <label htmlFor="research-report-select">Select Research Report</label>

          <select
            id="research-report-select"
            value={selectedTaskId}
            onChange={(event) => setSelectedTaskId(event.target.value)}
          >
            {tasks.map((task) => (
              <option key={task.research_id} value={String(task.research_id)}>
                {task.company_name} ({task.ticker})
              </option>
            ))}
          </select>
        </div>

        {selectedTask && (
          <div className="report-task-info">
            <span>Market: {selectedTask.market}</span>
            <span>Period: {selectedTask.analysis_period}</span>
          </div>
        )}
      </section>

      {report && (
        <>
          {/* REPORT METADATA */}

          <section className="report-overview-card">
            <div>
              <span className="report-eyebrow">GENERATED RESEARCH REPORT</span>

              <h2>{selectedTask.company_name}</h2>

              <p>
                {selectedTask.ticker} · {selectedTask.market}
              </p>
            </div>

            <div className="report-version">
              <span>Report Version</span>

              <strong>
                {report.report_metadata?.report_version || "Unavailable"}
              </strong>

              <span>Generated At (IST · UTC+05:30)</span>
              <strong>
                {report.report_metadata?.generated_at_utc
                  ? new Date(
                      report.report_metadata.generated_at_utc,
                    ).toLocaleString("en-IN", {
                      timeZone: "Asia/Kolkata",
                      day: "2-digit",
                      month: "long",
                      year: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                      second: "2-digit",
                      hour12: true,
                    })
                  : "Unavailable"}
              </strong>
            </div>
          </section>

          {/* SECTION SELECTION */}

          <section className="report-selection-panel">
            <div className="report-section-heading">
              <div>
                <span className="report-eyebrow">REPORT CUSTOMIZATION</span>

                <h2>Choose Report Sections</h2>

                <p>
                  Select the sections you want to display and export. Sources
                  and timestamps are always included.
                </p>
              </div>

              <div className="report-selection-actions">
                <button onClick={selectAllSections}>Select All</button>

                <button onClick={clearSections}>Clear Selection</button>
              </div>
            </div>

            <div className="report-section-checkboxes">
              {REPORT_SECTIONS.map((section) => (
                <label key={section.key}>
                  <input
                    type="checkbox"
                    checked={selectedSections.includes(section.key)}
                    onChange={() => toggleSection(section.key)}
                  />

                  <span>{section.label}</span>
                </label>
              ))}
            </div>

            <div className="mandatory-section-indicator">
              ✓ Sources and Timestamps — Mandatory, cannot be deselected
            </div>
          </section>

          {/* EXPORT ACTION */}

          <div className="report-export-actions">
            <button className="report-primary-button" onClick={exportMarkdown}>
              Export Markdown
            </button>
            <button className="report-primary-button" onClick={exportPDF}>
              Export PDF
            </button>
          </div>

          {/* SELECTED REPORT SECTIONS */}

          <div className="report-sections-container">
            {REPORT_SECTIONS.filter((section) =>
              selectedSections.includes(section.key),
            ).map((section) => (
              <section className="report-section-card" key={section.key}>
                <div className="report-section-heading">
                  <div>
                    <span className="report-eyebrow">RESEARCH ANALYSIS</span>

                    <h2>{section.label}</h2>
                  </div>
                </div>
                {section.key === "executive_summary" ? (
                  <ExecutiveSummary data={report[section.key]} />
                ) : section.key === "company_overview" ? (
                  <ReportValue
                    value={
                      report.company_overview ||
                      report.fundamental_analysis?.company
                    }
                  />
                ) : section.key === "peer_comparison" ? (
                  <PeerComparison data={report[section.key]} />
                ) : section.key === "fundamental_analysis" ? (
                  <FundamentalAnalysis data={report[section.key]} />
                ) : section.key === "technical_analysis" ? (
                  <TechnicalAnalysis data={report[section.key]} />
                ) : section.key === "news_and_sentiment" ? (
                  <NewsSentiment data={report[section.key]} />
                ) : section.key === "prediction_analysis" ? (
                  <PredictionAnalysis data={report[section.key]} />
                ) : section.key === "risk_assessment" ? (
                  <RiskAssessment data={report[section.key]} />
                ) : section.key === "conflicting_findings" ? (
                  <ConflictingFindings data={report[section.key]} />
                ) : (
                  <ReportValue value={report[section.key]} />
                )}
              </section>
            ))}

            {/* ALWAYS VISIBLE: SOURCES AND TIMESTAMPS */}

            <SourcesAndTimestamps data={report.sources_and_references} />
          </div>
        </>
      )}
    </div>
  );
}

export default ResearchReports;
