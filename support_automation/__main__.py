"""
Entry point for support automation.

Polls JIRA for new email tickets and processes them through the agent.

Usage:
    python -m support_automation
    python -m support_automation 60 10  # Custom poll interval and max tickets
"""

import asyncio
import logging
import time

from google.adk.runners import InMemoryRunner

from support_automation.agent import root_agent
from support_automation.config import config
from support_automation.jira_client import get_jira_client
from support_automation.jira_service import quarantine_ticket
from support_automation.logging_config import configure_logging
from support_automation.processor import (
    build_agent_input,
    extract_sender_email_from_issue,
    run_agent_sync,
)
from support_automation.tools.security import validate_and_sanitize_email

# Configure logging
configure_logging()
logger = logging.getLogger(__name__)

# Track processed tickets (in-memory, resets on restart)
processed_tickets: set[str] = set()


def process_ticket(issue, runner: InMemoryRunner, session) -> bool:
    """
    Process a single JIRA ticket through the agent.

    Returns:
        True if processed successfully, False otherwise
    """
    logger.info(f"{'=' * 50}")
    logger.info(f"Processing: {issue.key} - {issue.fields.summary}")
    logger.info(f"{'=' * 50}")

    # Extract email data from the ticket
    description = issue.fields.description or ""
    sender_email = extract_sender_email_from_issue(issue)

    # ============================================
    # STEP 1: Security validation (BEFORE LLM)
    # This runs as pure Python - deterministic, no prompt injection risk
    # ============================================
    logger.info(f"Running security validation for {sender_email}...")
    security_result = validate_and_sanitize_email(
        sender_email=sender_email,
        email_body=description,
    )

    if security_result["should_quarantine"] or not security_result["valid"]:
        # Security failed - quarantine directly without involving LLM
        reason = security_result["message"]
        logger.warning(f"Security check failed: {reason}")
        logger.info(f"Quarantining {issue.key} (no LLM involved)")

        quarantine_ticket(
            ticket_key=issue.key,
            reason=f"Security validation failed: {reason}",
        )

        processed_tickets.add(issue.key)
        return False

    logger.info(f"Security check passed: {security_result['message']}")

    # ============================================
    # STEP 2: LLM Agent for classification and ticket creation
    # Security already validated - agent just classifies and creates
    # ============================================
    # Use sanitized content from security check
    sanitized_description = security_result["sanitized_content"]

    # Build the input for the agent
    input_text = build_agent_input(
        ticket_key=issue.key,
        sender_email=sender_email,
        summary=issue.fields.summary,
        description=sanitized_description,
    )

    try:
        result = run_agent_sync(runner, session, input_text)
        logger.info(f"Result:\n{result}")
        processed_tickets.add(issue.key)
        return True

    except Exception as e:
        logger.error(f"Error processing {issue.key}: {e}")
        return False


async def poll_for_tickets() -> None:
    """
    Main polling loop.

    Continuously checks JIRA for new email tickets and processes them.
    Runs until interrupted with Ctrl+C.
    """
    # Validate config before starting
    config.validate()

    # Connect to JIRA
    jira = get_jira_client()
    if not jira:
        logger.error("Could not connect to JIRA. Check your configuration.")
        return

    # Initialize ADK runner and session
    # Note: app_name should match across runner and session
    runner = InMemoryRunner(agent=root_agent, app_name="support_automation")
    session = await runner.session_service.create_session(
        user_id="support_automation_user",
        app_name="support_automation",
    )

    # JQL query to find unprocessed email tickets
    jql = (
        f"project = {config.jira.project} "
        f'AND issuetype = "Email request" '
        f'AND status = "Email Intake" '
        f"ORDER BY created DESC"
    )

    logger.info("=" * 50)
    logger.info("SUPPORT AUTOMATION STARTED")
    logger.info("=" * 50)
    logger.info(f"Project: {config.jira.project}")
    logger.info(f"Poll interval: {config.agent.poll_interval}s")
    logger.info(f"Max tickets per poll: {config.agent.max_tickets_per_poll}")
    logger.info("Press Ctrl+C to stop\n")

    try:
        while True:
            logger.info(f"[{time.strftime('%H:%M:%S')}] Checking for new tickets...")

            try:
                # Search for tickets
                issues = jira.search_issues(
                    jql,
                    maxResults=config.agent.max_tickets_per_poll,
                )

                # Filter out already processed tickets
                new_issues = [
                    issue for issue in issues if issue.key not in processed_tickets
                ]

                if new_issues:
                    logger.info(f"Found {len(new_issues)} new ticket(s)")
                    for issue in new_issues:
                        process_ticket(issue, runner, session)
                else:
                    logger.info("No new tickets")

            except Exception as e:
                logger.error(f"Error during poll: {e}")

            # Wait before next poll
            await asyncio.sleep(config.agent.poll_interval)

    except KeyboardInterrupt:
        logger.info("\nStopping...")
        logger.info(f"Processed {len(processed_tickets)} ticket(s)")
        if processed_tickets:
            logger.info(f"Tickets: {', '.join(sorted(processed_tickets))}")


def main():
    """Entry point."""
    import sys

    # Allow overriding poll interval from command line
    if len(sys.argv) > 1:
        try:
            config.agent.poll_interval = int(sys.argv[1])
        except ValueError:
            pass

    if len(sys.argv) > 2:
        try:
            config.agent.max_tickets_per_poll = int(sys.argv[2])
        except ValueError:
            pass

    # Run the async polling loop
    try:
        asyncio.run(poll_for_tickets())
    except KeyboardInterrupt:
        # Graceful shutdown - no traceback
        pass


if __name__ == "__main__":
    main()
