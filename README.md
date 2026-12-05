# Backend patch for Girish's `app.py` and `db.py`

Copy these two files over the ones on the `girish-backend` branch, then copy the
frontend `templates/` and `static/` folders into the project root.

What changed (and why)
1. app.py: added missing `import json` and `import os`. Without them /api/evaluation
   crashed with a NameError.
2. app.py: added page routes /, /chat, /dashboard, /tests. The old JSON status page moved to /api/status.
3. app.py: /api/run-tests now runs girish_prompts.csv through make_decision() and returns
   one row per prompt (message, expected, predicted, score, decision). The old version ran
   pytest on a "tests" folder that does not exist in the repo.
4. db.py: get_stats() now also returns by_label so the Dashboard bar chart works.

One edit needed in test_api.py: in test_home_page_opens change `client.get("/")` to `client.get("/api/status")`.
After that, `pytest -q` gives 10 passed.
