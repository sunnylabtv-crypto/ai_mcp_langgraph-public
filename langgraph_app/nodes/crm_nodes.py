# langgraph_app/nodes/crm_nodes.py
"""
CRM (Salesforce) 관련 노드들

MCP Tools 사용 (세션 직접 호출):
- create_salesforce_lead: Lead 생성
"""
import logging
from typing import Dict, Any

from langgraph_app.workflows.state import CustomerInquiryState
from langgraph_app.utils.mcp_client import call_mcp_tool

logger = logging.getLogger(__name__)


async def register_lead_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 3: 신규 고객을 Salesforce에 Lead로 등록합니다.

    MCP Tool: create_salesforce_lead
    AI 사용: ❌ (단순 API 호출)
    조건: is_new_customer == True 일 때만 실행
    """
    logger.info("📊 [Node] register_lead — Salesforce Lead 등록 시작")

    customer_info = state.get("customer_info", {})

    name = customer_info.get("name", "")
    company = customer_info.get("company", "")
    email = customer_info.get("email", "")

    if not all([name, company, email]):
        logger.warning("⚠️ [Node] register_lead — 필수 정보 부족, 건너뜀")
        return {
            "lead_id": None,
            "lead_url": None,
            "workflow_log": state.get("workflow_log", []) + [
                f"⚠️ Lead 등록 건너뜀: 필수 정보 부족 (name={name}, company={company})"
            ]
        }

    result = await call_mcp_tool("create_salesforce_lead", {
        "customer_name": name,
        "customer_company": company,
        "customer_email": email,
        "customer_title": customer_info.get("title", ""),
        "customer_phone": customer_info.get("phone", "")
    })

    lead_id = result.get("lead_id")
    lead_url = result.get("lead_url", "")
    success = result.get("status") == "success"

    logger.info(f"{'✅' if success else '❌'} [Node] register_lead — "
                f"Lead {'생성 완료' if success else '생성 실패'}: {lead_id}")

    return {
        "lead_id": lead_id,
        "lead_url": lead_url,
        "workflow_log": state.get("workflow_log", []) + [
            f"📊 Lead {'등록 완료' if success else '등록 실패'}: "
            f"{name} ({company}) → {lead_id or 'N/A'}"
        ]
    }


async def skip_lead_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    기존 고객인 경우 Lead 등록을 건너뜁니다.

    AI 사용: ❌
    조건: is_new_customer == False 일 때 실행
    """
    logger.info("⏭️ [Node] skip_lead — 기존 고객, Lead 등록 건너뜀")

    return {
        "lead_id": None,
        "lead_url": None,
        "workflow_log": state.get("workflow_log", []) + [
            "⏭️ 기존 고객 — Lead 등록 건너뜀"
        ]
    }
