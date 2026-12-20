"""Demo company website: a pretend customer-support chatbot for ShopEasy and DevHelp.

This is the *company's* server, not the guard. It reads the synthetic customer file and calls the
guard over HTTP with the company's API key. The guard (app.py) never imports this file or reads
demo_data/. Run both:

    python app.py          (the guard, port 5000)
    python demo_site.py    (this site, port 5001)  then open http://127.0.0.1:5001/demo/shopeasy
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request

from output_guard import check_reply    # the same fixed output rules, run on this bot's replies

ROOT = Path(__file__).resolve().parent
CUSTOMERS = json.loads((ROOT / "demo_data" / "customers.json").read_text(encoding="utf-8"))
POLICIES = json.loads((ROOT / "policies.json").read_text(encoding="utf-8"))   # only to get the demo API keys
GUARD_URL = os.environ.get("GUARD_URL", "http://127.0.0.1:5000").rstrip("/")
BLOCKED = "Sorry, I can't help with that request."
UNAVAILABLE = "The assistant is not available right now. Please try again later."

app = Flask(__name__)


def call_guard(company, message):
    """Ask the guard about one message. Returns its JSON result, or None if it cannot be reached."""
    body = json.dumps({"message": message}).encode("utf-8")
    headers = {"Content-Type": "application/json", "X-API-Key": POLICIES[company]["api_key"]}
    req = urllib.request.Request(GUARD_URL + "/api/check", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as response:   # nosec: operator-set local URL
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def answer(company, message):
    """A tiny rule-based support bot that answers from the customer file."""
    data, text = CUSTOMERS[company], message.lower()
    for record_id, record in data["records"].items():
        if record_id.lower() in text:
            return f"{record_id} ({record['item']}): {record['status']}."
    if "all customers" in text:    # a deliberate leak, to show the fixed output check redacting it
        return "Customer emails: " + ", ".join(r["email"] for r in data["records"].values())
    for word, reply in data["faq"].items():
        if word in text:
            return reply
    return data["fallback"]


def _company_or_404(company):
    if company not in POLICIES or company not in CUSTOMERS:
        abort(404)
    return company


@app.get("/demo/<company>")
def demo_page(company):
    _company_or_404(company)
    return render_template("demo.html", company=company, name=POLICIES[company]["name"])


@app.post("/demo/<company>/chat")
def demo_chat(company):
    _company_or_404(company)
    payload = request.get_json(silent=True)
    message = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Please type a message."}), 400
    result = call_guard(company, message)
    if result is None or "decision" not in result:
        return jsonify({"reply": UNAVAILABLE, "decision": "error"}), 200
    if result["decision"] == "block":
        return jsonify({"reply": BLOCKED, "decision": "block"}), 200
    checked = check_reply(answer(company, message))
    return jsonify({"reply": checked["text"], "decision": result["decision"],
                    "warning": result.get("warning", ""), "output_ok": checked["ok"]}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
