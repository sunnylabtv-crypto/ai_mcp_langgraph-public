# langgraph_app/nodes/email_nodes.py
"""
이메일 관련 노드들

MCP Tools 사용 (세션 직접 호출):
- fetch_unread_emails: 이메일 조회
- analyze_email_with_ai: AI 이메일 분석 (🤖 AI 사용)
- generate_email_reply: AI 답변 생성 (🤖 AI 사용)
- send_email_reply: 이메일 발송
"""
import logging
from typing import Dict, Any

from langgraph_app.workflows.state import CustomerInquiryState
from langgraph_app.utils.mcp_client import call_mcp_tool

logger = logging.getLogger(__name__)


async def fetch_emails_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 1: 최근 이메일을 조회합니다.

    MCP Tool: fetch_unread_emails
    AI 사용: ❌ (단순 API 호출)
    """
    logger.info("📧 [Node] fetch_emails — 이메일 조회 시작")

    minutes_ago = state.get("minutes_ago", 30)

    result = await call_mcp_tool("fetch_unread_emails", {
        "minutes_ago": minutes_ago,
        "max_results": 10
    })

    emails = result.get("emails", [])
    email_count = len(emails)
    current_email = emails[0] if emails else {}

    logger.info(f"✅ [Node] fetch_emails — {email_count}개 이메일 조회 완료")

    return {
        "emails": emails,
        "current_email": current_email,
        "email_count": email_count,
        "workflow_log": state.get("workflow_log", []) + [
            f"📧 이메일 {email_count}개 조회 (최근 {minutes_ago}분)"
        ]
    }


async def analyze_email_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 2: AI로 이메일을 분석하여 고객 정보를 추출합니다.

    MCP Tool: analyze_email_with_ai
    AI 사용: ✅ (OpenAI가 이메일 내용에서 이름, 회사, 직급 등 추출)
    """
    logger.info("🤖 [Node] analyze_email — AI 이메일 분석 시작")

    current_email = state.get("current_email", {})

    if not current_email:
        return {
            "customer_info": {},
            "is_new_customer": False,
            "error": "처리할 이메일이 없습니다.",
            "workflow_log": state.get("workflow_log", []) + ["⚠️ 처리할 이메일 없음"]
        }

    result = await call_mcp_tool("analyze_email_with_ai", {
        "email_content": current_email.get("content", ""),
        "sender_email": current_email.get("sender", "")
    })

    customer_info = result.get("data", {})
    has_all_info = customer_info.get("has_all_info", False)

    logger.info(f"✅ [Node] analyze_email — 고객: {customer_info.get('name', 'unknown')}, "
                f"정보완전: {has_all_info}")

    return {
        "customer_info": customer_info,
        "is_new_customer": has_all_info,
        "workflow_log": state.get("workflow_log", []) + [
            f"🤖 AI 분석 완료: {customer_info.get('name', '미확인')} "
            f"({customer_info.get('company', '미확인')})"
        ]
    }


async def generate_reply_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 5: AI가 고객 맞춤 답변 이메일을 생성합니다.

    MCP Tool: generate_email_reply
    AI 사용: ✅ (OpenAI가 고객 정보 + 제품 답변을 조합하여 자연스러운 답변 작성)
    """
    logger.info("✍️ [Node] generate_reply — AI 답변 생성 시작")

    customer_info = state.get("customer_info", {})
    product_answer = state.get("product_answer", "")
    current_email = state.get("current_email", {})

    original_subject = current_email.get("subject", "고객 문의")
    enhanced_subject = original_subject
    if product_answer:
        enhanced_subject = f"{original_subject} (제품정보: {product_answer[:100]})"

    result = await call_mcp_tool("generate_email_reply", {
        "customer_name": customer_info.get("name", ""),
        "customer_company": customer_info.get("company", ""),
        "customer_title": customer_info.get("title", ""),
        "customer_phone": customer_info.get("phone", ""),
        "customer_email": customer_info.get("email", ""),
        "original_subject": enhanced_subject,
        "has_all_info": customer_info.get("has_all_info", False),
        "missing_fields": customer_info.get("missing_fields", [])
    })

    reply_data = result.get("data", {})
    reply_subject = reply_data.get("subject", f"Re: {original_subject}")
    reply_body = reply_data.get("body", "")

    logger.info(f"✅ [Node] generate_reply — 답변 생성 완료: {reply_subject}")

    return {
        "reply_subject": reply_subject,
        "reply_body": reply_body,
        "workflow_log": state.get("workflow_log", []) + [
            f"✍️ AI 답변 생성: {reply_subject}"
        ]
    }


async def send_reply_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 6: 생성된 답변을 고객에게 이메일로 발송합니다.

    MCP Tool: send_email_reply
    AI 사용: ❌ (단순 API 호출)
    """
    logger.info("📤 [Node] send_reply — 이메일 발송 시작")

    current_email = state.get("current_email", {})
    to_email = current_email.get("sender", "")
    reply_subject = state.get("reply_subject", "")
    reply_body = state.get("reply_body", "")

    if not to_email:
        return {
            "reply_sent": False,
            "error": "발송할 이메일 주소가 없습니다.",
            "workflow_log": state.get("workflow_log", []) + ["⚠️ 발송 실패: 이메일 주소 없음"]
        }

    result = await call_mcp_tool("send_email_reply", {
        "to_email": to_email,
        "subject": reply_subject,
        "body": reply_body,
        "original_email_id": current_email.get("id", "")
    })

    success = result.get("status") == "success"

    logger.info(f"{'✅' if success else '❌'} [Node] send_reply — "
                f"발송 {'성공' if success else '실패'}: {to_email}")

    return {
        "reply_sent": success,
        "workflow_log": state.get("workflow_log", []) + [
            f"📤 이메일 발송 {'성공' if success else '실패'}: {to_email}"
        ]
    }
