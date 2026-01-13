
"""
RAG Agent

This agent uses Google File Search to find similar tickets from past support requests
and incorporates that information into the response generation process.
input for the RAG agent is the created ticket in this format:
{
  "name": "create_jira_ticket",
  "arguments": {
    "summary": "User unable to login to VPN after password reset",
    "description": "<original email body>",
    "company": "Capgemini",
    "issue_type": "Bug",
    "priority": "Medium"
  }
}

"""


from __future__ import annotations

import os
from urllib import response

import vertexai
import importlib
from google import genai
from google.genai import types
from dotenv import load_dotenv
from google.adk.agents import Agent
from support_automation.config import config 
from support_automation.constants import IssueType, Priority
from support_automation.prompts.agent_instruction_multi import RAG_AGENT_INSTRUCTION

# Load environment variables from .env
load_dotenv()
#MODEL = os.getenv("MODEL", "gemini-2.5-flash-lite")

#vertexai.init(project=os.getenv("GOOGLE_CLOUD_PROJECT"), location=os.getenv("GOOGLE_CLOUD_LOCATION"))



def get_recommended_ticket_files_from_filesearch(
    summary: str,
    description: str,
    company: str = "",
    issue_type: str = IssueType.TASK,
    priority: str = Priority.MEDIUM,
    systems: str = "",
) -> dict:
    # sends a request to file search store to get recommended files
    # info to include in the RAG search is: summary, description, labels, issue type
    # Let the user choose what fields to include in the search
    # Temporarily override the Vertex AI setting for File Search

    # restarts genai with the new setting and then reloads it with vertex = true at the end
 
    # os.environ['GOOGLE_GENAI_USE_VERTEXAI'] = 'FALSE'

    # # Re-import genai to pick up the new setting
    # importlib.reload(genai)

    # load_dotenv()
    # MODEL = os.getenv("MODEL", "gemini-2.5-flash-lite")
    # FILE_SEARCH_STORE_NAME = os.getenv("FILE_SEARCH_STORE_NAME")
    # GOOGLEFILESEARCH_KEY = os.getenv("GOOGLEFILESEARCH_KEY")
    # client = genai.Client(api_key=GOOGLEFILESEARCH_KEY)
    # # Get the file search store
    # file_search_store = client.file_search_stores.get(
    #     name=FILE_SEARCH_STORE_NAME)
    # print(f"Using file search store: {file_search_store.name}")


    # # create a string with the ticket info given to the function arguments
    # ticket_info_to_file_search = f"Summary: '{summary}'. Description: '{description}'. Company: '{company}'. Issue type: '{issue_type}'. Priority: '{priority}', Systems: '{systems}'"
    # print("Ticket info to use for file search:")
    # print(ticket_info_to_file_search)
   

    # response = client.models.generate_content(
    #     model=MODEL,
    #     contents=f"List similar tickets (with key and summary), that might provide information to help solve the issue the user has. Summary: '{summary}'. Description: '{description}'. Labels: '{systems}'. Issue type: '{issue_type}'",
    #     config=types.GenerateContentConfig(
    #         tools=[
    #             types.Tool(
    #                 file_search=types.FileSearch(
    #                     file_search_store_names=[file_search_store.name],
    #                 )
    #             )
    #         ]
    #     )
    # )
    # print(response.text)

    # os.environ['GOOGLE_GENAI_USE_VERTEXAI'] = 'TRUE'

    # # Re-import genai to pick up the new setting
    # importlib.reload(genai)
    # return response.text

    try:
        # Import genai locally to avoid affecting other agents
        from google import genai
        from google.genai import types
        
        FILE_SEARCH_STORE_NAME = os.getenv("FILE_SEARCH_STORE_NAME")
        GOOGLEFILESEARCH_KEY = os.getenv("GOOGLEFILESEARCH_KEY")
        
        if not FILE_SEARCH_STORE_NAME or not GOOGLEFILESEARCH_KEY:
            return "Error: Missing FILE_SEARCH_STORE_NAME or GOOGLEFILESEARCH_KEY in .env"
        
        # Use Gemini API (not Vertex AI) for file search
        client = genai.Client(api_key=GOOGLEFILESEARCH_KEY, vertexai=False)
        
        # Get the file search store
        file_search_store = client.file_search_stores.get(name=FILE_SEARCH_STORE_NAME)
        print(f"Using file search store: {file_search_store.name}")
        
        # Build search query - FIXED: use issue_type not request_type
        ticket_info = (
            f"Summary: '{summary}'. "
            f"Description: '{description}'. "
            f"Company: '{company}'. "
            f"Issue type: '{issue_type}'. "
            f"Priority: '{priority}'. "
            f"Systems: '{systems}'"
        )
        print(f"Ticket info to use for file search:\n{ticket_info}")
        
        # Call file search with corrected query
        search_query = (
            f"List similar tickets (with jira key (example SA-1123) and summary) that might provide information to help solve this issue. {ticket_info}"
        )
        

        response = client.models.generate_content(
              model="gemini-2.5-flash", 
              contents=search_query, 
              config=types.GenerateContentConfig(
                    tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[file_search_store.name])
                    )
                ]
            )
        )

        print(response.text)
        
        result_text = response.text if response.text else "No similar tickets found."
        print(f"File search results:\n{result_text}")
        
        return result_text
        
    except Exception as e:
        error_msg = f"File search error: {str(e)}"
        print(error_msg)
        return error_msg

rag_agent = Agent(
    model=config.agent.model,
    name="rag_agent",
    instruction=RAG_AGENT_INSTRUCTION,
    tools=
        [get_recommended_ticket_files_from_filesearch]
        )
