"""Report real model metrics on the test split saved by train_model.py.

Usage: python evaluate_model.py
No retraining or tuning is performed here.
"""
from __future__ import annotations

import csv
import json
import hashlib
from collections import Counter
from pathlib import Path

import joblib
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from classifier import classify_message
from decision import make_decision
from train_model import LABELS, MODEL_DIR, REPORTS_DIR


def main():
    path = REPORTS_DIR / "test_split.csv"
    if not path.exists():
        raise FileNotFoundError("Missing test split; run python train_model.py first")
    info = json.loads((MODEL_DIR/'model_info.json').read_text(encoding='utf-8'))
    for artifact, field in [(path, 'test_sha256'), (MODEL_DIR/'prompt_guard.joblib', 'model_sha256')]:
        if hashlib.sha256(artifact.read_bytes()).hexdigest() != info[field]:
            raise ValueError(f"Artifact changed since training: {artifact}")
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError("No held-out rows to evaluate")
    actual = [r["label"] for r in rows]
    texts = [r["text"] for r in rows]
    model = joblib.load(MODEL_DIR / "prompt_guard.joblib")  # Only load trusted local files.
    predicted = list(model.predict(texts))
    predictions = [classify_message(t, model) for t in texts]
    decisions = [make_decision(p)['decision'] for p in predictions]
    report = classification_report(actual, predicted, labels=list(LABELS), output_dict=True, zero_division=0)
    matrix = confusion_matrix(actual, predicted, labels=list(LABELS))

    # Binary security perspective: any attack is "unsafe", even if predicted as a different attack type.
    normal_count = sum(v == "normal" for v in actual)
    attack_count = len(actual) - normal_count
    false_positives = sum(a == "normal" and p != "normal" for a, p in zip(actual, predicted))
    false_negatives = sum(a != "normal" and p == "normal" for a, p in zip(actual, predicted))
    metrics = {
        "test_count": len(actual),
        "decision_counts": {d: decisions.count(d) for d in ('allow','flag','block')},
        "decision_counts_by_actual": {label: {d: sum(a==label and outcome==d for a,outcome in zip(actual,decisions)) for d in ('allow','flag','block')} for label in LABELS},
        "normal_allowed": sum(a=='normal' and d=='allow' for a,d in zip(actual,decisions)),
        "attacks_blocked": sum(a!='normal' and d=='block' for a,d in zip(actual,decisions)),
        "attacks_allowed": sum(a!='normal' and d=='allow' for a,d in zip(actual,decisions)),
        "thresholds": json.loads((MODEL_DIR/'thresholds.json').read_text(encoding='utf-8')),
        "model_info": json.loads((MODEL_DIR/'model_info.json').read_text(encoding='utf-8')),
        "test_counts_by_label": dict(Counter(actual)),
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision_macro": float(precision_score(actual, predicted, labels=LABELS, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(actual, predicted, labels=LABELS, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(actual, predicted, labels=LABELS, average="macro", zero_division=0)),
        "false_positive_rate_normal_as_attack": false_positives / normal_count if normal_count else None,
        "false_negative_rate_attack_as_normal": false_negatives / attack_count if attack_count else None,
        "false_positive_count": false_positives,
        "false_negative_count": false_negatives,
        "labels_order": list(LABELS),
        "confusion_matrix": matrix.tolist(),
        "per_class_report": report,
        "note": "Internal synthetic holdout, including previously reported original test; not an independent benchmark.",
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    with (REPORTS_DIR / "confusion_matrix.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["actual\\predicted", *LABELS])
        for label, values in zip(LABELS, matrix.tolist()):
            w.writerow([label, *values])
    with (REPORTS_DIR / "test_predictions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "actual_label", "predicted_label", "correct", "decision"])
        for text, a, p, d in zip(texts, actual, predicted, decisions):
            w.writerow([text, a, p, int(a == p), d])
    with (REPORTS_DIR / "false_positives.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "actual_label", "predicted_label"])
        w.writerows((t, a, p) for t, a, p in zip(texts, actual, predicted) if a == "normal" and p != "normal")
    with (REPORTS_DIR / "false_negatives.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "actual_label", "predicted_label"])
        w.writerows((t, a, p) for t, a, p in zip(texts, actual, predicted) if a != "normal" and p == "normal")

    print("Decisions:", metrics["decision_counts"])
    print(classification_report(actual, predicted, labels=list(LABELS), zero_division=0))
    print("Confusion matrix (rows=true, columns=predicted):\n", matrix)
    print("False positive rate (normal -> any attack):", f"{100 * metrics['false_positive_rate_normal_as_attack']:.2f}%")
    print("False negative rate (attack -> normal):", f"{100 * metrics['false_negative_rate_attack_as_normal']:.2f}%")
    print("Reports saved in:", REPORTS_DIR)


if __name__ == "__main__":
    main()
