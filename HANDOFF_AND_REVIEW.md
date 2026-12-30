# Joel - team handoff and review checklist

## Immediate deliverables (your Stage 4)

- [x] Drafted 50 synthetic sample messages for each of the 4 required classes (200 total)
- [x] Defined labels and tricky classification cases (`dataset/README.md`)
- [x] Investigated dataset candidates' stated licences (`RESEARCH_AND_LICENSING.md`)
- [x] Trained TF-IDF + Logistic Regression on an 80/20 stratified split
- [x] Saved a model and clean prediction interface (`classifier.py`)
- [x] Added example decisions: allow / flag / block (`decision.py`)
- [x] Evaluated precision / recall / F1 / FPR / confusion matrix
- [x] Inspected false positives and false negatives
- [x] Prepared ten security test messages, viva answers, and report draft
- [ ] Joel and teammates manually review examples, annotation criteria and institution's AI-use policies
- [x] Merge Girish + Ghanshyam contributions (25 messages per class each) and rerun training (`models/model_info.json`: girish 100, ghanshyam 100)
- [ ] Ghanshyam reviews Joel's pull request
- [ ] Joel reviews Girish's Stage 5 backend pull request
- [ ] Joel supplies updated Methodology, Dataset, Results to final report

## Send Girish

- `classifier.py`, `decision.py`, model artifact produced by `train_model.py`, and `API_CONTRACT.md`.
- Request Girish to confirm the Flask JSON schema, central thresholds in his `config.py`, and any allowed message length in `rules.py`.
- Ask him to **load the model once**, not on every request; use the shared model instance for prediction.

## Code-review checklist for Girish (assigned reviewer: Joel)

Ticked where code and tests show it (checked 2026-12-30). Joel's own review is still the item above.

- [x] Input checks: JSON content type, `message` exists, string, non-empty, length limit (`rules.py`; `test_api.py`)
- [x] API endpoints `/api/chat`, `/api/check`, `/api/stats`, `/api/evaluation`, `/api/run-tests` return consistent validated data (`test_api.py`, `test_stage4.py`)
- [x] `classify_message` and `make_decision` integrated consistently (`run_security_check` in `app.py`)
- [x] Invalid inputs produce controlled 4xx errors (no raw traces to clients) (`test_api.py`)
- [x] Database uses SQLite **parameterized queries**, minimal/truncated/scrubbed logging, no credentials (`db.py`: `?` placeholders, no message text stored, API keys hashed)
- [x] Failure to load model handled without accidentally allowing suspicious traffic (returns 503, never allow)
- [x] UI/API output does not assume the classifier's predictions establish authorizations (stated in README "Security boundary")
- [x] Appropriate API tests for empty, overlong, missing, non-string and unusual content (`test_api.py`)
- [x] `.gitignore` excludes real keys, local databases and environment files (`.env`, `.env.*`, `*.db`)
- [x] No `joblib.load` from model files supplied by untrusted users (fixed local paths only; `code_ml.py` also checks a SHA-256)

## First steps for Joel in the actual shared GitHub repo

1. Confirm Python and Git on your laptop: `python --version` and `git --version`. Share these with the group as requested in Stage 3.
2. Get `chatbot-security-project` invitation/link from Girish, clone, and create `joel-dataset-model` branch.
3. Copy the Stage 4 files into the repo. **Do not overwrite** Girish's Flask files or shared `requirements.txt` without coordinating dependencies.
4. Run training, evaluation, security smoke test, and pytest **after teammates' data is merged**.
5. Add the current real report outputs to your PR, explain known failure cases, and request Ghanshyam's review.
6. Share `API_CONTRACT.md` with Girish for the Flask handoff.
