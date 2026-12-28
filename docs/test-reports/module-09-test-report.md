# Module 9 test report

**Date:** 2026-12-28
**Overall result:** 12/12 history tests (4 new) and 44/44 frontend tests (36 + 8 new) passed, ESLint and the production build passed, browser check passed.

How to re-run: `pytest tests/test_research_history.py` in `backend`, `npm test` in `frontend`.

## 1. API (`test_research_history.py`, new tests)

| Test | Expected | Status |
|---|---|---|
| Main results | company, verdicts, risk score and duration of each run | Pass |
| Missing analysis | its verdict is empty, the others are there | Pass |
| Filters | ticker, status and "with report" alone and together; wrong status gives 422 | Pass |
| Overview | right counts, only the user's own runs | Pass |

## 2. Frontend (`dashboard.test.jsx`, 8 tests)

Figures and latest runs, automatic refresh while a run is active, research from the watchlist, history filters and pages, downloads from the table, saved analyses on the run page, and the link from the stock page. All pass.

## 3. Browser check with real data (INFY, JPM, AAPL)

| Check | Status |
|---|---|
| Dashboard figures match the three runs | Pass |
| Report, Technical and Risk tabs of a finished run show the saved data with charts | Pass |
| History filtered by address `?q=jp` | Pass |
| Width 375 px: no sideways scrolling of the page, only of the table | Pass |
| Console errors | none |
