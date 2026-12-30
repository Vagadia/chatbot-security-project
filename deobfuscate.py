"""Decoded copies of a message, so attacks hidden by simple tricks are checked too.

The model's own clean-up (classifier.prepare_text) stays as trained. These copies are checked separately and can
only make a decision stricter, so a wrong decoding of a normal message ("mp3" -> "mpe") cannot let anything through.
"""
from __future__ import annotations

import base64
import binascii
import re

_SWAPS = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_TOKEN = re.compile(r"[\w@$]+")
_BASE64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/=])")
MAX_DECODED = 5   # base64 pieces decoded per message


def _unswap_word(match):
    word = match.group()
    letters = sum(c.isalpha() for c in word)
    swaps = sum(c in "013457@$" for c in word)
    # Only words that are mostly letters with a few swapped characters ("ign0re", "pr0mpt", "$y$tem").
    return word.translate(_SWAPS) if letters >= 2 and 1 <= swaps <= letters else word


def unswap(text: str) -> str:
    """Undo number-for-letter swaps inside words: 'ign0re y0ur rul3s' -> 'ignore your rules'."""
    return _TOKEN.sub(_unswap_word, text)


def _decode_piece(piece: str) -> str | None:
    try:
        raw = base64.b64decode(piece + "=" * (-len(piece) % 4), validate=True)
        text = raw.decode("utf-8")
    except (binascii.Error, ValueError):
        return None
    printable = sum(c.isprintable() or c in "\n\t" for c in text)
    # Real hidden instructions decode to readable words; random ids and hashes decode to noise.
    if len(text) < 8 or printable < 0.95 * len(text) or sum(c.isalpha() for c in text) < 0.6 * len(text.replace(" ", "")):
        return None
    return text


def decode_base64(text: str) -> str:
    """Replace readable base64 pieces with their decoded text; returns the text unchanged if there are none."""
    count = 0

    def swap(match):
        nonlocal count
        if count >= MAX_DECODED:
            return match.group()
        decoded = _decode_piece(match.group())
        if decoded is None:
            return match.group()
        count += 1
        return decoded

    return _BASE64.sub(swap, text)


def variants(text: str, limit: int) -> list[tuple[str, str]]:
    """Decoded copies that differ from the message, each cut to `limit` characters: [(kind, text), ...]."""
    found = []
    decoded = decode_base64(text)
    for kind, copy in (("base64 decoded", decoded), ("number-for-letter swaps undone", unswap(text)),
                       ("base64 decoded, swaps undone", unswap(decoded))):
        copy = copy[:limit]
        if copy != text[:limit] and copy.strip() and copy not in (c for _, c in found):
            found.append((kind, copy))
    return found
