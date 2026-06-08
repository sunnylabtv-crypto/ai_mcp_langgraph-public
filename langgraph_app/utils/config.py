# langgraph_app/utils/config.py
"""
Configuration management
"""
import os
from dotenv import load_dotenv

load_dotenv()

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

# FastMCP Server
FASTMCP_URL = os.getenv("FASTMCP_URL", "http://localhost:8000/mcp?user_id=admin&client_type=langgraph")

# LangGraph Server
LANGGRAPH_HOST = os.getenv("LANGGRAPH_HOST", "0.0.0.0")
LANGGRAPH_PORT = int(os.getenv("LANGGRAPH_PORT", "7002"))

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
