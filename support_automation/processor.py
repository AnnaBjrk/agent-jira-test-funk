"""
Shared ticket processing logic.

Used by both polling mode (__main__.py) and webhook mode (webhook.py).
"""

import logging
import re
from typing import Any

from google.adk.runners import InMemoryRunner
from google.genai.types import Part, UserContent

logger = logging.getLogger(__name__)

# Regex pattern for email extraction
EMAIL_PATTERN = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"


def extract_sender_email_from_dict(issue_data: dict[str, Any]) -> str:
    """
    Extract sender email from webhook payload (dict format).

    Priority:
    1. Reporter's emailAddress field
    2. Reporter's displayName (if it looks like an email)
    3. First email found in description
    4. Fallback to unknown@example.com
    """
    fields = issue_data.get("fields", {})
    if isinstance(fields, dict):
        reporter = fields.get("reporter", {})
        if isinstance(reporter, dict):
            # Try emailAddress
            email = reporter.get("emailAddress")
            if isinstance(email, str) and re.match(EMAIL_PATTERN, email):
                return email

            # Try displayName
            display_name = reporter.get("displayName", "")
            if isinstance(display_name, str) and re.match(EMAIL_PATTERN, display_name):
                return display_name

        # Try description
        description = fields.get("description", "") or ""
        if isinstance(description, str):
            matches = re.findall(EMAIL_PATTERN, description)
            if matches:
                return str(matches[0])

    return "unknown@example.com"


def extract_sender_email_from_issue(issue: Any) -> str:
    """
    Extract sender email from JIRA Issue object.

    Priority:
    1. Reporter's emailAddress field
    2. Reporter's displayName (if it looks like an email)
    3. First email found in description
    4. Fallback to unknown@example.com
    """
    reporter = issue.fields.reporter
    if reporter:
        # Try emailAddress
        email_attr = getattr(reporter, "emailAddress", None)
        if email_attr is not None:
            email = str(email_attr)
            if re.match(EMAIL_PATTERN, email):
                return email

        # Try displayName
        display_attr = getattr(reporter, "displayName", None)
        if display_attr is not None:
            display = str(display_attr)
            if re.match(EMAIL_PATTERN, display):
                return display

    # Fallback: search in description
    description: str = issue.fields.description or ""
    matches = re.findall(EMAIL_PATTERN, description)
    if matches:
        return str(matches[0])

    return "unknown@example.com"


def build_agent_input(
    ticket_key: str,
    sender_email: str,
    summary: str,
    description: str,
) -> str:
    """Build the standardized input text for the agent."""
    return f"""
Process this support email ticket:

INTAKE TICKET KEY: {ticket_key}
SENDER EMAIL: {sender_email}
SUBJECT: {summary}
EMAIL BODY:
{description}
"""


def run_agent_sync(
    runner: InMemoryRunner,
    session: Any,
    input_text: str,
) -> str:
    """
    Run the agent synchronously and collect response.

    Args:
        runner: ADK InMemoryRunner instance
        session: Active session from runner.session_service
        input_text: The prompt to send to the agent

    Returns:
        Concatenated text response from the agent
    """
    content = UserContent(parts=[Part(text=input_text)])

    result_parts = []
    for event in runner.run(
        user_id=session.user_id,
        session_id=session.id,
        new_message=content,
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    result_parts.append(part.text)

    return "\n".join(result_parts)
