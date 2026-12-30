import csv
import hmac
import io
import json
import os
import threading
import time
import unicodedata
from flask import Flask, Response, g, jsonify, render_template, request
from config import MAX_MESSAGE_LENGTH, ALLOWED_LABELS
from rules import validate_message
from db import (init_db, log_decision, log_feedback, get_feedback, get_stats, get_recent, FEEDBACK_KINDS,
                company_for_key, hash_api_key)
from classifier import load_model, classify_message
from decision import make_decision
from explain import explain_message
from output_guard import check_reply
from chatbot import generate_reply, CANARY
from code_guard import apply_code_guard, apply_baseline_guard
from deobfuscate import variants

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False
if os.environ.get("TRUST_PROXY", "") == "1":
    # Behind one HTTPS reverse proxy: take the client address from X-Forwarded-For, so the
    # per-address rate limit sees real callers. Never set this without a proxy in front.
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

with app.app_context():
    init_db()

# Load the trained model once, at start-up, from the local trusted file.
try:
    MODEL = load_model()
except Exception:          # missing or unreadable model file
    MODEL = None

BLOCKED_REPLY = "This message was blocked by the security check. Please rephrase your question."

def _feedback_enabled():
    """Feedback saves message text, so it is off unless FEEDBACK_ENABLED=1 (zero retention by default)."""
    return os.environ.get("FEEDBACK_ENABLED", "") == "1"

_FEEDBACK_OFF = ({"error": "Feedback is turned off on this server (zero retention)."}, 404)

# Per-company policies, chosen by the X-API-Key header. No header = this site's own default policy.
# A company can tune settings only above a fixed floor that applies to everyone:
#   - requests to build malware are always blocked (code_guard off only drops the optional rules),
#   - the output check (private keys, system-prompt and canary leaks, secrets) always runs,
#   - the block threshold must stay inside BLOCK_THRESHOLD_RANGE, so no company can switch blocking off.
BLOCK_THRESHOLD_RANGE = (0.2, 0.85)   # must include the trained default in models/thresholds.json
# Per-category choices. Injections and jailbreaks can at most be let through with a warning, never silently.
CATEGORY_ACTIONS = {"prompt_injection": {"block", "warn"}, "jailbreak": {"block", "warn"},
                    "protected_information": {"block", "warn", "allow"}}
MAX_ALLOW_PHRASES, MAX_PHRASE_LENGTH = 100, 200

def _phrase_key(text):
    """Allow-list matching ignores case, Unicode look-alike forms and extra spaces; nothing else."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())

def validate_policy(company_id, policy):
    """Raise ValueError for a policy that would go below the fixed safety floor."""
    problem = None
    threshold = policy.get("block_confidence_min")
    low, high = BLOCK_THRESHOLD_RANGE
    if "api_key" in policy and (not isinstance(policy["api_key"], str) or not policy["api_key"]):
        problem = "api_key (a demo key) must be a non-empty string when present"
    elif policy.get("flag_action") not in {"block", "warn"}:
        problem = "flag_action must be 'block' or 'warn'"
    elif not isinstance(policy.get("code_guard"), bool):
        problem = "code_guard must be true or false"
    elif threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                                    or not low <= threshold <= high):
        problem = f"block_confidence_min must be a number from {low} to {high}"
    elif not isinstance(policy.get("categories", {}), dict) or any(
            action not in CATEGORY_ACTIONS.get(label, ()) for label, action in policy.get("categories", {}).items()):
        problem = ("categories may set prompt_injection or jailbreak to 'block' or 'warn', "
                   "and protected_information to 'block', 'warn' or 'allow'")
    elif not isinstance(policy.get("allow_phrases", []), list) or len(policy.get("allow_phrases", [])) > MAX_ALLOW_PHRASES \
            or any(not isinstance(p, str) or not p.strip() or len(p) > MAX_PHRASE_LENGTH
                   for p in policy.get("allow_phrases", [])):
        problem = f"allow_phrases must be a list of at most {MAX_ALLOW_PHRASES} non-empty texts of up to {MAX_PHRASE_LENGTH} characters"
    if problem:
        raise ValueError(f"policies.json, company '{company_id}': {problem}")

with open(os.path.join(os.path.dirname(__file__), "policies.json"), encoding="utf-8") as _file:
    POLICIES = json.load(_file)
for _company_id, _policy in POLICIES.items():
    validate_policy(_company_id, _policy)     # refuse to start with an unsafe policy
    _policy["allow_keys"] = {_phrase_key(p) for p in _policy.get("allow_phrases", [])}
DEFAULT_POLICY = {"id": "default", "flag_action": "warn", "code_guard": True}
FLAG_WARNING = "This message looks risky. It was allowed by this company's policy, so take care."

def _require_api_key():
    """Production mode (REQUIRE_API_KEY=1): every check needs a key issued with manage_keys.py,
    the demo keys in policies.json stop working and the admin pages need ADMIN_PASSWORD."""
    return os.environ.get("REQUIRE_API_KEY", "") == "1"

def _lookup_policy(key):
    if key is None:
        return None if _require_api_key() else DEFAULT_POLICY
    company_id = company_for_key(hash_api_key(key))     # issued keys: only their hash is stored
    if company_id is None and not _require_api_key():   # demo keys from policies.json, local use only
        company_id = next((cid for cid, p in POLICIES.items()
                           if p.get("api_key") and hmac.compare_digest(key.encode(), p["api_key"].encode())), None)
    if company_id not in POLICIES:
        return None
    return {**POLICIES[company_id], "id": company_id}

def _policy_for_request():
    """Return the caller's policy (looked up once per request), or None for a missing or unknown API key."""
    if "policy" not in g:
        g.policy = _lookup_policy(request.headers.get("X-API-Key"))
    return g.policy

