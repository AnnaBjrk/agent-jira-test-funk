"""
Shared JIRA client for the support automation system.

Used by both:
- mcp_server.py (for MCP tools)
- __main__.py (for polling)
"""

import logging

from jira import JIRA
from jira.exceptions import JIRAError
from requests.exceptions import ConnectionError, Timeout

from .config import config
from .utils import retry

logger = logging.getLogger(__name__)

# Module-level JIRA client cache
_jira_client: JIRA | None = None

# Exceptions that are safe to retry (transient failures)
RETRYABLE_EXCEPTIONS = (ConnectionError, Timeout, JIRAError)


def get_jira_client() -> JIRA | None:
    """Get or create a cached JIRA client instance."""
    global _jira_client

    if _jira_client is not None:
        return _jira_client

    try:
        _jira_client = JIRA(
            server=config.jira.server_url,
            basic_auth=(config.jira.email, config.jira.api_token),
        )
        logger.info("Connected to JIRA successfully")
        return _jira_client
    except Exception as exc:
        logger.error(f"Failed to connect to JIRA: {exc}")
        return None


@retry(max_attempts=3, base_delay=1.0, exceptions=RETRYABLE_EXCEPTIONS)
def jira_create_issue(jira: JIRA, fields: dict):
    """Create a JIRA issue with retry logic."""
    return jira.create_issue(fields=fields)


@retry(max_attempts=3, base_delay=1.0, exceptions=RETRYABLE_EXCEPTIONS)
def jira_get_issue(jira: JIRA, ticket_key: str):
    """Get a JIRA issue with retry logic."""
    return jira.issue(ticket_key)


@retry(max_attempts=3, base_delay=1.0, exceptions=RETRYABLE_EXCEPTIONS)
def jira_add_comment(jira: JIRA, issue, comment: str):
    """Add a comment to a JIRA issue with retry logic."""
    return jira.add_comment(issue, comment)


@retry(max_attempts=3, base_delay=1.0, exceptions=RETRYABLE_EXCEPTIONS)
def jira_update_issue(issue, fields: dict):
    """Update a JIRA issue with retry logic."""
    return issue.update(fields=fields)


@retry(max_attempts=3, base_delay=1.0, exceptions=RETRYABLE_EXCEPTIONS)
def jira_transition_issue(jira: JIRA, issue, transition_id: str):
    """Transition a JIRA issue with retry logic."""
    return jira.transition_issue(issue, transition_id)
