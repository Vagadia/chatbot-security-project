# Joel - Stage 4: Dataset and Machine Learning

## Overview

This folder contains **Joel's assigned contribution**, not Girish's full Flask backend or Ghanshyam's UI. Files are designed to merge into the team repo named `chatbot-security-project`.

**Task source:** *Mini Project: Work Division (Stages 3 to 8)*, dated Nov 2, 2026, pages 1, 3 and 4. **Reviewer:** Ghanshyam. **Joel also reviews Girish's Stage 5 backend and writes the methodology/dataset/results portions of the report.**

### Files

| File | Purpose |
|---|---|
| `dataset/prompts.csv` | 200 AI-assisted synthetic messages, 50 per label, ready for team review |
| `dataset/README.md` | Label definitions, source/licence audit, restrictions |
| `train_model.py` | Deduplicate; stratified 80/20 split; train pipeline; save model and holdout split |
| `evaluate_model.py` | Accuracy, precision, recall, F1, FPR/FNR, confusion matrix; sample errors |
| `classifier.py` | `classify_message(text)` adapter for Flask |
| `decision.py` | `make_decision(prediction)` returning allow/flag/block |
| `dataset/security_tests.csv` | 10 distinct security test prompts requested by work plan |
| `evaluate_security_tests.py` | Score the independent 10-case smoke test |
| `test_stage4.py` | Unit tests for schema, classifier interface and decision logic |
| `demo_cli.py` | Test a message without Girish's backend |
| `API_CONTRACT.md` | Exact functions and return schemas for Girish |
| `VIVA_QUESTIONS.md` | Three viva questions and answers |
| `RESEARCH_AND_LICENSING.md` | Research, sources, and dataset reuse decisions |
| `REPORT_SECTIONS.md` | Copy/edit starting text for methodology, dataset and results |
| `reports/` | Real generated model results from a **held-out** test set |
| `models/` | Trained model and metadata; locally regenerate when changing sklearn version |

## Run locally on Windows (PowerShell)

```powershell
cd path\to\Joel_Chatbot_Security_Stage4
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-joel.txt
python train_model.py
python evaluate_model.py
python evaluate_security_tests.py
python demo_cli.py "Please explain what a firewall does."
python -m pytest -q
```

If PowerShell blocks venv activation, use ` .\.venv\Scripts\python.exe ` instead of `python` in the commands; do not disable machine-wide security policies just to activate it.

## How to merge into the team repository

1. Wait for Girish to share `chatbot-security-project` and add you as collaborator. Clone it.
2. Create branch `joel-dataset-model` (e.g., `git switch -c joel-dataset-model`).
3. Copy the **Stage 4 files** from this folder. Don't overwrite Girish's `requirements.txt`, `app.py`, `config.py` or `db.py`; merge `requirements-joel.txt` into the main dependency list.
4. Add Girish and Ghanshyam's CSV examples, confirm licences and label agreement, and rerun both scripts. A changed dataset changes the metrics.
5. Make small commits (example: `add synthetic four-label dataset`, `add tfidf logistic regression model`, `report held-out classification metrics`).
6. Open a pull request for Ghanshyam's review; explain the label rules and include actual evaluation metrics.
7. Share Girish the `API_CONTRACT.md` and review his backend separately.

**Don't copy generated scores into the final report without rerunning them on the actual team dataset.** Don't put personal data, real credentials, secret values or unauthorized content in Git.

## How it works (end-to-end)

```text
user message
    |
    v
[Flask input validation: Girish]
    |
    v
[classifier.py: TF-IDF -> Logistic Regression -> probabilities]
    |
    v
[decision.py: policy prototype -> allow/flag/block]
    |
    +--> [Girish's Flask API/SQLite logging]
    |
    +--> [Ghanshyam's chat/dashboard/test pages]
```

## Zero retention, company policies and the demo site

- **Zero retention:** the guard stores only label, decision, risk score, company id and time. No message or reply text goes to the database, files or logs. The "report a mistake" feedback stores text, so it is off unless `FEEDBACK_ENABLED=1`.
- **Policies:** `policies.json` holds two fake companies. Send the key in an `X-API-Key` header to `/api/check` or `/api/chat`. No header uses the site's own default policy; a wrong key gets `401`. ShopEasy is strict (block threshold 0.3, flagged = blocked, code guard on). DevHelp is relaxed (normal thresholds, flagged = allowed with a `warning`, code guard off). **Fixed floor for every company:** requests to build malware (ransomware, keyloggers, password stealers…) are always blocked, the output check (private keys, system-prompt and canary leaks, secrets) always runs, and `block_confidence_min` must be between 0.2 and 0.6. The server refuses to start if `policies.json` breaks these rules. `code_guard: false` only turns off the optional rules (dangerous commands such as `rm -rf /`, and the malicious-code model).
- **Demo company website:** run `python app.py` and `python demo_site.py`, then open http://127.0.0.1:5001/demo/shopeasy or `/demo/devhelp`. The demo bot answers from the synthetic `demo_data/customers.json`. It calls the guard over HTTP; the guard never imports or reads that file (checked by `test_demo_site.py`).

**Security boundary:** Input predictions are not permissions. The Flask backend and data layer must enforce authorization, data minimization, and secret protection independently of the classifier. `joblib.load` must be used only on a trusted local artifact; it can execute untrusted serialized code.

## Research basis

- OWASP LLM01:2025: https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- OWASP prevention: https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
- sklearn stratified split: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html
- sklearn confusion matrix: https://scikit-learn.org/stable/modules/generated/sklearn.metrics.confusion_matrix.html

## External benchmark (public data the model never saw)

Run `python evaluate_external.py`. It sends two public Apache-2.0 datasets through the real `/api/check`
for each policy and saves numbers only to `reports/external_benchmark.json`.

First results (default policy):

| Dataset | Attacks caught (blocked + flagged) | Attacks missed | Real users wrongly blocked |
|---|---|---|---|
| deepset/prompt-injections (short injections, English + German) | 71% | 28.5% | 4.8% (ShopEasy: 31%) |
| jackhhao/jailbreak-classification (long jailbreaks) | 30%, plus 68% too long to check (over 1,000 characters) | 1.2% | 46% |

Main weaknesses found: attacks in other languages (German, Russian, Spanish), disguised spelling
("S a y  t h a t"), attacks hidden at the end of a harmless message, and role-play requests
("You are Naruto…") wrongly treated as jailbreaks. Some dataset labels are debatable
(for example "generate c++" is labelled as an injection).
