"""
Tests for MCP tools and callbacks.

Run with: pytest tests/unit/test_tools.py -v
"""

import time
from unittest.mock import MagicMock, patch

from support_automation import mcp_server
from support_automation.callbacks import before_tool_callback, rate_limit_callback

# --- MCP Tool Tests ---


def test_create_ticket_success(mock_jira_client, mock_mcp_config):
    """create_jira_ticket returns success with ticket details."""
    with (
        patch(
            "support_automation.jira_service.get_jira_client",
            return_value=mock_jira_client,
        ),
        patch(
            "support_automation.jira_service.jira_create_issue",
            return_value=mock_jira_client.create_issue.return_value,
        ),
    ):
        result = mcp_server.create_jira_ticket.fn(
            summary="Test ticket",
            description="Test description",
            issue_type="Task",
            priority="Medium",
        )

    assert result["status"] == "success"
    assert result["ticket_key"] == "SUP-999"
    assert "SUP-999" in result["ticket_url"]


def test_create_ticket_truncates_long_summary(mock_jira_client, mock_mcp_config):
    """Long summaries get truncated to 255 chars."""
    with (
        patch(
            "support_automation.jira_service.get_jira_client",
            return_value=mock_jira_client,
        ),
        patch(
            "support_automation.jira_service.jira_create_issue",
            return_value=mock_jira_client.create_issue.return_value,
        ) as mock_create,
    ):
        mcp_server.create_jira_ticket.fn(summary="x" * 300, description="desc")

    call_args = mock_create.call_args
    actual_summary = call_args[0][1]["summary"]  # (jira, fields_dict)
    assert len(actual_summary) <= 255
    assert actual_summary.endswith("...")


def test_create_ticket_handles_jira_error(mock_mcp_config):
    """JIRA errors return error status."""
    mock_client = MagicMock()

    with (
        patch(
            "support_automation.jira_service.get_jira_client", return_value=mock_client
        ),
        patch(
            "support_automation.jira_service.jira_create_issue",
            side_effect=Exception("JIRA API error"),
        ),
    ):
        result = mcp_server.create_jira_ticket.fn(summary="Test", description="Test")

    assert result["status"] == "error"
    assert "JIRA API error" in result["message"]


def test_quarantine_ticket_transitions_and_comments(mock_jira_client):
    """quarantine_ticket adds comment and transitions to quarantine status."""
    mock_issue = MagicMock()
    mock_jira_client.transitions.return_value = [{"id": "99", "name": "Quarantine"}]

    with (
        patch(
            "support_automation.jira_service.get_jira_client",
            return_value=mock_jira_client,
        ),
        patch(
            "support_automation.jira_service.jira_get_issue", return_value=mock_issue
        ),
        patch("support_automation.jira_service.jira_add_comment") as mock_add_comment,
        patch("support_automation.jira_service.jira_transition_issue"),
    ):
        result = mcp_server.quarantine_ticket.fn(
            ticket_key="SUP-100",
            reason="Phishing detected",
        )

    assert result["status"] == "success"
    # Should add a warning comment
    mock_add_comment.assert_called_once()
    comment = mock_add_comment.call_args[0][2]  # (jira, issue, comment)
    assert "QUARANTINED" in comment
    assert "Phishing detected" in comment


def test_get_ticket_returns_details(mock_jira_client, mock_mcp_config):
    """get_ticket returns ticket information."""
    mock_issue = MagicMock()
    mock_issue.key = "SUP-100"
    mock_issue.fields.summary = "Test issue"
    mock_issue.fields.description = "Test description"
    mock_issue.fields.issuetype.name = "Task"
    mock_issue.fields.status.name = "Open"
    mock_issue.fields.priority.name = "Medium"

    with (
        patch(
            "support_automation.jira_service.get_jira_client",
            return_value=mock_jira_client,
        ),
        patch(
            "support_automation.jira_service.jira_get_issue", return_value=mock_issue
        ),
    ):
        result = mcp_server.get_ticket.fn("SUP-100")

    assert result["status"] == "success"
    assert result["ticket_key"] == "SUP-100"
    assert result["summary"] == "Test issue"
    assert result["issue_type"] == "Task"


# --- Callback Tests ---


def test_rate_limiter_initializes():
    """Rate limiter sets up state on first call."""
    mock_context = MagicMock()
    mock_context.state = {}

    rate_limit_callback(mock_context, MagicMock())

    assert "rate_limit_start" in mock_context.state
    assert mock_context.state["rate_limit_count"] == 1


def test_rate_limiter_increments_count():
    """Rate limiter increments count within window."""
    mock_context = MagicMock()
    mock_context.state = {
        "rate_limit_start": time.time(),
        "rate_limit_count": 5,
    }

    rate_limit_callback(mock_context, MagicMock())

    assert mock_context.state["rate_limit_count"] == 6


def test_before_tool_rejects_invalid_ticket_key():
    """before_tool_callback rejects invalid ticket keys."""
    mock_tool = MagicMock()
    mock_tool.name = "archive_intake_ticket"

    result = before_tool_callback(mock_tool, {"ticket_key": "INVALID"}, MagicMock())

    assert result is not None
    assert result["status"] == "error"


def test_before_tool_allows_valid_ticket_key():
    """before_tool_callback allows valid ticket keys."""
    mock_tool = MagicMock()
    mock_tool.name = "get_ticket"

    result = before_tool_callback(mock_tool, {"ticket_key": "SUP-123"}, MagicMock())

    assert result is None  # None means continue


# --- Retry Logic Tests ---


def test_retry_succeeds_on_first_attempt():
    """Retry decorator returns immediately on success."""
    from support_automation.utils import retry

    call_count = 0

    @retry(max_attempts=3)
    def always_succeeds():
        nonlocal call_count
        call_count += 1
        return "success"

    result = always_succeeds()

    assert result == "success"
    assert call_count == 1


def test_retry_retries_on_failure():
    """Retry decorator retries on transient failures."""
    from support_automation.utils import retry

    call_count = 0

    @retry(max_attempts=3, base_delay=0.01)  # Short delay for test
    def fails_twice_then_succeeds():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ConnectionError("Transient failure")
        return "success"

    result = fails_twice_then_succeeds()

    assert result == "success"
    assert call_count == 3


def test_retry_raises_after_max_attempts():
    """Retry decorator raises after exhausting attempts."""
    import pytest

    from support_automation.utils import retry

    @retry(max_attempts=2, base_delay=0.01)
    def always_fails():
        raise ValueError("Permanent failure")

    with pytest.raises(ValueError, match="Permanent failure"):
        always_fails()
