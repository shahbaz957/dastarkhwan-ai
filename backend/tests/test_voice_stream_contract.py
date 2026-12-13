"""WebSocket voice stream contract: text must not be gated on TTS."""

from app.voice.reply_chunks import split_reply_into_chunks
from app.voice.stream_plan import (
    all_text_chunks_present,
    plan_reply_stream_events,
    text_chunks_before_any_tts,
)


MENU = (
    "ہمارے مینو میں شامل ہیں: چکن بریانی، بیف بریانی، دال فرائی، نان، سلاد، رائیتہ، "
    "پیپسی 345ml، کوک 345ml، سیون اپ 345ml، چکن کڑاہی، بیف کڑاہی، چکن تکہ، "
    "چکن تکہ بوٹی، سیخ کباب، شامی کباب، پلاؤ، کھیر، چائے، کافی۔"
)


def test_menu_reply_splits_for_tts():
    chunks = split_reply_into_chunks(MENU)
    # Pack commas — too many micro-chunks caused edge-tts timeouts mid-menu.
    assert 1 <= len(chunks) <= 6
    assert all(len(c) <= 160 for c in chunks)
    joined = " ".join(chunks)
    assert "چکن بریانی" in joined and "بیف بریانی" in joined


def test_voice_plan_emits_all_text_before_any_tts():
    """Regression: interleaving TTS before next text_chunk left the UI on 1–2 phrases
    while fallback later spoke the full menu after 25–30s."""
    events = plan_reply_stream_events(
        MENU,
        channel="voice",
        lang="ur-PK",
        response={"reply_text": MENU, "session_id": "s1", "evaluation": {}},
    )
    assert text_chunks_before_any_tts(events)
    assert all_text_chunks_present(events, MENU)

    types = [e["type"] for e in events]
    assert types[0] == "stream_begin"
    assert "stream_end" in types
    assert types.index("stream_end") < types.index("reply")
    assert types.index("reply") < types.index("tts_chunk_begin")
    assert types.count("text_chunk") == types.count("tts_chunk_begin")


def test_interleaved_legacy_order_fails_invariant():
    """Document the bug pattern: TTS between text chunks (and abort drops the rest)."""
    fake_chunks = ["alpha", "bravo", "charlie"]
    interleaved: list[dict] = []
    for i, c in enumerate(fake_chunks):
        interleaved.append({"type": "text_chunk", "index": i, "text": c})
        interleaved.append({"type": "tts_chunk_begin", "index": i})
    assert text_chunks_before_any_tts(interleaved) is False

    aborted = interleaved[:2]  # first text + first tts, then break
    assert [e["text"] for e in aborted if e["type"] == "text_chunk"] != fake_chunks


def test_text_channel_has_no_tts_events():
    events = plan_reply_stream_events(MENU, channel="text")
    assert not any(e["type"].startswith("tts_") for e in events)
    assert all_text_chunks_present(events, MENU)
