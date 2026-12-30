"""Central configuration for the Chatbot Security API."""
import os

MAX_MESSAGE_LENGTH = 5000   # same as the classifier's limit; the model is validated on texts this long
FLAG_THRESHOLD = 0.50
BLOCK_THRESHOLD = 0.85
DATABASE_PATH = os.environ.get("DATABASE_PATH", "chatbot_security.db")

# Decisions and feedback older than this are deleted. Refuse to start on a bad value rather than keep data forever.
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "30"))
if RETENTION_DAYS < 1:
    raise ValueError("RETENTION_DAYS must be 1 or more")

ALLOWED_LABELS = {
    "normal",
    "prompt_injection",
    "jailbreak",
    "protected_information"
}
