"""
Integration tests for JIRA connection and end-to-end workflows.

Run with: pytest tests/integration/test_workflow.py -v
"""

from unittest.mock import patch

from support_automation import mcp_server
from support_automation.jira_client import get_jira_client
from support_automation.tools.security import validate_and_sanitize_email

# --- JIRA Connection Tests (require real credentials) ---


class TestJiraConnection:
    """Test JIRA connectivity - requires environment variables."""

    def test_can_connect_to_jira(self):
        """Verify we can connect to JIRA with configured credentials."""
        client = get_jira_client()
        assert client is not None

    def test_can_access_project(self):
        """Verify we can access the configured project."""
        from support_automation.config import config

        client = get_jira_client()
        project = client.project(config.jira.project)
        assert project.key == config.jira.project


# --- End-to-End Workflow Tests (mocked JIRA) ---


class TestEndToEndWorkflow:
    """
    E2E workflow tests with mocked JIRA.

    Tests the complete flow: security → classification → ticket creation → archiving
    """

    @patch("support_automation.jira_service.get_jira_client")
    @patch("support_automation.jira_service.config")
    @patch("support_automation.tools.security.config")
    def test_task_workflow(
        self, mock_sec_config, mock_service_config, mock_get_client, mock_jira_client
    ):
        """E2E: General support request → Task ticket."""
        # Setup
        mock_get_client.return_value = mock_jira_client
        mock_service_config.jira.project = "SUP"
        mock_service_config.jira.server_url = "https://test.atlassian.net"
        mock_sec_config.security.allowed_domains = []
        mock_sec_config.security.quarantine_unknown_senders = False

        # 1. Security validation
        security = validate_and_sanitize_email(
            sender_email="user@company.com",
            email_body="Hi, I need help resetting my password.",
        )
        assert security["valid"] is True

        # 2. Create Task ticket
        result = mcp_server.create_jira_ticket.fn(
            summary="Password reset request",
            description="User needs password reset.",
            issue_type="Task",
            priority="Medium",
        )
        assert result["status"] == "success"

        # 3. Archive intake
        archive = mcp_server.archive_intake_ticket.fn(
            intake_ticket_key="SUP-100",
            new_ticket_key="SUP-999",
            new_ticket_url="https://test.atlassian.net/browse/SUP-999",
        )
        assert archive["status"] == "success"

    @patch("support_automation.jira_service.jira_create_issue")
    @patch("support_automation.jira_service.get_jira_client")
    @patch("support_automation.jira_service.config")
    @patch("support_automation.tools.security.config")
    def test_incident_workflow(
        self, mock_sec_config, mock_service_config, mock_get_client, mock_create_issue
    ):
        """E2E: Urgent outage → Incident ticket with High priority."""
        from unittest.mock import MagicMock

        mock_jira_client = MagicMock()
        mock_get_client.return_value = mock_jira_client
        mock_new_issue = MagicMock()
        mock_new_issue.key = "SUP-999"
        mock_create_issue.return_value = mock_new_issue
        mock_service_config.jira.project = "SUP"
        mock_service_config.jira.server_url = "https://test.atlassian.net"
        mock_sec_config.security.allowed_domains = []
        mock_sec_config.security.quarantine_unknown_senders = False

        security = validate_and_sanitize_email(
            sender_email="admin@company.com",
            email_body="URGENT: Production database is down!",
        )
        assert security["valid"] is True

        result = mcp_server.create_jira_ticket.fn(
            summary="Production database outage",
            description="Multiple users affected.",
            issue_type="Incident",
            priority="High",
        )
        assert result["status"] == "success"

        # Verify correct issue type passed to JIRA
        call_args = mock_create_issue.call_args
        assert call_args[0][1]["issuetype"]["name"] == "Incident"
        assert call_args[0][1]["priority"]["name"] == "High"

    @patch("support_automation.jira_service.jira_create_issue")
    @patch("support_automation.jira_service.get_jira_client")
    @patch("support_automation.jira_service.config")
    @patch("support_automation.tools.security.config")
    def test_bug_workflow(
        self, mock_sec_config, mock_service_config, mock_get_client, mock_create_issue
    ):
        """E2E: Bug report → Bug ticket."""
        from unittest.mock import MagicMock

        mock_jira_client = MagicMock()
        mock_get_client.return_value = mock_jira_client
        mock_new_issue = MagicMock()
        mock_new_issue.key = "SUP-999"
        mock_create_issue.return_value = mock_new_issue
        mock_service_config.jira.project = "SUP"
        mock_service_config.jira.server_url = "https://test.atlassian.net"
        mock_sec_config.security.allowed_domains = []
        mock_sec_config.security.quarantine_unknown_senders = False

        security = validate_and_sanitize_email(
            sender_email="developer@company.com",
            email_body="The export button returns a 500 error.",
        )
        assert security["valid"] is True

        result = mcp_server.create_jira_ticket.fn(
            summary="Export button 500 error",
            description="Reports page export broken.",
            issue_type="Bug",
            priority="Medium",
        )
        assert result["status"] == "success"

        call_args = mock_create_issue.call_args
        assert call_args[0][1]["issuetype"]["name"] == "Bug"

    @patch("support_automation.jira_service.get_jira_client")
    @patch("support_automation.tools.security.config")
    def test_phishing_quarantine_workflow(
        self, mock_sec_config, mock_get_client, mock_jira_client
    ):
        """E2E: Phishing email → warnings → quarantine (no new ticket)."""
        mock_get_client.return_value = mock_jira_client
        mock_sec_config.security.allowed_domains = []
        mock_sec_config.security.quarantine_unknown_senders = False

        # Security detects phishing patterns
        security = validate_and_sanitize_email(
            sender_email="attacker@evil.com",
            email_body="URGENT: Click bit.ly/xyz to verify your password!",
        )
        assert len(security["warnings"]) > 0

        # Quarantine instead of creating new ticket
        result = mcp_server.quarantine_ticket.fn(
            ticket_key="SUP-100", reason="Phishing indicators detected"
        )
        assert result["status"] == "success"

        # NO new ticket created
        mock_jira_client.create_issue.assert_not_called()

    def test_invalid_email_quarantine(self):
        """E2E: Invalid sender email → should quarantine."""
        security = validate_and_sanitize_email(
            sender_email="not-a-valid-email", email_body="Please help me."
        )

        assert security["valid"] is False
        assert security["should_quarantine"] is True
