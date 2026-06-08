# langgraph_app/workflows/customer_inquiry.py
"""
고객 이메일 문의 처리 워크플로우

개발자가 설계한 LangGraph StateGraph:

    [START]
       ↓
    [fetch_emails] ← 이메일 조회 (API)
       ↓
    [analyze_email] ← 🤖 AI 분석 (고객 정보 추출)
       ↓
    <has_emails?> ── No ──→ [END]
       │
      Yes
       ↓
    <is_new_customer?>
       │          │
      Yes         No
       ↓          ↓
    [register_lead]  [skip_lead]
       │          │
       └────┬─────┘
            ↓
    [search_product] ← 🤖 RAG 검색 (제품 답변)
            ↓
    [generate_reply] ← 🤖 AI 답변 생성
            ↓
    [send_reply] ← 이메일 발송 (API)
            ↓
    [check_availability] ← 일정 확인 (API)
            ↓
    [schedule_meeting] ← 미팅 예약 (API)
            ↓
         [END]

총 9개 노드, 그 중 AI 사용 3개 (🤖 표시)

MCP 도구 호출: call_mcp_tool()로 MCP 세션 직접 호출
(langchain-mcp-adapters의 output validation 우회)
"""
import logging
from typing import Dict, Any

from langgraph.graph import StateGraph, END

from langgraph_app.workflows.state import CustomerInquiryState
from langgraph_app.nodes.email_nodes import (
    fetch_emails_node,
    analyze_email_node,
    generate_reply_node,
    send_reply_node,
)
from langgraph_app.nodes.crm_nodes import register_lead_node, skip_lead_node
from langgraph_app.nodes.cs_nodes import search_product_node
from langgraph_app.nodes.calendar_nodes import (
    check_availability_node,
    schedule_meeting_node,
)

logger = logging.getLogger(__name__)


def build_graph_with_new_customer_routing(tools: Dict[str, Any] = None) -> StateGraph:
    """
    신규/기존 고객 분기가 포함된 완전한 워크플로우 그래프

    NOTE: tools 파라미터는 하위 호환을 위해 유지하지만,
    실제로는 사용하지 않음. 노드들이 call_mcp_tool()을 직접 호출.

    [fetch_emails] → [analyze_email] → <has_emails?>
                                            │
                                     <is_new_customer?>
                                       Yes ↙     ↘ No
                              [register_lead]  [skip_lead]
                                       ↘         ↙
                                   [search_product]
                                         ↓
                                   [generate_reply]
                                         ↓
                                    [send_reply]
                                         ↓
                                 [check_availability]
                                         ↓
                                 [schedule_meeting]
                                         ↓
                                       [END]
    """
    logger.info("🔨 고객 문의 처리 워크플로우 (신규고객 분기 포함) 빌드 시작")

    graph = StateGraph(CustomerInquiryState)

    # ── 노드 등록 ──
    # 각 노드는 async 함수이며, MCP 세션을 직접 호출 (tools 불필요)
    graph.add_node("fetch_emails", fetch_emails_node)
    graph.add_node("analyze_email", analyze_email_node)
    graph.add_node("register_lead", register_lead_node)
    graph.add_node("skip_lead", skip_lead_node)
    graph.add_node("search_product", search_product_node)
    graph.add_node("generate_reply", generate_reply_node)
    graph.add_node("send_reply", send_reply_node)
    graph.add_node("check_availability", check_availability_node)
    graph.add_node("schedule_meeting", schedule_meeting_node)

    # ── 엣지 정의 ──

    # START → fetch_emails
    graph.set_entry_point("fetch_emails")

    # fetch_emails → analyze_email
    graph.add_edge("fetch_emails", "analyze_email")

    # analyze_email → 이메일 유무 확인 → 신규고객 분기
    graph.add_conditional_edges(
        "analyze_email",
        lambda state: (
            "no_emails" if state.get("email_count", 0) == 0
            else "new_customer" if state.get("is_new_customer", False)
            else "existing_customer"
        ),
        {
            "no_emails": END,
            "new_customer": "register_lead",
            "existing_customer": "skip_lead"
        }
    )

    # register_lead / skip_lead → search_product (합류)
    graph.add_edge("register_lead", "search_product")
    graph.add_edge("skip_lead", "search_product")

    # search_product → generate_reply → send_reply → check → schedule → END
    graph.add_edge("search_product", "generate_reply")
    graph.add_edge("generate_reply", "send_reply")
    graph.add_edge("send_reply", "check_availability")
    graph.add_edge("check_availability", "schedule_meeting")
    graph.add_edge("schedule_meeting", END)

    logger.info("✅ 워크플로우 그래프 (신규고객 분기 포함) 빌드 완료")

    return graph
