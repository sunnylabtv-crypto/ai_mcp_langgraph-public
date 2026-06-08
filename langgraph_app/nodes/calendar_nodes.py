# langgraph_app/nodes/calendar_nodes.py
"""
Calendar 관련 노드들

MCP Tools 사용 (세션 직접 호출):
- get_calendar_events: 일정 조회
- add_calendar_event: 일정 추가
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, Any

from langgraph_app.workflows.state import CustomerInquiryState
from langgraph_app.utils.mcp_client import call_mcp_tool

logger = logging.getLogger(__name__)


async def check_availability_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 7: 향후 일정을 확인하여 미팅 가능한 시간대를 파악합니다.

    MCP Tool: get_calendar_events
    AI 사용: ❌ (단순 API 호출 + 로직)
    """
    logger.info("📅 [Node] check_availability — 일정 확인 시작")

    result = await call_mcp_tool("get_calendar_events", {
        "days": 7,
        "max_results": 20
    })

    existing_events = result.get("events", [])

    # 간단한 빈 시간대 제안 로직
    now = datetime.now()
    candidate_hours = [10, 14, 16]
    available_slots = []

    for day_offset in range(1, 4):
        candidate_date = now + timedelta(days=day_offset)

        if candidate_date.weekday() >= 5:
            continue

        for hour in candidate_hours:
            slot_start = candidate_date.replace(
                hour=hour, minute=0, second=0, microsecond=0
            )
            slot_end = slot_start + timedelta(hours=1)

            conflict = False
            for event in existing_events:
                event_start = event.get("start", "")
                if slot_start.strftime("%Y-%m-%d %H") in event_start:
                    conflict = True
                    break

            if not conflict:
                available_slots.append({
                    "start": slot_start.strftime("%Y-%m-%d %H:%M"),
                    "end": slot_end.strftime("%Y-%m-%d %H:%M"),
                    "label": f"{slot_start.strftime('%m/%d(%a) %H:%M')}~{slot_end.strftime('%H:%M')}"
                })

    available_slots = available_slots[:3]

    logger.info(f"✅ [Node] check_availability — {len(available_slots)}개 가용 슬롯 확인")

    return {
        "available_slots": available_slots,
        "workflow_log": state.get("workflow_log", []) + [
            f"📅 일정 확인: 기존 {len(existing_events)}개, 가용 슬롯 {len(available_slots)}개"
        ]
    }


async def schedule_meeting_node(state: CustomerInquiryState) -> Dict[str, Any]:
    """
    Step 8: 고객과의 미팅 일정을 생성합니다.

    MCP Tool: add_calendar_event
    AI 사용: ❌ (단순 API 호출)
    """
    logger.info("📅 [Node] schedule_meeting — 미팅 예약 시작")

    customer_info = state.get("customer_info", {})
    available_slots = state.get("available_slots", [])

    if not available_slots:
        logger.warning("⚠️ [Node] schedule_meeting — 가용 슬롯 없음, 건너뜀")
        return {
            "meeting_scheduled": False,
            "meeting_info": {},
            "workflow_log": state.get("workflow_log", []) + [
                "⚠️ 미팅 예약 건너뜀: 가용 시간대 없음"
            ]
        }

    slot = available_slots[0]
    customer_name = customer_info.get("name", "고객")
    customer_company = customer_info.get("company", "")

    title = f"고객 미팅 — {customer_name}"
    if customer_company:
        title += f" ({customer_company})"

    result = await call_mcp_tool("add_calendar_event", {
        "title": title,
        "start_datetime": slot["start"],
        "end_datetime": slot["end"],
        "description": (
            f"고객: {customer_name}\n"
            f"회사: {customer_company}\n"
            f"이메일: {customer_info.get('email', '')}\n"
            f"문의 관련 후속 미팅"
        ),
        "location": "온라인 미팅 (링크 추후 공유)"
    })

    success = result.get("status") == "success"
    event_info = result.get("event", {})

    logger.info(f"{'✅' if success else '❌'} [Node] schedule_meeting — "
                f"미팅 {'예약 완료' if success else '예약 실패'}")

    return {
        "meeting_scheduled": success,
        "meeting_info": {
            "title": title,
            "start": slot["start"],
            "end": slot["end"],
            "event_id": event_info.get("id", ""),
            "html_link": event_info.get("html_link", "")
        },
        "workflow_log": state.get("workflow_log", []) + [
            f"📅 미팅 {'예약 완료' if success else '예약 실패'}: "
            f"{title} @ {slot.get('label', slot['start'])}"
        ]
    }
