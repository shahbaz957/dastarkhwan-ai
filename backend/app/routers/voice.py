import os
import re
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from groq import Groq
import edge_tts

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

router = APIRouter(prefix="/voice", tags=["voice"])


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    lang: str = "ur-PK"
    voice: str | None = None


def _prepare_tts_text(text: str, lang: str) -> str:
    cleaned = re.sub(r"[*_`#]", "", text).strip()
    is_urdu = lang.lower().startswith("ur") or bool(re.search(r"[\u0600-\u06FF]", cleaned))
    if is_urdu:
        cleaned = re.sub(
            r"Rs\.?\s*([\d,]+)",
            lambda m: f"{m.group(1).replace(',', '')} روپے",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"((?:code|کوڈ)\s*:?\s*)(\d{3,})",
            lambda m: m.group(1) + " ".join(m.group(2)),
            cleaned,
            flags=re.IGNORECASE,
        )
    else:
        cleaned = re.sub(
            r"Rs\.?\s*([\d,]+)",
            lambda m: f"{m.group(1).replace(',', '')} rupees",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"(code\s*:?\s*)(\d{3,})",
            lambda m: m.group(1) + ", ".join(m.group(2)),
            cleaned,
            flags=re.IGNORECASE,
        )
    return cleaned


async def iter_tts_audio(text: str, lang: str, voice_override: str | None = None):
    """Stream MP3 fragments from edge-tts (for WebSocket playback)."""
    spoken = _prepare_tts_text(text, lang)
    if not spoken:
        return
    voice = _pick_edge_voice(lang, voice_override)
    communicate = edge_tts.Communicate(spoken, voice=voice, rate="+0%")
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            yield chunk["data"]


def _pick_edge_voice(lang: str, override: str | None) -> str:
    if override:
        return override
    if lang.lower().startswith("ur"):
        return os.getenv("URDU_TTS_VOICE", "ur-PK-AsadNeural")
    if lang.lower().startswith("en-in"):
        return "en-IN-NeerjaNeural"
    return "en-US-JennyNeural"


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    lang: str = Form("ur"),
) -> dict:
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="GROQ_API_KEY is not configured (voice STT uses Groq Whisper directly)",
        )

    audio_bytes = await file.read()
    if len(audio_bytes) < 600:
        return {"text": ""}

    whisper_lang = "ur" if lang.lower().startswith("ur") else lang.split("-")[0].lower()
    prompt = (
        "Dastarkhwan Pakistani restaurant customer speaking Urdu or English: "
        "Chicken Karahi Half Full, Chicken Biryani, Beef Biryani, Chicken Tikka, "
        "Seekh Kebab, Daal Fry, Naan, Raita, Fresh Salad, Kheer, Coke, Pepsi, 7up, "
        "Deal 2, kam mirch, spicy, medium, confirm, cancel, ایک, دو, تین, کڑاہی, بریانی."
    )

    try:
        groq_base = os.getenv("GROQ_BASE_URL")
        client = Groq(api_key=api_key, base_url=groq_base) if groq_base else Groq(api_key=api_key)
        transcription = client.audio.transcriptions.create(
            file=(file.filename or "speech.webm", audio_bytes, file.content_type or "audio/webm"),
            model=os.getenv("GROQ_STT_MODEL", "whisper-large-v3"),
            language=whisper_lang,
            prompt=prompt,
            response_format="json",
            temperature=0.0,
        )
        text = (getattr(transcription, "text", "") or "").strip()
        # Filter common Whisper silence/noise hallucinations
        normalized = re.sub(r"[^\w\u0600-\u06FF\s]", "", text).strip().lower()
        hallucinations = {
            "موسیقی", "music", "thank you", "thanks for watching",
            "subtitles by", "amaraorg", "you", "bye",
            "مرحبا بھائیو سال دینا بہت خوبصورت ہے",
        }
        if (
            not normalized
            or normalized in hallucinations
            or text.startswith("[") and text.endswith("]")
            or text.startswith("(") and text.endswith(")")
        ):
            return {"text": ""}
        return {"text": text}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Speech transcription failed: {exc}") from exc


@router.post("/speak")
async def speak_audio(payload: SpeakRequest) -> Response:
    spoken_text = _prepare_tts_text(payload.text, payload.lang)
    if not spoken_text:
        raise HTTPException(status_code=400, detail="Empty text")

    voice = _pick_edge_voice(payload.lang, payload.voice)
    try:
        communicate = edge_tts.Communicate(spoken_text, voice=voice, rate="+0%")
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        audio_data = b"".join(chunks)
        if not audio_data:
            raise RuntimeError("Empty audio stream from edge-tts")
        return Response(content=audio_data, media_type="audio/mpeg")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Speech synthesis failed: {exc}") from exc
