# Evaluation results

Written by `python -m evaluation.run` on 2026-12-28 13:00 UTC. 8 real stocks, period 1Y.

| Metric | Result | Meaning |
|---|---|---|
| 1 Calculation accuracy | 100.0% (288 of 288) | recalculated from the raw data, equal to 6 digits |
| 2 Citation coverage | 100.0% (130 of 130) | facts and calculations with a source |
| 3 Citation correctness | 100.0% (563 of 563) | numbers and headlines found in the cited source |
| 4 Agent completion rate | 96.9% (31 of 32) | 7 of 8 research tasks completed |
| 5 Error recovery | 100.0% (8 of 8) | failures caused on purpose, handled as designed |
| 6 Response time | median 1.7 s, slowest 3.1 s | whole research task, nothing cached |
| 7 Operational cost | 0.00 per report | no paid service; see below |
| 8 Report completeness | 97.9% (47 of 48) | required sections present |

## Per stock

| Stock | Market | Status | Time | Numbers equal | Citations supported | Sections |
|---|---|---|---|---|---|---|
| INFY | NSE | completed | 1.5 s | 37/37 | 68/68 | 6/6 |
| RELIANCE | NSE | completed | 1.9 s | 37/37 | 68/68 | 6/6 |
| HDFCBANK | NSE | completed | 1.6 s | 33/33 | 64/64 | 6/6 |
| TCS | BSE | partial | 1.4 s | 37/37 | 65/65 | 5/6 |
| AAPL | NASDAQ | completed | 2.2 s | 37/37 | 81/81 | 6/6 |
| MSFT | NASDAQ | completed | 1.5 s | 37/37 | 78/78 | 6/6 |
| JPM | NYSE | completed | 3.1 s | 33/33 | 74/74 | 6/6 |
| KO | NYSE | completed | 1.8 s | 37/37 | 65/65 | 6/6 |

## Citation checks

| What was compared with the source | Supported |
|---|---|
| closing price | 100.0% (16 of 16) |
| headlines | 100.0% (30 of 30) |
| indicators | 100.0% (80 of 80) |
| ratios | 100.0% (112 of 112) |
| reported figures | 100.0% (99 of 99) |
| risk measures | 100.0% (96 of 96) |
| source numbers exist | 100.0% (130 of 130) |

Source links (71 different): 2 no answer, 58 opens, 11 refuses programs.

## Failures caused on purpose

Every download is tried twice, and the Supervisor runs a failed agent up to three times.

| Failure | Result | What happened | As designed |
|---|---|---|---|
| Every kind of request fails once (AAPL) | completed | agent attempts: one each; report with 6 of 6 sections | yes |
| Statements fail three times (AAPL) | completed | agent attempts: fundamental 2; report with 6 of 6 sections | yes |
| Prices fail five times (AAPL) | completed | agent attempts: one each; report with 6 of 6 sections | yes |
| Statements stay unavailable (AAPL) | partial | agent attempts: fundamental 3; report with 5 of 6 sections | yes |
| News stays unavailable, SEC filings still work (AAPL) | completed | agent attempts: one each; report with 6 of 6 sections | yes |
| News stays unavailable, no second source (INFY) | partial | agent attempts: news 3; report with 5 of 6 sections | yes |
| Yahoo is down, SEC filings still work (AAPL) | partial | agent attempts: fundamental 3, technical 3, risk 3; report with 1 of 6 sections | yes |
| Yahoo is down, no second source (INFY) | failed | agent attempts: fundamental 3, news 3, technical 3, risk 3; report with 0 of 6 sections | yes |

## Cost

Yahoo Finance and SEC EDGAR are free and the summary is written by rules, so a report costs nothing per run. With a language model switched on, the summary request would send about 194 tokens (776 characters, 4 per token) and receive about 200, once or twice per report. This is an estimate; no real model was used.
