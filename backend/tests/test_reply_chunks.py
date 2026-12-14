from app.voice.reply_chunks import split_reply_into_chunks


def test_split_urdu_sentences_when_over_max():
    # Two short sentences pack into one speakable chunk (fewer edge-tts calls).
    text = "پہلا جملہ۔ دوسرا جملہ!"
    chunks = split_reply_into_chunks(text)
    assert len(chunks) == 1
    assert "پہلا" in chunks[0] and "دوسرا" in chunks[0]


def test_empty():
    assert split_reply_into_chunks("") == []
    assert split_reply_into_chunks("   ") == []


def test_pack_long_comma_list_not_micro_chunks():
    text = (
        "چکن بریانی، بیف بریانی، دال فرائی، نان، سلاد، رائیتہ، "
        "پیپسی 345ml، کوک 345ml، سیون اپ، چکن کڑاہی، بیف کڑاہی، "
        "چکن تکہ، سیخ کباب، کheer، چائے"
    )
    chunks = split_reply_into_chunks(text)
    assert 1 <= len(chunks) <= 4
    assert all(len(c) <= 160 for c in chunks)
    # Must not emit one chunk per menu item (that timed out mid-stream).
    assert len(chunks) < text.count("،")