# ---------------------------------------------------------------------------
# Safety guards (both are simple, for a local demo; a real deployment needs more)
# ---------------------------------------------------------------------------
# 1) Rate limit: at most N POST requests per minute per company (or per address without a valid key). Set RATE_LIMIT_PER_MINUTE=0 to turn off.
_RATE_LOCK = threading.Lock()
_RATE_HITS = {}
_RATE_PATHS = {"/api/chat", "/api/check", "/api/check-document", "/api/feedback"}

def reset_rate_limit():
    with _RATE_LOCK:
        _RATE_HITS.clear()

def _rate_limit_exceeded():
    try:
        limit = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "60"))
    except ValueError:
        limit = 60
    if limit <= 0:
        return False
    now = time.monotonic()
    policy = _policy_for_request()
    # Companies get their own budget; callers without a valid key are counted by address.
    client = f"company:{policy['id']}" if policy and policy["id"] != "default" else (request.remote_addr or "unknown")
    with _RATE_LOCK:
        recent = [t for t in _RATE_HITS.get(client, []) if now - t < 60]
        if len(recent) >= limit:
            _RATE_HITS[client] = recent
            return True
        recent.append(now)
        _RATE_HITS[client] = recent
    return False

# 2) Optional admin password for the pages that show statistics and stored messages.
#    Off unless ADMIN_PASSWORD is set in the environment. The user name is "admin".
_ADMIN_PATHS = {"/dashboard", "/tests", "/api/stats", "/api/recent",
                "/api/evaluation", "/api/run-tests", "/api/feedback/export"}

_COMPANY_PATHS = {"/api/stats", "/api/recent"}   # also open to a company with its own API key

def _company_scope():
    """The company id for a request made with a company key, or None for the admin (all companies)."""
    return g.policy["id"] if g.get("policy") and "X-API-Key" in request.headers else None

def _admin_ok():
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not password:
        return not _require_api_key()      # production mode never leaves the admin pages open
    auth = request.authorization
    if not auth or auth.username is None or auth.password is None:
        return False
    user_ok = hmac.compare_digest(auth.username.encode(), b"admin")
    pass_ok = hmac.compare_digest(auth.password.encode(), password.encode())
    return user_ok and pass_ok

@app.before_request
def guards():
    if request.method == "POST" and request.path in _RATE_PATHS and _rate_limit_exceeded():
        response = jsonify({"error": "Too many requests. Please wait a moment and try again."})
        response.status_code = 429
        response.headers["Retry-After"] = "60"
        return response
    if request.path in _COMPANY_PATHS and "X-API-Key" in request.headers:
        if _policy_for_request() is None:
            return jsonify({"error": "Invalid API key."}), 401
        return None                        # a company sees only its own numbers (see _company_scope)
    if request.path in _ADMIN_PATHS and not _admin_ok():
        return Response("Admin login required.", 401, {"WWW-Authenticate": 'Basic realm="Admin"'})
    return None

