from __future__ import annotations

import os

import vertexai
from dotenv import load_dotenv
from google.adk import Agent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

from support_automation.config import config
from support_automation.prompts.agent_instruction_multi import MCP_AGENT_INSTRUCTION

# Load environment variables from .env
load_dotenv()

JIRA_MCP_SERVER_URL = os.getenv("JIRA_MCP_SERVER_URL", "http://127.0.0.1:8081/mcp")


vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))

url = JIRA_MCP_SERVER_URL


mcp_agent = Agent(
    model=config.agent.model,
    instruction=MCP_AGENT_INSTRUCTION,
    name="mcp_agent",
    tools=[McpToolset(connection_params=StreamableHTTPConnectionParams(url=url))]
)
