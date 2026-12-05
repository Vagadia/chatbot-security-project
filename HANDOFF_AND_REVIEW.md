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
- [ ] Merge Girish + Ghanshyam contributions (25 messages per class each) and rerun training
- [ ] Ghanshyam reviews Joel's pull request
- [ ] Joel reviews Girish's Stage 5 backend pull request
- [ ] Joel supplies updated Methodology, Dataset, Results to final report

## Send Girish

- `classifier.py`, `decision.py`, model artifact produced by `train_model.py`, and `API_CONTRACT.md`.
- Request Girish to confirm the Flask JSON schema, central thresholds in his `config.py`, and any allowed message length in `rules.py`.
- Ask him to **load the model once**, not on every request; use the shared model instance for prediction.

## Code-review checklist for Girish (assigned reviewer: Joel)

- [ ] Input checks: JSON content type, `message` exists, string, non-empty, length limit
- [ ] API endpoints `/api/chat`, `/api/check`, `/api/stats`, `/api/evaluation`, `/api/run-tests` return consistent validated data
- [ ] `classify_message` and `make_decision` integrated consistently
- [ ] Invalid inputs produce controlled 4xx errors (no raw traces to clients)
- [ ] Database uses SQLite **parameterized queries**, minimal/truncated/scrubbed logging, no credentials
- [ ] Failure to load model handled without accidentally allowing suspicious traffic
- [ ] UI/API output does not assume the classifier's predictions establish authorizations
- [ ] Appropriate API tests for empty, overlong, missing, non-string and unusual content
- [ ] `.gitignore` excludes real keys, local databases and environment files
- [ ] No `joblib.load` from model files supplied by untrusted users

## First steps for Joel in the actual shared GitHub repo

1. Confirm Python and Git on your laptop: `python --version` and `git --version`. Share these with the group as requested in Stage 3.
2. Get `chatbot-security-project` invitation/link from Girish, clone, and create `joel-dataset-model` branch.
3. Copy the Stage 4 files into the repo. **Do not overwrite** Girish's Flask files or shared `requirements.txt` without coordinating dependencies.
4. Run training, evaluation, security smoke test, and pytest **after teammates' data is merged**.
5. Add the current real report outputs to your PR, explain known failure cases, and request Ghanshyam's review.
6. Share `API_CONTRACT.md` with Girish for the Flask handoff.
