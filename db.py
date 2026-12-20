"""SQLite storage for security decisions and (opt-in) user feedback.

Zero retention: the decisions table never holds message or reply text, only
label, score, decision, company id and timestamp."""
import sqlite3
from datetime import datetime, timezone
from config import DATABASE_PATH

FEEDBACK_KINDS = {"false_positive", "false_negative", "wrong_label"}

def _connect():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                label TEXT NOT NULL,
                score REAL NOT NULL,
                decision TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT 'default',
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                predicted_label TEXT NOT NULL,
                decision TEXT NOT NULL,
                kind TEXT NOT NULL,
                correct_label TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # Migrate older databases: add the company column and drop the stored message text.
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(decisions)")}
        if "company" not in columns:
            connection.execute("ALTER TABLE decisions ADD COLUMN company TEXT NOT NULL DEFAULT 'default'")
        if "message" not in columns:
            return
        connection.execute("ALTER TABLE decisions DROP COLUMN message")
    vacuum = sqlite3.connect(DATABASE_PATH)   # VACUUM rewrites the file so the dropped text is really gone
    vacuum.execute("VACUUM")
    vacuum.close()

def log_decision(label, score, decision, company="default"):
    """Store the outcome of one check. Never pass message or reply text here."""
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO decisions (label, score, decision, company, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (label, score, decision, company, created_at)
        )

def log_feedback(message, predicted_label, decision, kind, correct_label=""):
    """Save one 'this was a mistake' report. Values must already be validated by the caller."""
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO feedback
               (message, predicted_label, decision, kind, correct_label, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (message[:200], predicted_label, decision, kind, correct_label or "", created_at)
        )

def get_feedback(limit=1000):
    limit = max(1, min(int(limit), 5000))
    with _connect() as connection:
        rows = connection.execute(
            """SELECT message, predicted_label, decision, kind, correct_label, created_at
               FROM feedback ORDER BY id DESC LIMIT ?""",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]

def get_stats():
    with _connect() as connection:
        total = connection.execute(
            "SELECT COUNT(*) AS count FROM decisions"
        ).fetchone()["count"]
        rows = connection.execute(
            "SELECT decision, COUNT(*) AS count FROM decisions GROUP BY decision"
        ).fetchall()
        by_decision = {row["decision"]: row["count"] for row in rows}
        label_rows = connection.execute(
            "SELECT label, COUNT(*) AS count FROM decisions GROUP BY label"
        ).fetchall()
        by_label = {row["label"]: row["count"] for row in label_rows}
        feedback_count = connection.execute(
            "SELECT COUNT(*) AS count FROM feedback"
        ).fetchone()["count"]
    return {"total_checked": total, "by_decision": by_decision, "by_label": by_label,
            "feedback_count": feedback_count}


def get_recent(limit=10):
    """Return the most recent decisions, newest first. No message text is stored."""
    limit = max(1, min(int(limit), 50))
    with _connect() as connection:
        rows = connection.execute(
            "SELECT label, score, decision, company, created_at FROM decisions ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [
        {"label": r["label"], "score": round(r["score"], 4), "decision": r["decision"],
         "company": r["company"], "created_at": r["created_at"]}
        for r in rows
    ]
