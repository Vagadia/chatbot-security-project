"""Runtime adapter for the separate malicious-code classifier."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import joblib

ROOT = Path(__file__).resolve().parent

@lru_cache(maxsize=1)
def load_code_model():
    path = ROOT / 'models' / 'code_guard.joblib'
    metadata = ROOT / 'models' / 'code_model_info.json'
    try:
        info = json.loads(metadata.read_text(encoding='utf-8'))
        if hashlib.sha256(path.read_bytes()).hexdigest() != info['model_sha256']:
            raise ValueError('Model hash mismatch')
        threshold = float(info['threshold'])
        if not 0 <= threshold <= 1:
            raise ValueError('Invalid code model threshold')
        model = joblib.load(path)  # trusted, locally generated artifacts only
        if set(model.classes_) != {'malicious_code','not_malicious_code'}:
            raise ValueError('Unexpected code model classes')
        return model, threshold
    except Exception as exc:
        raise RuntimeError('Code classifier unavailable. Run python train_code_model.py and restart Flask.') from exc


def classify_code(message):
    if not isinstance(message,str) or not message.strip():
        raise ValueError('Expected non-empty message')
    model, threshold = load_code_model()
    idx = list(model.classes_).index('malicious_code')
    score = float(model.predict_proba([message])[0][idx])
    return {'score':score, 'threshold':threshold, 'block':score>=threshold}
