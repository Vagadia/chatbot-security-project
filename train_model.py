"""Train Joel's TF-IDF + Logistic Regression baseline with a held-out test set.

Usage: python train_model.py
Run from the repository root; paths are resolved relative to this file.
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "dataset" / "prompts.csv"
MODEL_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
LABELS = ("normal", "prompt_injection", "jailbreak", "protected_information")
RANDOM_SEED = 42


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).casefold()


def read_clean_dataset(path: Path = DATASET):
    """Deduplicate *before* splitting and reject contradictory labels."""
    if not path.exists():
        raise FileNotFoundError(f"Dataset is missing: {path}")
    accepted: list[dict[str, str]] = []
    seen: dict[str, str] = {}
    duplicates = 0
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or set(reader.fieldnames) != {"text", "label"}:
            raise ValueError("CSV headers must be exactly: text,label")
        for number, row in enumerate(reader, start=2):
            text = (row.get("text") or "").strip()
            label = (row.get("label") or "").strip()
            if not text or label not in LABELS:
                raise ValueError(f"Invalid text or label on CSV row {number}")
            key = normalized(text)
            if key in seen:
                if seen[key] != label:
                    raise ValueError(f"Contradictory labels for the same text (row {number})")
                duplicates += 1
                continue
            seen[key] = label
            accepted.append({"text": text, "label": label})
    counts = Counter(row["label"] for row in accepted)
    if not all(counts[name] >= 5 for name in LABELS):
        raise ValueError("Need at least five unique examples per label for an 80/20 split")
    return accepted, duplicates


def main():
    rows, removed = read_clean_dataset()
    texts = [row["text"] for row in rows]
    labels = [row["label"] for row in rows]
    x_train, x_test, y_train, y_test = train_test_split(
        texts,
        labels,
        test_size=0.20,
        random_state=RANDOM_SEED,
        stratify=labels,
    )
    # A pipeline fits TF-IDF only on training messages, preventing vocabulary/IDF leakage.
    model = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
        ("logreg", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=RANDOM_SEED)),
    ])
    model.fit(x_train, y_train)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODEL_DIR / "prompt_guard.joblib"
    joblib.dump(model, model_path)
    with (REPORTS_DIR / "test_split.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "label"])
        writer.writerows(zip(x_test, y_test))
    metadata = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": "dataset/prompts.csv; AI-assisted synthetic examples drafted for this project",
        "model_file": "models/prompt_guard.joblib",
        "labels": list(LABELS),
        "algorithm": "TF-IDF (1,2)-grams + class-balanced Logistic Regression",
        "split": "stratified 80/20, random_state=42, duplicates removed first",
        "dataset_rows_unique": len(rows),
        "duplicates_removed": removed,
        "train_samples": len(x_train),
        "test_samples": len(x_test),
        "class_counts": dict(Counter(labels)),
        "test_labels": dict(Counter(y_test)),
        "limitations": "Small synthetic corpus; evaluated scores do not guarantee real-world attack detection",
    }
    (MODEL_DIR / "model_info.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Trained {len(x_train)} samples; held out {len(x_test)}; removed {removed} duplicates.")
    print("Class counts:", dict(Counter(labels)))
    print("Saved:", model_path)
    print("Next step: python evaluate_model.py")


if __name__ == "__main__":
    main()
