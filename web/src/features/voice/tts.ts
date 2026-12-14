export function ttsSupported(): boolean {
  return typeof window !== "undefined" && ("speechSynthesis" in window || "Audio" in window);
}

export function prepareForSpeech(text: string, lang = "ur-PK"): string {
  const isUrdu = lang.toLowerCase().startsWith("ur") || /[\u0600-\u06FF]/.test(text);
  const cleaned = text.replace(/[*_`#]/g, "");
  if (isUrdu) {
    return cleaned
      .replace(/(code\s*:?\s*)(\d{3,})/gi, (_m, pre: string, digits: string) => pre + digits.split("").join(" "))
      .replace(/Rs\.?\s*([\d,]+)/gi, (_m, n: string) => `${n.replace(/,/g, "")} روپے`)
      .trim();
  }
  return cleaned
    .replace(/(code\s*:?\s*)(\d{3,})/gi, (_m, pre: string, digits: string) => pre + digits.split("").join(", "))
    .replace(/Rs\.?\s*([\d,]+)/gi, (_m, n: string) => `${n.replace(/,/g, "")} rupees`)
    .trim();
}

function splitSentences(text: string): string[] {
  return text.match(/[^.!?\u06D4\n]+[.!?\u06D4]*/g)?.map((s) => s.trim()).filter(Boolean) ?? [text];
}

function pickVoice(lang: string): SpeechSynthesisVoice | undefined {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return undefined;
  const voices = window.speechSynthesis.getVoices();
  const base = lang.split("-")[0].toLowerCase();
  return (
    voices.find((v) => v.lang.toLowerCase() === lang.toLowerCase()) ??
    voices.find((v) => v.lang.toLowerCase().startsWith(base))
  );
}

let activeAudio: HTMLAudioElement | null = null;
let activeAudioUrl: string | null = null;
let activeAbort: AbortController | null = null;
let finishPlayback: (() => void) | null = null;

function stopActiveAudio(): void {
  const finish = finishPlayback;
  finishPlayback = null;
  finish?.();
  if (activeAbort) {
    activeAbort.abort();
    activeAbort = null;
  }
  if (activeAudio) {
    try {
      activeAudio.pause();
      activeAudio.src = "";
    } catch {
      // ignore cleanup errors
    }
    activeAudio = null;
  }
  if (activeAudioUrl) {
    URL.revokeObjectURL(activeAudioUrl);
    activeAudioUrl = null;
  }
}

function speakBrowser(text: string, lang: string): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      resolve();
      return;
    }
    const synth = window.speechSynthesis;
    synth.cancel();
    const chunks = splitSentences(prepareForSpeech(text, lang));
    if (chunks.length === 0) return resolve();
    finishPlayback = resolve;
    const voice = pickVoice(lang);
    chunks.forEach((chunk, i) => {
      const u = new SpeechSynthesisUtterance(chunk);
      u.lang = lang;
      if (voice) u.voice = voice;
      u.rate = 0.95;
      if (i === chunks.length - 1) {
        u.onend = () => resolve();
        u.onerror = () => resolve();
      }
      synth.speak(u);
    });
  });
}

export async function speakText(
  text: string,
  lang: string,
  opts?: { apiBase?: string; onStartPlay?: () => void }
): Promise<void> {
  stopActiveAudio();
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }

  const apiBase = opts?.apiBase;
  if (apiBase && typeof window !== "undefined" && "Audio" in window) {
    const controller = new AbortController();
    activeAbort = controller;
    try {
      const res = await fetch(`${apiBase}/voice/speak`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, lang }),
        signal: controller.signal,
      });
      if (res.ok) {
        const blob = await res.blob();
        if (controller.signal.aborted) return;
        const url = URL.createObjectURL(blob);
        activeAudioUrl = url;
        const audio = new Audio(url);
        activeAudio = audio;
        await new Promise<void>((resolve) => {
          finishPlayback = resolve;
          audio.onended = () => {
            if (activeAudio === audio) stopActiveAudio();
            resolve();
          };
          audio.onerror = () => {
            if (activeAudio === audio) stopActiveAudio();
            resolve();
          };
          opts?.onStartPlay?.();
          audio.play().catch(() => {
            if (activeAudio === audio) stopActiveAudio();
            resolve();
          });
        });
        return;
      }
    } catch {
      if (controller.signal.aborted) return;
      // Urdu: never fall back to browser speechSynthesis (reads as English).
      if (lang.toLowerCase().startsWith("ur")) return;
    } finally {
      if (activeAbort === controller) {
        activeAbort = null;
      }
    }
    // Urdu with apiBase: edge-tts failed — do not butcher with English browser voice.
    if (lang.toLowerCase().startsWith("ur")) return;
  }

  opts?.onStartPlay?.();
  await speakBrowser(text, lang);
}

export function cancelSpeech(): void {
  stopActiveAudio();
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
  void import("./ttsStream").then((m) => m.cancelStreamingTts());
}
