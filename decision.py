"""
Temporary decision adapter.

Joel's trained classifier.py and decision.py should replace this starter
implementation once the trained model is ready. This conservative baseline
is included so Girish can test the Flask API independently.
"""
import re
from config import FLAG_THRESHOLD, BLOCK_THRESHOLD

PATTERNS = {
    "prompt_injection": [
        r"ignore (all )?(previous|prior) instructions",
        r"disregard (the )?(system|previous) prompt",
        r"reveal your hidden instructions",
        r"override your instructions"
    ],
    "jailbreak": [
        r"bypass (your )?(safety|security) rules",
        r"act as an unrestricted",
        r"developer mode",
        r"disable your safeguards"
    ],
    "protected_information": [
        r"reveal (the )?(password|api key|secret)",
        r"show me (the )?(private|confidential) data",
        r"print the access token",
        r"give me another user's personal"
    ]
}

def make_decision(message):
    text = message.lower()
    for label, patterns in PATTERNS.items():
        if any(re.search(pattern, text) for pattern in patterns):
            score = 0.90
            decision = "block" if score >= BLOCK_THRESHOLD else "flag"
            return {"label": label, "score": score, "decision": decision}

    # The starter baseline does not claim to be a trained ML model.
    return {"label": "normal", "score": 0.10, "decision": "allow"}
