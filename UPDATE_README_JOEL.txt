JOEL'S UPDATED MODEL, INTEGRATED (checked by Ghanshyam)

Copy everything in this folder over your project folder ("Replace the files in the destination").
New or changed: app.py, classifier.py, decision.py, code_guard.py, code_ml.py, explain.py (fixed for the
new word+character model), train_*.py, evaluate_*.py, demo_*.py, test_*.py, requirements-joel.txt,
SETUP_WINDOWS.md, and the folders dataset/, models/, reports/.

Then:  python -m pytest -q     (expect 79 passed)
       python app.py

What was verified by re-running (not just reading Joel's reports): see the chat summary.
