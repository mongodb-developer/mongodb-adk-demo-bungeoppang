# Bungeo Agent

> The fish forgets. Bungeo remembers.

A lightweight Google ADK + Gemini workshop demo for agent memory design with MongoDB Atlas.

## What it demonstrates

- ADK `MongoDbSessionService` for durable conversation sessions and session state.
- Explicit episodic visit records, structured preference facts, expiring location sightings, and versioned recommendation playbooks.
- MongoDB exact filters, aggregation, geospatial queries, and `MongoDbToolset` hybrid search.
- Optional event-based recall through ADK `MongoDbMemoryService`.
- A Streamlit chat UI with session management, tool-call visibility, and a small data inspector.

Seeded stalls and visits are fictional demo data, not live business listings.

## Requirements

- Python 3.11–3.15
- [`uv`](https://docs.astral.sh/uv/)
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)
- MongoDB Atlas with Search and Vector Search. Hybrid search uses `$rankFusion` and requires Atlas 8.0 or later.

## Setup

```bash
uv sync --extra dev
cp .env.example .env
```

Set `GEMINI_API_KEY` and `MONGODB_URI` in `.env`. `GEMINI_MODEL` is optional and defaults to `gemini-3.5-flash-lite`. ADK's Gemini model uses the Google Gen AI SDK, which reads `GEMINI_API_KEY` from the environment; no separate ADK credential object or Google Cloud authentication is needed.

The app does not need `VOYAGE_API_KEY`: Atlas Vector Search's `autoEmbed` uses Atlas-hosted Voyage AI for document and query embeddings.

The configured MongoDB user needs read/write access to the demo database and permission to create indexes. Do not commit `.env` or credentials.

## Seed the demo data

```bash
uv run python -m bungeo_agent.seed_data
```

The idempotent seed command upserts fictional stalls, visits, preferences, and the recommendation playbook. It stores plain search text only; Atlas creates Voyage AI `voyage-4` embeddings through an `autoEmbed` Vector Search index for both documents and queries. The seed command creates:

- a `2dsphere` index for stall locations;
- vector and Atlas Search indexes for hybrid retrieval;
- visit lookup and playbook indexes;
- a TTL index that expires reported stall sightings.

This uses Atlas Automated Embedding (Preview); enable/configure Voyage AI Automated Embedding for the Atlas project. Atlas builds Search indexes and document embeddings asynchronously. Wait for `stalls_vector_index` and `stalls_search_index` to become ready before using hybrid search. Re-run the seed command after changing seed descriptions so Atlas re-embeds the updated text.

Seeded visits use relative timestamps with a margin inside the last week so the “last week” demo is not lost at a seven-day query boundary.

## Run the UI

```bash
uv run streamlit run src/bungeo_agent/ui.py
```

Use the sidebar's **Long-term memory** toggle to compare the memory-enabled agent with a baseline that has no domain tools or memory service. Changing modes starts a fresh session; sessions cannot be resumed across modes. Turning memory off blocks the agent's access but does not delete stored data, and the current conversation still provides short-term context. In memory-enabled mode, the sidebar can also consolidate session events into general ADK memory and inspect demo collections. The session inspector may contain user prompts and tool results; only enter demo information.

## Run the terminal agent

```bash
uv run python -m bungeo_agent.runner
```

The session ID is printed on startup. Resume it with:

```bash
uv run python -m bungeo_agent.runner --session-id <SESSION_ID>
```

Type `/remember` to copy the current session events into `MongoDbMemoryService`; type `exit` to quit.

Example questions:

- “I had custard bungeoppang last week. Where was it?”
- “Which stall did I visit most this winter?”
- “Find a red bean stall near latitude 37.56, longitude 126.92.”
- “Find a place with a crisp crust and filling all the way to the tail.”
- “I just had three red bean pastries in Mangwon; the tails were crispy.” (records a visit)
- “Remember that I prefer a crispy tail.” (updates a confirmed preference)

For proximity search without coordinates, first provide a location and coordinates in the conversation; the agent stores them as working memory for that session.

## Tests

```bash
uv run pytest
```

## Integration notes

`google-adk[mongodb]` is pinned to 2.15.0. Its MongoDB session service, tool settings, and toolset are experimental in this release. Review the [ADK integration README](https://github.com/google/adk-python/blob/v2.15.0/src/google/adk/integrations/mongodb/README.md) and rehearse session persistence, auto-embedding/index readiness, hybrid search, and memory recall against the actual Atlas project before presenting. Gemini responses use the Gemini Developer API with `GEMINI_API_KEY`; stall/query embeddings are generated in Atlas by Voyage AI.

