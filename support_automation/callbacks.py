"""
Agent callbacks for rate limiting and logging.

Callbacks are hooks that run before/after certain events:
- before_model_callback: Runs before each LLM call
- before_tool_callback: Runs before each tool execution
- after_tool_callback: Runs after each tool execution

These provide:
- Rate limiting (prevent hitting API quotas)
- Audit logging (track what happened for debugging/compliance)
"""

import logging
import time
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest
from google.adk.tools import BaseTool

logger = logging.getLogger(__name__)

# Rate limiting settings
RATE_LIMIT_WINDOW = 60  # seconds
MAX_REQUESTS_PER_WINDOW = 15  # Gemini API free tier is ~15 RPM


def rate_limit_callback(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> None:
    """
    Rate limiting callback - runs BEFORE each LLM call.

    If we've made too many requests in the time window, this pauses
    execution until the window resets. Prevents hitting API quotas.

    How it works:
    1. Track request count and window start time in state
    2. If count exceeds limit, sleep until window resets
    3. Reset counter after window passes
    """
    now = time.time()
    state = callback_context.state

    # Initialize on first call
    if "rate_limit_start" not in state:
        state["rate_limit_start"] = now
        state["rate_limit_count"] = 1
        logger.debug("Rate limiter initialized")
        return

    # Check if we're still in the same time window
    elapsed = now - state["rate_limit_start"]

    if elapsed > RATE_LIMIT_WINDOW:
        # Window expired, reset
        state["rate_limit_start"] = now
        state["rate_limit_count"] = 1
        logger.debug("Rate limit window reset")
        return

    # Increment counter
    state["rate_limit_count"] = state.get("rate_limit_count", 0) + 1
    count = state["rate_limit_count"]

    # Check if we need to wait
    if count > MAX_REQUESTS_PER_WINDOW:
        wait_time = RATE_LIMIT_WINDOW - elapsed + 1
        logger.warning(
            f"Rate limit reached ({count} requests). Waiting {wait_time:.0f}s..."
        )
        time.sleep(wait_time)
        # Reset after waiting
        state["rate_limit_start"] = time.time()
        state["rate_limit_count"] = 1


def before_tool_callback(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: CallbackContext,
) -> dict | None:
    """
    Runs BEFORE each tool execution.

    Use this for:
    - Logging what tools are being called (audit trail)
    - Validating inputs before execution
    - Short-circuiting calls (return a dict to skip the actual tool)

    Returns:
        None to continue with tool execution
        Dict to skip tool and return this value instead
    """
    logger.info(f"Tool called: {tool.name}")
    logger.debug(f"   Args: {args}")

    # Example: Validate JIRA ticket key format
    if "ticket_key" in args:
        key = args["ticket_key"]
        if not key or "-" not in key:
            logger.warning(f"   Invalid ticket key: {key}")
            return {"status": "error", "message": f"Invalid ticket key format: {key}"}

    return None  # Continue with normal execution


def after_tool_callback(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: CallbackContext,
    tool_response: Any,
) -> dict | None:
    """
    Runs AFTER each tool execution.

    Use this for:
    - Logging results
    - Error alerting
    - Modifying responses (return a dict to override)

    Returns:
        None to use the original response
        Dict to override the response
    """
    # Log the result
    if isinstance(tool_response, dict):
        status = tool_response.get("status", "")
        message = tool_response.get("message", "")
        valid = tool_response.get("valid")  # For security tool

        if status == "success":
            logger.info(f"   [OK] {message}")
        elif status == "error":
            logger.error(f"   [ERROR] {message}")
        elif valid is not None:
            # Security validation result
            if valid:
                logger.info(f"   [OK] {message or 'Validation passed'}")
            else:
                logger.warning(f"   [WARN] {message or 'Validation failed'}")
        elif message:
            logger.info(f"   {message}")
        else:
            logger.debug(f"   Response: {tool_response}")
    else:
        logger.debug(f"   Response: {tool_response}")

    return None  # Use original response
