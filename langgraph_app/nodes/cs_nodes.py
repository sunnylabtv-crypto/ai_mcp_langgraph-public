# langgraph_app/nodes/cs_nodes.py
"""
CS (Customer Service) 관련 노드들

MCP Tools 사용 (세션 직접 호출):
- ask_company_helpdesk: RAG 기반 제품/문서 검색 및 답변 (🤖 AI 사용)
"""
import logging
from typing import Dict, Any

from langgraph_app.workflows.state import CustomerInquiryState
from langgraph_app.utils.mcp_client import call_mcp_tool

logger = logging.getLogger(__name__)


async def search_product_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 4: 고객 문의에 대한 제품/서비스 답변을 RAG로 검색합니다.

    MCP Tool: ask_company_helpdesk
    AI 사용: ✅ (OpenAI Embedding + RAG 답변 생성)
    """
    logger.info("🔍 [Node] search_product — 제품 답변 검색 시작")

    current_email = state.get("current_email", {})
    email_content = current_email.get("content", "")
    email_subject = current_email.get("subject", "")

    question = f"{email_subject} {email_content}".strip()

    if not question:
        return {
            "product_answer": "고객 문의 내용을 확인할 수 없습니다.",
            "workflow_log": state.get("workflow_log", []) + [
                "⚠️ 제품 검색 건너뜀: 문의 내용 없음"
            ]
        }

    result = await call_mcp_tool("ask_company_helpdesk", {
        "question": question
    })

    answer = result.get("data", {}).get("answer", "")
    if not answer:
        answer = result.get("answer", "관련 제품 정보를 찾을 수 없습니다.")

    logger.info(f"✅ [Node] search_product — 답변 검색 완료 ({len(answer)}자)")

    return {
        "product_answer": answer,
        "workflow_log": state.get("workflow_log", []) + [
            f"🔍 제품 답변 검색 완료 ({len(answer)}자)"
        ]
    }
