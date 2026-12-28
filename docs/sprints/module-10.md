# Sprint 10: Module 10 (Testing, Integration and Deployment)

**Sprint goal:** measure how good the system is, close the security gaps, and package it so it can run on a server.

**Status:** Done, except the public deployment (see the requirements review)

## Evaluation

`python -m evaluation.run` sends real research requests through the real API and measures the eight metrics of the project document. Results: [../evaluation/results.md](../evaluation/results.md), discussion: [../test-reports/module-10-test-report.md](../test-reports/module-10-test-report.md).

- **Separate calculation:** `evaluation/reference.py` computes all ratios, indicators and risk measures a second time from the provider's raw tables. It imports nothing from the agents.
- **Failures on purpose:** a wrapper around the data provider makes chosen requests fail once, several times or always.
- **Citation correctness:** numbers and headlines in the report are looked up in the data of the source they cite.

## Security

| Topic | Solution |
|---|---|
| Secrets | environment variables only; the app refuses to start in production with the example key |
| Password guessing | 8 failed logins per account or 40 per network address in 5 minutes, then a waiting time (429) |
| HTTPS | Caddy gets and renews the certificate and redirects http to https; HSTS header |
| CORS | only the addresses in `CORS_ORIGINS`; `*` is refused in production |
| Headers | content security policy, no framing, no content sniffing, no referrer |
| Logging | one line per request with number and duration, without query, headers or body |
| Unexpected errors | the user gets an error number, the details stay in the log |
| Access | a test walks through the list of all endpoints: 23 of 26 need a login, open are register, login and health |
| Container | the API does not run as root; database and API are not reachable from outside |

## Deployment

```
Browser ──https──> web (Caddy) ──┬── React files
                                 └── /api ──> api (FastAPI) ──> db (PostgreSQL)
```

`docker-compose.prod.yml` starts all three. Website and API share one address. The API updates the database tables when it starts. `scripts/smoke_test.py` checks a running installation from the outside, and CI does this on every push.

For serverless hosting, `RESEARCH_IN_BACKGROUND=false` finishes the research before the reply is sent. This takes about two seconds.

## Requirements review against the PDF

| PDF requirement (Module 10) | Where | Result |
|---|---|---|
| Test all backend API endpoints | `test_end_to_end.py` and the module tests; `docs/postman_collection.json` | Met |
| Validate calculations against independent references | `evaluation/reference.py`, Kaggle data set (Module 3), `ta` library (Module 4) | Met |
| Test agent routing and structured outputs | `test_supervisor.py` | Met |
| Test error handling and retry logic | `test_supervisor.py`, 8 failure scenarios in the evaluation | Met |
| Verify source links and citation support | citation correctness and link check | Met |
| Measure completion rate, response time, cost per report | evaluation | Met |
| Protect API keys | environment variables | Met |
| Deploy frontend, backend and database | complete Docker stack, tested locally with HTTPS; **no public address yet** | Partly met |
| HTTPS, CORS, logging, access controls | see Security | Met |

## Bugs and findings during the sprint

| # | Finding | How found | Fix |
|---|---|---|---|
| 1 | A short failure of the price request cost the report its valuation ratios, without a retry | Failures on purpose | Every download is tried twice |
| 2 | Revenue CAGR was missing when the provider lists an empty oldest year | Reading a live report | Counted from the oldest year with revenue |
| 3 | Behind a proxy all visitors would have shared one login limit | Review | `TRUST_PROXY` |
| 4 | The deployment check failed on GitHub, because port 443 is already used there | First run of the new job | `HTTP_PORT` and `HTTPS_PORT` |
| 5 | The header broke into two rows on a laptop | Final interface review | Fits on one row, long email addresses are shortened |
| 6 | "Run full research" could be pressed twice while a run was starting | Final interface review | The button is locked until the run has started |

## Final interface review

- Rebuilt for someone who sees it for the first time: the dashboard asks one question ("Which company do you want to understand?") and starts with one click on a company name.
- The four agents are introduced as four everyday questions, the same ones on every page: is the business healthy, which way is the price moving, what is in the news, how risky is it.
- A finished run starts with one plain sentence and the four answers. A card opens the analysis behind it.
- Links to every section of the report.
- A progress bar with the elapsed time while the agents work.
- Search with the keyboard: arrow keys, Enter, Escape. Tabs also follow the arrow keys.
- The open tab is part of the address, so a refresh keeps it.
- Placeholders while data loads, and a clear message with a reload button if a page breaks.
- `GET /research/{task_id}` now also returns the verdicts, the same ones as the history list.

## Known issues and limitations

1. Yahoo Finance is an unofficial source. It can change or limit requests, more likely from a cloud server than from a home connection.
2. Login limits and the data cache live in memory, so they count per server process.
3. If the server restarts during a research run, that run stays unfinished and has to be started again.
4. No real language model has been tried. The summary is written by rules.
5. Stock news is only read as headline and short summary, not as the full article.
6. There is no "forgot password" and no email confirmation.

## Future enhancements

- Licensed market data with service guarantees
- A shared store (Redis) for limits and cache, and a job queue for research
- Password reset, account deletion
- Alerts for watchlist stocks, comparison of two reports of the same stock
- Evaluation with a real language model, including the cost per report