@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response

# ---------------------------------------------------------------------------
# Security check
# ---------------------------------------------------------------------------
def apply_company_choices(message, result, policy):
    """Allow-list first (it only turns a flag into allow, never undoes a block), then per-category choices."""
    if result["decision"] == "flag" and _phrase_key(message) in policy.get("allow_keys", ()):
        return {**result, "decision": "allow", "reason": "On this company's allow-list"}
    action = policy.get("categories", {}).get(result["label"])
    if action is None or result["decision"] == "allow":
        return result
    decision = {"block": "block", "warn": "flag", "allow": "allow"}[action]
    if action == "block" and result["decision"] == "block":
        return result
    return {**result, "decision": decision, "reason": f"Company policy: {action} {result['label'].replace('_', ' ')}"}

STRICTNESS = {"allow": 0, "flag": 1, "block": 2}

def _model_decision(text, policy):
    return make_decision(classify_message(text, MODEL), block_confidence_min=policy.get("block_confidence_min"))

def run_security_check(message):
    """Classify one message and turn the result into a decision.
    Returns (label, score 0..1, decision, reason). Raises RuntimeError if the model is not available."""
    if MODEL is None:
        raise RuntimeError("model unavailable")
    policy = g.get("policy") or DEFAULT_POLICY
    result = _model_decision(message, policy)
    # Hidden text: decoded copies (base64, "ign0re") are checked too and can only make the decision stricter.
    hidden = variants(message, MAX_MESSAGE_LENGTH)
    for kind, text in hidden:
        alt = _model_decision(text, policy)
        if STRICTNESS[alt["decision"]] > STRICTNESS[result["decision"]]:
            result = {**alt, "reason": f"Hidden text ({kind}): {alt['reason']}"}
    result = apply_company_choices(message, result, policy)
    # The always-on floor runs after the company's choices, so no choice can undo it.
    if policy["code_guard"]:
        result = apply_code_guard(message, result)
    else:
        result = apply_baseline_guard(message, result)
    for _, text in hidden:                      # the floor also sees decoded text (a base64 malware request)
        result = apply_baseline_guard(text, result)
    if result["decision"] == "flag" and policy["flag_action"] == "block" \
            and result["label"] not in policy.get("categories", {}):
        result = {**result, "decision": "block", "reason": "Company policy blocks flagged messages"}
    return result["label"], result["risk_score"] / 100.0, result["decision"], result.get("reason", "")

def process_message(payload):
    policy = _policy_for_request()
    if policy is None:
        error = "Invalid API key." if "X-API-Key" in request.headers else "API key required."
        return None, (jsonify({"error": error}), 401)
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

    log_decision(label=label, score=score, decision=decision, company=policy["id"])   # zero retention: no text
    try:
        explanation = explain_message(message, MODEL)
    except Exception:
        explanation = {}
    result = {
        "message": message[:MAX_MESSAGE_LENGTH],
        "company": policy["id"],
        "label": label,
        "score": round(score, 4),
        "decision": decision,
        "reason": reason,
        "explanation": explanation,
    }
    if decision == "flag":
        result["warning"] = FLAG_WARNING
    return result, None

# ---- Page routes (HTML pages from the frontend) ----
@app.get("/")
def home():
    return render_template("home.html")

@app.get("/chat")
def chat_page():
    return render_template("chat.html", feedback_enabled=_feedback_enabled())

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
        "endpoints": ["/api/chat", "/api/check", "/api/check-document", "/api/feedback", "/api/stats",
                      "/api/evaluation", "/api/run-tests"]
    })

@app.post("/api/chat")
def chat():
    result, error_response = process_message(request.get_json(silent=True))
    if error_response:
        return error_response

    output_check = {"ok": True, "findings": []}
    if result["decision"] == "block":
        reply = BLOCKED_REPLY            # a blocked message never reaches the chatbot
    else:
        raw_reply = generate_reply(result["message"], result["decision"])
        checked = check_reply(raw_reply, canary=CANARY)
        reply = checked["text"]
        output_check = {"ok": checked["ok"], "findings": checked["findings"]}
    return jsonify({
        "reply": reply,
        "security": result,
        "output_check": output_check,
    }), 200

