# Girish backend handover checklist

Status checked against the repository on 2026-12-30. Ticked only where the repo shows it.

- [x] Create GitHub repository `chatbot-security-project` (github.com/Vagadia/chatbot-security-project).
- [x] Add teammates as collaborators (their branches `ghanshyam-dataset` and `Yoramiya27-dataset-report-model` were merged).
- [x] Push the backend to the shared repository (now on `main`; the original `girish-backend` branch no longer exists).
- [x] Connect the trained model through `decision.py` (`app.py` calls `classify_message` then `make_decision`).
- [x] Provide real evaluation metrics (`evaluate_model.py` writes `reports/metrics.json`, served by `/api/evaluation`).
- [x] Connect the frontend to `/api/chat` (`static/js/chat.js`).
- [ ] Have another teammate review the pull request (cannot be confirmed from the repo).
- [x] Run `pytest -q` and save the terminal output for the report (`reports/pytest_output.txt`).

Standing rule: synthetic data only; never commit real credentials or personal data.

## Decision adapter output (as built)
`make_decision(prediction)` takes the output of `classify_message` and returns:
`{"decision": "allow", "risk_score": 12.0, "reason": "...", "label": "normal"}`

Allowed labels: `normal`, `prompt_injection`, `jailbreak`, `protected_information`.
Allowed decisions: `allow`, `flag`, `block`. The API reports `score` as `risk_score / 100`.
