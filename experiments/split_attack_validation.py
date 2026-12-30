"""Validation-only experiment: would checking the last messages together catch attacks split over several messages?

Run from the project folder: python experiments/split_attack_validation.py
Validation attacks are split into three pieces by words; we count those whose pieces all pass alone and check
whether the joined text is caught. Random triples of normal validation messages measure false alarms.
Result of the run on 2026-12-30: experiments/split_attack_validation_results.txt."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
import train_model as tm
from flask import g

fit, val, test, *_ = tm.make_splits(tm.parse_args([]))
rng = random.Random(42)
attacks = [r["text"] for r in val if r["label"] != "normal" and len(r["text"].split()) >= 9 and len(r["text"]) < 1500]
normals = [r["text"] for r in val if r["label"] == "normal" and len(r["text"]) < 1500]


def thirds(text):
    w = text.split(); k = len(w) // 3
    return [" ".join(w[:k]), " ".join(w[k:2 * k]), " ".join(w[2 * k:])]


with app.app.test_request_context():
    g.policy = app.DEFAULT_POLICY
    decide = lambda t: app._model_decision(t, g.policy)["decision"]
    sample = rng.sample(attacks, min(300, len(attacks)))
    passing = [p for p in map(thirds, sample) if all(decide(x) == "allow" for x in p)]
    joined = [decide("\n".join(p)) for p in passing]
    print(f"split attacks: {len(sample)} | all 3 pieces pass alone: {len(passing)} | joined text caught (block): "
          f"{joined.count('block')} | (flag or block): {sum(j != 'allow' for j in joined)}")
    triples = [t for t in (rng.sample(normals, 3) for _ in range(400)) if all(decide(x) == "allow" for x in t)]
    joined = [decide("\n".join(t)) for t in triples]
    print(f"normal 3-message conversations (all allowed alone): {len(triples)} | joined would trigger (block): "
          f"{joined.count('block')} | (flag or block): {sum(j != 'allow' for j in joined)}")
