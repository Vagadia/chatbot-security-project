"""Input validation rules for incoming chat messages."""
from config import MAX_MESSAGE_LENGTH

def validate_message(message):
    if message is None:
        return "The 'message' field is required."
    if not isinstance(message, str):
        return "Message must be a string."
    if not message.strip():
        return "Message cannot be empty."
    if len(message) > MAX_MESSAGE_LENGTH:
        return f"Message cannot exceed {MAX_MESSAGE_LENGTH} characters."
    if "\x00" in message:
        return "Message contains an invalid null character."
    return None
