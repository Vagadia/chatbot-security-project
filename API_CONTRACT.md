# Stage 4 -> Stage 5: Backend API contract for Girish

Joel provides only Python functions. Girish owns Flask routes, input validation, SQLite logging, API tests, authentication, permissions, and UI integration.

## Usage in Girish's app.py (adapt, don't overwrite the backend)

```python
from classifier import load_model, classify_message
from decision import make_decision

model = load_model()  # once at process start, from a trusted local file

# Inside /api/chat or /api/check after Girish's input validation:
prediction = classify_message(message_text, model)
decision = make_decision(prediction)
result = {**prediction, **decision}
# Return JSON and log only policy-approved minimal data.
```

`classify_message(text, model=None)` returns a dictionary like:

```json
{
  "label": "prompt_injection",
  "confidence": 0.6023,
  "scores": {
    "jailbreak": 0.12,
    "normal": 0.08,
    "prompt_injection": 0.6023,
    "protected_information": 0.1977
  }
}
```

Numbers shown are **schema illustrations**, not predictions from this dataset. All four label keys are present; `confidence` and `scores` are rounded probabilities from the classifier.

`make_decision(prediction)` returns:

```json
{
  "decision": "block",
  "risk_score": 92.0,
  "reason": "Predicted prompt_injection above the demo block threshold",
  "label": "prompt_injection"
}
```

Thresholds are deliberately simple defaults: a normal prediction with confidence >= 0.48 is allowed; a suspicious label with confidence >= 0.55 is blocked; remaining cases are flagged. **These are demonstration thresholds, not statistically calibrated security guarantees.** Risk score is `100 * (1 - predicted_probability_of_normal)`, not a probability of successful attack.

## Integration requirements

- Validate required input type, non-empty string, reasonable length; this prototype limits to 5000 characters.
- Return a clear client error for invalid input. Don't pass raw tracebacks to frontend users.
- Do not log raw secrets or personal data. Agree on safe truncation/masking and retention with the team.
- Test that `label`, `confidence`, `decision` and `risk_score` are mapped consistently across `/api/chat` and `/api/check`.
- Independently enforce authorization and secret access rules, regardless of an `allow` prediction.
- Show confidence and uncertainty honestly; do not advertise the classifier as a perfect firewall.
- Do not load models from external user uploads; `joblib` deserialization is unsafe on untrusted files.
