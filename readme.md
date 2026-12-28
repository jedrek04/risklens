# 📉 RiskLens

**A portfolio risk monitor for retail investors.** Pick your assets and weights, and RiskLens tells you how much you could lose, which days looked unusual, what the news mood is, and then explains it all in a short plain-English report.

Built end to end on Google Cloud: a nightly market-data pipeline, a Python risk API with three ML models, a React front end behind Google sign-in, and an LLM that writes the report but is **not allowed to invent numbers**.

It started as the practical part of my thesis, so there is also a full [evaluation](evaluation/README.md) that tests every model against real data and real people.

---

## What you get

| Screen | What it answers | How |
|---|---|---|
| **1. Build** | What is in my portfolio? | Search 700+ stocks, ETFs, crypto, commodities and currencies. Set weights (up to 12 assets) and model settings. |
| **2. Analyse** | How risky is it? | **GARCH(1,1)** volatility, **Monte Carlo** simulation for **VaR / CVaR** with a fan chart, **Isolation Forest** for unusual days, **FinBERT** for news sentiment. |
| **3. Report** | What does it mean in plain words? | **Gemini** writes four short sections plus recommendations. A checker verifies every number before you see it. |

### The models:

- **Value at Risk (VaR) and CVaR.** "In the worst 5% of cases you lose at least X, and on average Y." Volatility per asset comes from GARCH, then 10,000 (default) correlated price paths are simulated for your chosen horizon (1 to 90 days).
- **Anomaly detection.** An Isolation Forest looks at returns, 5- and 20-day volatility and volume, and flags days that don't look like the recent past. It is always trained only on days *before* the one it scores, so there is no peeking at the future.
- **News sentiment.** Last 7 days of headlines per asset (from GNews), filtered for relevance, scored positive / neutral / negative by FinBERT. Fewer than 10 headlines? The result is marked `low_confidence` instead of pretending.
- **The report.** Gemini only sees a fact sheet built from the results. Every number in its draft is checked against that sheet. If one doesn't match, or the text uses internal field names, or it is too long, the draft is rejected and rewritten once. A disclaimer is always attached.

---

## How it fits together

```mermaid
flowchart LR
    Y[Yahoo Finance] -->|nightly 01:00| P[Cloud Run Job<br/>market-data-load]
    P --> BQ[(BigQuery<br/>market_prices_raw)]

    U[Browser<br/>React + Google sign-in] --> G[risklens-web<br/>gateway, public]
    G -->|checks allowed_users| FS[(Firestore)]
    G -->|service identity| A[risklens-api<br/>FastAPI, private]

    A --> BQ
    A --> N[GNews] --> F[FinBERT]
    A --> M[Gemini on Vertex AI]
```

Two Cloud Run services and one job:

| Part | Folder | Job |
|---|---|---|
| **Pipeline** | [backend/app/pipeline](backend/app/pipeline) | Downloads prices, stages them in BigQuery, `MERGE`s into the main table. Runs every night. |
| **API** (private) | [backend/app](backend/app) | The risk engine: `/risk/portfolio`, `/risk/anomalies`, `/risk/sentiment`, `/risk/report`. |
| **Gateway** (public) | [backend/gateway](backend/gateway) | Serves the React site, verifies the Firebase sign-in, checks the email against an allow-list, and forwards `/api` calls to the API. |
| **Frontend** | [frontend](frontend/README.md) | The React app. |
| **Evaluation** | [evaluation](evaluation/README.md) | Notebooks that test the models. |

**Why a gateway?** The API has no public access at all. Only the gateway's service account can call it, and the gateway only lets signed-in people from the allow-list through.

---

## Project layout

```
backend/
  app/
    main.py              FastAPI app
    routers/             risk, sentiment, report endpoints
    services/
      market_data/       ticker universe + yfinance fetcher
      risk/              returns, GARCH, Monte Carlo, Isolation Forest
      sentiment/         GNews client, filters, FinBERT, BigQuery cache
      report/            fact sheet, Gemini writer, number verification
    pipeline/            nightly data load + data-quality report
  gateway/               auth, allow-list, proxy, static hosting
frontend/                React + Vite app
evaluation/              thesis notebooks, inputs and results
tests/                   pytest suite (no cloud needed)
scripts/                 helper scripts
deploy.py                build + deploy to Cloud Run
```

