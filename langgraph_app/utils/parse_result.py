# langgraph_app/utils/parse_result.py
"""
MCP Tool 결과 파싱 유틸리티

langchain-mcp-adapters의 tool.ainvoke()는 다양한 형태로 결과를 반환할 수 있음:
- str (JSON 문자열)
- dict (이미 파싱된 딕셔너리)
- ToolMessage (langchain 메시지 객체)
- list (content blocks)

이 모듈은 모든 형태를 안전하게 dict로 변환합니다.
"""
import json
import ast
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def parse_mcp_result(result: Any) -> Dict:
    """
    MCP tool 결과를 안전하게 dict로 파싱합니다.

    Args:
        result: tool.ainvoke()의 반환값 (str, dict, ToolMessage, list 등)

    Returns:
        파싱된 dict
    """
    logger.debug(f"🔍 parse_mcp_result — type={type(result).__name__}, value={repr(result)[:200]}")

    # 1. ToolMessage 등 content 속성이 있는 객체 → content 추출
    if hasattr(result, 'content'):
        logger.debug(f"   → content 속성 발견, 추출 중...")
        result = result.content

    # 2. str → JSON 파싱
    if isinstance(result, str):
        # 2a. 표준 JSON 파싱 시도
        try:
            parsed = json.loads(result)
            logger.debug(f"   → JSON 파싱 성공: {type(parsed).__name__}")
            if isinstance(parsed, dict):
                return parsed
            elif isinstance(parsed, list):
                return {"items": parsed, "count": len(parsed)}
            else:
                return {"value": parsed}
        except json.JSONDecodeError:
            pass

        # 2b. Python literal 파싱 시도 (single quotes 등)
        try:
            parsed = ast.literal_eval(result)
            logger.debug(f"   → literal_eval 파싱 성공: {type(parsed).__name__}")
            if isinstance(parsed, dict):
                return parsed
            elif isinstance(parsed, list):
                return {"items": parsed, "count": len(parsed)}
            else:
                return {"value": parsed}
        except (ValueError, SyntaxError):
            pass

        # 2c. 파싱 실패 → raw 문자열로 반환
        logger.warning(f"   → 파싱 실패, raw 문자열로 반환")
        return {"raw": result}

    # 3. dict → 그대로 반환
    if isinstance(result, dict):
        logger.debug(f"   → 이미 dict")
        return result

    # 4. list → content blocks일 수 있음
    if isinstance(result, list):
        logger.debug(f"   → list ({len(result)}개 항목)")
        for item in result:
            # TextContent block 처리
            if isinstance(item, dict) and "text" in item:
                try:
                    return json.loads(item["text"])
                except (json.JSONDecodeError, TypeError):
                    pass
            if hasattr(item, 'text'):
                try:
                    return json.loads(item.text)
                except (json.JSONDecodeError, TypeError):
                    pass
        # list 자체를 반환
        return {"items": result, "count": len(result)}

    # 5. 기타 → str 변환
    logger.warning(f"   → 알 수 없는 타입: {type(result).__name__}")
    return {"raw": str(result)}
