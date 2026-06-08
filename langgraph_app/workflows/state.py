# langgraph_app/workflows/state.py
"""
LangGraph State 정의

워크플로우 전체에서 공유되는 상태(State)를 정의합니다.
각 노드는 이 State를 읽고, 자신의 결과를 State에 기록합니다.
"""
from typing import TypedDict, Optional, List, Dict, Any
from dataclasses import dataclass, field


class CustomerInquiryState(TypedDict, total=False):
    """
    고객 이메일 문의 처리 워크플로우의 State

    노드 간 데이터 흐름:
    ┌─────────────────────────────────────────────────────┐
    │ fetch_emails → emails                                │
    │ analyze_email → customer_info, is_new_customer       │
    │ register_lead → lead_id, lead_url                    │
    │ search_product → product_answer                      │
    │ generate_reply → reply_subject, reply_body           │
    │ send_reply → reply_sent                              │
    │ check_availability → available_slots                 │
    │ schedule_meeting → meeting_scheduled, meeting_info   │
    └─────────────────────────────────────────────────────┘

    NOTE: Any 타입 사용 — LangGraph의 JSON Schema 검증 호환성 확보
    """

    # ── 입력 ──
    minutes_ago: Any               # 몇 분 전부터 이메일을 확인할지

    # ── Step 1: 이메일 조회 (fetch_emails) ──
    emails: Any                    # 수신된 이메일 목록 (List[Dict])
    current_email: Any             # 현재 처리 중인 이메일 (Dict)
    email_count: Any               # 조회된 이메일 수 (int)

    # ── Step 2: 이메일 분석 (analyze_email) ──
    customer_info: Any             # AI가 추출한 고객 정보 (Dict)
    is_new_customer: Any           # 신규 고객 여부 (bool)

    # ── Step 3: CRM 등록 (register_lead) ──
    lead_id: Any                   # Salesforce Lead ID (Optional[str])
    lead_url: Any                  # Lead URL (Optional[str])

    # ── Step 4: 제품 답변 검색 (search_product) ──
    product_answer: Any            # CS Agent의 RAG 기반 답변 (str)

    # ── Step 5: 답변 생성 (generate_reply) ──
    reply_subject: Any             # 생성된 답변 제목 (str)
    reply_body: Any                # 생성된 답변 본문 (str)

    # ── Step 6: 답변 발송 (send_reply) ──
    reply_sent: Any                # 발송 성공 여부 (bool)

    # ── Step 7: 일정 확인 (check_availability) ──
    available_slots: Any           # 가용 시간대 목록 (List[Dict])

    # ── Step 8: 미팅 예약 (schedule_meeting) ──
    meeting_scheduled: Any         # 미팅 예약 성공 여부 (bool)
    meeting_info: Any              # 미팅 상세 정보 (Dict)

    # ── 메타 ──
    error: Any                     # 에러 메시지 (Optional[str])
    workflow_log: Any              # 각 스텝 실행 로그 (List[str])
