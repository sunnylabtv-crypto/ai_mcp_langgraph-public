# langgraph_app/server.py
"""
LangGraph + MCP Orchestrator — FastAPI Web Server

엔드포인트:
- POST /workflow/customer-inquiry  → 고객 이메일 문의 처리 워크플로우 실행
- GET  /workflow/graph              → 워크플로우 그래프 구조 조회
- GET  /health                      → 서버 상태 확인
- GET  /tools                       → 연결된 MCP tool 목록 조회
"""
import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from langgraph_app.utils.mcp_client import get_mcp_tools, get_tool_by_name, init_mcp_session, close_mcp_session
from langgraph_app.workflows.customer_inquiry import build_graph_with_new_customer_routing

load_dotenv()

# ── Logging ──
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ── Global State ──
_mcp_tools = []          # LangChain Tool 리스트
_mcp_client = None       # MCP Client 인스턴스
_tools_dict = {}         # name → Tool 딕셔너리
_compiled_graph = None   # 컴파일된 LangGraph


# ============================================================
# Lifespan — 서버 시작 시 MCP 연결 & 그래프 빌드
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """서버 시작/종료 시 MCP 연결 관리"""
    global _mcp_tools, _mcp_client, _tools_dict, _compiled_graph

    logger.info("=" * 70)
    logger.info("🚀 LangGraph + MCP Orchestrator 시작")
    logger.info("=" * 70)

    try:
        # 1. MCP 서버 연결 & tool 로드
        fastmcp_url = os.getenv("FASTMCP_URL", "http://localhost:8000/mcp?user_id=admin&client_type=langgraph")
        logger.info(f"🔗 FastMCP 서버 연결: {fastmcp_url}")

        _mcp_tools, _mcp_client = await get_mcp_tools()
        _tools_dict = {tool.name: tool for tool in _mcp_tools}

        logger.info(f"✅ MCP Tool {len(_mcp_tools)}개 로드 완료:")
        for name in sorted(_tools_dict.keys()):
            logger.info(f"   📌 {name}")

        # 2. MCP 직접 세션 초기화 (call_mcp_tool용)
        logger.info("\n🔗 MCP 직접 세션 초기화 중...")
        await init_mcp_session()

        # 3. 워크플로우 그래프 빌드 & 컴파일
        logger.info("\n🔨 워크플로우 그래프 빌드 중...")
        graph = build_graph_with_new_customer_routing(_tools_dict)
        _compiled_graph = graph.compile()

        logger.info("✅ 워크플로우 그래프 컴파일 완료")
        logger.info("=" * 70)

    except Exception as e:
        logger.error(f"❌ 초기화 실패: {e}", exc_info=True)
        logger.warning("⚠️ MCP 서버 없이 시작합니다 (tool 사용 불가)")

    yield

    # 서버 종료
    logger.info("🛑 서버 종료 중...")
    await close_mcp_session()
    if _mcp_client:
        try:
            await _mcp_client.__aexit__(None, None, None)
        except Exception:
            pass
    logger.info("✅ 서버 종료 완료")


# ============================================================
# FastAPI App
# ============================================================

