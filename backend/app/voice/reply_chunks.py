"""Split assistant replies into speakable chunks for synced text + TTS streaming."""

from __future__ import annotations

import re

# Prefer fewer edge-tts round-trips. Tiny comma-slices caused 14s timeouts mid-menu
# (heard only «چکن بریانی» then English browser fallback).
DEFAULT_MAX_CHUNK_LEN = 160


def _split_oversized(piece: str, max_len: int) -> list[str]:
    if len(piece) <= max_len:
        return [piece] if piece.strip() else []
    words = piece.split()
    out: list[str] = []
    buf = ""
    for w in words:
        if len(buf) + len(w) + 1 > max_len and buf:
            out.append(buf.strip())
            buf = w
        else:
            buf = f"{buf} {w}".strip()
    if buf.strip():
        out.append(buf.strip())
    return out


def split_reply_into_chunks(text: str, *, max_len: int = DEFAULT_MAX_CHUNK_LEN) -> list[str]:
    """Pack sentences/clauses into chunks up to max_len (do not emit one chunk per comma)."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    sentences = re.findall(
        r"[^.!?\u06D4\n]+[.!?\u06D4]?",
        cleaned,
        flags=re.UNICODE,
    )
    sentences = [s.strip() for s in sentences if s.strip()]
    if not sentences:
        sentences = [cleaned]

    pieces: list[str] = []
    for sentence in sentences:
        clauses = re.split(r"(?<=[،,;:\n])\s*", sentence)
        clauses = [c.strip() for c in clauses if c.strip()]
        pieces.extend(clauses if clauses else [sentence])

    chunks: list[str] = []
    buf = ""
    for piece in pieces:
        if len(piece) > max_len:
            if buf:
                chunks.append(buf.strip())
                buf = ""
            chunks.extend(_split_oversized(piece, max_len))
            continue
        candidate = f"{buf} {piece}".strip() if buf else piece
        if len(candidate) <= max_len:
            buf = candidate
        else:
            if buf:
                chunks.append(buf.strip())
            buf = piece
    if buf.strip():
        chunks.append(buf.strip())

    return chunks if chunks else [cleaned]
