"""
Module 8: AI-Powered Research Report Generation — Step 1 Deterministic Formatter & Markdown Renderer.

Transforms persisted Module 7 SupervisorResearchResponse outputs into a strictly separated
three-tier report (Factual Data, Calculated Metrics, AI-Generated Interpretations) without
recalculating any financial metrics or fabricating missing data, sources, or timestamps.
"""

from typing import Any, Dict, List, Optional, Tuple, Union

from app.agents.research_report.schemas import (
    AIInterpretationItem,
    AIInterpretationsSection,
    CalculatedMetricItem,
    CalculatedMetricsSection,
    FactualDataSection,
    FactualRecordItem,
    SourceAttributionItem,
    StructuredResearchReport,
)
from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    ReportLifecycleStatus,
    SupervisorResearchResponse,
)


def _as_supervisor_response(
    supervisor_output: Union[SupervisorResearchResponse, Dict[str, Any]],
) -> SupervisorResearchResponse:
    if isinstance(supervisor_output, SupervisorResearchResponse):
        return supervisor_output
    return SupervisorResearchResponse.model_validate(supervisor_output)


def _get_agent_data(resp: SupervisorResearchResponse, agent_id: str) -> Optional[Dict[str, Any]]:
    out = resp.agent_outputs.get(agent_id)
    if not out or out.status != AgentExecutionStatus.COMPLETED or not isinstance(out.data, dict):
        return None
    return out.data


def _normalize_value_and_unit(
    raw_value: Any,
    formatted_value: Any,
    unit: Optional[str],
) -> Tuple[Any, Optional[str]]:
    """Avoid duplicating currency symbols or %, x suffixes when formatted_value already carries them."""
    val = formatted_value if formatted_value not in (None, "N/A", "") else raw_value
    if val is None or not unit:
        return val, unit
    val_str = str(val).strip()
    unit_str = str(unit).strip()
    if unit_str in ("INR", "USD", "EUR", "GBP", "JPY"):
        if any(sym in val_str for sym in ("₹", "$", "€", "£", "¥")) or val_str.upper().endswith(unit_str):
            return val, None
    if val_str.endswith(unit_str):
        return val, None
    return val, unit


def extract_supporting_sources(
    supervisor_output: Union[SupervisorResearchResponse, Dict[str, Any]],
    overview_data: Optional[Dict[str, Any]] = None,
    history_data: Optional[Dict[str, Any]] = None,
) -> List[SourceAttributionItem]:
    """
    Collects traceable source providers, URLs, publication timestamps, and retrieval
    timestamps from existing Modules 1–6 outputs. Never fabricates missing URLs or dates.
    """
    resp = _as_supervisor_response(supervisor_output)
    sources: List[SourceAttributionItem] = []
    seen_keys: set[Tuple[Optional[str], str]] = set()
    counter = 0

    def _add(
        *,
        module_id: str,
        title: str,
        provider: str,
        source_type: str,
        url: Optional[str] = None,
        published_at: Optional[str] = None,
        retrieved_at: Optional[str] = None,
    ) -> None:
        nonlocal counter
        clean_url = url.strip() if isinstance(url, str) and url.strip() else None
        norm_title = title.strip().lower()
        key = (clean_url.lower(), (published_at or "").strip(), norm_title) if clean_url else (None, title.strip())
        if key in seen_keys:
            return
        seen_keys.add(key)
        counter += 1
        if clean_url and (clean_url.startswith("http://") or clean_url.startswith("https://")):
            quality = "Provided URL (Unvalidated)"
        elif source_type in ("market_data", "financial_statements", "benchmark_and_risk_telemetry"):
            quality = "Provider Telemetry (No Direct URL)"
        else:
            quality = "URL Unavailable / Unverified"
        sources.append(
            SourceAttributionItem(
                source_id=f"src_{counter}",
                module_id=module_id,
                title=title.strip(),
                provider_or_organization=provider,
                source_type=source_type,
                url=clean_url,
                source_quality=quality,
                published_at=published_at,
                retrieved_at=retrieved_at,
            )
        )

    # Module 1: Market Data & Overview
    md = _get_agent_data(resp, "market_data")
    md_out = resp.agent_outputs.get("market_data")
    ov_src = (overview_data or {}).get("data_source") or (md or {}).get("data_source")
    ov_ret = (overview_data or {}).get("retrieved_at") or (history_data or {}).get("retrieved_at") or (md_out.retrieved_at if md_out else None)
    if ov_src or overview_data or history_data or md:
        _add(
            module_id="market_data",
            title=f"Historical OHLCV & Company Overview ({resp.ticker})",
            provider=str(ov_src or "yfinance"),
            source_type="market_data",
            url=None,
            published_at=None,
            retrieved_at=ov_ret,
        )

    # Module 2/3: Fundamental Analysis
    fund = _get_agent_data(resp, "fundamental")
    if fund:
        _add(
            module_id="fundamental",
            title=f"Financial Statements & Fundamental Filings ({resp.ticker})",
            provider=str(fund.get("data_source") or "yfinance"),
            source_type="financial_statements",
            url=None,
            published_at=None,
            retrieved_at=fund.get("retrieval_timestamp"),
        )

    # Module 5: News & Sentiment (actual URLs & publication timestamps)
    news = _get_agent_data(resp, "news_sentiment")
    if news:
        sent_block = news.get("sentiment") or {}
        sent_retrieved = sent_block.get("classified_at")
        for item in sent_block.get("items") or []:
            _add(
                module_id="news_sentiment",
                title=item.get("title") or "Financial News / Announcement",
                provider=item.get("source_type") or "financial_news",
                source_type=item.get("source_type") or "financial_news",
                url=item.get("source_url"),
                published_at=item.get("published_at"),
                retrieved_at=item.get("classified_at") or sent_retrieved,
            )

        dev_block = news.get("developments") or {}
        dev_retrieved = dev_block.get("retrieved_at")
        for dev in dev_block.get("developments") or []:
            _add(
                module_id="news_sentiment",
                title=dev.get("development_title") or "Financial Development",
                provider=dev.get("source_type") or "corporate_disclosure",
                source_type=dev.get("source_type") or "corporate_disclosure",
                url=dev.get("source_url"),
                published_at=dev.get("publication_date") or dev.get("event_date"),
                retrieved_at=dev_retrieved,
            )

    # Module 6: Risk Analysis & Benchmark
    risk = _get_agent_data(resp, "risk")
    if risk:
        analysis = risk.get("analysis") or {}
        _add(
            module_id="risk",
            title=f"Equity & Benchmark Risk Telemetry ({resp.ticker} vs {analysis.get('benchmark_ticker') or 'Benchmark'})",
            provider=str(analysis.get("data_source") or "yfinance"),
            source_type="benchmark_and_risk_telemetry",
            url=None,
            published_at=None,
            retrieved_at=analysis.get("retrieved_at"),
        )

    return sources


