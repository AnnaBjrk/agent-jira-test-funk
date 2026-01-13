"""
Priority Ranker Agent

This module defines the priority_ranker agent, which uses a language model to determine the priority level of a support issue based on the email content provided in JSON format. The agent analyzes the issue description and context, then assigns one of three priority levels: High, Medium, or Low.

Features:
- Loads environment variables from .env for configuration.
- Initializes Vertex AI for model operations.
- Uses a configurable model and detailed instructions for consistent priority ranking.
- Defaults to "Medium" if information is insufficient.

Intended for use as a subagent in parallel ticket processing workflows.
"""

from __future__ import annotations

import os

import vertexai
from dotenv import load_dotenv
from google.adk import Agent

from support_automation.config import config
from support_automation.prompts.agent_instruction_multi import (
    PRIORITY_RANKER_INSTRUCTION,
)

# Load environment variables from .env
load_dotenv()
vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))

priority_ranker = Agent(
    model=config.agent.model,
    instruction = PRIORITY_RANKER_INSTRUCTION,
    name="PriorityRanker",
    output_key="priority")