app = FastAPI(
    title="LangGraph + MCP Orchestrator",
    description="개발자가 설계한 워크플로우 그래프로 MCP 도구를 제어하는 오케스트레이터",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# ============================================================
# Request / Response Models
# ============================================================

class CustomerInquiryRequest(BaseModel):
    """고객 이메일 문의 처리 요청"""
    minutes_ago: int = 30

    class Config:
        json_schema_extra = {
            "example": {
                "minutes_ago": 30
            }
        }


class WorkflowResponse(BaseModel):
    """워크플로우 실행 결과"""
    status: str
    duration_ms: float
    result: Dict[str, Any]
    workflow_log: list


# ============================================================
# API Endpoints
# ============================================================

@app.get("/")
async def root():
    """서버 루트"""
    return {
        "service": "LangGraph + MCP Orchestrator",
        "version": "1.0.0",
        "description": "개발자가 설계한 워크플로우 그래프로 MCP 도구를 제어",
        "endpoints": {
            "POST /workflow/customer-inquiry": "고객 이메일 문의 처리",
            "GET /workflow/graph": "워크플로우 그래프 구조",
            "GET /tools": "MCP tool 목록",
            "GET /health": "서버 상태"
        }
    }


@app.get("/health")
async def health():
    """서버 상태 확인"""
    return {
        "status": "healthy",
        "mcp_connected": len(_mcp_tools) > 0,
        "mcp_tool_count": len(_mcp_tools),
        "graph_compiled": _compiled_graph is not None
    }


@app.get("/tools")
async def list_tools():
    """연결된 MCP tool 목록"""
    return {
        "count": len(_mcp_tools),
        "tools": [
            {
                "name": tool.name,
                "description": tool.description[:100] + "..." if len(tool.description) > 100 else tool.description
            }
            for tool in _mcp_tools
        ]
    }


@app.get("/workflow/diagram", response_class=HTMLResponse)
async def get_workflow_diagram():
    """워크플로우를 Mermaid 다이어그램으로 시각화"""
    html = """<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <title>LangGraph Workflow — Customer Inquiry</title>
    <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
    <style>
        body {
            font-family: 'Segoe UI', sans-serif;
            background: #0d1117;
            color: #c9d1d9;
            margin: 0;
            padding: 20px;
            display: flex;
            flex-direction: column;
            align-items: center;
        }
        h1 { color: #58a6ff; margin-bottom: 5px; }
        .subtitle { color: #8b949e; margin-bottom: 30px; font-size: 14px; }
        .mermaid {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 12px;
            padding: 30px;
            max-width: 900px;
            width: 100%;
        }
        .legend {
            display: flex;
            gap: 20px;
            margin-top: 20px;
            font-size: 13px;
        }
        .legend-item {
            display: flex;
            align-items: center;
            gap: 6px;
        }
        .legend-color {
            width: 14px;
            height: 14px;
            border-radius: 3px;
        }
        .info-box {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 8px;
            padding: 15px 20px;
            margin-top: 20px;
            max-width: 900px;
            width: 100%;
            font-size: 13px;
            line-height: 1.6;
        }
    </style>
</head>
<body>
    <h1>LangGraph + MCP Orchestrator</h1>
    <p class="subtitle">개발자가 설계한 워크플로우 그래프 — 고객 이메일 문의 처리</p>

    <div class="mermaid">
    graph TD
        START((START)) --> fetch_emails

        fetch_emails["📧 fetch_emails<br/><small>이메일 조회</small>"]
        analyze_email["🤖 analyze_email<br/><small>AI 이메일 분석</small>"]
        register_lead["📊 register_lead<br/><small>Salesforce Lead 등록</small>"]
        skip_lead["⏭️ skip_lead<br/><small>기존 고객 건너뜀</small>"]
        search_product["🔍 search_product<br/><small>RAG 제품 답변 검색</small>"]
        generate_reply["✍️ generate_reply<br/><small>AI 답변 생성</small>"]
        send_reply["📤 send_reply<br/><small>이메일 발송</small>"]
        check_availability["📅 check_availability<br/><small>일정 확인</small>"]
        schedule_meeting["📅 schedule_meeting<br/><small>미팅 예약</small>"]
        END_NODE((END))

        fetch_emails --> analyze_email
        analyze_email -->|"email_count == 0"| END_NODE
        analyze_email -->|"is_new_customer"| register_lead
        analyze_email -->|"existing_customer"| skip_lead
        register_lead --> search_product
        skip_lead --> search_product
        search_product --> generate_reply
        generate_reply --> send_reply
        send_reply --> check_availability
        check_availability --> schedule_meeting
        schedule_meeting --> END_NODE

        style fetch_emails fill:#1f6feb,stroke:#58a6ff,color:#fff
        style analyze_email fill:#8957e5,stroke:#bc8cff,color:#fff
        style register_lead fill:#1f6feb,stroke:#58a6ff,color:#fff
        style skip_lead fill:#30363d,stroke:#8b949e,color:#c9d1d9
        style search_product fill:#8957e5,stroke:#bc8cff,color:#fff
        style generate_reply fill:#8957e5,stroke:#bc8cff,color:#fff
        style send_reply fill:#1f6feb,stroke:#58a6ff,color:#fff
        style check_availability fill:#1f6feb,stroke:#58a6ff,color:#fff
        style schedule_meeting fill:#1f6feb,stroke:#58a6ff,color:#fff
        style START fill:#238636,stroke:#3fb950,color:#fff
        style END_NODE fill:#da3633,stroke:#f85149,color:#fff
    </div>

    <div class="legend">
        <div class="legend-item">
            <div class="legend-color" style="background:#8957e5"></div>
            <span>🤖 AI 사용 (OpenAI)</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background:#1f6feb"></div>
            <span>📡 MCP API 호출</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background:#30363d"></div>
            <span>⚙️ 로직 (코드)</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background:#238636"></div>
            <span>시작</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background:#da3633"></div>
            <span>종료</span>
        </div>
    </div>

    <div class="info-box">
        <strong>워크플로우 요약:</strong> 총 9개 노드 | AI 사용 3개 (보라색) | MCP API 호출 5개 (파란색) | 로직 1개 (회색)<br/>
        <strong>오케스트레이션:</strong> LangGraph StateGraph — 개발자가 설계한 매뉴얼 방식<br/>
        <strong>MCP 서버:</strong> FastMCP Single Agent (:8000) — 29개 도구 직접 호출<br/>
        <strong>AI 모델:</strong> OpenAI GPT-4o (이메일 분석, RAG 검색, 답변 생성)
    </div>

    <script>mermaid.initialize({theme:'dark',startOnLoad:true});</script>
</body>
</html>"""
    return HTMLResponse(content=html)


@app.get("/workflow/graph")
async def get_graph_structure():
    """워크플로우 그래프 구조 반환 (JSON)"""
    return {
        "name": "customer_inquiry_workflow",
        "description": "고객 이메일 문의 → 분석 → CRM → 제품답변 → 회신 → 미팅예약",
        "nodes": [
            {"id": "fetch_emails",      "type": "api",  "description": "이메일 조회"},
            {"id": "analyze_email",     "type": "ai",   "description": "🤖 AI 이메일 분석"},
            {"id": "register_lead",     "type": "api",  "description": "Salesforce Lead 등록"},
            {"id": "skip_lead",         "type": "logic", "description": "기존 고객 — 건너뜀"},
            {"id": "search_product",    "type": "ai",   "description": "🤖 RAG 제품 답변 검색"},
            {"id": "generate_reply",    "type": "ai",   "description": "🤖 AI 답변 생성"},
            {"id": "send_reply",        "type": "api",  "description": "이메일 발송"},
            {"id": "check_availability","type": "api",  "description": "일정 확인"},
            {"id": "schedule_meeting",  "type": "api",  "description": "미팅 예약"},
        ],
        "edges": [
            {"from": "START",              "to": "fetch_emails"},
            {"from": "fetch_emails",       "to": "analyze_email"},
            {"from": "analyze_email",      "to": "register_lead",  "condition": "is_new_customer == True"},
            {"from": "analyze_email",      "to": "skip_lead",      "condition": "is_new_customer == False"},
            {"from": "analyze_email",      "to": "END",            "condition": "email_count == 0"},
            {"from": "register_lead",      "to": "search_product"},
            {"from": "skip_lead",          "to": "search_product"},
            {"from": "search_product",     "to": "generate_reply"},
            {"from": "generate_reply",     "to": "send_reply"},
            {"from": "send_reply",         "to": "check_availability"},
            {"from": "check_availability", "to": "schedule_meeting"},
            {"from": "schedule_meeting",   "to": "END"},
        ],
        "ai_nodes": ["analyze_email", "search_product", "generate_reply"],
        "api_nodes": ["fetch_emails", "register_lead", "send_reply", "check_availability", "schedule_meeting"]
    }


@app.get("/debug/test-tool")
async def debug_test_tool():
    """디버깅: MCP tool 호출 결과의 실제 타입과 값을 확인"""
    if not _tools_dict:
        return {"error": "MCP tools not loaded"}

    tool = _tools_dict.get("fetch_unread_emails")
    if not tool:
        return {"error": "fetch_unread_emails tool not found"}

    try:
        raw_result = await tool.ainvoke({"minutes_ago": 5, "max_results": 1})
        return {
            "raw_type": type(raw_result).__name__,
            "raw_repr": repr(raw_result)[:500],
            "has_content_attr": hasattr(raw_result, 'content'),
            "is_str": isinstance(raw_result, str),
            "is_dict": isinstance(raw_result, dict),
            "is_list": isinstance(raw_result, list),
        }
    except Exception as e:
        return {"error": str(e), "error_type": type(e).__name__}


@app.post("/workflow/customer-inquiry", response_model=WorkflowResponse)
async def run_customer_inquiry(request: CustomerInquiryRequest):
    """
    고객 이메일 문의 처리 워크플로우 실행

    1. 이메일 조회 → 2. AI 분석 → 3. CRM 등록(신규) →
    4. 제품 답변 검색 → 5. AI 답변 생성 → 6. 이메일 발송 →
    7. 일정 확인 → 8. 미팅 예약
    """
    if not _compiled_graph:
        raise HTTPException(status_code=503, detail="워크플로우 그래프가 초기화되지 않았습니다.")

    if not _mcp_tools:
        raise HTTPException(status_code=503, detail="MCP 서버에 연결되지 않았습니다.")

    logger.info(f"\n{'='*70}")
    logger.info(f"📋 워크플로우 실행 시작: customer-inquiry (minutes_ago={request.minutes_ago})")
    logger.info(f"{'='*70}")

    start_time = time.time()

    try:
        # 초기 State
        initial_state = {
            "minutes_ago": request.minutes_ago,
            "workflow_log": []
        }

        # 그래프 실행
        final_state = await _compiled_graph.ainvoke(initial_state)

        duration_ms = (time.time() - start_time) * 1000

        logger.info(f"\n{'='*70}")
        logger.info(f"✅ 워크플로우 완료: {duration_ms:.0f}ms")
        logger.info(f"{'='*70}")

        # 결과 정리
        result = {
            "email_count": final_state.get("email_count", 0),
            "customer_info": final_state.get("customer_info", {}),
            "is_new_customer": final_state.get("is_new_customer", False),
            "lead_id": final_state.get("lead_id"),
            "lead_url": final_state.get("lead_url"),
            "product_answer": final_state.get("product_answer", ""),
            "reply_sent": final_state.get("reply_sent", False),
            "reply_subject": final_state.get("reply_subject", ""),
            "meeting_scheduled": final_state.get("meeting_scheduled", False),
            "meeting_info": final_state.get("meeting_info", {}),
        }

        return WorkflowResponse(
            status="success",
            duration_ms=round(duration_ms, 1),
            result=result,
            workflow_log=final_state.get("workflow_log", [])
        )

    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(f"❌ 워크플로우 실패: {e}", exc_info=True)

        return WorkflowResponse(
            status="error",
            duration_ms=round(duration_ms, 1),
            result={"error": str(e)},
            workflow_log=[f"❌ 오류 발생: {str(e)}"]
        )
