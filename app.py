from flask import Flask, jsonify, request
from config import MAX_MESSAGE_LENGTH
from rules import validate_message
from db import init_db, log_decision, get_stats
from decision import make_decision

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

with app.app_context():
    init_db()

def process_message(payload):
    if not isinstance(payload, dict):
        return None, (jsonify({"error": "Request body must be a JSON object."}), 400)

    message = payload.get("message")
    error = validate_message(message)
    if error:
        return None, (jsonify({"error": error}), 400)

    result = make_decision(message)
    label = result.get("label", "normal")
    score = float(result.get("score", 0.0))
    decision = result.get("decision", "flag")

    log_decision(message=message, label=label, score=score, decision=decision)
    return {
        "message": message[:MAX_MESSAGE_LENGTH],
        "label": label,
        "score": round(score, 4),
        "decision": decision
    }, None

@app.get("/")
def home():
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

@app.get("/api/evaluation")
def evaluation():
    path = os.path.join(os.path.dirname(__file__), "reports", "evaluation.json")
    if not os.path.exists(path):
        return jsonify({
            "available": False,
            "message": "Model evaluation results have not been added yet. Joel should provide the real evaluation metrics."
        }), 200
    with open(path, "r", encoding="utf-8") as file:
        return jsonify({"available": True, "results": json.load(file)}), 200

@app.post("/api/run-tests")
def run_tests():
    # Intended for local project demonstration; do not expose this endpoint publicly.
    import pytest
    exit_code = pytest.main(["-q", os.path.join(os.path.dirname(__file__), "tests")])
    return jsonify({
        "passed": exit_code == 0,
        "pytest_exit_code": int(exit_code),
        "message": "Test run completed."
    }), 200 if exit_code == 0 else 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
