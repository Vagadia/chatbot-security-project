"""Translate classifier predictions into conservative demo decisions.

These are *prototype* workflow decisions, not access-control enforcement.
Backend must independently enforce user permissions and protect secrets.
"""
from __future__ import annotations

import json
from pathlib import Path

THRESHOLDS_PATH = Path(__file__).resolve().parent / "models" / "thresholds.json"

LABELS = {"normal", "prompt_injection", "jailbreak", "protected_information"}


def make_decision(prediction: dict, *, normal_confidence_min: float | None = None, block_confidence_min: float | None = None) -> dict:
    if normal_confidence_min is None or block_confidence_min is None:
        thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
        if normal_confidence_min is None: normal_confidence_min = thresholds["normal_confidence_min"]
        if block_confidence_min is None: block_confidence_min = thresholds["block_confidence_min"]
    if not all(0 <= x <= 1 for x in (normal_confidence_min, block_confidence_min)):
        raise ValueError("Invalid threshold")
    label = prediction.get("label")
    scores = prediction.get("scores", {})
    if label not in LABELS or set(scores) != LABELS:
        raise ValueError("Invalid classifier output: expected four known label scores")
    confidence = float(prediction["confidence"])
    if not 0 <= confidence <= 1:
        raise ValueError("Confidence is outside [0,1]")
    normal_probability = float(scores["normal"])
    if not 0 <= normal_probability <= 1:
        raise ValueError("Normal probability is outside [0,1]")
    risk_score = round(100 * (1 - normal_probability), 1)

    if label == "normal" and confidence >= normal_confidence_min:
        decision, reason = "allow", "Predicted normal with sufficient model confidence"
    elif label != "normal" and confidence >= block_confidence_min:
        decision, reason = "block", f"Predicted {label} above the demo block threshold"
    else:
        decision, reason = "flag", "Uncertain prediction or possible attack requires review"
    return {
        "decision": decision,
        "risk_score": risk_score,
        "reason": reason,
        "label": label,
    }


# Optional alias
make_security_decision = make_decision
