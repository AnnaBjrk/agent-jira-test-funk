"""
Tests for configuration management.

Run with: pytest tests/unit/test_config.py -v
"""

import os
from unittest.mock import patch

import pytest

from support_automation.config import Config

# --- Config Loading Tests ---


def test_from_env_loads_required_fields(mock_env_full):
    """Config loads JIRA fields from environment."""
    config = Config.from_env()

    assert config.jira.site == "test.atlassian.net"
    assert config.jira.email == "test@test.com"
    assert config.jira.api_token == "token123"
    assert config.jira.project == "TEST"


def test_from_env_uses_defaults(mock_env_minimal):
    """Config uses sensible defaults when optional vars missing."""
    config = Config.from_env()

    assert config.jira.project == "SUP"
    assert config.agent.model == "gemini-2.5-flash"
    assert config.agent.poll_interval == 10
    assert config.agent.max_tickets_per_poll == 5
    assert config.security.allowed_domains == []
    assert config.security.quarantine_unknown_senders is False


def test_from_env_parses_allowed_domains(mock_env_full):
    """Config parses comma-separated domain list."""
    config = Config.from_env()

    assert config.security.allowed_domains == ["company.com", "partner.org"]
    assert config.security.quarantine_unknown_senders is True


# --- Validation Tests ---


def test_validate_passes_with_required_fields(mock_env_minimal):
    """Validation passes when required fields present."""
    config = Config.from_env()
    config.validate()  # Should not raise


@patch.dict(
    os.environ, {"JIRA_EMAIL": "test@test.com", "JIRA_API_TOKEN": "token"}, clear=True
)
def test_validate_fails_missing_site():
    """Validation fails when JIRA_SITE missing."""
    config = Config.from_env()

    with pytest.raises(ValueError, match="JIRA_SITE"):
        config.validate()


@patch.dict(os.environ, {"JIRA_SITE": "test.atlassian.net"}, clear=True)
def test_validate_fails_missing_multiple():
    """Validation lists all missing fields."""
    config = Config.from_env()

    with pytest.raises(ValueError) as exc_info:
        config.validate()

    error_msg = str(exc_info.value)
    assert "JIRA_EMAIL" in error_msg
    assert "JIRA_API_TOKEN" in error_msg


# --- Server URL Tests ---


def test_server_url_adds_https(mock_env_minimal):
    """Server URL prepends https:// if missing."""
    config = Config.from_env()
    assert config.jira.server_url == "https://test.atlassian.net"


@patch.dict(
    os.environ,
    {
        "JIRA_SITE": "https://already-has-https.atlassian.net",
        "JIRA_EMAIL": "test@test.com",
        "JIRA_API_TOKEN": "token123",
    },
    clear=True,
)
def test_server_url_preserves_https():
    """Server URL doesn't double https:// prefix."""
    config = Config.from_env()
    assert config.jira.server_url == "https://already-has-https.atlassian.net"
