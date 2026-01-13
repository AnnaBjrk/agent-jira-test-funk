"""
Email security validation tools.

These are pure Python functions - no LLM involved.
This is intentional: security checks should be deterministic and not
susceptible to prompt injection attacks.
"""

import re

from support_automation.config import config


def validate_email_format(email: str) -> bool:
    """Check if email has valid format using regex."""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def get_domain(email: str) -> str:
    """Extract domain from email address."""
    if "@" in email:
        return email.split("@")[-1].lower()
    return ""


def is_domain_allowed(email: str) -> tuple[bool, str]:
    """
    Check if sender's domain is in the allowlist.

    Returns:
        (is_allowed, reason)
    """
    allowed = config.security.allowed_domains

    # If no allowlist configured, allow all domains
    if not allowed:
        return True, "No domain restrictions configured"

    domain = get_domain(email)
    if domain in allowed:
        return True, f"Domain '{domain}' is approved"
    else:
        return False, f"Domain '{domain}' is not in approved list"


def sanitize_html(content: str) -> str:
    """
    Remove HTML tags and normalize whitespace.
    Preserves the text content while stripping formatting.
    """
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", content)
    # Normalize whitespace (multiple spaces/newlines → single space)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def detect_suspicious_patterns(content: str) -> list[str]:
    """
    Check for suspicious patterns that might indicate phishing or spam.
    Returns list of warnings (empty if clean).
    """
    warnings = []
    content_lower = content.lower()

    # Shortened URLs (often used in phishing)
    shortened_url_domains = ["bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly"]
    for domain in shortened_url_domains:
        if domain in content_lower:
            warnings.append(f"Contains shortened URL ({domain})")

    # Urgency + money/credentials patterns
    urgency_words = ["urgent", "immediately", "asap", "right now", "act now"]
    sensitive_words = [
        "password",
        "credential",
        "bank",
        "wire transfer",
        "ssn",
        "social security",
    ]

    has_urgency = any(word in content_lower for word in urgency_words)
    has_sensitive = any(word in content_lower for word in sensitive_words)

    if has_urgency and has_sensitive:
        warnings.append("Contains urgency language combined with sensitive topics")

    return warnings


def validate_and_sanitize_email(
    sender_email: str,
    email_body: str,
) -> dict:
    """
    Main security validation function.
    Called by the agent as a tool.

    Args:
        sender_email: The sender's email address
        email_body: Raw email body content

    Returns:
        Dict with validation results:
        - valid: bool - whether email passed all checks
        - sanitized_content: str - cleaned email body
        - warnings: list - any security concerns found
        - should_quarantine: bool - whether to quarantine instead of process
        - message: str - human-readable summary
    """
    # Use typed local variables (cleaner than dict manipulation)
    valid = True
    sanitized_content = ""
    warnings: list[str] = []
    should_quarantine = False
    message = ""

    # Step 1: Validate email format
    if not validate_email_format(sender_email):
        return {
            "valid": False,
            "sanitized_content": "",
            "warnings": [],
            "should_quarantine": True,
            "message": f"Invalid email format: {sender_email}",
        }

    # Step 2: Check domain allowlist
    domain_ok, domain_reason = is_domain_allowed(sender_email)
    if not domain_ok:
        warnings.append(domain_reason)
        if config.security.quarantine_unknown_senders:
            return {
                "valid": False,
                "sanitized_content": "",
                "warnings": warnings,
                "should_quarantine": True,
                "message": domain_reason,
            }

    # Step 3: Sanitize content
    sanitized_content = sanitize_html(email_body)

    # Step 4: Check for suspicious patterns
    pattern_warnings = detect_suspicious_patterns(sanitized_content)
    warnings.extend(pattern_warnings)

    # Build summary message
    if warnings:
        message = f"Passed with warnings: {'; '.join(warnings)}"
    else:
        message = "Email validated successfully"

    return {
        "valid": valid,
        "sanitized_content": sanitized_content,
        "warnings": warnings,
        "should_quarantine": should_quarantine,
        "message": message,
    }
