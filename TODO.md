# TODO

## Teams Notifications

Add webhook notifications to Teams when tickets are created or quarantined.

**Requires:** Teams channel with Incoming Webhook connector

**Implementation:**

```python
# support_automation/notifications.py
"""
Teams notifications via incoming webhook.

Simple one-way notifications - send alerts to a Teams channel.
For interactive features (buttons, replies), you'd need Graph API + Azure AD.
"""

import logging

import httpx

from .config import config

logger = logging.getLogger(__name__)


def notify_teams(
    message: str,
    title: str = "Support Automation",
    color: str = "0076D7",
) -> bool:
    """
    Send a notification to Teams via incoming webhook.

    Args:
        message: The message body (supports basic markdown)
        title: Card title
        color: Accent color (hex without #). Default is blue.
                Use "FF0000" for red (errors), "FFA500" for orange (warnings)

    Returns:
        True if sent successfully, False otherwise
    """
    webhook_url = config.teams_webhook_url

    if not webhook_url:
        logger.debug("Teams webhook not configured, skipping notification")
        return False

    # MessageCard format (legacy but simpler, works everywhere)
    payload = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "themeColor": color,
        "summary": title,
        "sections": [
            {
                "activityTitle": title,
                "text": message,
                "markdown": True,
            }
        ],
    }

    try:
        response = httpx.post(webhook_url, json=payload, timeout=10)
        if response.status_code == 200:
            logger.info(f"✅ Teams notification sent: {title}")
            return True
        else:
            logger.warning(f"Teams webhook returned {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"Failed to send Teams notification: {e}")
        return False


def notify_quarantine(ticket_key: str, ticket_url: str, reason: str) -> bool:
    """Send a quarantine alert to Teams."""
    return notify_teams(
        message=(
            f"**Ticket:** [{ticket_key}]({ticket_url})\n\n"
            f"**Reason:** {reason}\n\n"
            f"Please review manually before processing."
        ),
        title="⚠️ Email Quarantined",
        color="FFA500",  # Orange for warning
    )


def notify_ticket_created(
    ticket_key: str, ticket_url: str, summary: str, priority: str
) -> bool:
    """Send a notification when a new ticket is created."""
    return notify_teams(
        message=(
            f"**Ticket:** [{ticket_key}]({ticket_url})\n\n"
            f"**Summary:** {summary}\n\n"
            f"**Priority:** {priority}"
        ),
        title="🎫 New Support Ticket",
        color="0076D7",  # Blue for info
    )
```

**Config changes needed:**

1. Add to `config.py`:
   ```python
   # In Config class
   teams_webhook_url: str = ""
   
   # In from_env()
   teams_webhook_url=os.getenv("TEAMS_WEBHOOK_URL", ""),
   ```

2. Add to `.env.example`:
   ```
   # Teams notifications (optional)
   # TEAMS_WEBHOOK_URL=https://outlook.office.com/webhook/...
   ```

3. Call in `mcp_server.py`:
   ```python
   from .notifications import notify_quarantine, notify_ticket_created
   
   # After creating ticket:
   notify_ticket_created(new_issue.key, ticket_url, summary, priority)
   
   # After quarantining:
   notify_quarantine(ticket_key, ticket_url, reason)
   ```

**Setup steps:**
1. In Teams: Channel → `...` → Connectors → Incoming Webhook → Create
2. Copy the webhook URL
3. Add to `.env`: `TEAMS_WEBHOOK_URL=https://...`
