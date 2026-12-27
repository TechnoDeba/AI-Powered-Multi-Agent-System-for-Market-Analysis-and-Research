# Module 6: Risk Analysis Agent (Active)

Implemented quantitative equity risk workspace in `RiskAnalysisDashboard.jsx` integrated with `/api/risk/{ticker}/analyze` and `/api/risk/{ticker}/stress-test`:

- **Risk Score & Classification**: 6-pillar deterministic scoring (`0–100`) across `Very Low`, `Low`, `Moderate`, `High`, and `Very High` risk tiers with dynamic weight re-normalization.
- **Quantitative Risk Suite**: Daily & annualized volatility, Historical & Parametric VaR (`95%` / `99%`), CVaR / Expected Shortfall, Maximum Drawdown & recovery tracking, date-aligned benchmark Beta & Correlation, Sharpe & Sortino ratios, and Downside Deviation / Capture.
- **Interactive SVG Charts**: Underwater Drawdown curve, Historical Return VaR Histogram, and Rolling Volatility / Beta / Correlation charts.
- **Stress Testing & Evidence**: Hypothetical `-5%`, `-10%`, `-20%` benchmark shock scenarios alongside realized historical stress extremes, data hygiene diagnostics, Modules 2–5 read-only context, and complete multi-page PDF export.
