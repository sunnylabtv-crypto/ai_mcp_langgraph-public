# langgraph_app/utils/mcp_client.py
"""
MCP Client — FastMCP Single Agent 서버(:8000)에 연결

두 가지 방식 제공:
1. get_mcp_tools() → LangChain Tool 리스트 (메타데이터/목록 조회용)
2. call_mcp_tool() → MCP 세션 직접 호출 (실제 도구 실행용)
   - langchain-mcp-adapters의 output validation을 우회
   - MCP 서버가 반환하는 원본 결과를 그대로 받아 파싱
"""
import json
import os
import logging
from typing import List, Dict, Any

from langchain_core.tools import BaseTool

logger = logging.getLogger(__name__)

FASTMCP_URL = os.getenv("FASTMCP_URL", "http://localhost:8000/mcp?user_id=admin&client_type=langgraph")

# 글로벌 MCP 세션 (mcp 라이브러리 직접 사용)
_mcp_session = None
_session_transport = None


async def get_mcp_tools():
    """
    FastMCP 서버에서 MCP tool 목록을 가져와 LangChain Tool로 변환.
    도구 목록/메타데이터 조회용.

    Returns:
        (tools, client) 튜플
    """
    from langchain_mcp_adapters.client import MultiServerMCPClient

    logger.info(f"🔗 FastMCP 서버 연결 중: {FASTMCP_URL}")

    client = MultiServerMCPClient(
        {
            "fastmcp": {
                "url": FASTMCP_URL,
                "transport": "streamable_http",
            }
        }
    )

    tools = await client.get_tools()

    tool_names = [t.name for t in tools]
    logger.info(f"✅ {len(tools)}개 MCP tool 로드 완료: {tool_names}")

    return tools, client


async def init_mcp_session():
    """
    MCP 세션을 직접 초기화합니다 (mcp 라이브러리 사용).
    call_mcp_tool()에서 사용할 세션을 생성합니다.
    """
    global _mcp_session, _session_transport

    from mcp.client.streamable_http import streamablehttp_client
    from mcp import ClientSession

    logger.info(f"🔗 MCP 직접 세션 초기화: {FASTMCP_URL}")

    # streamable_http 트랜스포트로 연결
    transport = streamablehttp_client(FASTMCP_URL)
    read_stream, write_stream, _ = await transport.__aenter__()
    _session_transport = transport

    # MCP 세션 생성 및 초기화
    session = ClientSession(read_stream, write_stream)
    await session.__aenter__()
    await session.initialize()

    _mcp_session = session

    # 세션 확인
    tools_result = await session.list_tools()
    tool_count = len(tools_result.tools) if tools_result.tools else 0
    logger.info(f"✅ MCP 직접 세션 초기화 완료 — {tool_count}개 도구 확인")

    return session


async def call_mcp_tool(tool_name: str, arguments: Dict[str, Any], _retry: bool = True) -> Dict[str, Any]:
    """
    MCP 세션을 통해 도구를 직접 호출합니다.
    langchain-mcp-adapters의 output validation을 우회합니다.

    Args:
        tool_name: MCP 도구 이름 (예: "fetch_unread_emails")
        arguments: 도구에 전달할 인자 딕셔너리
        _retry: 세션 오류 시 재연결 후 재시도 여부 (내부용)

    Returns:
        파싱된 결과 딕셔너리
    """
    global _mcp_session

    if _mcp_session is None:
        logger.warning("⚠️ MCP 세션 없음 — 자동 초기화 시도")
        await init_mcp_session()

    logger.info(f"🔧 MCP 직접 호출: {tool_name}({arguments})")

    try:
        # MCP 프로토콜로 직접 호출
        result = await _mcp_session.call_tool(tool_name, arguments)

        # isError 체크 — MCP 서버가 에러를 반환한 경우 (타입 검증 실패 등)
        is_error = getattr(result, 'isError', False)
        if is_error:
            logger.warning(f"⚠️ MCP 서버 에러 응답: {tool_name} (isError=True)")

        # CallToolResult → 텍스트 추출 → JSON 파싱
        if hasattr(result, 'content') and result.content:
            text_parts = []
            for block in result.content:
                if hasattr(block, 'text'):
                    text_parts.append(block.text)
                elif isinstance(block, dict) and 'text' in block:
                    text_parts.append(block['text'])

            raw_text = "\n".join(text_parts)
            logger.info(f"📨 MCP 응답 ({tool_name}): {raw_text[:300]}")

            # isError인 경우 — 에러 메시지에서 원본 데이터 복구 시도
            if is_error and "Output validation error:" in raw_text:
                logger.warning(f"⚠️ Output validation error 감지 — 원본 데이터 복구 시도")
                try:
                    # "Output validation error: {...} is not of type 'xxx'" 에서 dict 추출
                    import re
                    match = re.search(r"Output validation error: (\{.*\}) is not of type", raw_text, re.DOTALL)
                    if match:
                        # Python repr → JSON 변환 (single quotes → double quotes)
                        py_repr = match.group(1)
                        import ast
                        parsed = ast.literal_eval(py_repr)
                        logger.info(f"✅ 원본 데이터 복구 성공: {list(parsed.keys()) if isinstance(parsed, dict) else type(parsed)}")
                        return parsed
                except Exception as recovery_err:
                    logger.warning(f"⚠️ 원본 데이터 복구 실패: {recovery_err}")

            try:
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict):
                    return parsed
                elif isinstance(parsed, list):
                    return {"items": parsed, "count": len(parsed)}
                else:
                    return {"value": parsed}
            except json.JSONDecodeError:
                logger.warning(f"⚠️ JSON 파싱 실패: {raw_text[:200]}")
                return {"raw": raw_text}
        else:
            logger.warning(f"⚠️ MCP 응답에 content 없음: {result}")
            return {"raw": str(result)}

    except Exception as e:
        # 세션 오류 시 재연결 후 1회 재시도
        if _retry:
            logger.warning(f"⚠️ MCP 호출 실패, 세션 재연결 시도: {tool_name} — {e}")
            try:
                await close_mcp_session()
                await init_mcp_session()
                return await call_mcp_tool(tool_name, arguments, _retry=False)
            except Exception as reconnect_err:
                logger.error(f"❌ MCP 재연결 후에도 실패: {tool_name} — {reconnect_err}", exc_info=True)
                raise reconnect_err
        else:
            logger.error(f"❌ MCP 도구 호출 실패: {tool_name} — {e}", exc_info=True)
            raise


async def close_mcp_session():
    """MCP 세션 종료"""
    global _mcp_session, _session_transport

    if _mcp_session:
        try:
            await _mcp_session.__aexit__(None, None, None)
        except Exception:
            pass
        _mcp_session = None

    if _session_transport:
        try:
            await _session_transport.__aexit__(None, None, None)
        except Exception:
            pass
        _session_transport = None

    logger.info("✅ MCP 직접 세션 종료")


def get_tool_by_name(tools: List[BaseTool], name: str) -> BaseTool:
    """이름으로 특정 tool을 찾아 반환"""
    for tool in tools:
        if tool.name == name:
            return tool
    raise ValueError(f"Tool '{name}' not found. Available: {[t.name for t in tools]}")
