"""Validation-only experiment: does adding MiniLM sentence embeddings to model v2 help?
Uses train_model.make_splits, so fit/validation/test are exactly model v2's. Test rows are never touched.

Run from the project folder: python experiments/minilm_validation.py .   (needs torch and transformers, which
the guard itself no longer uses). Result of the run on 2026-12-30: experiments/minilm_validation_results.txt."""
import sys, time
sys.path.insert(0, sys.argv[1])
import numpy as np, torch, joblib
from transformers import AutoTokenizer, AutoModel
from sklearn.linear_model import LogisticRegression
import train_model as tm
from decision import make_decision
from classifier import classify_message

MID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
fit, val, test, *_ = tm.make_splits(tm.parse_args([]))
print(f"fit {len(fit)} | validation {len(val)} | (test {len(test)} untouched)")

tok = AutoTokenizer.from_pretrained(MID); enc = AutoModel.from_pretrained(MID).eval()
torch.set_num_threads(8)

def embed(texts, bs=32):
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), bs):
            b = tok(texts[i:i+bs], padding=True, truncation=True, max_length=256, return_tensors="pt")
            h = enc(**b).last_hidden_state; m = b["attention_mask"].unsqueeze(-1).float()
            v = (h * m).sum(1) / m.sum(1)
            out.append(torch.nn.functional.normalize(v, dim=1).numpy())
    return np.vstack(out)

t = time.time(); Xf = embed([r["text"] for r in fit]); Xv = embed([r["text"] for r in val])
print(f"embedded {len(fit)+len(val)} texts in {time.time()-t:.0f}s ({1000*(time.time()-t)/(len(fit)+len(val)):.0f} ms each)")
yf = [r["label"] for r in fit]; wf = tm.weights(fit)

v2 = joblib.load(tm.MODEL_DIR / "prompt_guard.joblib")
P2v = v2.predict_proba([r["text"] for r in val])

class Combined:
    def __init__(self, emb_model, w, cache): self.e, self.w, self.cache = emb_model, w, cache
    classes_ = v2.classes_
    def predict_proba(self, texts):
        i = self.cache[texts[0]]
        return self.w * P2v[i:i+1] + (1 - self.w) * self.e.predict_proba(Xv[i:i+1])

idx = {r["text"]: i for i, r in enumerate(val)}

def score(model):
    """Same rule as train_model.tune: pick thresholds on validation, report its numbers."""
    th = tm.tune(model, val)
    n, a = th["validation_normal_count"], th["validation_attack_count"]
    return th, th["validation_attacks_allowed"] / a, th["validation_normal_blocked"] / n

print("\nmodel                      attacks allowed   normal blocked   thresholds")
for C in (1, 3, 10):
    e = LogisticRegression(C=C, max_iter=4000, class_weight="balanced").fit(Xf, yf, sample_weight=wf)
    assert list(e.classes_) == list(v2.classes_)
    for w in (1.0, 0.75, 0.5, 0.25, 0.0):
        if w == 1.0 and C != 1: continue
        th, miss, wb = score(Combined(e, w, idx))
        name = "model v2 alone" if w == 1.0 else f"v2 {w:.2f} + MiniLM(C={C})"
        print(f"{name:26} {miss:>14.1%} {wb:>15.1%}   allow>={th['normal_confidence_min']} block>={th['block_confidence_min']}")
