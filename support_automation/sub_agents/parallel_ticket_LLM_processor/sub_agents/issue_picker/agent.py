"""
Issue Picker Agent

This module defines the issue_picker agent, which uses a language model to classify the type of issue described in a support ticket email. The agent analyzes the email content and assigns one of four issue types: Bug, Incident, Question, or Task.

Features:
- Loads environment variables from .env for configuration.
- Initializes Vertex AI for model operations.
- Uses a configurable model and instructions for accurate classification.
- Returns the identified issue type as output.

Intended for use as a subagent in parallel ticket processing workflows.
"""

from __future__ import annotations

import os

import vertexai
from dotenv import load_dotenv
from google.adk import Agent

from support_automation.config import config
from support_automation.prompts.agent_instruction_multi import ISSUE_PICKER_INSTRUCTION

# Load environment variables from .env
load_dotenv()
vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))

issue_picker = Agent(
    model=config.agent.model,
    instruction=ISSUE_PICKER_INSTRUCTION,
    name="IssuePicker",
    output_key="issue_type"

)