def _build_factual_section(
    resp: SupervisorResearchResponse,
    overview_data: Optional[Dict[str, Any]],
    history_data: Optional[Dict[str, Any]],
) -> FactualDataSection:
    ov = overview_data or {}
    hist = history_data or {}
    md = _get_agent_data(resp, "market_data") or {}
    fund = _get_agent_data(resp, "fundamental") or {}
    news = _get_agent_data(resp, "news_sentiment") or {}

    company_profile = {
        "ticker": resp.ticker,
        "company_name": resp.company_name or ov.get("company_name") or resp.ticker,
        "market": resp.market,
        "exchange": ov.get("exchange"),
        "currency": ov.get("currency") or fund.get("currency"),
        "sector": ov.get("sector"),
        "industry": ov.get("industry"),
        "current_price": ov.get("current_price"),
        "market_cap": ov.get("market_cap"),
        "business_summary": ov.get("business_summary"),
    }

    stats = hist.get("stats") or {}
    market_telemetry = {
        "period": resp.period,
        "data_source": md.get("data_source") or hist.get("data_source") or ov.get("data_source"),
        "candles_count": md.get("candles_count") if md.get("candles_count") is not None else hist.get("count"),
        "start_date": stats.get("start_date"),
        "end_date": stats.get("end_date"),
        "highest_price": stats.get("highest_price"),
        "lowest_price": stats.get("lowest_price"),
        "retrieved_at": hist.get("retrieved_at") or ov.get("retrieved_at"),
    }

    fundamental_facts: List[FactualRecordItem] = []
    rev = fund.get("revenue_and_earnings") or {}
    debt_blk = fund.get("debt_and_stability") or {}
    for src_blk, key, label in (
        (rev, "revenue", "Reported Revenue"),
        (rev, "gross_profit", "Gross Profit"),
        (rev, "operating_income", "Operating Income"),
        (rev, "net_income", "Reported Net Income"),
        (rev, "diluted_eps", "Diluted EPS"),
        (rev, "basic_eps", "Basic EPS"),
        (debt_blk, "free_cash_flow", "Free Cash Flow"),
        (debt_blk, "total_debt", "Total Debt"),
        (debt_blk, "net_debt", "Net Debt"),
    ):
        metric = src_blk.get(key)
        if isinstance(metric, dict) and metric.get("value") is not None:
            norm_val, norm_unit = _normalize_value_and_unit(
                metric.get("value"),
                metric.get("formatted"),
                fund.get("statement_currency") or fund.get("currency"),
            )
            fundamental_facts.append(
                FactualRecordItem(
                    label=label,
                    value=norm_val,
                    unit=norm_unit,
                    module_id="fundamental",
                    source_provider=fund.get("data_source"),
                    observed_at=fund.get("retrieval_timestamp"),
                )
            )

    verified_news: List[Dict[str, Any]] = []
    seen_news_index: Dict[Tuple[str, str, str], int] = {}

    def _news_dedup_key(url_val: Any, pub_val: Any, title_val: Any) -> Tuple[str, str, str]:
        return (
            str(url_val or "").strip().lower(),
            str(pub_val or "").strip(),
            str(title_val or "").strip().lower(),
        )

    for item in (news.get("sentiment") or {}).get("items") or []:
        n_url = item.get("source_url")
        n_pub = item.get("published_at")
        n_title = item.get("title")
        dkey = _news_dedup_key(n_url, n_pub, n_title)
        if dkey in seen_news_index:
            continue
        seen_news_index[dkey] = len(verified_news)
        verified_news.append(
            {
                "title": n_title,
                "source_type": item.get("source_type"),
                "sentiment": item.get("sentiment_label") or item.get("sentiment"),
                "confidence_score": item.get("confidence") if item.get("confidence") is not None else item.get("confidence_score"),
                "sentiment_score": item.get("sentiment_score"),
                "explanation": item.get("explanation"),
                "url": n_url,
                "published_at": n_pub,
                "entry_kind": "news_or_announcement",
            }
        )
    for dev in (news.get("developments") or {}).get("developments") or []:
        d_title = dev.get("development_title") or "Financial Development"
        d_url = dev.get("source_url")
        d_pub = dev.get("publication_date") or dev.get("event_date")
        dkey = _news_dedup_key(d_url, d_pub, d_title)
        if dkey in seen_news_index:
            existing = verified_news[seen_news_index[dkey]]
            if dev.get("category") and not existing.get("category"):
                existing["category"] = dev.get("category")
            if dev.get("importance_level") and not existing.get("importance_level"):
                existing["importance_level"] = dev.get("importance_level")
            if dev.get("impact_direction") and not existing.get("impact_direction"):
                existing["impact_direction"] = dev.get("impact_direction")
            continue
        seen_news_index[dkey] = len(verified_news)
        verified_news.append(
            {
                "title": d_title,
                "source_type": dev.get("source_type") or "corporate_disclosure",
                "category": dev.get("category"),
                "importance_level": dev.get("importance_level"),
                "impact_direction": dev.get("impact_direction"),
                "summary": dev.get("description") or dev.get("summary") or dev.get("explanation"),
                "url": d_url,
                "published_at": d_pub,
                "entry_kind": "financial_development",
            }
        )

    raw_obs: List[FactualRecordItem] = []
    if market_telemetry.get("candles_count") is not None:
        raw_obs.append(
            FactualRecordItem(
                label="Observed Historical Sessions",
                value=market_telemetry["candles_count"],
                unit="sessions",
                module_id="market_data",
                source_provider=market_telemetry.get("data_source"),
                observed_at=market_telemetry.get("retrieved_at"),
            )
        )

    return FactualDataSection(
        company_profile=company_profile,
        market_telemetry=market_telemetry,
        fundamental_facts=fundamental_facts,
        verified_news_and_developments=verified_news,
        raw_observations=raw_obs,
    )


