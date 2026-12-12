# Dastarkhwan AI Backend

## Requirements

- Python and PostgreSQL installed locally.
- A PostgreSQL database named `dastarkhwan` and an Anthropic API key.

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
Set `ANTHROPIC_API_KEY` to your API key. Load these values in the current shell:

```bash
set -a
source .env
set +a
```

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

## Model

Model: `claude-sonnet-5-5` through `langchain-anthropic`.
Reason: it handles multilingual, code-switched conversations while backend code controls menu facts, prices, validation, and analytics queries.
