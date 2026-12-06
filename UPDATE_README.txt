EXTRA LAYERS UPDATE (Ghanshyam)

Copy these into the project folder and choose "Replace the files in the destination":
  app.py, db.py, explain.py, output_guard.py, chatbot.py, test_extras.py, SETUP_WINDOWS.md
  static/js/chat.js, static/js/common.js, static/css/style.css
  .github/workflows/tests.yml         (keep the folder names exactly)
  suggestions_for_joel/               (new folder, for Joel)

Then:
  python -m pytest -q        (expect 47 passed)
  python app.py

Also remove the stray compiled file from git:
  git rm test_api.cpython-313-pytest-9.0.2.pyc

What is new
  1. "Key words" in the chat Details panel (which words raised or lowered the risk).
  2. "Mistake?" dropdown in Details: saved in the database; export at /api/feedback/export.
  3. Output check on every chatbot reply (fake keys, passwords, hidden-prompt leaks, email lists).
  4. chatbot.py: safe demo mode by default; optional real chatbot via environment variables.
  5. Rate limit (60 POST/min per address), optional ADMIN_PASSWORD, security headers.
  6. GitHub Actions workflow that runs the tests on every push.
Not changed: decision.py, classifier.py, the model and the datasets (Joel's part).
