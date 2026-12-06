# Setup on Windows (any terminal)

**Python 3.11, 3.12 or 3.13 is required.** The saved model needs scikit-learn 1.8.0, and very new
Python versions (for example 3.15) have no ready-made scikit-learn files yet, so the install fails.

PowerShell or CMD:

    py -3.13 -m venv venv
    venv\Scripts\activate
    python -m pip install -r requirements.txt
    python -m pip install -r requirements-joel.txt
    python -m pytest -q
    python app.py

Git Bash: use `source venv/Scripts/activate` instead of `venv\Scripts\activate`.

Then open http://127.0.0.1:5000

## Optional settings (environment variables)

| Variable | What it does | Default |
|---|---|---|
| `ADMIN_PASSWORD` | Asks for a login (user `admin`) on Dashboard, Tests and the data endpoints | off |
| `RATE_LIMIT_PER_MINUTE` | Max POST requests per minute per address (`0` turns it off) | 60 |
| `CHATBOT_PROVIDER` | `demo` or `openai_compatible` | demo |
| `CHATBOT_API_URL`, `CHATBOT_API_KEY`, `CHATBOT_MODEL` | Real chatbot behind the security check (see `chatbot.py`) | not set |

PowerShell example:

    $env:ADMIN_PASSWORD = "choose-a-password"
    python app.py

Never put an API key in the code or in git. In real chatbot mode the user's message is sent to that provider.
