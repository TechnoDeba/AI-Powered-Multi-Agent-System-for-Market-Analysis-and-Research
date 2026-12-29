# AlphaAgent: AI-Powered Multi-Agent Stock Research & Analysis Platform

> **Infosys Springboard Virtual Internship Project**  
> A production-ready, full-stack multi-agent equity research platform combining live market feeds, LangGraph orchestration, fundamental & technical analysis, news sentiment intelligence, risk modeling, and downloadable PDF/Markdown research reports.

---

## 📌 Project Overview

**AlphaAgent** is an end-to-end **AI-Powered Multi-Agent Stock Research Analyst** built with **FastAPI**, **LangGraph**, **PostgreSQL**, and **React + Vite + Plotly**. Users can search any publicly traded company across **NSE, BSE, NASDAQ, and NYSE**, run specialized autonomous agents on 100% live Yahoo Finance feeds, inspect cross-agent contradictions, and export citation-backed PDF/Markdown reports.

---
<img width="1837" height="837" alt="Screenshot 2026-11-14 231137" src="https://github.com/user-attachments/assets/94f8b631-c554-4d22-bebc-97d361485403" />
<img width="1886" height="866" alt="Screenshot 2026-11-14 231254" src="https://github.com/user-attachments/assets/92ff8035-adac-415b-87fe-cf2e7ac5f507" />

---

## 🚀 Complete Module Architecture (Modules 1 – 10)

### 1. User Authentication & Research Workspace (Module 1)
- **Bcrypt + JWT Authentication:** Stateless HS256 JWT tokens, 5-point password complexity validation, interactive strength meter, and Google Identity Services (`OAuth 2.0`).
- **7-Table PostgreSQL Schema:** `users`, `user_preferences`, `saved_stocks`, `research_tasks`, `agent_results`, `source_documents`, and `research_reports`.

### 2. Stock Search & Market Data Collection (Module 2)
- **Dynamic Company & Ticker Search:** Live `yf.Search` lookup across NSE (`.NS`), BSE (`.BO`), NASDAQ, and NYSE.
- **OHLCV Validation (`validate_and_clean_ohlcv`):** Automatically cleans duplicate dates, missing `NaN` rows, and inconsistent candles.
- **Financial Statements & Interactive Charts:** Income Statement, Balance Sheet, Cash Flow, and Plotly OHLCV + Volume Histogram.

### 3. Fundamental Analysis Agent (Module 3)
- Computes Trailing P/E, P/B, ROE, Net/Operating Margins, Debt-to-Equity, Current Ratio, and YoY Revenue/Earnings growth.
- Multi-year historical performance comparison, dynamic peer benchmarking, quantitative score breakdown, and missing-data audit.

### 4. Technical Analysis Agent (Module 4)
- Uses a 2-year lookback window to compute **SMA (20, 50, 200)**, **EMA (12, 26, 50)**, **Golden/Death Cross**, **Wilder's RSI (14)**, **MACD (12, 26, 9)**, **Bollinger Bands (20, 2σ)**, Annualized Volatility, and Return Distribution Histogram.
- Predefined condition matrix with interactive Plotly subplots and mandatory non-prediction disclaimer.

### 5. News & Sentiment Analysis Agent (Module 5)
- Retrieves live Yahoo Finance headlines with strict ticker/company relevance filtering and timestamp parsing.
- Word-boundary sentiment classification (`POSITIVE`, `NEGATIVE`, `NEUTRAL`, polarity `-1.0` to `+1.0`), corporate event categorization (*Earnings, M&A, Regulatory, Expansion, Dividends, Analyst*) with *"Why It Matters"* insights, conflicting-report detection, and speculative-language audit.

### 6. Risk Analysis Agent (Module 6)
- Computes Historical Volatility (daily & annualized), Maximum Drawdown + Underwater Curve, Financial & Sector-Related Risks, and Cross-Agent Conflict Detection.
- Audits missing/outdated information, scores combined research reliability (`0–100`), and models volatility-calibrated **Bull / Base / Bear** scenarios.

