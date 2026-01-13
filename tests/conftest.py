"""
Shared test fixtures for all tests.

Pytest automatically loads this file and makes fixtures available.
"""

import os
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def mock_env_minimal():
    """Minimal environment variables for config tests."""
    with patch.dict(
        os.environ,
        {
            "JIRA_SITE": "test.atlassian.net",
            "JIRA_EMAIL": "test@test.com",
            "JIRA_API_TOKEN": "token123",
        },
        clear=True,
    ):
        yield


@pytest.fixture
def mock_env_full():
    """Full environment variables including optional ones."""
    with patch.dict(
        os.environ,
        {
            "JIRA_SITE": "test.atlassian.net",
            "JIRA_EMAIL": "test@test.com",
            "JIRA_API_TOKEN": "token123",
            "JIRA_PROJECT": "TEST",
            "ALLOWED_DOMAINS": "company.com, partner.org",
            "QUARANTINE_UNKNOWN": "true",
        },
        clear=True,
    ):
        yield


@pytest.fixture
def mock_security_config():
    """Mock security config with no restrictions."""
    with patch("support_automation.tools.security.config") as mock:
        mock.security.allowed_domains = []
        mock.security.quarantine_unknown_senders = False
        yield mock


@pytest.fixture
def mock_jira_client():
    """Mock JIRA client with standard responses."""
    mock_client = MagicMock()

    # Mock issue creation
    mock_new_issue = MagicMock()
    mock_new_issue.key = "SUP-999"
    mock_client.create_issue.return_value = mock_new_issue

    # Mock issue retrieval
    mock_issue = MagicMock()
    mock_issue.key = "SUP-100"
    mock_issue.fields.labels = []
    mock_issue.fields.summary = "Test issue"
    mock_issue.fields.description = "Test description"
    mock_issue.fields.issuetype.name = "Task"
    mock_issue.fields.status.name = "Open"
    mock_issue.fields.priority.name = "Medium"
    mock_client.issue.return_value = mock_issue

    # Mock transitions
    mock_client.transitions.return_value = [{"id": "31", "name": "Email Processed"}]

    return mock_client


@pytest.fixture
def mock_mcp_config():
    """Mock MCP server config."""
    with patch("support_automation.mcp_server.config") as mock:
        mock.jira.project = "SUP"
        mock.jira.server_url = "https://test.atlassian.net"
        yield mock
