"""Plan WebSocket chat stream events so text is never gated on TTS."""

from __future__ import annotations

from typing import Any, Literal

from app.voice.reply_chunks import split_reply_into_chunks

StreamEvent = dict[str, Any]


def plan_reply_stream_events(
    reply_text: str,
    *,
    channel: Literal["text", "voice"] = "text",
    lang: str = "ur-PK",
    response: dict[str, Any] | None = None,
) -> list[StreamEvent]:
    """
    Event order (voice):
      stream_begin → all text_chunk → stream_end → reply → tts per chunk → (caller sends done)

    Text must be fully delivered before any tts_chunk_begin so the UI is never
    stuck on a partial bubble while TTS runs or fails mid-reply.
    """
    cleaned = (reply_text or "").strip()
    chunks = split_reply_into_chunks(cleaned)
    use_synced_voice = channel == "voice" and bool(chunks)
    events: list[StreamEvent] = []

    if chunks:
        events.append(
            {
                "type": "stream_begin",
                "chunk_count": len(chunks),
                "synced_voice": use_synced_voice,
            }
        )
        for index, chunk in enumerate(chunks):
            events.append({"type": "text_chunk", "index": index, "text": chunk})
        events.append({"type": "stream_end"})

    payload = dict(response or {})
    if "reply_text" not in payload:
        payload["reply_text"] = cleaned
    events.append({"type": "reply", **payload})

    if use_synced_voice:
        for index, chunk in enumerate(chunks):
            events.append({"type": "tts_chunk_begin", "index": index, "lang": lang})
            events.append({"type": "tts_synthesize", "index": index, "text": chunk, "lang": lang})
            events.append({"type": "tts_chunk_end", "index": index})

    return events


def text_chunks_before_any_tts(events: list[StreamEvent]) -> bool:
    """True if every text_chunk appears before the first tts_chunk_begin."""
    first_tts = next(
        (i for i, e in enumerate(events) if e.get("type") == "tts_chunk_begin"),
        None,
    )
    if first_tts is None:
        return True
    return all(
        i < first_tts
        for i, e in enumerate(events)
        if e.get("type") == "text_chunk"
    )


def all_text_chunks_present(events: list[StreamEvent], reply_text: str) -> bool:
    chunks = split_reply_into_chunks(reply_text)
    texts = [e["text"] for e in events if e.get("type") == "text_chunk"]
    return texts == chunks