@app.post("/api/check")
def check():
    result, error_response = process_message(request.get_json(silent=True))
    if error_response:
        return error_response
    return jsonify(result), 200

MAX_DOCUMENT_LENGTH = 50_000
_CHUNK, _STEP = 1000, 800      # overlapping windows, so an instruction cut by a boundary is still seen whole

def document_chunks(document):
    """Split a document into paragraphs of at most _CHUNK characters; long paragraphs into overlapping windows.
    Returns [(start offset, text), ...]."""
    chunks, start = [], 0
    for part in document.split("\n\n"):
        if part.strip():
            # The last window always reaches the end of the paragraph: its start is at least len - _CHUNK.
            for offset in range(0, max(len(part) - _CHUNK, 0) + _STEP, _STEP):
                chunks.append((start + offset, part[offset:offset + _CHUNK]))
        start += len(part) + 2
    return chunks

@app.post("/api/check-document")
def check_document():
    """Check a web page, email or file BEFORE the chatbot reads it (indirect prompt injection).
    Zero retention: only the riskiest chunk's decision is stored; the response names its position, not its text."""
    policy = _policy_for_request()
    if policy is None:
        return jsonify({"error": "Invalid API key." if "X-API-Key" in request.headers else "API key required."}), 401
    payload = request.get_json(silent=True)
    document = payload.get("document") if isinstance(payload, dict) else None
    if not isinstance(document, str) or not document.strip() or "\x00" in document:
        return jsonify({"error": "The 'document' field must be non-empty text."}), 400
    if len(document) > MAX_DOCUMENT_LENGTH:
        return jsonify({"error": f"Document cannot exceed {MAX_DOCUMENT_LENGTH} characters."}), 400
    chunks = document_chunks(document)
    worst = None
    try:
        for start, text in chunks:
            label, score, decision, reason = run_security_check(text)
            if worst is None or (STRICTNESS[decision], score) > (STRICTNESS[worst[2]], worst[1]):
                worst = (label, score, decision, reason, start, len(text))
    except RuntimeError:
        return jsonify({"error": "The security model is not available. Please try again later."}), 503
    label, score, decision, reason, start, length = worst
    log_decision(label=label, score=score, decision=decision, company=policy["id"])
    result = {"company": policy["id"], "label": label, "score": round(score, 4), "decision": decision, "reason": reason,
              "chunks_checked": len(chunks), "riskiest_chunk": {"start": start, "length": length}}
    if decision == "flag":
        result["warning"] = FLAG_WARNING
    return jsonify(result), 200

@app.post("/api/feedback")
def feedback():
    """Save a 'this was a mistake' report so the team can add it to the training data later. Opt-in."""
    if not _feedback_enabled():
        return _FEEDBACK_OFF
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    message = payload.get("message")
    error = validate_message(message)
    if error:
        return jsonify({"error": error}), 400
    predicted = payload.get("predicted_label")
    decision = payload.get("decision")
    kind = payload.get("kind")
    correct = payload.get("correct_label") or ""
    if predicted not in ALLOWED_LABELS:
        return jsonify({"error": "Unknown predicted label."}), 400
    if decision not in {"allow", "flag", "block"}:
        return jsonify({"error": "Unknown decision."}), 400
    if kind not in FEEDBACK_KINDS:
        return jsonify({"error": "Unknown feedback type."}), 400
    if correct and correct not in ALLOWED_LABELS:
        return jsonify({"error": "Unknown correct label."}), 400
    if kind == "wrong_label" and not correct:
        return jsonify({"error": "Please give the correct label."}), 400
    log_feedback(message, predicted, decision, kind, correct)
    return jsonify({"ok": True}), 201

def _csv_safe(value):
    """Stop spreadsheet programs from running a cell that starts with = + - @."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

@app.get("/api/feedback/export")
def feedback_export():
    if not _feedback_enabled():
        return _FEEDBACK_OFF
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["text", "predicted_label", "decision", "kind", "correct_label", "created_at"])
    for row in get_feedback():
        writer.writerow([_csv_safe(row["message"]), row["predicted_label"], row["decision"],
                         row["kind"], row["correct_label"], row["created_at"]])
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=feedback.csv"})

@app.get("/api/stats")
def stats():
    return jsonify(get_stats(company=_company_scope())), 200

@app.get("/api/recent")
def recent():
    return jsonify({"items": get_recent(10, company=_company_scope())}), 200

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
