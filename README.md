# Support Email Automation

Automates support email processing using Google ADK (Agent Development Kit). Emails arrive in JIRA as intake tickets → AI agent analyzes and classifies them → creates proper support tickets → archives the intake.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              Google Cloud Run                               │
├─────────────────────────────────────┬───────────────────────────────────────┤
│         Webhook Handler             │           MCP Server                  │
│         (port 8080)                 │           (port 8081)                 │
│                                     │                                       │
│  ┌─────────────────────────────┐    │    ┌─────────────────────────────┐    │
│  │  FastAPI Webhook Receiver   │    │    │   FastMCP JIRA Tools        │    │
│  │  POST /webhook/jira         │    │    │   - create_jira_ticket      │    │
│  └──────────┬──────────────────┘    │    │   - archive_intake_ticket   │    │
│             │                       │    │   - quarantine_ticket       │    │
│  ┌──────────▼──────────────────┐    │    │   - get_intake_tickets      │    │
│  │  ADK Agent (Gemini 2.5)     │◄───┼───►│                             │    │
│  │  + Security Tool (local)    │ MCP│    └─────────────────────────────┘    │
│  └─────────────────────────────┘    │                                       │
└─────────────────────────────────────┴───────────────────────────────────────┘
         ▲                                              ▲
         │ webhook                                      │ JIRA API
         │                                              │
┌────────┴────────┐                           ┌────────┴────────┐
│      JIRA       │                           │      JIRA       │
│  (issue_created)│                           │  (CRUD tickets) │
└─────────────────┘                           └─────────────────┘
```

**Two-Service Architecture:**
- **Webhook Handler**: Receives JIRA webhooks, runs the ADK agent
- **MCP Server**: Exposes JIRA tools via Model Context Protocol

This separation allows:
- Independent scaling of agent vs tools
- Reuse of JIRA tools by other agents
- Cleaner dependency management (agent doesn't need JIRA client)

## How It Works

1. Email arrives → JIRA creates "Email Intake" ticket
2. JIRA webhook triggers Cloud Run webhook handler
3. Agent validates email (security checks, sender domain)
4. Agent classifies: incident/bug/task, priority level
5. Agent calls MCP server to create proper support ticket
6. Agent archives intake ticket with link to new one

Suspicious emails get quarantined for manual review.

## Tech Stack

- **Google ADK** with Gemini 2.5 Flash
- **MCP** (Model Context Protocol) via FastMCP for JIRA tools
- **FastAPI** for webhook handling
- **Google Cloud Run** for production deployment
- Python 3.13, jira-python, Pydantic

## Setup

```bash
# Clone and install
git clone https://github.com/nabilelbajdi/adk-project.git
cd adk-project
pip install -e ".[dev]"

# Configure (copy and edit)
cp .env.example .env
```

Required in `.env`:
```
JIRA_SITE=your-site.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-api-token
JIRA_PROJECT=YOUR_PROJECT_KEY
GOOGLE_API_KEY=your-gemini-key
```

## Running Locally

```bash
# Docker Compose (runs both services)
docker compose up

# View logs
docker compose logs -f

# Stop
docker compose down
```

## Cloud Run Deployment

Use the deploy script:
```bash
./deploy.sh
```

This will:
1. Build and push both Docker images
2. Deploy MCP Server to Cloud Run
3. Deploy Webhook Handler with MCP server URL
4. Output the webhook URL for JIRA configuration

Then configure JIRA webhook to POST to the webhook URL.

## Project Structure

```
support_automation/
├── agent.py        # ADK agent with instructions (connects to MCP)
├── webhook.py      # FastAPI webhook handler (Cloud Run entry point)
├── mcp_server.py   # JIRA tools via FastMCP
├── config.py       # Settings from environment
├── callbacks.py    # Rate limiting, logging
├── jira_client.py  # JIRA API wrapper
└── tools/
    └── security.py # Email validation (local, deterministic)

Dockerfile.cloudrun  # Webhook handler container
Dockerfile.mcp       # MCP server container
docker-compose.yml   # Local development
deploy.sh            # Cloud Run deployment script
```

## Tests

```bash
pytest tests/ -v
```

## Design Decisions

- **Security validation is local Python**, not an LLM tool. Keeps it deterministic and immune to prompt injection.
- **Two-service architecture** separates the agent from tools, enabling independent scaling and tool reuse.
- **JIRA tools in MCP server** for reusability across agents.
- **Webhooks vs polling**: Production uses webhooks for real-time response; polling mode available for development.
- **Rate limiting callback** (15 req/min) prevents Gemini API quota issues.