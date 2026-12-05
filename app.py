import csv
import json
import os
from flask import Flask, jsonify, render_template, request
from config import MAX_MESSAGE_LENGTH
from rules import validate_message
from db import init_db, log_decision, get_stats, get_recent
from classifier import load_model, classify_message
from decision import make_decision

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

with app.app_context():
    init_db()

# Load the trained model once, at start-up, from the local trusted file.
try:
    MODEL = load_model()
except Exception:          # missing or unreadable model file
    MODEL = None

def run_security_check(message):
    """Classify one message and turn the result into a decision.
    Returns (label, score 0..1, decision, reason). Raises RuntimeError if the model is not available."""
    if MODEL is None:
        raise RuntimeError("model unavailable")
    prediction = classify_message(message, MODEL)
    result = make_decision(prediction)
    return result["label"], result["risk_score"] / 100.0, result["decision"], result.get("reason", "")

def process_message(payload):
    if not isinstance(payload, dict):
        return None, (jsonify({"error": "Request body must be a JSON object."}), 400)

    message = payload.get("message")
    error = validate_message(message)
    if error:
        return None, (jsonify({"error": error}), 400)

    try:
        label, score, decision, reason = run_security_check(message)
    except RuntimeError:
        # Fail closed: if the model cannot run, do not pretend the message is safe.
        return None, (jsonify({"error": "The security model is not available. Please try again later."}), 503)
    except ValueError as exc:
        return None, (jsonify({"error": str(exc)}), 400)

    log_decision(message=message, label=label, score=score, decision=decision)
    return {
        "message": message[:MAX_MESSAGE_LENGTH],
        "label": label,
        "score": round(score, 4),
        "decision": decision,
        "reason": reason
    }, None

# ---- Page routes (HTML pages from the frontend) ----
@app.get("/")
def home():
    return render_template("home.html")

@app.get("/chat")
def chat_page():
    return render_template("chat.html")

@app.get("/dashboard")
def dashboard_page():
    return render_template("dashboard.html")

@app.get("/tests")
def tests_page():
    return render_template("tests.html")

# The old JSON status page moved here so test_api.py can still check it.
@app.get("/api/status")
def status():
    return jsonify({
        "project": "Chatbot Security API",
        "status": "running",
        "endpoints": ["/api/chat", "/api/check", "/api/stats",
                      "/api/evaluation", "/api/run-tests"]
    })

@app.post("/api/chat")
def chat():
    result, error_response = process_message(request.get_json(silent=True))
    if error_response:
        return error_response
    return jsonify({
        "reply": "Message checked successfully.",
        "security": result
    }), 200

@app.post("/api/check")
def check():
    result, error_response = process_message(request.get_json(silent=True))
    if error_response:
        return error_response
    return jsonify(result), 200

@app.get("/api/stats")
def stats():
    return jsonify(get_stats()), 200

@app.get("/api/recent")
def recent():
    return jsonify({"items": get_recent(10)}), 200

@app.get("/api/evaluation")
def evaluation():
    folder = os.path.join(os.path.dirname(__file__), "reports")
    for name in ("evaluation.json", "metrics.json"):      # metrics.json is written by evaluate_model.py
        path = os.path.join(folder, name)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as file:
                return jsonify({"available": True, "results": json.load(file)}), 200
    return jsonify({
        "available": False,
        "message": "Model evaluation results have not been added yet. Run evaluate_model.py first."
    }), 200

@app.post("/api/run-tests")
def run_tests():
    """Run Joel's held-out test messages (reports/test_split.csv, 20% never used for training)
    through the real classifier and return one result per message. Local demo only."""
    path = os.path.join(os.path.dirname(__file__), "reports", "test_split.csv")
    if not os.path.exists(path):
        return jsonify({"error": "reports/test_split.csv not found. Run train_model.py first."}), 404
    results = []
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            try:
                label, score, decision, reason = run_security_check(row["text"])
            except RuntimeError:
                return jsonify({"error": "The security model is not available."}), 503
            results.append({
                "message": row["text"][:200],
                "expected": row["label"],
                "predicted": label,
                "score": round(score, 4),
                "decision": decision,
            })
    return jsonify({"results": results}), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
