# OmniRoute setup (multi-provider / combos)

Dastarkhwan talks to the LLM through **one OpenAI-compatible endpoint**. OmniRoute holds your real provider keys and combos; this app only needs an **OmniRoute API key**.

## 1. OmniRoute dashboard

1. Run OmniRoute (default API: `http://localhost:20128/v1`).
2. Add your providers (Groq, Gemini, OpenRouter, etc.) and/or **combos** in the dashboard.
3. Create an **API key**: Dashboard → API Keys (this is **not** a Groq `gsk_` key).

## 2. `backend/.env`

```env
# Agent + chat LLM (all routes via OmniRoute)
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...your_omniroute_key...
LLM_BASE_URL=http://localhost:20128/v1

# Choose how OmniRoute routes (one line):
LLM_MODEL=auto
# LLM_MODEL=my-free-stack-combo
# LLM_MODEL=gemini/gemini-2.5-flash
# LLM_MODEL=groq/openai/gpt-oss-120b
```

Do **not** set `GROQ_API_KEY` to the OmniRoute key for chat — that only worked with `LLM_PROVIDER=groq` and still called `api.groq.com`.

Optional alias: `OMNIROUTE_MODEL` instead of `LLM_MODEL`.

### Voice transcription (`POST /voice/transcribe`)

Still uses the **Groq Whisper API** by default (`groq` Python SDK). Options:

- Keep a **real** `GROQ_API_KEY=gsk_...` only for voice, or  
- Point STT at an OpenAI-compatible audio endpoint later (not wired yet).

## 3. Restart and verify

```bash
uvicorn app.main:app --reload --port 8000
curl -s http://localhost:8000/health | jq .
```

Expect:

```json
"llm_provider": "openai",
"llm_base_url": "http://localhost:20128/v1",
"llm_model": "auto"
```

## 4. LangSmith

Traces may show **`ChatOpenAI`** (or similar) instead of `ChatGroq` — that means routing through OmniRoute is working.

## 5. Quick OmniRoute test (same key/model as `.env`)

```bash
curl http://localhost:20128/v1/chat/completions \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"ping"}]}'
```

If this fails, fix OmniRoute before testing the restaurant app.