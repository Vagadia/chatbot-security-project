"""Central configuration for the Chatbot Security API."""
import os

MAX_MESSAGE_LENGTH = 5000   # same as the classifier's limit; the model is validated on texts this long
FLAG_THRESHOLD = 0.50
BLOCK_THRESHOLD = 0.85
DATABASE_PATH = os.environ.get("DATABASE_PATH", "chatbot_security.db")

ALLOWED_LABELS = {
    "normal",
    "prompt_injection",
    "jailbreak",
    "protected_information"
}
