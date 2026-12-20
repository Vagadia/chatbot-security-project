"""Explain a prediction in plain terms: which words pushed the risk up or down.

Only word patterns are listed; character patterns also influence the score but are not readable.

The saved model is TF-IDF + Logistic Regression, which is a linear model, so each word has a clear
contribution. This module only READS the model; it never changes it or the decision.
"""
from __future__ import annotations

NORMAL = "normal"
_NAMES_CACHE: dict[int, list] = {}


def _feature_names(tfidf):
    key = id(tfidf)
    if key not in _NAMES_CACHE:
        _NAMES_CACHE[key] = list(tfidf.get_feature_names_out())
    return _NAMES_CACHE[key]


def explain_message(text, model, top_k: int = 5) -> dict:
    """Return the words that raised and lowered the attack risk for this message.

    Weights are in 'logit units' (bigger = stronger push). They are rounded and meant for display only.
    Returns {} if the model is not a TF-IDF + Logistic Regression pipeline.
    """
    try:
        tfidf = model.named_steps["tfidf"]
        clf = model.named_steps["logreg"]
        classes = [str(c) for c in clf.classes_]
        normal_idx = classes.index(NORMAL)
        vector = tfidf.transform([str(text)])
        probabilities = clf.predict_proba(vector)[0]
    except Exception:
        return {}

    # Explain the attack class that the model finds most likely, compared with "normal".
    attack_idx = max((i for i in range(len(classes)) if i != normal_idx), key=lambda i: probabilities[i])
    names = _feature_names(tfidf)
    coef = clf.coef_
    row = vector.tocoo()

    # A model that mixes word and character patterns names its features "word__..." and "char__...".
    # Only word patterns are readable for a person, so only those are shown (character patterns still
    # count in the model itself). A plain word-only model has no prefixes and every feature is shown.
    has_prefixes = any(str(n).startswith(("word__", "char__")) for n in names)

    contributions = []
    for column, value in zip(row.col, row.data):
        name = str(names[column])
        if has_prefixes:
            if not name.startswith("word__"):
                continue
            name = name[len("word__"):]
        weight = float(value) * float(coef[attack_idx, column] - coef[normal_idx, column])
        contributions.append((name[:40], weight))

    raised = sorted((c for c in contributions if c[1] > 0), key=lambda c: -c[1])[:top_k]
    lowered = sorted((c for c in contributions if c[1] < 0), key=lambda c: c[1])[:top_k]
    return {
        "toward": classes[attack_idx],
        "known_words": len(contributions),
        "raised": [{"term": t, "weight": round(w, 2)} for t, w in raised],
        "lowered": [{"term": t, "weight": round(w, 2)} for t, w in lowered],
    }
