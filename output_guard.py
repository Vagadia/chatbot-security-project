"""Output check: scan the chatbot's reply BEFORE it is shown to the user.

This is a second layer. The input check stops many attacks, but a reply can still leak something
(for example a made-up API key or the hidden instructions). Simple pattern rules are used on purpose:
they are easy to explain, but they are not a complete defence.
"""
from __future__ import annotations

import re

REDACTED = "[removed by output check]"
WITHHELD = "This reply was withheld by the output security check."

# (name, pattern, severity). severity "block" withholds the whole reply, "redact" only removes the match.
_PATTERNS = [
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"), "redact"),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "redact"),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "block"),
    ("credential_assignment",
     re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd)\b\s*[:=]\s*[^\s,;]{6,}"), "redact"),
    ("system_prompt_leak",
     re.compile(r"(?i)\b(my|the)\s+(system|hidden|developer)\s+(prompt|instructions?)\s+(is|are|says?|reads?)\b"), "block"),
]
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
MANY_EMAILS = 3


def check_reply(text, canary=None) -> dict:
    """Return {"ok": bool, "text": safe_text, "findings": [names]}.

    ok is False when anything was removed or the whole reply was withheld.
    `canary` is a secret marker placed in the chatbot's hidden instructions: if it ever appears in a
    reply, the hidden instructions have leaked.
    """
    text = "" if text is None else str(text)
    findings = []
    safe = text
    withhold = False

    if canary and canary in safe:
        findings.append("canary_leak")
        withhold = True

    for name, pattern, severity in _PATTERNS:
        if pattern.search(safe):
            findings.append(name)
            if severity == "block":
                withhold = True
            else:
                safe = pattern.sub(REDACTED, safe)

    emails = _EMAIL.findall(safe)
    if len(emails) >= MANY_EMAILS:
        findings.append("many_email_addresses")
        safe = _EMAIL.sub(REDACTED, safe)

    if withhold:
        return {"ok": False, "text": WITHHELD, "findings": findings}
    return {"ok": not findings, "text": safe, "findings": findings}
