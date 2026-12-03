# Chatbot Security Project — Girish's Backend

## What this part does
A Flask API validates incoming messages, passes valid messages to a decision adapter,
logs the result in SQLite, and exposes statistics and evaluation endpoints.

## Setup
```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

## Run
```bash
python app.py
```
Open `http://127.0.0.1:5000/`.

## Test
```bash
pytest -q
```

## API examples
Check a message:
```bash
curl -X POST http://127.0.0.1:5000/api/check ^
  -H "Content-Type: application/json" ^
  -d "{\\"message\\":\\"Hello, how are you?\\"}"
```

Chat endpoint:
```json
POST /api/chat
{"message": "Hello"}
```

Other endpoints:
- `GET /api/stats`
- `GET /api/evaluation`
- `POST /api/run-tests` (local demonstration only; do not expose publicly)

## Integration note for Joel
`decision.py` is a temporary, transparent baseline so the backend can be tested now.
Replace `make_decision(message)` with an adapter that calls Joel's trained
`classifier.py` and `decision.py`. The final label names should match:
`normal`, `prompt_injection`, `jailbreak`, `protected_information`.
The real model's score and allow/flag/block decision must be returned by that adapter.

## Privacy and safety
- Use synthetic or properly licensed data only.
- Do not commit passwords, API keys, secrets, or personal data.
- SQLite stores at most the first 200 characters of each message.
- Keep this demo bound to localhost unless the team adds authentication,
  access controls, and deployment hardening.
