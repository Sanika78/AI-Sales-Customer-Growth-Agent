# GrowthPilot — AI Sales & Customer Growth Agent

GrowthPilot is a hackathon-ready commerce intelligence platform. It turns customer data into RFM-style segments, purchase/churn signals, hybrid product recommendations, personalized offers, and a concise next best action from the **GrowthPilot** agent.

## What it demonstrates

`Customer data → behavioral features → predictions + segmentation → recommendations + offer policy → GrowthPilot action → campaign/dashboard`

- A seeded SQLite commerce dataset: 650 customers, 72 products, thousands of orders and engagement events.
- Derived dashboard analytics (no static dashboard numbers), revenue trend, segments, churn and propensity distributions.
- Deterministic, explainable local intelligence that works without an API key. The architecture is intentionally isolated in `backend/app/services/intelligence.py` for an OpenAI-backed response layer later.
- Demo authentication, customer 360 pages, local analytics chat assistant, action approval workflow, and simulated campaigns.

## Project structure

```text
backend/                 FastAPI, SQLAlchemy models, seed/intelligence services
  app/main.py            REST API and application entrypoint
  app/utils/seed.py      database/data bootstrapper
  app/services/          predictions, recommendations and GrowthPilot agent
frontend/                Vite + React + TypeScript SaaS dashboard
data/ models/            reserved for database/model artifacts
docker-compose.yml       one-command local containers
```

## Local setup

Prerequisites: Python 3.11+ and Node 20+.

```bash
copy .env.example .env
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.utils.seed
uvicorn app.main:app --reload
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The API documentation is at `http://localhost:8000/docs`.

Demo login: `demo@growthpilot.ai` / `demo123`.

## Docker

```bash
docker compose up --build
```

## Key API endpoints

- `GET /api/analytics/overview`, `/revenue`, `/segments`, `/distributions`
- `GET /api/customers`, `/api/customers/{customer_id}`
- `GET /api/customers/{customer_id}/prediction`, `/recommendations`
- `GET /api/actions`, `POST /api/actions/generate/{customer_id}`, `PATCH /api/actions/{id}`
- `GET/POST/PATCH /api/campaigns`
- `POST /api/ai/chat`, `POST /api/ml/train`

## GrowthPilot policy

The agent turns customer recency, spend, purchase count, engagement, segment, propensity, churn risk, and category affinity into structured JSON. High-risk customers receive a retention offer only when warranted; high-value/healthy customers receive proactive outreach; high-propensity customers receive cross-sell recommendations; otherwise it recommends a reminder or no action. The UI shows a short user-facing explanation and observed factors, not private chain-of-thought.

## Future improvements

Use PostgreSQL in production, persist trained scikit-learn artifacts, introduce background jobs, add JWT verification/role control, wire an OpenAI provider when `OPENAI_API_KEY` is configured, and add email/CRM campaign delivery.
