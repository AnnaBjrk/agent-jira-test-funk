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

from support_automation.config import config
from support_automation.prompts.agent_instruction_multi import (
    COMPANY_PICKER_INSTRUCTION,
)

# Load environment variables from .env
load_dotenv()

vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT_ID"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))

company_list_path = "support_automation/sub_agents/parallel_ticket_LLM_processor/sub_agents/company_picker/company_list.csv"

def tool_get_company_list() -> list[str]:
    """Tool to get the predefined company list, from a csv file
    Returns: company list as a list of strings"""
    company_list = []
    with open(company_list_path) as file:
        for line in file:
            company_list.append(line.strip())
    return company_list

company_picker = Agent(
    model=config.agent.model,
    instruction=COMPANY_PICKER_INSTRUCTION,
    name="company_picker",
    tools=[tool_get_company_list],
    output_key="company_label"
)