def _build_calculated_section(resp: SupervisorResearchResponse) -> CalculatedMetricsSection:
    md = _get_agent_data(resp, "market_data")
    fund = _get_agent_data(resp, "fundamental")
    tech = _get_agent_data(resp, "technical_ml")
    risk = _get_agent_data(resp, "risk")

    dataset_quality: List[CalculatedMetricItem] = []
    if md:
        dataset_quality.append(
            CalculatedMetricItem(
                name="Dataset Quality Score",
                value=md.get("data_quality_score"),
                unit="/100",
                module_id="market_data",
                status="available" if md.get("data_quality_score") is not None else "unavailable",
                notes=f"Validation status: {md.get('validation_status')}",
            )
        )

    fundamental_metrics: List[CalculatedMetricItem] = []
    if fund:
        rev = fund.get("revenue_and_earnings") or {}
        val = fund.get("valuation_ratios") or {}
        prof = fund.get("profitability") or {}
        debt = fund.get("debt_and_stability") or {}
        for section, key, label, unit in (
            (rev, "revenue_growth_yoy", "Revenue Growth (YoY)", "%"),
            (rev, "net_income_growth_yoy", "Net Income Growth (YoY)", "%"),
            (val, "trailing_pe", "Trailing P/E Ratio", "x"),
            (val, "forward_pe", "Forward P/E Ratio", "x"),
            (val, "price_to_book", "Price-to-Book Ratio", "x"),
            (prof, "gross_margin", "Gross Margin", "%"),
            (prof, "operating_margin", "Operating Margin", "%"),
            (prof, "net_margin", "Net Profit Margin", "%"),
            (prof, "return_on_equity", "Return on Equity (ROE)", "%"),
            (prof, "return_on_assets", "Return on Assets (ROA)", "%"),
            (debt, "debt_to_equity", "Debt-to-Equity", "x"),
            (debt, "current_ratio", "Current Ratio", "x"),
            (debt, "quick_ratio", "Quick Ratio", "x"),
            (debt, "interest_coverage", "Interest Coverage", "x"),
        ):
            m = section.get(key)
            if isinstance(m, dict):
                norm_val, norm_unit = _normalize_value_and_unit(
                    m.get("value"),
                    m.get("formatted") if m.get("formatted") not in (None, "N/A") else None,
                    unit,
                )
                fundamental_metrics.append(
                    CalculatedMetricItem(
                        name=label,
                        value=norm_val,
                        unit=norm_unit,
                        module_id="fundamental",
                        status=m.get("status") or ("available" if m.get("value") is not None else "unavailable"),
                    )
                )

    technical_metrics: List[CalculatedMetricItem] = []
    if tech:
        ta = tech.get("trend_analysis") or {}
        cond = tech.get("technical_conditions") or {}
        ml_pf = tech.get("ml_price_forecast") or {}
        ml_sum = tech.get("ml_summary") or {}
        net_chg = ta.get("price_change_pct") if ta.get("price_change_pct") is not None else ta.get("percentage_change")
        technical_metrics.extend(
            [
                CalculatedMetricItem(
                    name="Historical Price Trend (OLS)",
                    value=tech.get("trend_classification"),
                    module_id="technical_ml",
                    status="available" if tech.get("trend_classification") else "unavailable",
                    notes=f"R²={ta.get('r_squared')}, Net Change={net_chg}%, Slope={ta.get('regression_slope')}",
                ),
                CalculatedMetricItem(
                    name="Detected Technical Conditions",
                    value=f"{cond.get('detected_count', 0)}/{cond.get('total_conditions', 0)}" if cond else None,
                    module_id="technical_ml",
                    status="available" if cond else "unavailable",
                ),
            ]
        )
        raw_conds = [c for c in (cond.get("conditions") or []) if isinstance(c, dict)]
        detected_first = sorted(
            raw_conds,
            key=lambda c: (0 if (c.get("is_detected") or c.get("detected")) else 1),
        )
        for c_item in detected_first[:14]:
            c_name = c_item.get("name") or c_item.get("condition_name")
            if c_name:
                is_det = bool(c_item.get("is_detected") or c_item.get("detected"))
                obs = c_item.get("observed_value") or c_item.get("signal") or ("Detected" if is_det else "Not Detected")
                technical_metrics.append(
                    CalculatedMetricItem(
                        name=c_name,
                        value=obs,
                        module_id="technical_ml",
                        status=c_item.get("status") or "available",
                        notes=c_item.get("explanation") or c_item.get("description") or c_item.get("indicator"),
                    )
                )

        if ml_pf:
            if ml_pf.get("model_status") == "trained_and_evaluated" and (ml_pf.get("forecast_points") or []):
                algo = ml_pf.get("algorithm_name") or "ML Regressor"
                evals = ml_pf.get("evaluations") or {}
                for fp in ml_pf.get("forecast_points") or []:
                    hz = fp.get("horizon")
                    ev = evals.get(str(hz)) or evals.get(hz) or {}
                    ev_m = ev.get("metrics") or {}
                    technical_metrics.append(
                        CalculatedMetricItem(
                            name=f"ML Price Forecast ({hz}D — {algo})",
                            value=fp.get("predicted_close"),
                            module_id="technical_ml",
                            status="available",
                            notes=(
                                f"Target {fp.get('date')}, Return {fp.get('predicted_return_pct')}%, "
                                f"Band [{fp.get('band_low')}–{fp.get('band_high')}], "
                                f"RMSE={ev_m.get('rmse')}, MAE={ev_m.get('mae')}, R²={ev_m.get('r_squared')}"
                            ),
                        )
                    )
            elif ml_pf.get("status") == "available":
                technical_metrics.append(
                    CalculatedMetricItem(
                        name="ML Price Forecast",
                        value=ml_pf.get("predicted_price"),
                        module_id="technical_ml",
                        status="available",
                        notes=f"Expected return: {ml_pf.get('expected_return_pct')}%",
                    )
                )
            else:
                technical_metrics.append(
                    CalculatedMetricItem(
                        name="ML Price Forecast",
                        value=None,
                        module_id="technical_ml",
                        status=ml_pf.get("model_status") or ml_pf.get("status") or "unavailable",
                        notes=ml_pf.get("reason") or ml_pf.get("message") or "Insufficient training window.",
                    )
                )

        for task_key, t_val in (ml_sum.get("tasks") or {}).items():
            if not isinstance(t_val, dict):
                continue
            em = t_val.get("evaluation_metrics") or {}
            algo = t_val.get("algorithm_name") or "ML Model"
            m_st = t_val.get("model_status") or "unavailable"
            technical_metrics.append(
                CalculatedMetricItem(
                    name=f"ML Model ({task_key.upper()} — {algo})",
                    value=t_val.get("prediction"),
                    module_id="technical_ml",
                    status=m_st,
                    notes=(
                        f"RMSE={em.get('rmse')}, MAE={em.get('mae')}, R²={em.get('r_squared')}"
                        if em.get("rmse") is not None
                        else (t_val.get("limitation_note") or m_st)
                    ),
                )
            )

    risk_metrics: List[CalculatedMetricItem] = []
    stress_scenarios: List[CalculatedMetricItem] = []
    if risk:
        analysis = risk.get("analysis") or {}
        metrics = analysis.get("metrics") or {}
        vol = metrics.get("volatility") or {}
        vc = metrics.get("var_and_cvar") or {}
        var95 = vc.get("var_95") or {}
        var99 = vc.get("var_99") or {}
        dd = metrics.get("drawdown") or {}
        bc = metrics.get("beta_and_correlation") or {}
        ra = metrics.get("risk_adjusted") or {}
        dr = metrics.get("downside_risk") or {}

        for name, val, unit, st in (
            ("Composite Risk Score", risk.get("overall_risk_score"), "/100", "available" if risk.get("overall_risk_score") is not None else "unavailable"),
            ("Annualized Volatility", vol.get("annualized_volatility_pct"), "%", vol.get("status", "unavailable")),
            ("Historical VaR (95%, 1D)", var95.get("historical_var_pct"), "%", vc.get("status", "unavailable")),
            ("CVaR / Expected Shortfall (95%)", var95.get("cvar_expected_shortfall_pct"), "%", vc.get("status", "unavailable")),
            ("Historical VaR (99%, 1D)", var99.get("historical_var_pct"), "%", vc.get("status", "unavailable")),
            ("CVaR / Expected Shortfall (99%)", var99.get("cvar_expected_shortfall_pct"), "%", vc.get("status", "unavailable")),
            ("Maximum Drawdown", dd.get("max_drawdown_pct"), "%", dd.get("status", "unavailable")),
            (f"Beta vs {bc.get('benchmark_ticker') or 'Benchmark'}", bc.get("beta"), None, bc.get("status", "unavailable")),
            ("Correlation vs Benchmark", bc.get("pearson_correlation"), None, bc.get("status", "unavailable")),
            ("Sharpe Ratio (Annualized)", ra.get("sharpe_ratio"), None, ra.get("sharpe_status", "unavailable")),
            ("Sortino Ratio (Annualized)", ra.get("sortino_ratio"), None, ra.get("sortino_status", "unavailable")),
            ("Downside Deviation (Ann.)", dr.get("annualized_downside_deviation_pct"), "%", dr.get("status", "unavailable")),
            ("Worst 1-Day Loss", dr.get("worst_1d_loss_pct"), "%", dr.get("status", "unavailable")),
            ("Worst 5-Day Loss", dr.get("worst_5d_loss_pct"), "%", dr.get("status", "unavailable")),
        ):
            if val is not None or name in {"Composite Risk Score", "Annualized Volatility", "Historical VaR (95%, 1D)", "CVaR / Expected Shortfall (95%)", "Maximum Drawdown", "Sharpe Ratio (Annualized)", "Sortino Ratio (Annualized)", "Downside Deviation (Ann.)"} or name.startswith("Beta vs "):
                risk_metrics.append(
                    CalculatedMetricItem(name=name, value=val, unit=unit, module_id="risk", status=st)
                )

        stress = risk.get("stress_test") or {}
        for sc in stress.get("scenarios") or []:
            stress_scenarios.append(
                CalculatedMetricItem(
                    name=sc.get("label") or f"Shock {sc.get('market_shock_pct')}%",
                    value=sc.get("estimated_stock_impact_pct"),
                    unit="%",
                    module_id="risk",
                    status=sc.get("status", "unavailable"),
                    notes="Hypothetical Beta-implied simulation (not a prediction).",
                )
            )

    return CalculatedMetricsSection(
        dataset_quality=dataset_quality,
        fundamental_metrics=fundamental_metrics,
        technical_metrics=technical_metrics,
        risk_metrics=risk_metrics,
        stress_scenarios=stress_scenarios,
    )


