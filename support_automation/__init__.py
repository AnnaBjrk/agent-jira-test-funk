"""
Support Automation - Email to JIRA ticket processor.

A single-agent system that:
1. Receives email tickets via JIRA webhooks
2. Validates and sanitizes incoming emails
3. Classifies them (incident vs. help request)
4. Creates properly classified JIRA tickets
5. Archives the original email intake tickets

Architecture:
    - MCP Server: Exposes JIRA tools via MCP protocol
    - Webhook Handler: Receives JIRA webhooks, runs the agent

Usage:
    docker-compose up           # Local development
    ./deploy.sh                 # Deploy to Cloud Run
"""

from .config import config

__all__ = ["config"]
