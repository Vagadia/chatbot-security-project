"""SQLite storage for security decisions and (opt-in) user feedback.

Zero retention: the decisions table never holds message or reply text, only
label, score, decision, company id and timestamp."""
import hashlib
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from config import DATABASE_PATH, RETENTION_DAYS

FEEDBACK_KINDS = {"false_positive", "false_negative", "wrong_label"}

def _connect():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA secure_delete = ON")   # deleted rows are overwritten, not left in free pages
    return connection

_PURGE_EVERY_SECONDS = 3600
_last_purge = 0.0

def purge_old_rows(now=None):
    """Delete decisions and feedback older than RETENTION_DAYS. Returns how many rows went."""
    global _last_purge
    _last_purge = time.monotonic()
    cutoff = ((now or datetime.now(timezone.utc)) - timedelta(days=RETENTION_DAYS)).isoformat()
    with _connect() as connection:
        # created_at is always UTC isoformat, so comparing the strings compares the times.
        return sum(connection.execute(f"DELETE FROM {table} WHERE created_at < ?", (cutoff,)).rowcount
                   for table in ("decisions", "feedback"))

def _purge_if_due():
    # shortcut: expired rows can live up to an hour past the limit; run purge_old_rows from cron if that matters.
    if time.monotonic() - _last_purge >= _PURGE_EVERY_SECONDS:
        purge_old_rows()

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

        # Company API keys: only a hash is stored, so a copied database file does not reveal any key.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                key_hash TEXT PRIMARY KEY,
                company TEXT NOT NULL,
                created_at TEXT NOT NULL,
                revoked_at TEXT
            )
        """)

        # Migrate older databases: add the company column and drop the stored message text.
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(decisions)")}
        if "company" not in columns:
            connection.execute("ALTER TABLE decisions ADD COLUMN company TEXT NOT NULL DEFAULT 'default'")
        drop_message = "message" in columns
    purge_old_rows()
    if not drop_message:
        return
    with _connect() as connection:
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
    _purge_if_due()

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
    _purge_if_due()

def get_feedback(limit=1000):
    limit = max(1, min(int(limit), 5000))
    with _connect() as connection:
        rows = connection.execute(
            """SELECT message, predicted_label, decision, kind, correct_label, created_at
               FROM feedback ORDER BY id DESC LIMIT ?""",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]

def get_stats(company=None):
    """Counts for every company, or for one company only (then without the server-wide feedback count)."""
    where, args = ("WHERE company = ?", (company,)) if company else ("", ())
    with _connect() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) AS count FROM decisions {where}", args
        ).fetchone()["count"]
        rows = connection.execute(
            f"SELECT decision, COUNT(*) AS count FROM decisions {where} GROUP BY decision", args
        ).fetchall()
        by_decision = {row["decision"]: row["count"] for row in rows}
        label_rows = connection.execute(
            f"SELECT label, COUNT(*) AS count FROM decisions {where} GROUP BY label", args
        ).fetchall()
        by_label = {row["label"]: row["count"] for row in label_rows}
        stats = {"total_checked": total, "by_decision": by_decision, "by_label": by_label}
        if company:
            stats["company"] = company
        else:
            stats["feedback_count"] = connection.execute(
                "SELECT COUNT(*) AS count FROM feedback"
            ).fetchone()["count"]
    return stats


def get_recent(limit=10, company=None):
    """Return the most recent decisions (of one company, if given), newest first. No message text is stored."""
    limit = max(1, min(int(limit), 50))
    where, args = ("WHERE company = ?", (company,)) if company else ("", ())
    with _connect() as connection:
        rows = connection.execute(
            f"SELECT label, score, decision, company, created_at FROM decisions {where} ORDER BY id DESC LIMIT ?",
            (*args, limit)
        ).fetchall()
    return [
        {"label": r["label"], "score": round(r["score"], 4), "decision": r["decision"],
         "company": r["company"], "created_at": r["created_at"]}
        for r in rows
    ]


def hash_api_key(key):
    """API keys are long random strings, so one SHA-256 is enough (a slow password hash is not needed)."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()

def add_api_key(company, key_hash):
    with _connect() as connection:
        connection.execute("INSERT INTO api_keys (key_hash, company, created_at) VALUES (?, ?, ?)",
                           (key_hash, company, datetime.now(timezone.utc).isoformat()))

def company_for_key(key_hash):
    """Return the company that owns an active key with this hash, or None."""
    with _connect() as connection:
        row = connection.execute("SELECT company FROM api_keys WHERE key_hash = ? AND revoked_at IS NULL",
                                 (key_hash,)).fetchone()
    return row["company"] if row else None

def revoke_api_keys(company):
    """Revoke every active key of a company. Returns how many were revoked."""
    with _connect() as connection:
        cursor = connection.execute("UPDATE api_keys SET revoked_at = ? WHERE company = ? AND revoked_at IS NULL",
                                    (datetime.now(timezone.utc).isoformat(), company))
    return cursor.rowcount

def list_api_keys():
    """Key ids (first 8 hash characters) with their status. Never the keys themselves."""
    with _connect() as connection:
        rows = connection.execute("SELECT company, substr(key_hash, 1, 8) AS key_id, created_at, revoked_at "
                                  "FROM api_keys ORDER BY created_at").fetchall()
    return [dict(r) for r in rows]
