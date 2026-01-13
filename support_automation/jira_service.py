"""
JIRA business operations.

High-level operations that combine multiple JIRA API calls.
Used by MCP tools and potentially other integrations.

This separates business logic from the MCP protocol layer,
making the code more testable and reusable.
"""

import logging

from .config import config
from .constants import IssueType, Priority
from .jira_client import (
    get_jira_client,
    jira_add_comment,
    jira_create_issue,
    jira_get_issue,
    jira_transition_issue,
)

logger = logging.getLogger(__name__)


def create_ticket(
    summary: str,
    description: str,
    company: str = "",
    issue_type: str = IssueType.TASK,
    priority: str = Priority.MEDIUM,
    systems: list[str] = None,
) -> dict:
    """
    Create a new JIRA ticket.
        Labels include:
        - "from_agent" (always added)
        - company name (if provided)
        - all systems (if provided and validated)

    Args:
        summary: Ticket title (max 255 chars). Will be truncated if longer.
        description: Ticket description/body with full details.
        company: Company name to add as a label.
        issue_type: One of "Incident", "Bug", "Question", or "Task".
        priority: One of "Highest", "High", "Medium", "Low", "Lowest".

    Returns:
        Dict with ticket_key, ticket_url, and status.
    """
    logger.info(f"Creating ticket: {summary[:50]}...")

    jira = get_jira_client()
    if not jira:
        return {"status": "error", "message": "Could not connect to JIRA"}

    # Truncate summary if too long (JIRA limit)
    if len(summary) > 255:
        summary = summary[:252] + "..."

    try:
        labels = ["agent-created"]
        if company:
            labels.append(company.replace(" ", "-"))
        if systems:
            labels.extend(systems)

        issue_dict = {
            "project": {"key": config.jira.project},
            "summary": summary,
            "description": description,
            "issuetype": {"name": issue_type},
            "priority": {"name": priority},
            "labels": labels,
        }

        new_issue = jira_create_issue(jira, issue_dict)
        ticket_url = f"{config.jira.server_url}/browse/{new_issue.key}"

        logger.info(f"Created ticket: {new_issue.key}")
        return {
            "status": "success",
            "message": f"Created ticket {new_issue.key}",
            "ticket_key": new_issue.key,
            "ticket_url": ticket_url,
        }
    except Exception as exc:
        logger.error(f"Failed to create ticket: {exc}")
        return {"status": "error", "message": f"Failed to create ticket: {exc}"}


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
    logger.info(f"Archiving: {intake_ticket_key} → {new_ticket_key}")

    jira = get_jira_client()
    if not jira:
        return {"status": "error", "message": "Could not connect to JIRA"}

    try:
        issue = jira_get_issue(jira, intake_ticket_key)

        # 1. Add comment linking to new ticket
        comment = (
            f"Processed by support automation.\n\n"
            f"New ticket: [{new_ticket_key}|{new_ticket_url}]"
        )
        jira_add_comment(jira, issue, comment)

        # 2. Link tickets (best effort - comment already has reference)
        try:
            jira.create_issue_link(
                type="relates to",
                inwardIssue=intake_ticket_key,
                outwardIssue=new_ticket_key,
            )
        except Exception:
            pass  # Comment already has the reference

        # 3. Transition to archived status (find the right transition)
        transitions = jira.transitions(issue)
        for t in transitions:
            if any(
                word in t["name"].lower() for word in ["processed", "archived", "done"]
            ):
                jira_transition_issue(jira, issue, t["id"])
                break

        logger.info(f"Archived: {intake_ticket_key}")
        return {
            "status": "success",
            "message": f"Archived {intake_ticket_key}, linked to {new_ticket_key}",
        }
    except Exception as exc:
        logger.error(f"Failed to archive: {exc}")
        return {"status": "error", "message": f"Failed to archive: {exc}"}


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
    logger.info(f"Quarantining: {ticket_key} - {reason}")

    jira = get_jira_client()
    if not jira:
        return {"status": "error", "message": "Could not connect to JIRA"}

    try:
        issue = jira_get_issue(jira, ticket_key)

        # 1. Add warning comment
        comment = (
            f"QUARANTINED - Security Review Required\n\n"
            f"Reason: {reason}\n\n"
            f"This email was flagged by automated security checks. "
            f"Please review manually before processing."
        )
        jira_add_comment(jira, issue, comment)

        # 2. Transition to Quarantine status
        transitions = jira.transitions(issue)
        for t in transitions:
            if "quarantine" in t["name"].lower():
                jira_transition_issue(jira, issue, t["id"])
                break

        logger.info(f"Quarantined: {ticket_key}")
        return {
            "status": "success",
            "message": f"Quarantined {ticket_key}: {reason}",
            "ticket_key": ticket_key,
        }
    except Exception as exc:
        logger.error(f"Failed to quarantine: {exc}")
        return {"status": "error", "message": f"Failed to quarantine: {exc}"}


def get_ticket(ticket_key: str) -> dict:
    """
    Retrieve details of an existing JIRA ticket.

    Args:
        ticket_key: The ticket key (e.g., "SUP-123").

    Returns:
        Dict with ticket details including key, summary, description,
        issue_type, status, priority, and URL.
    """
    logger.info(f"Getting ticket: {ticket_key}")

    jira = get_jira_client()
    if not jira:
        return {"status": "error", "message": "Could not connect to JIRA"}

    try:
        issue = jira_get_issue(jira, ticket_key)
        logger.info(f"Retrieved: {ticket_key}")
        return {
            "status": "success",
            "ticket_key": issue.key,
            "summary": issue.fields.summary,
            "description": issue.fields.description or "",
            "issue_type": issue.fields.issuetype.name,
            "ticket_status": issue.fields.status.name,
            "priority": issue.fields.priority.name
            if issue.fields.priority
            else "Medium",
            "ticket_url": f"{config.jira.server_url}/browse/{issue.key}",
        }
    except Exception as exc:
        logger.error(f"Failed to get ticket: {exc}")
        return {"status": "error", "message": f"Failed to get ticket: {exc}"}
