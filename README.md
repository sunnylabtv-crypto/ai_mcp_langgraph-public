# MCP × LangGraph — Agentic Workflow

A customer-inquiry workflow built as a **LangGraph `StateGraph`** on top of an **MCP (Model Context Protocol)** tool layer, served as a FastAPI service. LangGraph owns the *orchestration* — nodes, typed state, conditional branching — while MCP owns the *capabilities*. Same backend tools as the rest of the series; different brain.

> Part of the **SunnyLab** build series validating the same agent ideas across frameworks (MCP, LangGraph, Google ADK). The contrast worth noting: in the MCP-native version an **LLM orchestrator decides** which agent runs next; here the **developer decides** — the graph is explicit, so the path is inspectable and reproducible, and the LLM is used only inside 3 of the 9 nodes. Sanitized public showcase — secrets/infra removed; configure your own `.env`.

## What it demonstrates
- **An explicit state machine over an implicit agent loop** — deterministic routing, no "hope the planner picks right"
- **Conditional branching on real business state** — new customer vs. existing changes the path
- **Typed shared state** (`CustomerInquiryState`) threaded through every node
- **Direct MCP session calls** — nodes call `call_mcp_tool()` against the MCP server, deliberately bypassing `langchain-mcp-adapters`' output validation, which rejected valid tool payloads
- **Served, not scripted** — FastAPI + Swagger, with an endpoint that renders the graph so you can see the executed path

## The workflow
```
[START]
   ↓
[fetch_emails]                     ← Gmail via MCP
   ↓
[analyze_email]                    🤖 AI — extract customer info
   ↓
<has_emails?> ── No ──────────────► [END]
   │ Yes
   ▼
<is_new_customer?>
   │ Yes            │ No
   ▼                ▼
[register_lead]   [skip_lead]      ← Salesforce via MCP
   └────────┬───────┘
            ▼
    [search_product]               🤖 AI — RAG over product docs
            ↓
    [generate_reply]               🤖 AI — draft the response
            ↓
    [send_reply]                   ← Gmail via MCP
            ↓
    [check_availability]           ← Google Calendar via MCP
            ↓
    [schedule_meeting]             ← Google Calendar via MCP
            ↓
         [END]
```
**9 nodes, 3 of them AI.** The other 6 are deterministic API calls — the same "LLM only where the answer depends on context" boundary the flagship repo formalizes with an ontology.

## Architecture
```
HTTP client ──► FastAPI (:7002)  ──►  LangGraph StateGraph
                                            │  call_mcp_tool()
                                            ▼
                                   FastMCP server (:8000)
                                   Gmail · Salesforce · Calendar · RAG
```

### Endpoints
| Method | Path | Purpose |
|---|---|---|
| `POST` | `/workflow/customer-inquiry` | run the workflow |
| `GET`  | `/workflow/diagram` | rendered graph (HTML) |
| `GET`  | `/workflow/graph` | graph structure (JSON) |
| `GET`  | `/tools` | tools discovered from the MCP server |
| `GET`  | `/health` | health check |
| `GET`  | `/docs` | Swagger UI |

## Tech stack
Python · LangGraph · LangChain · MCP · OpenAI (`gpt-4o`) · FastAPI / Uvicorn · Docker · GitHub Actions

## Project structure
```
langgraph_app/
  workflows/customer_inquiry.py  # the StateGraph — nodes, edges, conditional routing
  workflows/state.py             # CustomerInquiryState (typed shared state)
  nodes/                         # email · crm · cs · calendar node implementations
  utils/mcp_client.py            # direct MCP session calls
  utils/config.py, parse_result.py
  server.py                      # FastAPI app
main.py                          # entrypoint (uvicorn, port 7002)
.github/workflows/               # CI/CD (placeholders for project/VM)
Dockerfile
.env.example                     # required env vars (no real keys)
```

## Setup
```bash
cp .env.example .env      # OPENAI_API_KEY, FASTMCP_URL
pip install -r requirements.txt
python main.py            # serves on http://localhost:7002
```

| Env var | Purpose | Default |
|---|---|---|
| `OPENAI_API_KEY` | the 3 AI nodes | — (required) |
| `OPENAI_MODEL` | reasoning model | `gpt-4o` |
| `FASTMCP_URL` | MCP server to call | `http://localhost:8000/mcp?user_id=admin&client_type=langgraph` |
| `LANGGRAPH_HOST` / `LANGGRAPH_PORT` | bind address | `0.0.0.0` / `7002` |

> The graph is only as capable as the MCP server behind it — start [ai_mcp_fastmcp_remote-public](https://github.com/sunnylabtv-crypto/ai_mcp_fastmcp_remote-public) (or your own MCP server) first, then point `FASTMCP_URL` at it. `GET /tools` confirms the connection.

Or with Docker:
```bash
docker build -t langgraph-mcp . && docker run -p 7002:7002 --env-file .env langgraph-mcp
```

## The SunnyLab build series
| # | Repo | What it adds |
|---|------|--------------|
| 1 | [ai_mcp_fastmcp](https://github.com/sunnylabtv-crypto/ai_mcp_fastmcp) | Local MCP server (stdio), single user — Gmail · OpenAI · Salesforce as tools |
| 2 | [ai_mcp_fastmcp_remote-public](https://github.com/sunnylabtv-crypto/ai_mcp_fastmcp_remote-public) | Remote, HTTP-streamable **resumable** transport — multi-user, deployed to cloud |
| 3 | [ai_mcp_multi_agent-public](https://github.com/sunnylabtv-crypto/ai_mcp_multi_agent-public) | Orchestrator + 6 domain agents over the same tool layer |
| **4** | **ai_mcp_langgraph-public** ← *you are here* | **Same capabilities, orchestrated by an explicit LangGraph state machine** |
| 5 | [ai_web_orchestrator_adk-public](https://github.com/sunnylabtv-crypto/ai_web_orchestrator_adk-public) | Google ADK (Gemini) web/mobile front door onto the MCP server |
| 6 | [ai_mcp_multi_agent_oosdk-public](https://github.com/sunnylabtv-crypto/ai_mcp_multi_agent_oosdk-public) | **Flagship** — ontology-driven policy engine, order-to-cash end to end |

## Note
Public **portfolio showcase**. Credentials/tokens and infrastructure identifiers were removed before publishing; configure your own `.env` to run.

---
**SunnyLab** — building agentic AI in public · Medium [@sunnylabtv](https://medium.com/@sunnylabtv) · YouTube [@sunnylabtv](https://www.youtube.com/@sunnylabtv)
