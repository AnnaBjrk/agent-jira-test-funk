"""
Tests for security validation tools.

Run with: pytest tests/unit/test_security.py -v
"""

from support_automation.tools.security import (
    detect_suspicious_patterns,
    get_domain,
    is_domain_allowed,
    sanitize_html,
    validate_and_sanitize_email,
    validate_email_format,
)

# --- Email Format Validation ---


def test_valid_email_formats():
    """Valid emails pass validation."""
    assert validate_email_format("user@example.com") is True
    assert validate_email_format("user.name@company.org") is True
    assert validate_email_format("user+tag@domain.co.uk") is True


def test_invalid_email_formats():
    """Invalid emails fail validation."""
    assert validate_email_format("not-an-email") is False
    assert validate_email_format("missing@domain") is False
    assert validate_email_format("@nodomain.com") is False
    assert validate_email_format("spaces in@email.com") is False
    assert validate_email_format("") is False


# --- Domain Extraction ---


def test_extract_domain():
    """Domain extracted correctly from email."""
    assert get_domain("user@example.com") == "example.com"
    assert get_domain("USER@COMPANY.ORG") == "company.org"


def test_extract_domain_edge_cases():
    """Domain extraction handles edge cases."""
    assert get_domain("nodomain") == ""
    assert get_domain("") == ""
    assert get_domain("weird@address@domain.com") == "domain.com"


# --- Domain Allowlist ---


def test_no_allowlist_allows_all(mock_security_config):
    """Empty allowlist allows all domains."""
    allowed, reason = is_domain_allowed("user@anything.com")
    assert allowed is True
    assert "No domain restrictions" in reason


def test_allowed_domain_passes(mock_security_config):
    """Domain in allowlist passes."""
    mock_security_config.security.allowed_domains = ["company.com", "partner.org"]
    allowed, reason = is_domain_allowed("user@company.com")
    assert allowed is True
    assert "approved" in reason.lower()


def test_blocked_domain_fails(mock_security_config):
    """Domain not in allowlist fails."""
    mock_security_config.security.allowed_domains = ["company.com"]
    allowed, reason = is_domain_allowed("user@gmail.com")
    assert allowed is False
    assert "not in approved list" in reason.lower()


# --- HTML Sanitization ---


def test_sanitize_removes_html_tags():
    """HTML tags are stripped."""
    assert sanitize_html("<p>Hello <b>World</b></p>") == "Hello World"


def test_sanitize_removes_script_tags():
    """Script tags are removed."""
    result = sanitize_html("<script>alert('xss')</script>Text")
    assert "script" not in result.lower()
    assert "Text" in result


def test_sanitize_normalizes_whitespace():
    """Multiple spaces/newlines normalized."""
    result = sanitize_html("Multiple   spaces\n\nand\nnewlines")
    assert result == "Multiple spaces and newlines"


def test_sanitize_handles_empty():
    """Empty string returns empty."""
    assert sanitize_html("") == ""


def test_sanitize_preserves_plain_text():
    """Plain text unchanged."""
    assert sanitize_html("Plain text message") == "Plain text message"


# --- Suspicious Pattern Detection ---


def test_detect_shortened_urls():
    """Shortened URLs detected."""
    warnings = detect_suspicious_patterns("Click here: bit.ly/abc123")
    assert any("bit.ly" in w for w in warnings)


def test_detect_urgency_with_sensitive_words():
    """Urgency + sensitive words detected."""
    warnings = detect_suspicious_patterns("URGENT: Update your password immediately!")
    assert any("urgency" in w.lower() for w in warnings)


def test_clean_content_no_warnings():
    """Normal content has no warnings."""
    warnings = detect_suspicious_patterns("Hello, I need help with my computer.")
    assert len(warnings) == 0


def test_urgency_alone_ok():
    """Urgency without sensitive words is fine."""
    warnings = detect_suspicious_patterns("This is urgent, please help!")
    assert len(warnings) == 0


def test_sensitive_alone_ok():
    """Sensitive words without urgency is fine."""
    warnings = detect_suspicious_patterns("I forgot my password.")
    assert len(warnings) == 0


# --- Main Validation Function ---


def test_valid_email_passes(mock_security_config):
    """Valid email from any domain passes."""
    result = validate_and_sanitize_email(
        sender_email="user@company.com", email_body="Hello, I need help."
    )
    assert result["valid"] is True
    assert result["should_quarantine"] is False


def test_invalid_format_quarantines(mock_security_config):
    """Invalid email format triggers quarantine."""
    result = validate_and_sanitize_email(
        sender_email="not-an-email", email_body="Some content"
    )
    assert result["valid"] is False
    assert result["should_quarantine"] is True


def test_blocked_domain_with_quarantine(mock_security_config):
    """Blocked domain + quarantine_unknown quarantines."""
    mock_security_config.security.allowed_domains = ["allowed.com"]
    mock_security_config.security.quarantine_unknown_senders = True

    result = validate_and_sanitize_email(
        sender_email="user@blocked.com", email_body="Hello"
    )
    assert result["valid"] is False
    assert result["should_quarantine"] is True


def test_blocked_domain_without_quarantine_warns(mock_security_config):
    """Blocked domain without quarantine_unknown just warns."""
    mock_security_config.security.allowed_domains = ["allowed.com"]

    result = validate_and_sanitize_email(
        sender_email="user@blocked.com", email_body="Hello"
    )
    assert result["valid"] is True
    assert result["should_quarantine"] is False
    assert len(result["warnings"]) > 0


def test_html_is_sanitized(mock_security_config):
    """HTML content is sanitized."""
    result = validate_and_sanitize_email(
        sender_email="user@company.com", email_body="<p>Hello <b>World</b></p>"
    )
    assert result["sanitized_content"] == "Hello World"


def test_suspicious_patterns_add_warnings(mock_security_config):
    """Suspicious patterns add warnings but don't block."""
    result = validate_and_sanitize_email(
        sender_email="user@company.com",
        email_body="URGENT: Update password now! Click bit.ly/link",
    )
    assert result["valid"] is True
    assert len(result["warnings"]) > 0
