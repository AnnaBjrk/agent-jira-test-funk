"""
Webhook handler for JIRA events.

This module provides an HTTP endpoint that receives JIRA webhooks
instead of polling. Used for Cloud Run deployment.

Architecture:
- This service receives JIRA webhooks and runs the agent
- Connects to MCP server for JIRA tools (separate service)
- Set JIRA_MCP_SERVER_URL env var to point to your MCP server

JIRA sends a POST request when:
- A new issue is created
- An issue is updated
- etc.

We filter for "Email Intake" issues and process them through the agent.
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from google.adk.runners import InMemoryRunner

from .agent import root_agent
from .config import config
from .constants import TicketStatus
from .jira_service import quarantine_ticket
from .logging_config import configure_logging
from .processor import (
    build_agent_input,
    extract_sender_email_from_dict,
    run_agent_sync,
)
from .tools.security import validate_and_sanitize_email

# MCP server URL - from environment or default for local dev
JIRA_MCP_SERVER_URL = os.getenv("JIRA_MCP_SERVER_URL", "http://127.0.0.1:8081/mcp")

# Configure logging
configure_logging()
logger = logging.getLogger(__name__)

# ADK runner - initialized once at startup
runner: InMemoryRunner | None = None
session = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, cleanup on shutdown."""
    global runner, session

    logger.info("=" * 50)
    logger.info("SUPPORT AUTOMATION WEBHOOK SERVER")
    logger.info("=" * 50)

    # Validate config
    config.validate()

    # Initialize ADK runner with agent connected to MCP server
    logger.info(f"Connecting to MCP server: {JIRA_MCP_SERVER_URL}")
    runner = InMemoryRunner(agent=root_agent, app_name="support_automation")
    session = await runner.session_service.create_session(
        user_id="webhook_processor",
        app_name="support_automation",
    )

    logger.info("Agent initialized")
    logger.info(f"Project: {config.jira.project}")
    logger.info("Ready to receive webhooks\n")

    yield

    logger.info("Shutting down...")


app = FastAPI(
    title="Support Automation Webhook",
    description="Receives JIRA webhooks and processes support emails",
    lifespan=lifespan,
)


async def process_ticket(issue_data: dict) -> dict:
    """Process a single ticket through the agent."""
    global runner, session

    if not runner or not session:
        raise HTTPException(status_code=503, detail="Agent not initialized")

    issue_key = issue_data.get("key", "UNKNOWN")
    summary = issue_data.get("fields", {}).get("summary", "No summary")
    description = issue_data.get("fields", {}).get("description", "") or ""
    sender_email = extract_sender_email_from_dict(issue_data)

    logger.info(f"{'=' * 50}")
    logger.info(f"Processing: {issue_key} - {summary}")
    logger.info(f"{'=' * 50}")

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
        logger.info(f"Quarantining {issue_key} (no LLM involved)")

        quarantine_result = quarantine_ticket(
            ticket_key=issue_key,
            reason=f"Security validation failed: {reason}",
        )

        return {
            "status": "quarantined",
            "ticket_key": issue_key,
            "reason": reason,
            "quarantine_result": quarantine_result,
        }

    logger.info(f"Security check passed: {security_result['message']}")

    # ============================================
    # STEP 2: LLM Agent for classification and ticket creation
    # Security already validated - agent just classifies and creates
    # ============================================
    # Use sanitized content from security check
    sanitized_description = security_result["sanitized_content"]

    # Build input for agent using shared function
    input_text = build_agent_input(
        ticket_key=issue_key,
        sender_email=sender_email,
        summary=summary,
        description=sanitized_description,
    )

    try:
        result = run_agent_sync(runner, session, input_text)
        logger.info(f"Result:\n{result}")

        return {
            "status": "success",
            "ticket_key": issue_key,
            "result": result,
        }

    except Exception as e:
        logger.error(f"Error processing {issue_key}: {e}")
        return {
            "status": "error",
            "ticket_key": issue_key,
            "error": str(e),
        }


@app.get("/")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "support-automation-webhook",
        "project": config.jira.project,
    }


@app.post("/webhook/jira")
async def jira_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Receive JIRA webhook events.

    JIRA webhook payload includes:
    - webhookEvent: e.g., "jira:issue_created", "jira:issue_updated"
    - issue: The full issue object

    We only process:
    - New issues (jira:issue_created)
    - Issue type = "Email request"
    - Status = "Email Intake"
    """
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from None

    # Log the event type
    event_type = payload.get("webhookEvent", "unknown")
    logger.info(f"Webhook received: {event_type}")

    # Only process issue_created events
    if event_type != "jira:issue_created":
        logger.info(f"Ignoring event type: {event_type}")
        return {"status": "ignored", "reason": f"Event type {event_type} not processed"}

    # Extract issue data
    issue = payload.get("issue", {})
    if not issue:
        logger.warning("No issue data in webhook payload")
        return {"status": "ignored", "reason": "No issue data"}

    # Check issue type (case-insensitive)
    issue_type = issue.get("fields", {}).get("issuetype", {}).get("name", "")
    if issue_type.lower() != "email request":
        logger.info(f"Ignoring issue type: {issue_type}")
        return {"status": "ignored", "reason": f"Issue type {issue_type} not processed"}

    # Check status (case-insensitive)
    status = issue.get("fields", {}).get("status", {}).get("name", "")
    if status.lower() != TicketStatus.EMAIL_INTAKE.lower():
        logger.info(f"Ignoring status: {status}")
        return {"status": "ignored", "reason": f"Status {status} not processed"}

    issue_key = issue.get("key", "UNKNOWN")
    logger.info(f"Processing ticket: {issue_key}")

    # Process in background so webhook returns quickly
    # (JIRA expects response within 10 seconds)
    background_tasks.add_task(process_ticket, issue)

    return {
        "status": "accepted",
        "ticket_key": issue_key,
        "message": "Processing started",
    }


@app.post("/webhook/test")
async def test_webhook(request: Request):
    """
    Test endpoint - process a ticket directly.

    Send a POST with JSON body:
    {
        "key": "SUP-123",
        "fields": {
            "summary": "Test email subject",
            "description": "Test email body",
            "reporter": {"emailAddress": "test@example.com"},
            "issuetype": {"name": "Email request"},
            "status": {"name": "Email Intake"}
        }
    }
    """
    try:
        issue = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from None

    result = await process_ticket(issue)
    return result


def main():
    """Run the webhook server."""
    import uvicorn

    port = int(os.getenv("PORT", "8080"))  # Cloud Run uses PORT env var
    host = os.getenv("HOST", "0.0.0.0")

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
