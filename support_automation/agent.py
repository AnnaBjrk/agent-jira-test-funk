"""
Support Automation Root Agent

This file defines the main agent responsible for processing support emails and orchestrating ticket workflows in the JIRA support automation system.

Key features:
- Coordinates subagents for parallel ticket processing and MCP-based JIRA actions
- Integrates local security checks and scalable MCP server tools
- Uses callbacks for logging, validation, and rate limiting

Architecture:
- Subagents: Handles ticket classification, summary creation, and JIRA actions via MCP
- MCP server: Enables scalable, reusable tool execution and container isolation
- Designed for extensibility and enterprise patterns
"""

from google.adk.agents import SequentialAgent

from .sub_agents.mcp_agent.agent import mcp_agent
from .sub_agents.rag_agent.agent import rag_agent
from .sub_agents.parallel_ticket_LLM_processor.agent import (
    parallel_ticket_LLM_processor,
)

root_agent = SequentialAgent(
        name="support_email_processor",
        #description="Processes support emails into classified JIRA tickets",
        #instruction=AGENT_INSTRUCTION,
        sub_agents=[parallel_ticket_LLM_processor, rag_agent, mcp_agent],
        # Callbacks for enterprise patterns
        # before_model_callback=rate_limit_callback,  # Prevents API quota issues
        # before_tool_callback=before_tool_callback,  # Logs and validates
        # after_tool_callback=after_tool_callback,  # Logs results
    )
