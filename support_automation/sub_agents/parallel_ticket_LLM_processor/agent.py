
"""
ParallelTicketLLMProcessor Agent

This module defines the ParallelTicketLLMProcessor agent, which orchestrates multiple subagents to process JIRA support tickets in parallel using LLMs (Large Language Models). The agent coordinates specialized subagents for company selection, issue identification, summary creation, and priority ranking.

Environment variables are loaded from .env for configuration, and Vertex AI is initialized for model operations.

Subagents:
    - company_picker: Selects the relevant company for the ticket.
    - issue_picker: Identifies the main issue in the ticket.
    - summary_creator: Generates a summary of the ticket.
    - priority_ranker: Assigns a priority to the ticket.

This agent is intended to be used as part of a larger support automation workflow.
"""


from __future__ import annotations

import os

import vertexai
from dotenv import load_dotenv
from google.adk.agents import ParallelAgent

from .sub_agents.company_picker.agent import company_picker
from .sub_agents.issue_picker.agent import issue_picker
from .sub_agents.priority_ranker.agent import priority_ranker
from .sub_agents.summary_creator.agent import summary_creator
from .sub_agents.technology_picker.agent import technology_picker

# Load environment variables from .env
load_dotenv()

vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))

parallel_ticket_LLM_processor = ParallelAgent(
    #model=MODEL,
    #instruction=PARALLEL_PROCESSOR_INSTRUCTION,
    name="ParallelTicketLLMProcessor",
    sub_agents=[
        company_picker,
        technology_picker,
        issue_picker,
        summary_creator,
        priority_ranker,

    ]
)
