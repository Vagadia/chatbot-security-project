"""SQLite storage for security decisions."""
import sqlite3
from datetime import datetime, timezone
from config import DATABASE_PATH

def _connect():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                label TEXT NOT NULL,
                score REAL NOT NULL,
                decision TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

def log_decision(message, label, score, decision):
    # Store only a shortened message to reduce retained user content.
    truncated = message[:200]
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO decisions
               (message, label, score, decision, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (truncated, label, score, decision, created_at)
        )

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
    return {"total_checked": total, "by_decision": by_decision, "by_label": by_label}
