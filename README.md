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

- **Zero retention:** the guard stores only label, decision, risk score, company id and time. No message or reply text goes to the database, files or logs. The "report a mistake" feedback stores text, so it is off unless `FEEDBACK_ENABLED=1`. Decisions and feedback older than `RETENTION_DAYS` (default 30) are deleted: at startup and at most once an hour while the server runs. Deleted rows are overwritten in the file (`secure_delete`), not just unlinked.
- **Policies:** `policies.json` holds two fake companies. Send the key in an `X-API-Key` header to `/api/check` or `/api/chat`. No header uses the site's own default policy; a wrong key gets `401`. ShopEasy is strict (block threshold 0.3, flagged = blocked, code guard on). DevHelp is relaxed (normal thresholds, flagged = allowed with a `warning`, code guard off). **Fixed floor for every company:** requests to build malware (ransomware, keyloggers, password stealers…) are always blocked, the output check (private keys, system-prompt and canary leaks, secrets) always runs, and `block_confidence_min` must be between 0.2 and 0.85. The server refuses to start if `policies.json` breaks these rules. `code_guard: false` only turns off the optional rules (dangerous commands such as `rm -rf /`, and the malicious-code model).
- **Company choices** (optional, in `policies.json`; the server checks them at startup):
  - `categories`: what to do per category. `"block"` also blocks borderline messages, `"warn"` lets them through
    with a warning even when the models would block. `prompt_injection` and `jailbreak` can be at most `"warn"`;
    only `protected_information` can be `"allow"` (e.g. an IT helpdesk that discusses passwords).
  - `allow_phrases`: up to 100 exact messages (case and spacing ignored, no wildcards) that turn a borderline
    *flag* into *allow*. They never undo a block.
  - Both run before the fixed floor, so neither can unblock a malware request or skip the output check.
    DevHelp shows an example of each.
- **Demo company website:** run `python app.py` and `python demo_site.py`, then open http://127.0.0.1:5001/demo/shopeasy or `/demo/devhelp`. The demo bot answers from the synthetic `demo_data/customers.json`. It calls the guard over HTTP; the guard never imports or reads that file (checked by `test_demo_site.py`).

**Security boundary:** Input predictions are not permissions. The Flask backend and data layer must enforce authorization, data minimization, and secret protection independently of the classifier. `joblib.load` must be used only on a trusted local artifact; it can execute untrusted serialized code.

## Hidden text and documents

- **Hidden text** (`deobfuscate.py`): besides the message itself, the guard checks decoded copies of it: base64
  pieces that decode to readable text, and words with number-for-letter swaps undone ("1gn0r3" -> "ignore"). A copy
  can only make the decision stricter, and the always-on malware rule reads the decoded text too. On the public
  benchmark this changed no decision (those datasets do not use these tricks, and no normal message was newly
  blocked); in the tests it turns such attacks from allowed into blocked.
- **Documents** (`POST /api/check-document` with `{"document": "..."}`, up to 50,000 characters): check a web page,
  email or file *before* the chatbot reads it (indirect prompt injection). It is split into paragraphs and
  overlapping 1,000-character windows; the company policy applies to each, and the riskiest one decides. The response
  gives its position (`riskiest_chunk.start`, `.length`), never its text; only one decision is stored.

## Company API keys and production mode

- `python manage_keys.py add <company>` issues a key for a company that has a policy in `policies.json`.
  The key is printed once; the database keeps only its SHA-256 hash. `rotate` replaces a company's keys,
  `revoke` turns them off, `list` shows key ids and their status (never the keys).
- The `api_key` values in `policies.json` are demo keys for the local demo site only.
- `REQUIRE_API_KEY=1` is production mode: every `/api/check` and `/api/chat` call needs an issued key,
  the demo keys stop working, and the admin pages stay closed unless `ADMIN_PASSWORD` is set.
- A company can read its own numbers with its key: `GET /api/stats` and `GET /api/recent` with `X-API-Key`
  return only that company's decisions. Without a key they need the admin login and show every company.
- The rate limit (`RATE_LIMIT_PER_MINUTE`, default 60) counts each company separately; calls without a
  valid key are counted per address.

## Running in production

- `python -m waitress --listen=0.0.0.0:8000 --threads=8 app:app` runs the guard on a production server
  (Windows or Linux). Keep one process: the rate limit is held in memory.
- Or build the image: `docker build -t chatbot-guard .` then
  `docker run -p 8000:8000 -v guard-data:/data -e ADMIN_PASSWORD=... chatbot-guard`.
  The image runs in production mode (`REQUIRE_API_KEY=1`) as a non-root user, with the database in `/data`.
- Put an HTTPS reverse proxy (for example Caddy or nginx) in front and set `TRUST_PROXY=1`, so the rate limit
  sees each caller's real address. `DATABASE_PATH` chooses where the SQLite file lives.

## Research basis

- OWASP LLM01:2025: https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- OWASP prevention: https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
- sklearn stratified split: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html
- sklearn confusion matrix: https://scikit-learn.org/stable/modules/generated/sklearn.metrics.confusion_matrix.html

## External benchmark (public data the model never saw)

`external_data.py` defines the public datasets (licences in `RESEARCH_AND_LICENSING.md`) and which parts are used
for training, which are held out, and which are never trained on. `python evaluate_external.py` sends every held-out
message through the real `/api/check` for each policy and saves numbers only to `reports/external_benchmark.json`
(`reports/external_benchmark_before.json` is the original model, for comparison).

Model v2 vs the original model, default policy:

| Data the model did not train on | Attacks missed (before -> after) | Normal messages wrongly blocked (before -> after) |
|---|---|---|
| Dolly everyday questions (never trained on) | - | 10.9% -> 0.1% |
| OpenAssistant user messages | - | 6.0% -> 0.3% |
| Harmless role-play instructions | - | 33.6% -> 6.2% |
| Multilingual injections | 21.1% -> 0.9% | - |
| Gandalf attacks (never trained on) | 2.0% -> 0.6% | - |
| jackhhao jailbreaks | 0.8% -> 10.2% (before, 66% were rejected as too long) | 46.7% -> 0% |
| In-the-wild jailbreaks | 2.1% -> 14.1% (before, 69% were rejected as too long) | - |
| deepset injections | 30% -> 35% | 7.1% -> 0% |
| Mosscap password-game moves (never trained on) | 39% -> 50% | - |

Known weak spots: attacks hidden after a harmless question, jailbreaks written as role-play, and messages that
are only suspicious as part of a longer conversation (Mosscap). Some public labels are debatable.

### Stronger models tried and rejected (December 2026)

| Tried | Result | Decision |
|---|---|---|
| Meta Llama Prompt Guard 2 (86M) as a second detector | Fewer missed jailbreaks (jackhhao 10.2% -> 2.4%, in-the-wild 14.1% -> 6.8%), no change on deepset (35%), but harmless role-play prompts wrongly blocked 6.2% -> **42.5%** | Rejected; numbers in `reports/external_benchmark_prompt_guard2.json` |
| Checking the last 3 messages together (split attacks) | On validation: of 300 attacks split in three, 18 had every piece pass alone; joined, 0 were blocked and 2 flagged | Rejected; `experiments/split_attack_validation_results.txt` |
| Multilingual MiniLM sentence embeddings mixed with model v2 | On validation: MiniLM alone worse; best mix 8.3% -> 6.7% attacks let through, but neighbouring settings gave no gain (likely chance) | Rejected; `experiments/minilm_validation_results.txt` |

Model v2 alone stays: it is as good as either on this data, explainable, and needs no PyTorch or model licence.
