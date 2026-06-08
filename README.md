# MCP × LangGraph — Agentic Workflow

An agentic workflow built with **LangGraph** on top of an **MCP (Model Context Protocol)** tool layer. LangGraph manages the stateful graph (nodes, branches, loops) while MCP exposes the tools the agent calls — a clean separation of *orchestration* from *capabilities*.

> Part of the **SunnyLab** build series validating the same agent ideas across frameworks (MCP, LangGraph, Google ADK). Sanitized public showcase — secrets/infra removed; configure your own `.env`.

## What it demonstrates
- **LangGraph state machine** driving a multi-step agent (plan → act → observe → loop)
- **MCP tool integration** — tools consumed over the Model Context Protocol
- Model-agnostic reasoning (OpenAI / others via env config)
- Containerized (Docker) with a CI workflow (placeholders for project/VM)

## Architecture
```
main.py
  └─ LangGraph graph
        nodes ──► call MCP tools ──► update state ──► conditional edges (loop/branch/end)
```
See [`langgraph_app/`](langgraph_app/) for the graph and node definitions.

## Tech stack
Python · LangGraph · MCP · OpenAI API · Docker · GitHub Actions

## Project structure
```
langgraph_app/   # LangGraph graph, nodes, agent logic
tests/           # unit tests
main.py          # entrypoint
.github/         # CI workflow (placeholders)
Dockerfile
requirements.txt
.env.example     # required env vars (no real keys)
```

## Setup
```bash
cp .env.example .env      # fill in your own OPENAI_API_KEY etc.
pip install -r requirements.txt
python main.py
```

## Note
Public **portfolio showcase**. Credentials/tokens and infrastructure identifiers were removed before publishing; configure your own `.env` to run.

---
**SunnyLab** — building agentic AI in public · Medium [@sunnylabtv](https://medium.com/@sunnylabtv) · YouTube [@sunnylabtv](https://www.youtube.com/@sunnylabtv)
