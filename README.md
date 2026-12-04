# AI Data Migration Orchestrator — Multi-Agent System

A multi-agent LLM system that generates, validates, and explains SQL migration scripts
for a CRM migration from **Raiser's Edge** to **Salesforce Nonprofit Cloud**.

---

## Architecture

```
source_schema.json ──┐
target_schema.json ──┤──► Schema Analyst Agent
field_mapping.csv  ──┘           │
                                 ▼
                       SQL Generator Agent  ◄──── Memory Agent (context)
                                 │
                                 ▼
                       Validation Agent
                                 │
                    ┌────────────┴────────────┐
                    │ PASSED                  │ FAILED (up to 3 retries)
                    ▼                         └──► SQL Generator Agent (reprompt)
              Explainer Agent
                    │
                    ▼
           outputs/ (SQL + report + explanation)
```

### Agents

| Agent | File | Role |
|---|---|---|
| Schema Analyst | `agents/schema_analyst.py` | Reads schemas, detects type mismatches, unmapped fields |
| SQL Generator | `agents/sql_generator.py` | LLM-powered SQL generation with few-shot prompting |
| Validation Agent | `agents/validator.py` | Rule-based + LLM validation of generated SQL |
| Explainer Agent | `agents/explainer.py` | Plain-English audit-ready explanation |
| Memory Agent | `agents/memory_agent.py` | Persists validation failures across runs (JSON store) |

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp .env.example .env
# Edit .env and fill in your keys
```

`.env` options:
```
OPENAI_API_KEY=sk-...          # If set, uses OpenAI
OPENROUTER_API_KEY=sk-or-...   # Fallback if no OpenAI key
LLM_MODEL=                     # Optional: override the default model
```

**Key selection logic:** If `OPENAI_API_KEY` is set → OpenAI. Otherwise → OpenRouter (set `LLM_MODEL` to any model available on your OpenRouter account).

### 3. Run

**CLI (headless):**
```bash
python main.py
```

**Streamlit UI (recommended):**
```bash
streamlit run app.py
```

---

## Model Used

| Provider | Default Model | Notes |
|---|---|---|
| OpenAI | `gpt-4o` | Highly capable; any OpenAI model can be used via `LLM_MODEL` in `.env` |
| OpenRouter | Any model of your choice | Set via `LLM_MODEL` in `.env` — OpenRouter supports many free and paid models |

Both providers are accessed via the OpenAI-compatible SDK (`openai` Python package), so switching requires only a key and model name change in `.env`.

---

## Outputs

After running, the `outputs/` folder contains:

| File | Contents |
|---|---|
| `sample_output.sql` | Final generated SQL migration script |
| `validation_report.md` | Validation Agent findings + LLM review |
| `sql_explanation.md` | Plain-English explanation for auditors |
| `memory_store.json` | Persisted validation issues (Memory Agent) |

---

## Multi-Agent Coordination

1. **Message passing via Python objects** — each agent returns a typed dataclass that the next agent consumes. No files or queues needed for in-process coordination.
2. **Orchestrator** (`main.py`) drives the pipeline sequentially and handles the retry loop.
3. **Auto-reprompting** — if Validation Agent finds ERRORs, it formats structured feedback and reinjects it into the SQL Generator's prompt (up to `MAX_RETRIES = 3` times).
4. **Memory Agent** runs alongside the main pipeline, persisting all validation failures to `outputs/memory_store.json`. On subsequent runs, the LLM is primed with known historical issues.

---

## Bonus Features

- **Streamlit UI** — visual dashboard with tabs per agent, live status, and download buttons
- **Auto-reprompting** — SQL Generator retries with structured validation feedback
- **Memory Agent** — JSON-backed persistence of known migration issues across runs

---

## Project Structure

```
multi_agent_sql_tool/
├── main.py                    # CLI orchestrator
├── app.py                     # Streamlit UI
├── llm_client.py              # OpenAI / OpenRouter wrapper
├── requirements.txt
├── .env.example
├── agents/
│   ├── schema_analyst.py
│   ├── sql_generator.py
│   ├── validator.py
│   ├── explainer.py
│   └── memory_agent.py
├── data/
│   ├── source_schema.json     # Raiser's Edge schema
│   ├── target_schema.json     # Salesforce NPSC schema
│   └── field_mapping.csv      # Field-level mapping rules
└── outputs/                   # Generated on first run
    ├── sample_output.sql
    ├── validation_report.md
    ├── sql_explanation.md
    └── memory_store.json
```
