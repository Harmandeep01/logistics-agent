# Logistics Intelligence Agent

An agent that answers logistics questions by combining **document search (RAG)** with **live shipment lookups**, using **MCP-exposed tools** behind a streaming FastAPI backend.

Built as a portfolio project to demonstrate production-style agent architecture — not a tutorial chatbot.

---

## What it does

- Answers policy questions (delays, cargo damage, liability limits) by searching real indexed documents
- Looks up live shipment status by tracking ID
- Remembers conversation context across turns (multi-turn memory)
- Streams its reasoning live to the UI as it works — not just a spinner, an actual trace of which tool fired and why
- Decides *on its own* which tool(s) a question needs — RAG, a live lookup, both, or neither

## Demo

[Video Link](https://drive.google.com/file/d/1pN6XhVOb6OpnpEpOnps5B7kBQd5I772O/view?usp=sharing)

## Architecture

```
                    ┌───────────────────────┐
   Browser  ──────▶ │   FastAPI (main.py)   │
   (HTML/JS UI)     │   - /chat             │
   SSE stream  ◀─── │   - /chat/stream      │
                    │   - lifespan: discovers│
                    │     tools at startup   │
                    └──────────┬─────────────┘
                               │ MCP client (stdio)
                               ▼
                    ┌─────────────────────┐
                    │  MCP Server          │
                    │  (mcp_server.py)      │
                    │                       │
                    │  ┌─────────────────┐  │
                    │  │ get_shipment_    │  │
                    │  │ status (mock DB) │  │
                    │  └─────────────────┘  │
                    │  ┌─────────────────┐  │
                    │  │ calculator       │  │
                    │  └─────────────────┘  │
                    │  ┌─────────────────┐  │
                    │  │ search_documents │  │
                    │  │ (LlamaIndex RAG) │  │
                    │  └─────────────────┘  │
                    └─────────────────────┘
```

The FastAPI app never directly imports or knows about RAG, embeddings, or the mock database — it only knows "an MCP server exists and has some tools." Everything tool-related lives in a separate process, discovered at runtime.

## Why these design choices

**RAG is exposed as a tool, not a fixed pipeline.** Most RAG demos always run retrieval on every message. Here, the agent decides whether a question needs document search, a live lookup, both, or neither — closer to how a real assistant should behave than a hardcoded "always retrieve" pipeline.

**Tools are served over MCP, not hardcoded into the agent.** The FastAPI process discovers available tools at startup by asking the MCP server `tools/list` — it never hardcodes tool schemas. Add a new tool to the server, restart, and the agent gains a new capability with zero changes to the client code.

**Streaming uses manual SSE parsing, not `EventSource`.** Browser's native `EventSource` only supports GET requests; this app needs POST (to send the message + thread ID), so the frontend reads the response stream manually via `fetch()` and parses `data: ...` events itself.

**Memory uses LangGraph's checkpointer, not a custom session store.** Each browser session gets a `thread_id`; the checkpointer keys conversation history off that ID, so concurrent users never see each other's context.

## Tech stack

FastAPI · LangChain / LangGraph (`create_agent`, `InMemorySaver`) · LlamaIndex · MCP (Model Context Protocol) · Gemini (LLM + embeddings) · Vanilla HTML/CSS/JS (no framework, Server-Sent Events for streaming)

## Running it locally

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd logistics-doc-agent

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add your Gemini API key
cp .env.example .env
# then edit .env and paste your key

# 4. Run the backend
uvicorn app.main:app --reload

# 5. Open the UI
# Open ui/index.html directly in your browser
```

API docs (interactive): `http://127.0.0.1:8000/docs`

## What I'd do differently for production

- **Memory**: swap `InMemorySaver` for a Redis-backed checkpointer — current memory is lost on server restart, fine for a demo, not for real users
- **Vector store**: LlamaIndex's default in-process index works for a handful of documents; a real deployment would use a proper vector DB (Pinecone, Weaviate, or pgvector) for scale and persistence
- **CORS**: currently wide open (`allow_origins=["*"]`) for local development; would be locked to the actual frontend domain
- **Auth**: no authentication layer currently exists; a real version would need per-user identity, not just a random session thread ID
- **MCP transport**: using `stdio` (same-machine subprocess) for simplicity; a multi-service production setup would likely use HTTP/SSE transport so the tools server could run independently and be shared across multiple consumers

## Known limitations (intentional, for an honest demo)

- Shipment data is mocked (a hardcoded dictionary), not a real tracking API
- Documents are a small sample set (2 policy files); chunking behavior at this scale doesn't fully exercise large-document failure modes
- No automated test suite beyond manual verification — would add `pytest` coverage for the tool functions and agent routing logic next