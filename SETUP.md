# Setup Guide

Quick start guide for developers cloning this project.

## Prerequisites

- Python 3.12 or 3.13
- Docker & Docker Compose (for local testing)
- JIRA account with API token
- Google Cloud Project with Vertex AI enabled (or Gemini API key)

## Initial Setup

### 1. Clone the repository

```bash
git clone https://github.com/Capgemini-Learners/jira-support-tickets.git
cd jira-support-tickets
```

### 2. Create Python virtual environment

```bash
# Create venv
python3 -m venv .venv

# Activate it
# macOS/Linux:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate
```

### 3. Install dependencies

```bash
# Upgrade pip first
pip install --upgrade pip

# Install project with dev dependencies
pip install -e ".[dev]"
```

This installs:
- Main dependencies: `google-adk`, `jira`, `fastmcp`, `fastapi`, etc.
- Dev dependencies: `pytest`, `ruff`, `mypy` (for testing & linting)

### 4. Configure environment variables

```bash
# Copy the example file
cp .env.example .env

# Edit .env with your credentials
nano .env  # or use your preferred editor
```

Required values in `.env`:
```bash
# Google Cloud / Vertex AI Configuration
GOOGLE_CLOUD_PROJECT=your-gcp-project-id
GOOGLE_CLOUD_QUOTA_PROJECT=your-gcp-project-id
GOOGLE_CLOUD_LOCATION=europe-west1
GOOGLE_GENAI_USE_VERTEXAI=TRUE

# JIRA Configuration
JIRA_SITE=your-site.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-jira-api-token
JIRA_PROJECT=YOUR_PROJECT_KEY

# Optional settings
ALLOWED_DOMAINS=example.com,capgemini.com
QUARANTINE_UNKNOWN=false
```

**Getting credentials:**
- **JIRA API Token**: https://id.atlassian.com/manage-profile/security/api-tokens
- **Google Cloud Project**: Use your existing Capgemini GCP project with Vertex AI enabled
- **Alternative (free tier)**: Use `GOOGLE_API_KEY` instead from https://aistudio.google.com/app/apikey

### 5. Verify installation

```bash
# Run tests
pytest tests/ -v

# Run linter
ruff check support_automation/

# Run type checker
mypy support_automation/
```

## Running Locally

### Option 1: Docker Compose (Recommended)

Runs both services in containers (webhook handler + MCP server):

```bash
# Start both services
docker compose up

# Or run in background
docker compose up -d

# View logs
docker compose logs -f

# Stop
docker compose down
```

Services will be available at:
- **Webhook Handler**: http://localhost:8080
- **MCP Server**: http://localhost:8081

### Option 2: Polling Mode (No Docker)

Polls JIRA for new tickets instead of webhooks:

```bash
# Run directly
python -m support_automation

# Or use the startup script
python start.py
```

### Option 3: Run Services Separately

```bash
# Terminal 1: Start MCP server
python -m support_automation.mcp_server

# Terminal 2: Start webhook handler
python -m support_automation.webhook
```

## Testing the System

### Health Check

```bash
# Check webhook handler
curl http://localhost:8080/

# Expected: {"status":"healthy","service":"support-automation-webhook",...}
```

### Send Test Email

```bash
curl -X POST http://localhost:8080/webhook/test \
  -H "Content-Type: application/json" \
  -d '{
    "key": "TEST-123",
    "fields": {
      "summary": "Test: Cannot login",
      "description": "Getting 500 error when trying to login",
      "reporter": {"emailAddress": "test@example.com"},
      "issuetype": {"name": "Email request"},
      "status": {"name": "Email Intake"}
    }
  }'
```

### View Logs

```bash
# Docker Compose
docker compose logs -f

# Or specific service
docker compose logs -f webhook-handler
docker compose logs -f jira-mcp-server
```

## Project Structure

```
.
├── support_automation/        # Main package
│   ├── agent.py              # ADK agent (Gemini integration)
│   ├── webhook.py            # FastAPI webhook handler
│   ├── mcp_server.py         # MCP server (JIRA tools)
│   ├── config.py             # Environment config
│   ├── jira_client.py        # JIRA API wrapper
│   ├── tools/
│   │   └── security.py       # Email validation
│   └── prompts/
│       └── agent_instruction.md  # Agent workflow
├── tests/                    # Test suite
│   ├── unit/                # Unit tests
│   └── integration/         # Integration tests
├── .github/workflows/       # CI/CD
├── Dockerfile.cloudrun      # Webhook handler container
├── Dockerfile.mcp           # MCP server container
├── docker-compose.yml       # Local development
├── deploy.sh               # Cloud Run deployment
└── pyproject.toml          # Project config & dependencies
```

## Common Tasks

### Run Tests

```bash
# All tests
pytest tests/ -v

# Specific test file
pytest tests/unit/test_security.py -v

# With coverage
pytest tests/ --cov=support_automation
```

### Code Quality

```bash
# Lint
ruff check support_automation/

# Auto-fix issues
ruff check --fix support_automation/

# Type checking
mypy support_automation/
```

### Update Dependencies

```bash
# Reinstall package after pulling changes
pip install -e ".[dev]"

# Or force reinstall
pip install -e ".[dev]" --force-reinstall
```

### Clean Build Artifacts

```bash
# Remove Python cache
find . -type d -name "__pycache__" -exec rm -rf {} +
find . -type f -name "*.pyc" -delete

# Remove egg-info
rm -rf *.egg-info
```

## GitHub Actions Setup

For CI/CD to work, add these secrets to GitHub:
1. Go to **Settings** → **Secrets and variables** → **Actions**
2. Add **New repository secret** for each:

```
GOOGLE_CLOUD_PROJECT
GOOGLE_CLOUD_QUOTA_PROJECT
GOOGLE_CLOUD_LOCATION
GOOGLE_GENAI_USE_VERTEXAI
JIRA_SITE
JIRA_EMAIL
JIRA_API_TOKEN
JIRA_PROJECT
```

**Note:** The team uses Vertex AI (Google Cloud), not the free Gemini API.

## Troubleshooting

### "No module named 'support_automation'"
```bash
# Make sure you installed the package
pip install -e .
```

### "Could not connect to JIRA"
```bash
# Verify credentials in .env
cat .env | grep JIRA

# Test JIRA connection
python -c "from support_automation.jira_client import get_jira_client; print(get_jira_client())"
```

### Docker containers won't start
```bash
# Rebuild images
docker compose build --no-cache

# Check logs
docker compose logs
```

### Tests fail with "Missing configuration"
```bash
# Ensure .env file exists
cp .env.example .env

# Add your credentials to .env
```

## Next Steps

- Read [README.md](README.md) for system architecture
- Check [TODO.md](TODO.md) for planned features
- See [deploy.sh](deploy.sh) for Cloud Run deployment

## Need Help?

- Check existing issues in GitHub
- Review the architecture diagrams
- Ask in the team channel
