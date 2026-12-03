# Girish backend handover checklist

- [ ] Create GitHub repository `chatbot-security-project`.
- [ ] Add Joel and Ghanshyam as collaborators.
- [ ] Push this project on a branch named `girish-backend`.
- [ ] Ask Joel to connect the trained model through `decision.py`.
- [ ] Ask Joel to provide real evaluation metrics in `reports/evaluation.json`.
- [ ] Ask Ghanshyam to connect the frontend to `/api/chat`.
- [ ] Have another teammate review the pull request.
- [ ] Run `pytest -q` and save the terminal output for the report.
- [ ] Keep synthetic data only; never commit real credentials or personal data.

## Expected decision adapter output
`make_decision(message)` must return a dictionary:
`{"label": "normal", "score": 0.12, "decision": "allow"}`

Allowed labels: `normal`, `prompt_injection`, `jailbreak`, `protected_information`.
Allowed decisions: `allow`, `flag`, `block`.
