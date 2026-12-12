export const DEEPGRAM_KEY = process.env.NEXT_PUBLIC_DEEPGRAM_API_KEY ?? "";

export type DgSession = { stop: () => void };

type Opts = {
  apiKey: string;
  lang: string;
  onResult: (finalText: string, interimText: string) => void;
  onError: (code: string, message: string) => void;
};

const dgLang = (l: string) => (/^(ur|hi)/i.test(l) ? l.slice(0, 2).toLowerCase() : l);

export async function startDeepgram({ apiKey, lang, onResult, onError }: Opts): Promise<DgSession | null> {
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (e) {
    const name = (e as DOMException).name;
    if (name === "NotFoundError") onError("audio-capture", "No microphone found.");
    else onError("not-allowed", "Microphone permission denied.");
    return null;
  }

  const params = new URLSearchParams({
    model: "nova-3",
    language: dgLang(lang),
    interim_results: "true",
    smart_format: "true",
    endpointing: "500",
    utterance_end_ms: "1000",
  });
  const ws = new WebSocket(`wss://api.deepgram.com/v1/listen?${params}`, ["token", apiKey]);
  let recorder: MediaRecorder | null = null;
  let opened = false;
  let closedByUs = false;
  let buffer = "";

  const cleanup = () => {
    try {
      if (recorder && recorder.state !== "inactive") recorder.stop();
    } catch {

    }
    stream.getTracks().forEach((t) => t.stop());
  };

  ws.onopen = () => {
    opened = true;
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
    recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    recorder.ondataavailable = (ev) => {
      if (ev.data.size > 0 && ws.readyState === WebSocket.OPEN) ws.send(ev.data);
    };
    recorder.start(250);
  };

  ws.onmessage = (ev) => {
    let msg: {
      type?: string;
      is_final?: boolean;
      speech_final?: boolean;
      channel?: { alternatives?: { transcript?: string }[] };
    };
    try {
      msg = JSON.parse(ev.data as string);
    } catch {
      return;
    }
    if (msg.type === "UtteranceEnd") {
      if (buffer.trim()) {
        const t = buffer.trim();
        buffer = "";
        onResult(t, "");
      }
      return;
    }
    if (msg.type !== "Results") return;
    const text = (msg.channel?.alternatives?.[0]?.transcript ?? "").trim();
    if (msg.is_final) {
      if (text) buffer = (buffer + " " + text).trim();
      if (msg.speech_final && buffer) {
        const t = buffer;
        buffer = "";
        onResult(t, "");
      } else if (buffer) {
        onResult("", buffer);
      }
    } else if (text) {
      onResult("", (buffer + " " + text).trim());
    }
  };

  ws.onerror = () => {

  };
  ws.onclose = () => {
    cleanup();
    if (closedByUs) return;
    onError(
      "dg-failed",
      opened ? "Deepgram connection dropped." : "Could not connect to Deepgram (check the API key and internet).",
    );
  };

  return {
    stop: () => {
      closedByUs = true;
      cleanup();
      try {
        if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "CloseStream" }));
        ws.close();
      } catch {

      }
    },
  };
}