### 7. Supervisor Agent & LangGraph Orchestration (Module 7)
- Built on **LangGraph `StateGraph`** (`SupervisorState` with conditional routing edges).
- Plans dynamic research steps, validates every agent output against Pydantic schemas, executes bounded retries (`max_retries=2`), marks unavailable feeds honestly without fabricating data, and persists `AgentResult` & `SourceDocument` rows to PostgreSQL.

### 8. AI-Powered Research Report Generation (Module 8)
- Consolidates all 4 agents into an 8-section research dossier clearly separating **`[FACTUAL DATA]`**, **`[CALCULATED METRICS]`**, and **`[AI INTERPRETATION]`**.
- Exports directly to styled **A4 PDF** (`reportlab`) and **Markdown (`.md`)** with source links, timestamps, conflicts, and limitations.

### 9. Dashboard, Saved Reports & History (Module 9)
- Unified sidebar workspace with live Watchlist, Research Task History, Saved Consolidated Reports (`research_reports`), and 1-click `.md` / `.pdf` re-export.

### 10. Testing, Evaluation Metrics & Deployment (Module 10)
- **Live Evaluation Metrics (`/api/agents/evaluation-metrics`):** Computes Task Completion Rate, Agent Reliability, Citation Coverage, Average Latency, and Operational Cost (`$0.00`).
- **Automated Test Suite (`pytest`):** 15 unit, schema, mathematical, LangGraph retry, PDF export, and FastAPI `TestClient` integration tests.
- **Docker & CI/CD:** Production `Dockerfile`s, Nginx SPA + `/api/` reverse proxy, `docker-compose.yml`, `.env.example`, and GitHub Actions CI.

---

## 🏗️ Technology Stack

| Layer | Technologies Used |
| :--- | :--- |
| **Backend & Orchestration** | Python 3.10+, FastAPI, Pydantic v2, LangGraph |
| **Database & ORM** | PostgreSQL 16/18, SQLAlchemy 2.0, Psycopg2-binary |
| **Security & Auth** | Passlib, Bcrypt, Python-Jose (JWT), Google Identity Services |
| **Financial Data & Export** | Yahoo Finance (`yfinance`), Pandas, NumPy, ReportLab (PDF) |
| **Frontend & Charts** | React 19, Vite, Tailwind CSS v4, Plotly.js, Lucide React |
| **Testing & DevOps** | Pytest, FastAPI TestClient, Docker, Docker Compose, Nginx, GitHub Actions |

---

## 📁 Repository Structure

