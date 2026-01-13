"""
Company Picker Agent

This module defines the company_picker agent, which uses a language model to identify the company associated with the sender of a support ticket email. The agent leverages a predefined company list (from a CSV file) and applies strict matching rules to ensure accurate identification.

Features:
- Loads environment variables from .env for configuration.
- Initializes Vertex AI for model operations.
- Provides a tool to retrieve the valid company list.
- Uses email content, signature, and sender domain to determine the company.
- Returns 'UnknownCompany' if no valid match is found.

Intended for use as a subagent in parallel ticket processing workflows.
"""

from __future__ import annotations

import os

import vertexai
from dotenv import load_dotenv
from google.adk import Agent

from support_automation.constants import ALLOWED_SYSTEMS, CompanyData

from support_automation.config import config
from support_automation.prompts.agent_instruction_multi import (
    TECHNOLOGY_PICKER_INSTRUCTION,
)

# Load environment variables from .env
load_dotenv()

vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT_ID"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))


def tool_get_technology_list() -> list[str]:
    """Tool to get the predefined technology list.
    Returns: technology list as a list of strings"""
    return sorted(list(ALLOWED_SYSTEMS))

technology_picker = Agent(
    model=config.agent.model,
    instruction=TECHNOLOGY_PICKER_INSTRUCTION,
    name="technology_picker",
    tools=[tool_get_technology_list],
    #response_format=CompanyData,  # Ev lägga denna i MCP istället...Forces structured output with auto-correction
    output_key="technology_label"
)