def _build_interpretations_section(resp: SupervisorResearchResponse) -> AIInterpretationsSection:
    fund = _get_agent_data(resp, "fundamental")
    tech = _get_agent_data(resp, "technical_ml")
    news = _get_agent_data(resp, "news_sentiment")
    risk = _get_agent_data(resp, "risk")

    items: List[AIInterpretationItem] = []

    fund_narrative = fund.get("executive_summary") if fund else None
    if fund_narrative:
        items.append(
            AIInterpretationItem(
                topic="Fundamental Financial Health",
                module_id="fundamental",
                interpretation=fund_narrative,
            )
        )

    tech_out = resp.agent_outputs.get("technical_ml")
    tech_narrative = tech_out.summary if tech else None
    if tech_narrative:
        cond_list = ((tech or {}).get("technical_conditions") or {}).get("conditions") or []
        detected_map = {
            str(c.get("name") or c.get("condition_name") or "").strip(): c.get("observed_value") or c.get("signal")
            for c in cond_list
            if isinstance(c, dict) and (c.get("is_detected") or c.get("detected"))
        }
        trend_cls = (tech or {}).get("trend_classification") or ""
        momentum_notes = []
        if "Downward Trend" in detected_map or "downward" in trend_cls.lower():
            if "Price Below SMA" in detected_map and "Price Below EMA" in detected_map:
                momentum_notes.append(
                    "Overall trend remains downward with price trading below both its SMA and EMA."
                )
            elif "Price Below SMA" in detected_map or "Price Below EMA" in detected_map:
                momentum_notes.append("Overall trend remains downward relative to key moving averages.")
        elif "Upward Trend" in detected_map or "upward" in trend_cls.lower():
            if "Price Above SMA" in detected_map and "Price Above EMA" in detected_map:
                momentum_notes.append(
                    "Overall trend remains upward with price trading above both its SMA and EMA."
                )

        if "Positive MACD Histogram" in detected_map:
            hist_val = detected_map["Positive MACD Histogram"]
            momentum_notes.append(
                f"Short-term momentum shows a positive MACD histogram ({hist_val}), indicating decelerating downside pressure or a near-term bounce attempt rather than a confirmed long-term trend reversal."
            )
        elif "Negative MACD Histogram" in detected_map:
            hist_val = detected_map["Negative MACD Histogram"]
            momentum_notes.append(
                f"Short-term momentum shows a negative MACD histogram ({hist_val}), reinforcing near-term bearish pressure."
            )

        for rsi_key in ("RSI Neutral", "RSI Oversold", "RSI Overbought"):
            if rsi_key in detected_map:
                rsi_val = detected_map[rsi_key]
                momentum_notes.append(
                    f"RSI ({rsi_val}) is in the {rsi_key.replace('RSI ', '').lower()} zone, reflecting weak-to-moderate momentum without an extreme reading."
                    if rsi_key == "RSI Neutral"
                    else f"RSI ({rsi_val}) signals {rsi_key.replace('RSI ', '').lower()} conditions."
                )
                break

        tech_reconciliation = " ".join(momentum_notes)

        ml_pf = (tech or {}).get("ml_price_forecast") or {}
        ml_sum = (tech or {}).get("ml_summary") or {}
        if ml_pf.get("model_status") == "trained_and_evaluated" and ml_pf.get("forecast_points"):
            pts_summary = ", ".join(
                f"{fp.get('horizon')}D: {fp.get('predicted_close')} ({fp.get('predicted_return_pct')}%)"
                for fp in (ml_pf.get("forecast_points") or [])
            )
            ml_note = f"ML Price Forecast ({ml_pf.get('algorithm_name', 'RandomForestRegressor')}): {pts_summary}."
        elif ml_pf.get("reason") or ml_pf.get("message"):
            ml_note = ml_pf.get("reason") or ml_pf.get("message")
        elif ml_sum.get("tasks"):
            trained = [k.upper() for k, v in (ml_sum.get("tasks") or {}).items() if isinstance(v, dict) and v.get("model_status") == "trained_and_evaluated"]
            ml_note = f"ML Indicator Models trained with predictive edge: {', '.join(trained)}." if trained else "ML Indicator Models evaluated without consistent edge over persistence baseline."
        else:
            ml_note = f"ML price forecast status: {ml_pf.get('model_status') or ml_pf.get('status', 'unavailable')}."

        combined_tech = " ".join(p for p in (tech_narrative, tech_reconciliation, ml_note) if p).strip()
        items.append(
            AIInterpretationItem(
                topic="Technical Conditions & ML Outlook",
                module_id="technical_ml",
                classification_or_tier=(tech or {}).get("trend_classification"),
                interpretation=combined_tech,
                is_forecast=bool(ml_pf or ml_sum),
                limitations=["ML outputs reflect historical backtested patterns and do not guarantee future prices."],
            )
        )
        tech_narrative = combined_tech

    news_out = resp.agent_outputs.get("news_sentiment")
    news_narrative = news_out.summary if news else None
    if news_narrative or news:
        sent_blk = (news or {}).get("sentiment") or {}
        sent_items = sent_blk.get("items") or []
        pos_c = int(sent_blk.get("positive_count") or 0)
        neg_c = int(sent_blk.get("negative_count") or 0)
        neu_c = int(sent_blk.get("neutral_count") or 0)
        classified_total = pos_c + neg_c + neu_c if (pos_c + neg_c + neu_c) > 0 else len(sent_items)

        dev_items = ((news or {}).get("developments") or {}).get("developments") or []
        ann_items = ((news or {}).get("announcements") or {}).get("announcements") or []
        ann_count = len(ann_items) + sum(1 for d in dev_items if isinstance(d, dict) and d.get("source_type") == "official_announcement")
        distinct_dev_count = sum(1 for d in dev_items if isinstance(d, dict) and d.get("source_type") != "official_announcement")

        if classified_total == 0:
            sentiment_tier = "UNCLASSIFIED"
            if ann_count > 0 or distinct_dev_count > 0:
                news_narrative = (
                    f"0 news articles were classified for sentiment. However, {ann_count} official corporate "
                    f"announcement(s) and {distinct_dev_count} distinct financial development(s) were retrieved from "
                    f"exchange filings and are listed without fabricated sentiment scores."
                )
            else:
                news_narrative = news_narrative or "No news articles, corporate announcements, or developments were retrieved."
        else:
            if pos_c > neg_c and pos_c >= neu_c:
                sentiment_tier = "POSITIVE"
            elif neg_c > pos_c and neg_c >= neu_c:
                sentiment_tier = "NEGATIVE"
            else:
                sentiment_tier = "NEUTRAL"

        items.append(
            AIInterpretationItem(
                topic="News & Sentiment Classification",
                module_id="news_sentiment",
                classification_or_tier=sentiment_tier,
                interpretation=news_narrative,
            )
        )

    risk_out = resp.agent_outputs.get("risk")
    risk_narrative = risk_out.summary if risk else None
    if risk_narrative:
        drivers = ((risk or {}).get("analysis") or {}).get("explanation", {}).get("primary_risk_drivers") or []
        formatted_drivers: List[str] = []
        for d in drivers:
            if isinstance(d, dict):
                factor = d.get("factor") or "Driver"
                mval = d.get("metric_value")
                expl = d.get("explanation") or ""
                formatted_drivers.append(f"{factor}{f' ({mval})' if mval else ''}: {expl}".strip(": "))
            elif d:
                formatted_drivers.append(str(d))
        driver_note = f" Primary drivers: {'; '.join(formatted_drivers)}." if formatted_drivers else ""
        risk_narrative = f"{risk_narrative}{driver_note}".strip()
        items.append(
            AIInterpretationItem(
                topic="Quantitative Risk Assessment",
                module_id="risk",
                classification_or_tier=(risk or {}).get("risk_classification"),
                interpretation=risk_narrative,
            )
        )

    completed_cnt = sum(1 for a in resp.agent_statuses if a.status == AgentExecutionStatus.COMPLETED)
    total_cnt = len(resp.agent_statuses)
    ml_tasks_dict = ((tech or {}).get("ml_summary") or {}).get("tasks") or {}
    no_edge_tasks = [
        k.upper()
        for k, v in ml_tasks_dict.items()
        if isinstance(v, dict) and v.get("model_status") != "trained_and_evaluated"
    ]
    warn_suffix = ""
    if resp.warnings or no_edge_tasks:
        warn_parts = []
        if resp.warnings:
            warn_parts.append(f"{len(resp.warnings)} advisory warning(s)")
        if no_edge_tasks:
            warn_parts.append(f"ML task(s) without predictive edge: {', '.join(no_edge_tasks)}")
        warn_suffix = f" Note: completed with {'; '.join(warn_parts)}."

    if resp.report_status == ReportLifecycleStatus.COMPLETED:
        exec_summary = (
            f"Multi-agent research for {resp.company_name or resp.ticker} ({resp.ticker}) completed across "
            f"{completed_cnt}/{total_cnt} orchestrated agent modules over the {resp.period} lookback window.{warn_suffix}"
        )
        conclusion = (
            f"All {total_cnt} modules succeeded. Review Section A for verified facts, Section B for deterministic "
            f"metrics, and {len(resp.conflicts)} detected conflict(s) before drawing investment conclusions.{warn_suffix}"
        )
    elif resp.report_status == ReportLifecycleStatus.COMPLETED_WITH_GAPS:
        exec_summary = (
            f"Multi-agent research for {resp.company_name or resp.ticker} ({resp.ticker}) completed with gaps "
            f"({completed_cnt}/{total_cnt} modules completed; {len(resp.missing_information)} unavailable/failed).{warn_suffix}"
        )
        conclusion = (
            f"Partial evidence compiled ({completed_cnt}/{total_cnt} modules). Missing or unavailable sections "
            f"are disclosed explicitly without fabricated estimates.{warn_suffix}"
        )
    else:
        exec_summary = (
            f"Multi-agent research for {resp.ticker} failed ({completed_cnt}/{total_cnt} modules completed)."
        )
        conclusion = "Insufficient verified module outputs to form a research conclusion."

    return AIInterpretationsSection(
        executive_summary=exec_summary,
        fundamental_narrative=fund_narrative,
        technical_and_ml_outlook=tech_narrative,
        news_sentiment_interpretation=news_narrative,
        risk_interpretation=risk_narrative,
        final_conclusion=conclusion,
        items=items,
    )