```
├── .github/workflows/
│   └── ci.yml                       # GitHub Actions CI (pytest + vite build)
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── base_agent.py        # Shared base agent contract
│   │   │   ├── fundamental_agent.py # Module 3: Fundamental Analysis Agent
│   │   │   ├── technical_agent.py   # Module 4: Technical Analysis Agent
│   │   │   ├── news_agent.py        # Module 5: News & Sentiment Agent
│   │   │   ├── risk_agent.py        # Module 6: Risk Analysis Agent
│   │   │   ├── orchestrator.py      # Module 7: LangGraph Supervisor Agent
│   │   │   └── report_agent.py      # Module 8: Report Generation + PDF/MD Export
│   │   ├── routers/
│   │   │   ├── agents.py            # /api/agents/* endpoints + evaluation metrics
│   │   │   ├── auth.py              # /api/auth/* (Register, Login, Google OAuth)
│   │   │   ├── market.py            # /api/market/* (Quotes, history, tape)
│   │   │   ├── preferences.py       # /api/preferences
│   │   │   ├── research.py          # /api/research/* (Tasks & saved reports)
│   │   │   ├── stock_routes.py      # /api/stocks/* (Search, OHLCV, financials)
│   │   │   └── watchlist.py         # /api/watchlist CRUD
│   │   ├── services/
│   │   │   └── market_data.py       # Live Yahoo Finance & OHLCV validation
│   │   ├── utils/
│   │   │   └── time_series_analysis.py
│   │   ├── auth.py                  # JWT & bcrypt utilities
│   │   ├── config.py                # Environment configuration
│   │   ├── database.py              # SQLAlchemy engine & session
│   │   ├── main.py                  # FastAPI entrypoint, CORS & logging
│   │   ├── models.py                # PostgreSQL ORM models (7 tables)
│   │   └── schemas.py               # Pydantic schemas
│   ├── tests/
│   │   ├── test_api_integration.py  # FastAPI TestClient integration tests
│   │   ├── test_fundamental_agent.py
│   │   ├── test_news_agent.py
│   │   ├── test_report_agent.py
│   │   ├── test_risk_agent.py
│   │   ├── test_supervisor_agent.py
│   │   └── test_technical_agent.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── FundamentalAnalysisView.jsx
│   │   │   ├── FundamentalChart.jsx
│   │   │   ├── Navbar.jsx
│   │   │   ├── NewsSentimentView.jsx
│   │   │   ├── ResearchReportView.jsx
│   │   │   ├── RiskAnalysisView.jsx
│   │   │   ├── StockAnalyticsHub.jsx
│   │   │   ├── StockPriceChart.jsx
│   │   │   ├── SupervisorView.jsx
│   │   │   └── TechnicalAnalysisView.jsx
│   │   ├── context/
│   │   │   ├── AuthContext.jsx
│   │   │   └── ThemeContext.jsx
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Home.jsx
│   │   │   ├── Login.jsx
│   │   │   └── Register.jsx
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── Dockerfile
│   ├── nginx.conf                   # SPA routing & /api/ reverse proxy
│   ├── package.json
│   └── vite.config.js
├── .env.example                     # Environment variable template
├── .gitignore
├── docker-compose.yml               # PostgreSQL + FastAPI + Nginx React stack
└── README.md
```

---

## ⚙️ Quick Start (Local Development or Docker)

### Option A: Docker Compose (Recommended for Production)
```bash
cp .env.example .env
docker compose up --build -d
```
- **Frontend UI:** `http://localhost:5173`
- **Backend API & Docs:** `http://localhost:8000/docs`

### Option B: Local Development
1. **PostgreSQL:** Create database `stock_research_db` on port `5432` (tables auto-initialize on startup).
2. **Backend:**
   ```bash
   cd backend
   pip install -r requirements.txt
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. **Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. **Run Automated Tests:**
   ```bash
   cd backend
   pytest tests/ -v
   ```

---

## 🌐 Core API Endpoints

| Method | Endpoint | Description | Auth |
| :--- | :--- | :--- | :---: |
| `GET` | `/api/health` | Service health check | No |
| `POST` | `/api/auth/register` | Register user with strong password policy | No |
| `POST` | `/api/auth/login` | Authenticate & receive JWT token | No |
| `GET` | `/api/stocks/search?q=...` | Dynamic live ticker/company search | No |
| `GET` | `/api/agents/fundamental` | Run Fundamental Analysis Agent | No |
| `GET` | `/api/agents/technical` | Run Technical Analysis Agent | No |
| `GET` | `/api/agents/news` | Run News & Sentiment Agent | No |
| `GET` | `/api/agents/risk` | Run Risk Analysis Agent | No |
| `GET` | `/api/agents/analyze-all` | Run LangGraph Supervisor pipeline | No |
| `GET` | `/api/agents/report` | Generate consolidated 8-section report | No |
| `GET` | `/api/agents/report/export/pdf` | Download styled A4 PDF report | No |
| `GET` | `/api/agents/report/export/markdown` | Download Markdown (`.md`) report | No |
| `GET` | `/api/agents/evaluation-metrics` | Live PostgreSQL evaluation metrics | No |
| `GET` | `/api/research/reports` | List user saved reports from PostgreSQL | **JWT** |
| `GET/POST/DELETE` | `/api/watchlist` | Manage user saved watchlist | **JWT** |

---

## 👩‍💻 Author & Acknowledgements

- **Student:** M. Vaishnavi
- **Mentorship & Program:** Infosys Springboard Virtual Internship
- **Project Domain:** AI-Powered Multi-Agent Stock Research and Analysis
