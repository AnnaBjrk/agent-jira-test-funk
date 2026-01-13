"""
Configuration management for Support Automation.

This module centralizes all configuration in one place.
Local development uses .env file, production should use Secret Manager.
"""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load .env file for local development
load_dotenv()


@dataclass
class JiraConfig:
    """JIRA connection settings."""

    site: str
    email: str
    api_token: str
    project: str

    @property
    def server_url(self) -> str:
        """Returns the full JIRA server URL."""
        if self.site.startswith("http"):
            return self.site
        return f"https://{self.site}"


@dataclass
class AgentConfig:
    """Agent behavior settings."""

    model: str = "gemini-2.5-flash"
    poll_interval: int = 10  # seconds between JIRA polls
    max_tickets_per_poll: int = 5


@dataclass
class SecurityConfig:
    """Email security settings."""

    # Domains that are allowed to send emails (allowlist approach)
    # Empty list = allow all domains (not recommended for production)
    allowed_domains: list[str] = field(default_factory=list)

    # Whether to quarantine unknown senders or just warn
    quarantine_unknown_senders: bool = False


@dataclass
class Config:
    """
    Main configuration container.

    Usage:
        config = Config.from_env()
        config.validate()  # Raises error if required fields missing

        # Then use throughout the app:
        jira_url = config.jira.server_url
        model = config.agent.model
    """

    jira: JiraConfig
    agent: AgentConfig
    security: SecurityConfig

    @classmethod
    def from_env(cls) -> "Config":
        """
        Load configuration from environment variables.

        Required env vars:
            JIRA_SITE, JIRA_EMAIL, JIRA_API_TOKEN

        Optional env vars:
            JIRA_PROJECT (default: SUP)
            AGENT_MODEL (default: gemini-2.5-flash)
            POLL_INTERVAL (default: 30)
            ALLOWED_DOMAINS (comma-separated, default: empty = allow all)
            QUARANTINE_UNKNOWN (default: false)
        """
        # Parse allowed domains from comma-separated string
        domains_str = os.getenv("ALLOWED_DOMAINS", "")
        allowed_domains = [
            d.strip().lower() for d in domains_str.split(",") if d.strip()
        ]

        return cls(
            jira=JiraConfig(
                site=os.getenv("JIRA_SITE", ""),
                email=os.getenv("JIRA_EMAIL", ""),
                api_token=os.getenv("JIRA_API_TOKEN", ""),
                project=os.getenv("JIRA_PROJECT", "SUP"),
            ),
            agent=AgentConfig(
                model=os.getenv("AGENT_MODEL", "gemini-2.5-flash"),
                poll_interval=int(os.getenv("POLL_INTERVAL", "10")),
                max_tickets_per_poll=int(os.getenv("MAX_TICKETS_PER_POLL", "5")),
            ),
            security=SecurityConfig(
                allowed_domains=allowed_domains,
                quarantine_unknown_senders=os.getenv("QUARANTINE_UNKNOWN", "").lower()
                == "true",
            ),
        )

    def validate(self) -> None:
        """
        Validate that required configuration is present.
        Raises ValueError if anything is missing.

        Call this at startup to fail fast.
        """
        missing = []

        if not self.jira.site:
            missing.append("JIRA_SITE")
        if not self.jira.email:
            missing.append("JIRA_EMAIL")
        if not self.jira.api_token:
            missing.append("JIRA_API_TOKEN")

        if missing:
            raise ValueError(
                f"Missing required configuration: {', '.join(missing)}\n"
                f"Please set these in your .env file or environment."
            )


# Global config instance - loaded once at module import
config = Config.from_env()
