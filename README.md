# MarketMind AI

### AI-Powered Multi-Agent System for Stock Market Analysis & Research

MarketMind AI is an intelligent stock research platform designed to simplify financial market analysis through AI-powered agents, machine learning models, and automated research workflows.

The platform combines technical analysis, fundamental analysis, news sentiment, peer comparison, stock prediction, and risk assessment to generate comprehensive stock research reports.

---

## Overview

MarketMind AI uses a multi-agent architecture to analyze stocks from multiple perspectives. Each specialized agent performs a dedicated analytical task, while a supervisor coordinates the workflow and consolidates the results into a unified research report.

The goal is to make complex financial research more structured, accessible, and data-driven.

## Key Features

### Multi-Agent Stock Research

- **Technical Analysis:** Evaluates price movements, technical indicators, and historical market trends.
- **Fundamental Analysis:** Examines financial performance, company fundamentals, and valuation-related metrics.
- **News Sentiment Analysis:** Uses FinBERT-based NLP to assess financial news sentiment.
- **Peer Comparison:** Identifies comparable companies and evaluates relative performance.
- **Stock Prediction:** Uses machine learning models to generate experimental price forecasts.
- **Risk Analysis:** Evaluates volatility, maximum drawdown, beta, and other financial risk indicators.

### Machine Learning & AI

- FinBERT-based financial sentiment analysis.
- Machine learning-powered stock prediction.
- Experimental ML volatility forecasting.
- ML-based risk classification.
- Historical market data analysis.

### Research Reports

- Consolidated stock research reports.
- Historical stock performance visualizations.
- Risk and volatility analysis.
- Agent execution status and workflow timing.
- Exportable research reports.

### Research Management

- User authentication and protected access.
- Saved research history.
- Background research task execution.
- Persistent research results.

## Technology Stack

| Component         | Technologies                       |
| ----------------- | ---------------------------------- |
| Frontend          | React, Vite, JavaScript, CSS       |
| Backend           | Python, FastAPI                    |
| Database          | PostgreSQL, SQLAlchemy             |
| AI Orchestration  | LangGraph                          |
| NLP               | FinBERT, Hugging Face Transformers |
| Machine Learning  | Scikit-learn                       |
| Data Processing   | Pandas, NumPy                      |
| Authentication    | JWT, bcrypt                        |
| Visualization     | Recharts                           |
| API Communication | Axios                              |

## System Architecture

The research workflow follows a supervisor-based multi-agent architecture.

1. A user submits a stock research request.
2. The supervisor prepares the research task and collects stock market data.
3. Technical, fundamental, and news sentiment agents perform their analyses.
4. Peer comparison and stock prediction are executed.
5. The risk analysis agent evaluates financial and market risks.
6. The supervisor consolidates the outputs into a comprehensive research report.
7. Results are saved and made available through the frontend.

## Project Structure

```text
MarketMind-AI/
│
├── backend/
│   ├── agents/
│   ├── routes/
│   ├── services/
│   ├── models/
│   ├── migrations/
│   └── main.py
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── styles/
│   └── package.json
│
├── README.md
└── .gitignore
```

## Getting Started

### Prerequisites

Make sure you have the following installed:

- Python 3.10+
- Node.js and npm
- PostgreSQL
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/springboardmentor23232a-eng/AI-Powered-Multi-Agent-System-for-Market-Analysis-and-Research.git

cd AI-Powered-Multi-Agent-System-for-Market-Analysis-and-Research
```

### 2. Backend Setup

```bash
cd backend

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

Configure your environment variables and PostgreSQL database connection using your local environment configuration.

Start the backend:

```bash
uvicorn main:app --reload
```

Backend API:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend

npm install
npm run dev
```

The Vite development server will display the local frontend URL in your terminal.

## Important Notes

- Stock market data availability depends on the configured data providers.
- Machine learning predictions are experimental estimates, not guaranteed outcomes.
- Financial analysis and risk metrics are informational and should not be treated as investment recommendations.
- Some analytical results may be unavailable when source data is incomplete.

## Future Enhancements

- Enhanced model evaluation and prediction reliability.
- Additional financial datasets and market coverage.
- Improved research workflow observability.
- Expanded analytical visualizations.
- Further optimization of multi-agent execution.

## Author

**Debajit Pramanick**

GitHub: [TechnoDeba](https://github.com/TechnoDeba)

## License

This project is currently maintained as a development project. Licensing terms can be added when a license is selected.
