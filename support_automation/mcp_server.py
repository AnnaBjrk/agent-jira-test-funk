"""
MCP Server for JIRA tools.

Exposes JIRA operations as MCP tools that can be consumed
by any MCP-compatible client (ADK agents, Claude, Cursor, etc.).

The MCP tools are thin wrappers around jira_service.py functions,
keeping protocol concerns separate from business logic.

Usage:
    python -m support_automation.mcp_server
"""

import asyncio
import logging
import os

from fastmcp import FastMCP

from .config import config
from .constants import IssueType, Priority
from .jira_client import get_jira_client
from .jira_service import (
    archive_intake_ticket as service_archive,
)
from .jira_service import (
    create_ticket as service_create,
)
from .jira_service import (
    get_ticket as service_get,
)
from .jira_service import (
    quarantine_ticket as service_quarantine,
)
from .logging_config import configure_logging

logger = logging.getLogger(__name__)
configure_logging()

mcp = FastMCP("Support Automation JIRA Server")


@mcp.tool()
def create_jira_ticket(
    summary: str,
    description: str,
    company: str = "",
    issue_type: str = IssueType.TASK,
    priority: str = Priority.MEDIUM,
    systems: list[str] = None,
) -> dict:
    """
    Create a new JIRA ticket.

    Args:
        summary: Ticket title (max 255 chars). Keep it short and clear.
        description: Ticket description/body with full details.
        company: Company name to add as a label (from company_picker).
        issue_type: One of "Incident", "Bug", "Question", or "Task".
        priority: One of "Highest", "High", "Medium", "Low", "Lowest".
        systems: List of technology/system names to add as labels (auto-corrected to standard spelling).


    Returns:
        Dict with ticket_key, ticket_url, and status.
    """
    logger.info(f"create_jira_ticket: {summary[:50]}...")
     # Validate and auto-correct systems using Pydantic
    corrected_systems = None
    if systems:
        try:
            company_data = CompanyData(systems=systems, story=description)
            corrected_systems = company_data.systems
            logger.info(f"Systems auto-corrected: {systems} -> {corrected_systems}")
        except Exception as e:
            logger.warning(f"System validation failed: {e}. Using original systems.")
            corrected_systems = systems
    
    return service_create(summary, description, company, issue_type, priority, corrected_systems)


@mcp.tool()
def archive_intake_ticket(
    intake_ticket_key: str,
    new_ticket_key: str,
    new_ticket_url: str,
) -> dict:
    """
    Archive an email intake ticket after it has been processed.

    This adds a comment linking to the new ticket, creates a link between
    the tickets, adds tracking labels, and transitions to archived status.

    Args:
        intake_ticket_key: The original email ticket key (e.g., "SUP-100").
        new_ticket_key: The newly created ticket key (e.g., "SUP-101").
        new_ticket_url: Full URL to the new ticket.

    Returns:
        Dict with status and message.
    """
    logger.info(f"archive_intake_ticket: {intake_ticket_key} -> {new_ticket_key}")
    return service_archive(intake_ticket_key, new_ticket_key, new_ticket_url)


@mcp.tool()
def quarantine_ticket(
    ticket_key: str,
    reason: str,
) -> dict:
    """
    Quarantine a suspicious email ticket instead of processing it.

    This adds a warning comment, applies quarantine labels, and
    transitions to a review status for manual inspection.

    Args:
        ticket_key: The email ticket key to quarantine (e.g., "SUP-100").
        reason: Why this email was flagged (shown in the comment).

    Returns:
        Dict with status, message, and ticket_key.
    """
    logger.info(f"quarantine_ticket: {ticket_key} - {reason}")
    return service_quarantine(ticket_key, reason)


@mcp.tool()
def get_ticket(ticket_key: str) -> dict:
    """
    Retrieve details of an existing JIRA ticket.

    Args:
        ticket_key: The ticket key (e.g., "SUP-123").

    Returns:
        Dict with ticket details including key, summary, description,
        issue_type, status, priority, and URL.
    """
    logger.info(f"get_ticket: {ticket_key}")
    return service_get(ticket_key)


def main():
    """Run the MCP server."""
    port = int(os.getenv("MCP_PORT", "8081"))
    host = os.getenv("MCP_HOST", "127.0.0.1")

    logger.info("=" * 50)
    logger.info("JIRA MCP SERVER")
    logger.info("=" * 50)
    logger.info(f"Host: {host}")
    logger.info(f"Port: {port}")
    logger.info(f"JIRA Project: {config.jira.project}")
    logger.info("Press Ctrl+C to stop\n")

    # Validate config before starting
    config.validate()

    # Test JIRA connection
    get_jira_client()

    asyncio.run(
        mcp.run_async(
            transport="streamable-http",
            host=host,
            port=port,
        )
    )


if __name__ == "__main__":
    main()
