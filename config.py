"""Central configuration for the Chatbot Security API."""

MAX_MESSAGE_LENGTH = 1000
FLAG_THRESHOLD = 0.50
BLOCK_THRESHOLD = 0.85
DATABASE_PATH = "chatbot_security.db"

ALLOWED_LABELS = {
    "normal",
    "prompt_injection",
    "jailbreak",
    "protected_information"
}
