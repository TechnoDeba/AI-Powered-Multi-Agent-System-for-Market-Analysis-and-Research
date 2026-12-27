/**
 * riskService.js
 * Frontend API client for Module 6: Risk Analysis Agent.
 * Uses existing HTTP-only cookie / Bearer authentication with AbortController support.
 */

const RISK_API_BASE = '/api/risk';

export const cleanTicker = (ticker) => (ticker || '').trim().toUpperCase();

async function riskApiGet(url, signal) {
  const res = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    credentials: 'include',
    signal,
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const err = new Error(errBody.detail || `Risk analysis request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }

  return await res.json();
}

/**
 * Fetches full quantitative risk metrics, composite score, explanation & cross-module context.
 */
export async function fetchRiskAnalysis(
  ticker,
  {
    period = '1y',
    benchmark = '',
    confidence = 95,
    riskFreeRate = '',
    includeContext = true,
    signal,
  } = {}
) {
  const sym = cleanTicker(ticker);
  if (!sym) throw new Error('Stock ticker symbol is required.');

  const params = new URLSearchParams({
    period: String(period),
    confidence: String(confidence),
    include_context: String(Boolean(includeContext)),
  });
  if (benchmark && benchmark.trim()) {
    params.set('benchmark', benchmark.trim().toUpperCase());
  }
  if (riskFreeRate !== '' && riskFreeRate !== null && riskFreeRate !== undefined) {
    params.set('risk_free_rate', String(riskFreeRate));
  }

  return await riskApiGet(`${RISK_API_BASE}/${encodeURIComponent(sym)}/analyze?${params.toString()}`, signal);
}

/**
 * Fetches deterministic hypothetical shock scenarios (-5%, -10%, -20%) & historical extremes.
 */
export async function fetchStressTest(
  ticker,
  {
    period = '1y',
    benchmark = '',
    riskFreeRate = '',
    signal,
  } = {}
) {
  const sym = cleanTicker(ticker);
  if (!sym) throw new Error('Stock ticker symbol is required.');

  const params = new URLSearchParams({ period: String(period) });
  if (benchmark && benchmark.trim()) {
    params.set('benchmark', benchmark.trim().toUpperCase());
  }
  if (riskFreeRate !== '' && riskFreeRate !== null && riskFreeRate !== undefined) {
    params.set('risk_free_rate', String(riskFreeRate));
  }

  return await riskApiGet(`${RISK_API_BASE}/${encodeURIComponent(sym)}/stress-test?${params.toString()}`, signal);
}
