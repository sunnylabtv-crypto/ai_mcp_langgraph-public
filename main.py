#!/usr/bin/env python3
# main.py
"""
LangGraph + MCP Orchestrator — Entry Point

사용법:
    python main.py                    # 기본 실행 (port 7002)
    LANGGRAPH_PORT=7002 python main.py  # 포트 지정
"""
import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()


def main():
    host = os.getenv("LANGGRAPH_HOST", "0.0.0.0")
    port = int(os.getenv("LANGGRAPH_PORT", "7002"))

    print("=" * 70)
    print("🚀 LangGraph + MCP Orchestrator")
    print("=" * 70)
    print(f"   Host: {host}")
    print(f"   Port: {port}")
    print(f"   FastMCP: {os.getenv('FASTMCP_URL', 'http://localhost:8000/mcp')}")
    print(f"   LLM: {os.getenv('OPENAI_MODEL', 'gpt-4o')}")
    print("")
    print("   📌 Endpoints:")
    print(f"      POST http://{host}:{port}/workflow/customer-inquiry")
    print(f"      GET  http://{host}:{port}/workflow/graph")
    print(f"      GET  http://{host}:{port}/tools")
    print(f"      GET  http://{host}:{port}/health")
    print(f"      GET  http://{host}:{port}/docs  (Swagger UI)")
    print("=" * 70)

    uvicorn.run(
        "langgraph_app.server:app",
        host=host,
        port=port,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()