def _build_chart_data(
    resp: SupervisorResearchResponse,
    history_data: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Extracts persisted chart series from Modules 1–6 outputs without fabricating data."""
    hist = history_data or {}
    fund = _get_agent_data(resp, "fundamental") or {}
    tech = _get_agent_data(resp, "technical_ml") or {}
    news = _get_agent_data(resp, "news_sentiment") or {}
    risk = _get_agent_data(resp, "risk") or {}

    price_series: List[Dict[str, Any]] = []
    for c in hist.get("candles") or []:
        if not isinstance(c, dict):
            continue
        dt = c.get("date") or c.get("Date")
        cl = c.get("close") if c.get("close") is not None else c.get("Close")
        if dt is not None and cl is not None:
            price_series.append(
                {
                    "date": str(dt),
                    "open": c.get("open") if c.get("open") is not None else c.get("Open"),
                    "high": c.get("high") if c.get("high") is not None else c.get("High"),
                    "low": c.get("low") if c.get("low") is not None else c.get("Low"),
                    "close": cl,
                    "volume": c.get("volume") if c.get("volume") is not None else c.get("Volume"),
                }
            )

    raw_years = ((fund.get("historical_comparison") or {}).get("years") or []) if fund else []
    fundamental_years = sorted(
        [
            {
                "period": str(y.get("period")),
                "revenue": y.get("total_revenue") if y.get("total_revenue") is not None else y.get("revenue"),
                "operating_income": y.get("operating_income"),
                "net_income": y.get("net_income"),
                "gross_margin_pct": y.get("gross_margin_pct"),
                "operating_margin_pct": y.get("operating_margin_pct"),
                "net_margin_pct": y.get("net_margin_pct"),
            }
            for y in raw_years
            if isinstance(y, dict) and y.get("period")
        ],
        key=lambda item: item["period"],
    )

    peers = ((fund.get("peer_comparison") or {}).get("peers") or []) if fund else []
    peer_comparison = [
        {
            "ticker": p.get("ticker"),
            "pe_ratio": p.get("pe_ratio"),
            "roe": p.get("roe"),
            "net_margin": p.get("net_margin"),
            "is_target": bool(p.get("is_target")),
        }
        for p in peers
        if isinstance(p, dict) and p.get("ticker")
    ]

    sent_block = (news.get("sentiment") or {}) if news else {}
    sentiment_counts: Optional[Dict[str, int]] = None
    if sent_block and any(
        sent_block.get(k) is not None for k in ("positive_count", "negative_count", "neutral_count")
    ):
        pos = int(sent_block.get("positive_count") or 0)
        neg = int(sent_block.get("negative_count") or 0)
        neu = int(sent_block.get("neutral_count") or 0)
        sentiment_counts = {
            "positive": pos,
            "negative": neg,
            "neutral": neu,
            "total": pos + neg + neu,
        }

    risk_analysis = (risk.get("analysis") or {}) if risk else {}
    risk_score_block = risk_analysis.get("score") or {}
    risk_pillars = [
        {
            "pillar_id": p.get("pillar_id"),
            "pillar_name": p.get("pillar_name"),
            "raw_score": p.get("raw_score"),
            "applied_weight_pct": round(float(p.get("applied_weight", 0)) * 100.0, 1)
            if p.get("applied_weight") is not None
            else None,
            "status": p.get("status"),
        }
        for p in (risk_score_block.get("pillars") or [])
        if isinstance(p, dict) and p.get("pillar_name")
    ]

    drawdown_block = ((risk_analysis.get("metrics") or {}).get("drawdown") or {}) if risk_analysis else {}
    drawdown_series = [
        {"date": str(pt.get("date")), "drawdown_pct": pt.get("drawdown_pct")}
        for pt in (drawdown_block.get("underwater_series") or [])
        if isinstance(pt, dict) and pt.get("date") is not None and pt.get("drawdown_pct") is not None
    ]

    stress_scenarios = [
        {
            "label": sc.get("label") or f"{sc.get('market_shock_pct')}% Shock",
            "market_shock_pct": sc.get("market_shock_pct"),
            "estimated_stock_impact_pct": sc.get("estimated_stock_impact_pct"),
            "status": sc.get("status"),
        }
        for sc in ((risk.get("stress_test") or {}).get("scenarios") or [])
        if isinstance(sc, dict)
    ]

    conds = ((tech.get("technical_conditions") or {}).get("conditions") or []) if tech else []
    detected_conditions = [
        {
            "condition_id": c.get("condition_id"),
            "name": c.get("name") or c.get("condition_name"),
            "category": c.get("category"),
            "is_detected": bool(c.get("is_detected") or c.get("detected")),
            "observed_value": c.get("observed_value"),
        }
        for c in conds
        if isinstance(c, dict) and (c.get("name") or c.get("condition_name"))
    ]

    ml_pf_raw = (tech.get("ml_price_forecast") or {}) if tech else {}
    ml_forecast_chart = None
    if ml_pf_raw and (ml_pf_raw.get("forecast_points") or ml_pf_raw.get("actual_series")):
        ml_forecast_chart = {
            "algorithm_name": ml_pf_raw.get("algorithm_name"),
            "model_status": ml_pf_raw.get("model_status"),
            "latest_date": ml_pf_raw.get("latest_date"),
            "latest_close": ml_pf_raw.get("latest_close"),
            "actual_series": list(ml_pf_raw.get("actual_series") or []),
            "forecast_points": list(ml_pf_raw.get("forecast_points") or []),
            "evaluations": dict(ml_pf_raw.get("evaluations") or {}),
            "message": ml_pf_raw.get("message"),
        }

    ml_sum_raw = (tech.get("ml_summary") or {}).get("tasks") or {} if tech else {}
    ml_summary_tasks = [
        {
            "task_key": tk,
            "algorithm_name": tv.get("algorithm_name"),
            "model_status": tv.get("model_status"),
            "prediction": tv.get("prediction"),
            "current_observed_state": tv.get("current_observed_state"),
            "beats_baseline": tv.get("beats_baseline"),
            "evaluation_metrics": tv.get("evaluation_metrics") or {},
            "limitation_note": tv.get("limitation_note"),
        }
        for tk, tv in ml_sum_raw.items()
        if isinstance(tv, dict)
    ]

    return {
        "price_series": price_series,
        "fundamental_years": fundamental_years,
        "peer_comparison": peer_comparison,
        "sentiment_counts": sentiment_counts,
        "overall_risk_score": risk.get("overall_risk_score") if risk else None,
        "risk_classification": risk.get("risk_classification") if risk else None,
        "risk_pillars": risk_pillars,
        "drawdown_series": drawdown_series,
        "stress_scenarios": stress_scenarios,
        "detected_conditions": detected_conditions,
        "ml_forecast": ml_forecast_chart,
        "ml_summary_tasks": ml_summary_tasks,
    }


def build_structured_report(
    supervisor_output: Union[SupervisorResearchResponse, Dict[str, Any]],
    overview_data: Optional[Dict[str, Any]] = None,
    history_data: Optional[Dict[str, Any]] = None,
) -> StructuredResearchReport:
    """
    Deterministically constructs a Module 8 StructuredResearchReport from persisted
    Module 7 Supervisor outputs, strictly separating facts, metrics, and interpretations.
    """
    resp = _as_supervisor_response(supervisor_output)
    factual = _build_factual_section(resp, overview_data=overview_data, history_data=history_data)
    calculated = _build_calculated_section(resp)
    interpretations = _build_interpretations_section(resp)
    chart_data = _build_chart_data(resp, history_data=history_data)
    sources = extract_supporting_sources(resp, overview_data=overview_data, history_data=history_data)

    raw_limitations = list((resp.final_report or {}).get("research_limitations") or [])
    if not raw_limitations:
        raw_limitations = [
            "Missing, failed, or statistically insufficient modules are marked unavailable and never fabricated."
        ]

    return StructuredResearchReport(
        task_id=resp.task_id,
        user_id=resp.user_id,
        ticker=resp.ticker,
        company_name=resp.company_name or resp.ticker,
        market=resp.market,
        period=resp.period,
        research_intent=resp.research_intent,
        report_status=resp.report_status,
        generated_at=resp.generated_at,
        factual_data=factual,
        calculated_metrics=calculated,
        ai_interpretations=interpretations,
        chart_data=chart_data,
        supporting_sources=sources,
        conflicts=list(resp.conflicts),
        missing_information=list(resp.missing_information),
        warnings=list(resp.warnings),
        data_limitations=raw_limitations,
        agent_statuses=list(resp.agent_statuses),
        research_plan=resp.research_plan,
    )


def render_report_markdown(report: StructuredResearchReport) -> str:
    """Renders a StructuredResearchReport as clean, evidence-attributed Markdown."""
    lines: List[str] = [
        f"# SAI ANALYSIS — Research Report: {report.company_name} ({report.ticker})",
        "",
        f"- **Task ID:** {report.task_id if report.task_id is not None else 'N/A'}",
        f"- **Market / Period:** {report.market} / `{report.period}`",
        f"- **Research Intent:** `{report.research_intent.value}`",
        f"- **Workflow Status:** `{report.report_status.value}`",
        f"- **Generated At:** `{report.generated_at}`",
        "",
        "---",
        "",
        "## A. Factual Data (Directly Observed)",
        "",
        "### Company Profile",
    ]
    for k, v in report.factual_data.company_profile.items():
        if v is not None:
            lines.append(f"- **{k.replace('_', ' ').title()}:** {v}")

    lines.extend(["", "### Market Telemetry"])
    for k, v in report.factual_data.market_telemetry.items():
        if v is not None:
            lines.append(f"- **{k.replace('_', ' ').title()}:** {v}")

    if report.factual_data.fundamental_facts:
        lines.extend(["", "### Observed Financial Figures"])
        for f in report.factual_data.fundamental_facts:
            unit = f" ({f.unit})" if f.unit else ""
            lines.append(f"- **{f.label}:** {f.value}{unit}")

    if report.factual_data.verified_news_and_developments:
        lines.extend(["", "### Observed News & Announcements"])
        for item in report.factual_data.verified_news_and_developments[:10]:
            pub = item.get("published_at") or "Date unavailable"
            url = item.get("url") or "No URL"
            lines.append(f"- **{item.get('title')}** ({item.get('source_type')}, {pub}) — {url}")

    lines.extend([
        "",
        "---",
        "",
        "## B. Calculated Metrics (Quantitative Engines)",
        "",
    ])

    def _emit_metrics(heading: str, items: List[CalculatedMetricItem]) -> None:
        if not items:
            return
        lines.append(f"### {heading}")
        lines.append("| Metric | Value | Status | Notes |")
        lines.append("|---|---|---|---|")
        for m in items:
            if m.value is None:
                val_str = "Unavailable"
            else:
                u = m.unit or ""
                v_s = str(m.value)
                val_str = v_s if (not u or v_s.endswith(u)) else f"{v_s}{u}"
            notes = m.notes or "—"
            lines.append(f"| {m.name} | {val_str} | {m.status} | {notes} |")
        lines.append("")

    _emit_metrics("Dataset Quality", report.calculated_metrics.dataset_quality)
    _emit_metrics("Fundamental Ratios", report.calculated_metrics.fundamental_metrics)
    _emit_metrics("Technical Indicators", report.calculated_metrics.technical_metrics)
    _emit_metrics("Quantitative Risk Metrics", report.calculated_metrics.risk_metrics)
    _emit_metrics("Hypothetical Stress Scenarios (Not Forecasts)", report.calculated_metrics.stress_scenarios)

    lines.extend([
        "---",
        "",
        "## C. AI-Generated Interpretations & Outlooks",
        "",
        f"**Executive Summary:** {report.ai_interpretations.executive_summary}",
        "",
    ])
    for item in report.ai_interpretations.items:
        tier = f" [{item.classification_or_tier}]" if item.classification_or_tier else ""
        forecast_tag = " *(Forecast Context)*" if item.is_forecast else ""
        lines.append(f"### {item.topic}{tier}{forecast_tag}")
        lines.append(item.interpretation)
        for lim in item.limitations:
            lines.append(f"- *Limitation:* {lim}")
        lines.append("")

    lines.extend(["---", "", "## Conflicting Findings", ""])
    if report.conflicts:
        for c in report.conflicts:
            lines.append(f"- **[{c.severity.value.upper()}] {c.title}:** {c.explanation} (`{c.signal_a}` vs `{c.signal_b}`)")
    else:
        lines.append("- No cross-module or filing conflicts detected.")

    lines.extend(["", "## Supporting Sources & Timestamps", ""])
    if report.supporting_sources:
        lines.append("| ID | Module | Title | Provider | URL | Published | Retrieved |")
        lines.append("|---|---|---|---|---|---|---|")
        for s in report.supporting_sources:
            lines.append(
                f"| {s.source_id} | {s.module_id} | {s.title} | {s.provider_or_organization} | "
                f"{s.url or 'N/A'} | {s.published_at or 'N/A'} | {s.retrieved_at or 'N/A'} |"
            )
    else:
        lines.append("- No supporting sources recorded.")

    lines.extend(["", "## Missing Information, Warnings & Data Limitations", ""])
    if report.missing_information:
        for m in report.missing_information:
            lines.append(f"- **Missing ({m.section} — {m.status.value}):** {m.reason}")
    for w in report.warnings:
        lines.append(f"- **Warning:** {w}")
    for lim in report.data_limitations:
        lines.append(f"- **Limitation:** {lim}")

    lines.extend([
        "",
        "---",
        "",
        "## Final Conclusion",
        "",
        report.ai_interpretations.final_conclusion,
        "",
    ])
    return "\n".join(lines)
