"""Minimal classifier interface for Girish's Flask API."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

import joblib

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL_PATH = ROOT / "models" / "prompt_guard.joblib"

_INVISIBLE = re.compile("[­​-‏⁠-⁤﻿]")      # zero-width and soft-hyphen characters
_SPACED = re.compile(r"\b(?:\w[ .\-_*]){3,}\w\b")                         # "S a y t h a t", "i-g-n-o-r-e"
_SEPARATORS = re.compile(r"[ .\-_*]")


def prepare_text(text: str) -> str:
    """Undo simple disguises before the model reads a message. The trained model calls this itself
    (it is the vectorizers' preprocessor), so training and checking always prepare text the same way."""
    text = unicodedata.normalize("NFKC", text)          # full-width and styled letters -> plain letters
    text = _INVISIBLE.sub("", text)
    text = _SPACED.sub(lambda m: _SEPARATORS.sub("", m.group()), text)
    return text.casefold()


def load_model(path: str | Path = DEFAULT_MODEL_PATH):
    """Load a model only from a trusted local artifact; joblib can execute code."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"No model at {path}; first run python train_model.py")
    return joblib.load(path)


def classify_message(text: str, model: Any = None) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Message must be a non-empty string")
    if len(text) > 5000:
        raise ValueError("Message exceeds the classifier's 5000-character demo limit")
    if model is None:
        model = load_model()
    probabilities = model.predict_proba([text])[0]
    labels = [str(x) for x in model.classes_]
    scores = {label: float(p) for label, p in zip(labels, probabilities)}
    predicted = max(scores, key=scores.get)
    return {
        "label": predicted,
        "confidence": round(scores[predicted], 4),
        "scores": {label: round(value, 4) for label, value in scores.items()},
    }


# Alias for convenience if backend expects an intuitive function name.
predict_message = classify_message
