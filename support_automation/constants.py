"""
Constants for Support Automation and pydantic for company data validation.
"""

from enum import StrEnum
from pydantic import BaseModel, field_validator
from typing import List, Dict


class IssueType(StrEnum):
    """JIRA Issue Types."""

    INCIDENT = "Incident"
    BUG = "Bug"
    TASK = "Task"
    QUESTION = "Question"


class Priority(StrEnum):
    """JIRA Priorities."""

    HIGHEST = "Highest"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    LOWEST = "Lowest"


class TicketStatus(StrEnum):
    """JIRA Ticket Statuses."""

    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    DONE = "Done"
    EMAIL_INTAKE = "Email Intake"
    QUARANTINED = "Quarantined"



# pydantic model for company data validation, to ensure that the systems always are
# spelled the same way - this to ensure that listings, filtering and metadata works correctly
# att diskutera - ska enbart kända system tillåtas eller ska okända system också kunna läggas till?

ALLOWED_SYSTEMS = {
    "Amazon_Redshift",
    "Apache_Airflow",
    "Apache_Kafka",
    "Azure_Data_Factory",
    "Databricks",
    "dbt",
    "Elastic_Stack",
    "Fivetran",
    "Google_BigQuery",
    "Looker",
    "Matillion",
    "Metabase",
    "Mode_Analytics",
    "Power_BI",
    "Qlik",
    "Snowflake",
    "SSIS",
    "Tableau"
}

class CompanyData(BaseModel):
    systems: List[str]
    story: str
    
    @field_validator('systems', mode='before')
    @classmethod
    def auto_correct_system_spelling(cls, systems: List[str]) -> List[str]:
        """Auto-correct system names if they're in the known list."""
        allowed_lower = {s.lower(): s for s in ALLOWED_SYSTEMS}
        corrected_systems = []
        
        for system in systems:
            system_lower = system.lower()
            if system_lower in allowed_lower:
                # Auto-correct to proper spelling
                corrected_systems.append(allowed_lower[system_lower])
            else:
                # Unknown system, keep as-is
                corrected_systems.append(system)
        
        return corrected_systems
