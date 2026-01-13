"""
Summary Creator Agent

This module defines the summary_creator agent, which uses a language model to generate concise summaries of support issues described in email content (provided in JSON format). The agent analyzes the email and produces a clear, professional summary of the main points in 1-3 sentences.

Features:
- Loads environment variables from .env for configuration.
- Initializes Vertex AI for model operations.
- Uses a configurable model and detailed instructions for consistent summary creation.
- Excludes sender details and generic text for clarity.

Intended for use as a subagent in parallel ticket processing workflows.
"""

from __future__ import annotations

import os

import vertexai
from dotenv import load_dotenv
from google.adk import Agent

from support_automation.config import config
from support_automation.prompts.agent_instruction_multi import (
    SUMMARY_CREATOR_INSTRUCTION,
)

# Load environment variables from .env
load_dotenv()
vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))


summary_creator = Agent(
    model=config.agent.model,
    instruction=SUMMARY_CREATOR_INSTRUCTION,
    name="SummaryCreator",
    output_key="summary"


)