---

## Run it

You need **Python 3.12**. Run everything from the repo root.

### 1. Tests (no cloud needed)

```bash
python3.12 -m venv venv && source venv/bin/activate
pip install -r requirements.txt -r requirements-pipeline.txt -r requirements-gateway.txt pytest

pytest                # fast unit + API tests
pytest -m slow        # also runs the real FinBERT model (downloads it)
```

### 2. API locally

The API reads prices from BigQuery and uses Gemini on Vertex AI, so you need your own Google Cloud project and `gcloud auth application-default login`.

```bash
# .env
PROJECT_ID=your-project-id
GNEWS_API_KEY=your-gnews-key

uvicorn backend.app.main:app --reload
```

Try it:

```bash
curl -X POST http://localhost:8000/risk/portfolio \
  -H "Content-Type: application/json" \
  -d '{"portfolio": [{"ticker": "SPY", "weight": 0.6}, {"ticker": "BTC-USD", "weight": 0.4}],
       "days": 365, "horizon": 10, "n_sim": 10000}'
```

Against the deployed (private) API, add `-H "Authorization: Bearer $(gcloud auth print-identity-token)"`.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev     # http://localhost:5173
```

More in the [frontend README](frontend/README.md).

### 4. Other commands

```bash
python -m backend.app.pipeline.quality   # data-quality report on the BigQuery table
python scripts/export_tickers.py         # regenerate the frontend asset list
```

---

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `PROJECT_ID` | `risklens-498721` | Google Cloud project |
| `DATASET` / `PRICE_TABLE` | `market_data` / `market_prices_raw` | Where prices live |
| `NEWS_TABLE` / `NEWS_FETCH_TABLE` | `news_headlines` / `news_fetches` | Headline cache |
| `GNEWS_API_KEY` | none | Locally in `.env`, in the cloud from Secret Manager (`gnews-api-key`) |
| `GEMINI_MODEL` / `GEMINI_LOCATION` | `gemini-3.8-flash` / `global` | Report writer |

---

## Deploy

```bash
python deploy.py api        # risklens-api (private Cloud Run service)
python deploy.py pipeline   # market-data-load (Cloud Run Job)
python deploy.py web        # React site + gateway -> risklens-web (public)
```

Each command builds the image with Cloud Build and updates the service. Region is `europe-west1`.

Backfill history manually:

```bash
gcloud run jobs execute market-data-load --region europe-west1 --args="--days,3700"
```

### Who can get in

`risklens-web` is public, but every `/api` call needs a Google sign-in **and** an email that exists as a document in the Firestore collection `allowed_users` (document id = the email in lowercase).

```bash
python -c "from google.cloud import firestore; firestore.Client(project='risklens-498721').collection('allowed_users').document('name@gmail.com').set({'note': 'tester'})"
```

> 💡 Changes take effect within a minute. To remove someone, delete their document.

---

## Tech stack

**Backend:** Python 3.12, FastAPI, pandas, NumPy, `arch` (GARCH), scikit-learn (Isolation Forest), PyTorch + Transformers (FinBERT), Google GenAI SDK (Gemini)
**Data and cloud:** BigQuery, Cloud Run (services + jobs), Cloud Scheduler, Cloud Build, Secret Manager, Firestore, Firebase Auth, Vertex AI
**Frontend:** React 19, Vite, Vitest, plain CSS
**Data sources:** Yahoo Finance (`yfinance`), GNews

---

## Evaluation

The models were tested against real history and real people. Short version of what was measured:

1. **Anomalies:** does the Isolation Forest warn earlier than a plain volatility threshold, on five historical market events?
2. **VaR:** do the forecasts hold up in a backtest (Kupiec and conditional-coverage tests)?
3. **Sentiment:** how often does FinBERT agree with a human on 200 real headlines?
4. **Reports:** do readers find the written report clearer than the raw numbers, and how many of its sentences are actually correct?

Notebooks, data and results are in [evaluation](evaluation/README.md).

---

## Disclaimer

RiskLens is a research project. Its output is not financial advice, and model estimates can be wrong.
