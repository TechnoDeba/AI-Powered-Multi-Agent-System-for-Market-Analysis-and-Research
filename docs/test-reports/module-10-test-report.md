# Module 10 test report

**Date:** 2026-12-28
**Overall result:** 399/399 backend tests and 52/52 frontend tests passed, ESLint and the production build passed, the Docker stack passed all 14 outside checks.

## 1. The eight metrics (8 real stocks)

Complete tables: [../evaluation/results.md](../evaluation/results.md). Re-run: `python -m evaluation.run` in `backend`.

| Metric | Result |
|---|---|
| Calculation accuracy | 288 of 288 numbers equal to the separate calculation |
| Citation coverage | 130 of 130 facts and calculations have a source |
| Citation correctness | 563 of 563 checks supported by the cited source |
| Agent completion rate | 31 of 32 agents, 7 of 8 research tasks |
| Error recovery | 8 of 8 failures handled as designed |
| Response time | median 1.7 s, slowest 3.1 s (1.4 s and 2.3 s with nothing else running) |
| Operational cost | 0 per report |
| Report completeness | 47 of 48 sections |

**The one gap:** Yahoo had no story from the last 30 days that names TCS. The News Agent then reports "unavailable" instead of using unrelated stories, and the run is marked as partial.

**What the numbers do not say:**

- "Accuracy" means that the formulas are applied correctly. If Yahoo's data is wrong, both calculations are wrong.
- "Citation correctness" compares numbers and headlines. It does not judge whether an article is true.
- 12 of 71 source links refuse automatic requests, so they could not be checked by the program. None was reported as missing.
- Response times are from one computer with one user. The language model cost is an estimate.

**First run:** it showed 7 differences, all in P/E. The app was right: the reference did not know the documented fallback for a missing EPS (profit divided by shares). Two expectations about failures were also corrected, because SEC filings still work when Yahoo is down.

## 2. New automated tests

| File | Covers |
|---|---|
| `test_end_to_end.py` | every endpoint without a login and with a forged token; the complete journey from registration to deletion with a failure in between; a second user sees nothing |
| `test_hardening.py` | login limits, headers, error answers, log without personal data, production settings |
| `test_reference.py` | agents against the separate calculation, offline |
| `test_market_service.py` (2 new) | second try after a failed download |

## 3. Deployment check

`docker-compose.prod.yml` on one computer with PostgreSQL and HTTPS (certificate made by Caddy for localhost), `scripts/smoke_test.py --research`:

| Check | Status |
|---|---|
| Health, security headers, HTTPS, redirect from http | Pass |
| Website, also when a page like `/history` is opened directly | Pass |
| Closed without login; register, login, save a stock, dashboard | Pass |
| Research on Apple: completed after 4 s, PDF and Markdown | Pass |
| Charts in the browser under the content security policy | Pass, nothing blocked |

**Not covered:** a public server with a real domain, many users at the same time, a real language model.
