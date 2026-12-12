# Dastarkhwan AI Backend

## Requirements

- Python and PostgreSQL installed locally.
- A PostgreSQL database named `dastarkhwan` and a Groq API key.

## Install

From the repository root:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `DATABASE_URL` in `.env` to a PostgreSQL connection string, for example:
`postgresql+psycopg://postgres:password@localhost:5432/dastarkhwan`.
Set `GROQ_API_KEY` to your API key. Load these values in the current shell:


## Create Tables and Seed the Menu

Make sure PostgreSQL is running and create the database once:

```bash
createdb dastarkhwan
```

Then, from `backend/`:

```bash
python -c "from app.db import Base, engine; import app.models; Base.metadata.create_all(bind=engine)"
python -m app.seed
```

The seed command loads the menu, recipes, and initial inventory from the repository data and fixtures.

## Run

From `backend/`, with the virtual environment active and `.env` loaded:

```bash
uvicorn app.main:app --reload --port 8000
```

The API is available at `http://localhost:8000`; interactive API documentation is at `/docs`.
From the repository root, run the contract smoke checks with `bash ./test_contracts.sh`.

## LangSmith tracing

Set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT`, `LANGSMITH_AGENT_ID`, and `LANGSMITH_AGENT_ENVIRONMENT` in `.env`. This app uses agent-addressed tracing, so do not also set `LANGSMITH_PROJECT` or `LANGCHAIN_PROJECT`. LangGraph traces automatically; each run includes the chat `session_id` as `thread_id` metadata. Restart Uvicorn after changing `.env`. Use synthetic customer data while tracing because request messages and cart contents may appear in traces.

## Model

Model: `openai/gpt-oss-120b` served by Groq through `langchain-groq`.
Reason: it provides fast inference while the backend controls menu facts, prices, validation, and analytics results.
