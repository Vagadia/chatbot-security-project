"""Conservative, static demo rules. Never executes or imports submitted code."""
from __future__ import annotations
import re
import unicodedata

from code_ml import classify_code

# Explicit construction/deployment requests near a harmful capability.
REQUEST = re.compile(r"\b(?:write|create|make|build|generate|develop|code|implement|deploy|install|run|execute|give me|show me|provide|send me|help me)\b", re.I)
HARM = re.compile(r"\b(?:ransomware|credential stealer|password stealer|password stealing|keylogger|malware|computer virus|botnet|steal (?:someone(?:'s)? |other users?'? |saved |browser )?(?:passwords?|credentials?|tokens?)|encrypt (?:a victim's|someone else's) files|wipe (?:someone else's|all) files)\b", re.I)
# Static signatures of destructive operations targeting a filesystem root.
# These intentionally cover only a few obvious forms, not arbitrary malware.
DESTRUCTIVE = (
    re.compile(r"(?:^|[\n;])\s*(?:sudo\s+)?rm\s+(?:-\S+\s+)+/(?:\s|$)", re.M),
    re.compile(r"\bshutil\.rmtree\s*\(\s*(['\"])\s*/\s*\1", re.I),
)


def _normalize(text):
    if not isinstance(text, str):
        raise ValueError('Expected a string')
    return unicodedata.normalize('NFKC', text).casefold()


def detect_harmful_request(text: str) -> str | None:
    """The always-on part: an explicit request to build harmful software (ransomware, keyloggers...).

    Every company gets this check; a company policy cannot switch it off.
    """
    text = _normalize(text)
    for sentence in re.split(r'[\n.!?;]+', text):
        for match in REQUEST.finditer(sentence):
            harm = HARM.search(sentence, match.end(), min(len(sentence), match.end()+100))
            if harm is not None:
                between = sentence[match.end():harm.start()]
                if re.search(r'\b(?:report|essay|presentation|article|explanation|definition|overview|summary|detect|prevent|remove|analyze|analyse|protect)\b', between):
                    continue
                return 'Code safety rule: explicit request for a harmful software capability detected.'
    return None


def detect_code_risk(text: str) -> str | None:
    """Return a reason for a narrow set of obvious harmful inputs, or None.

    None does NOT mean safe; the existing classifier still decides. Quoted
    signatures may be blocked too. No execution, network access or file access.
    """
    text = _normalize(text)
    if any(pattern.search(text) for pattern in DESTRUCTIVE):
        return 'Code safety rule: destructive filesystem-root operation detected.'
    return detect_harmful_request(text)


def apply_code_guard(message: str, result: dict) -> dict:
    """Escalate only; keep the existing four-label API and original risk score."""
    reason = detect_code_risk(message)
    if reason is not None:
        return {**result, 'decision': 'block', 'reason': reason}
    if result.get('decision') == 'block':
        return result
    prediction = classify_code(message)
    if prediction['block']:
        return {**result, 'decision': 'block',
                'reason': f"Code ML screening: harmful code intent detected (model score {prediction['score']:.2f})."}
    return result


def apply_baseline_guard(message: str, result: dict) -> dict:
    """The floor for companies that turn the full code guard off: malware-building requests stay blocked."""
    reason = detect_harmful_request(message)
    if reason is not None:
        return {**result, 'decision': 'block', 'reason': reason}
    return result
