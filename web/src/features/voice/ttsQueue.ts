import { API_BASE_URL, USE_MOCKS } from "@/lib/api";
import { cancelSpeech, prepareForSpeech, speakText } from "./tts";
import { cancelStreamingTts } from "./ttsStream";

function splitUtterances(text: string): string[] {
  const parts =
    text.match(/[^.!?\u06D4\n]+[.!?\u06D4]*/gu)?.map((s) => s.trim()).filter(Boolean) ?? [];
  return parts.length > 0 ? parts : [text.trim()].filter(Boolean);
}

async function fetchSpeakBlob(
  text: string,
  lang: string,
  apiBase: string | undefined
): Promise<Blob | null> {
  if (!apiBase || typeof window === "undefined") return null;
  const res = await fetch(`${apiBase}/voice/speak`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, lang }),
  });
  if (!res.ok) return null;
  return res.blob();
}

async function playBlob(blob: Blob): Promise<void> {
  const url = URL.createObjectURL(blob);
  try {
    const audio = new Audio(url);
    await new Promise<void>((resolve) => {
      audio.onended = () => resolve();
      audio.onerror = () => resolve();
      audio.play().catch(() => resolve());
    });
  } finally {
    URL.revokeObjectURL(url);
  }
}

let queueToken = 0;

/** Speak long replies sentence-by-sentence so audio starts after the first clause, not the full MP3. */
export async function speakTextQueued(
  text: string,
  lang: string,
  opts?: { apiBase?: string; onStartPlay?: () => void }
): Promise<void> {
  const apiBase = opts?.apiBase ?? (USE_MOCKS ? undefined : API_BASE_URL);
  const token = ++queueToken;
  cancelSpeech();

  const parts = splitUtterances(prepareForSpeech(text, lang));
  if (parts.length === 0) return;

  let started = false;
  const markStart = () => {
    if (!started) {
      started = true;
      opts?.onStartPlay?.();
    }
  };

  if (!apiBase) {
    // Browser path only when mocks / no API — Urdu may sound wrong without neural TTS.
    for (const part of parts) {
      if (token !== queueToken) return;
      markStart();
      await speakText(part, lang, opts);
    }
    return;
  }

  let nextPrefetch: Promise<Blob | null> | null = fetchSpeakBlob(parts[0], lang, apiBase);
  for (let i = 0; i < parts.length; i++) {
    if (token !== queueToken) return;
    const blobPromise = nextPrefetch ?? fetchSpeakBlob(parts[i], lang, apiBase);
    nextPrefetch =
      i + 1 < parts.length ? fetchSpeakBlob(parts[i + 1], lang, apiBase) : null;
    let blob = await blobPromise;
    if (!blob) {
      // One retry — concurrent WS TTS often causes a transient 502.
      await new Promise((r) => setTimeout(r, 400));
      blob = await fetchSpeakBlob(parts[i], lang, apiBase);
    }
    if (token !== queueToken) return;
    if (blob) {
      markStart();
      await playBlob(blob);
    }
    // Skip browser English fallback for Urdu when neural TTS fails.
  }
}

export function cancelQueuedSpeech(): void {
  queueToken++;
  cancelStreamingTts();
  cancelSpeech();
}