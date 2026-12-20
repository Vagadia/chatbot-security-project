# Setup on Windows (any terminal)

**Python 3.12 or 3.13 is recommended.** The saved model was trained with scikit-learn 1.8.0.
On Python 3.15, `requirements-joel.txt` installs scikit-learn 1.9.1 instead. We checked that the tests pass
and the model gives the same decisions on our 80 test messages, but scikit-learn prints an
"InconsistentVersionWarning" because the model was saved with a different version. For anything you hand in, use 3.13.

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
