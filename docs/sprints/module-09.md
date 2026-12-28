# Sprint 9: Module 9 (Dashboard and Research History)

**Sprint goal:** one place to start research, follow it, read the results with charts, and find every earlier run again.

**Status:** Done

## What was built

| Page | Content |
|---|---|
| Dashboard `/` | Five figures (runs, running, reports, stocks, gaps), new research, watchlist with a Research button, the latest runs, preferences |
| Stock `/stocks/NSE/INFY` | Prices, fundamentals, technical, news and risk with today's data, plus a link to earlier research on this stock |
| Run `/research/12` | Tabs: Report, Fundamentals, Technical, News, Risk, How it ran |
| History `/history` | Every run with its verdicts and risk score, filters, pages, PDF and Markdown buttons |

**Live or saved:** the analysis panels are the same components on both pages. On a stock page they load the current analysis. On a run page they get the `taskId` and show what was saved with that run, so an old report and its charts always belong together.

## API changes

| Endpoint | Change |
|---|---|
| `GET /research/history` | filters `ticker`, `status`, `with_report`; each line has company, verdicts, risk score and duration |
| `GET /research/overview` | new: the figures at the top of the dashboard |

The history reads single fields out of the saved JSON inside the database. A page of 20 runs does not load 20 complete analyses with their chart data.

## Requirements review against the PDF

| PDF requirement (Module 9) | Where | Result |
|---|---|---|
| Stock search interface | search box on every page | Met |
| Research task status | dashboard and history (refresh every 3 s while something runs), live progress on the run page | Met |
| Stock price and indicator charts | stock page, Technical tab | Met |
| Fundamental analysis dashboard | Fundamentals tab | Met |
| News summary and source links | News tab | Met |
| Risk analysis section | Risk tab | Met |
| Consolidated research report | Report tab | Met |
| Saved stocks and watchlists | dashboard | Met |
| Previous research reports | history page, "Earlier research" on the stock page | Met |
| PDF or Markdown export | run page and every history line | Met |

## Design decisions

| Decision | Reason |
|---|---|
| Filters are part of the address (`/history?q=INFY&status=completed`) | Back button, reload and bookmarks work |
| One table component for dashboard and history | Both show a run in the same way |
| Refresh only while a run is active | No useless requests from an open tab |

## Bugs and findings during the sprint

| # | Finding | Fix |
|---|---|---|
| 1 | The company name was empty when research was started with a ticker | It is read from the saved report |

## Known issues and limitations

1. The history can be filtered but not sorted by a column.
2. On a phone the table scrolls sideways.
