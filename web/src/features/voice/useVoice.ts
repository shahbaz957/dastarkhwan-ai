"use client";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getRecognitionCtor, type SpeechRecognitionLike } from "./speechRecognition";
import { cancelSpeech, speakText, ttsSupported } from "./tts";
export type VoiceState = "idle" | "listening" | "speaking";
export type TranscriptMeta = { interrupted: boolean };
export type VoiceFailure = { at: number; kind: "no-speech" | "error"; detail?: string };
export type UseVoiceOptions = 
{
  onTranscript: (text: string, meta: TranscriptMeta) => void;
  sttLang?: string;
  ttsLang?: string;
  onFailure?: (f: VoiceFailure) => void;
};
const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();
export function useVoice({ onTranscript, sttLang = "ur-PK", ttsLang = "en-IN", onFailure }: UseVoiceOptions)
{
  const [state, setState] = useState<VoiceState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [interim, setInterim] = useState("");
  const supported = useSyncExternalStore(
    () => () => {},
    () => getRecognitionCtor() !== null,
    () => true,
  );
  const [failures, setFailures] = useState<VoiceFailure[]>([]);
  const rec = useRef<SpeechRecognitionLike | null>(null);
  const micOn = useRef(false);
  const speaking = useRef(false);
  const interrupted = useRef(false);
  const speakStart = useRef(0);
  const replyNorm = useRef("");
  const speakToken = useRef(0);
  const restarts = useRef<number[]>([]);
  const restartRef = useRef<() => void>(() => {});
  const cbTranscript = useRef(onTranscript);
  const cbFailure = useRef(onFailure);
  const langRef = useRef({ sttLang, ttsLang });
  useEffect(() => {
    cbTranscript.current = onTranscript;
    cbFailure.current = onFailure;
    langRef.current = { sttLang, ttsLang };
  });
  const refresh = useCallback(() => {
    setState(speaking.current ? "speaking" : micOn.current ? "listening" : "idle");
  }, []);
  const logFailure = useCallback((kind: VoiceFailure["kind"], detail?: string) => {
    const f = { at: Date.now(), kind, detail };
    setFailures((p) => [...p, f]);
    cbFailure.current?.(f);
  }, []);
  const stopSpeaking = useCallback(() => {
    speakToken.current++;
    cancelSpeech();
    speaking.current = false;
    refresh();
  }, [refresh]);

  const bargeIn = useCallback(() => {
    interrupted.current = true;
    stopSpeaking();
  }, [stopSpeaking]);

  const speak = useCallback(
    async (text: string) => {
      if (!text) return;
      if (!ttsSupported()) {
        setError("Voice playback is not supported in this browser. Reply is shown as text.");
        return;
      }
      const token = ++speakToken.current;
      replyNorm.current = norm(text);
      speaking.current = true;
      speakStart.current = Date.now();
      refresh();
      try 
      {
        await speakText(text, langRef.current.ttsLang);
      } 
      catch 
      {
        setError("Voice playback failed. Reply is shown as text.");
      } 
      finally 
      {
        if (token === speakToken.current) {
          speaking.current = false;
          refresh();
        }
      }
    },
    [refresh],
  );

  const createRecognition = useCallback(() => {
    const Ctor = getRecognitionCtor();
    if (!Ctor) return;
    const r = new Ctor();
    r.lang = langRef.current.sttLang;
    r.continuous = true;
    r.interimResults = true;

    const isEcho = (t: string) => {
      const n = norm(t);
      return n.length > 0 && replyNorm.current.includes(n);
    };

    r.onresult = (e) => {
      let finalText = "";
      let interimText = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i];
        if (res.isFinal) finalText += res[0].transcript;
        else interimText += res[0].transcript;
      }
      const heard = (finalText || interimText).trim();
      if (speaking.current && heard.length >= 3 && Date.now() - speakStart.current > 500 && !isEcho(heard)) {
        bargeIn();
      }
      setInterim(interimText.trim());
      const text = finalText.trim();
      if (!text) return;
      if (speaking.current && isEcho(text)) return;
      const meta = { interrupted: interrupted.current };
      interrupted.current = false;
      setInterim("");
      cbTranscript.current(text, meta);
    };

    r.onerror = (e) => {
      switch (e.error) 
      {
        case "aborted":
          return;
        case "no-speech":
          logFailure("no-speech");
          return;
        case "not-allowed":
        case "service-not-allowed":
          micOn.current = false;
          setError("Microphone permission denied. Allow mic access in the browser, or type your order.");
          break;
        case "audio-capture":
          micOn.current = false;
          setError("No microphone found. Plug one in, or type your order.");
          break;
        case "network":
          micOn.current = false;
          setError("Speech service not reachable. Check your internet, or type your order.");
          break;
        default:
          micOn.current = false;
          setError(`Voice recognition failed (${e.error}). You can still type your order.`);
      }
      logFailure("error", e.error);
      refresh();
    };

    r.onend = () => {
      if (!micOn.current) return refresh();
      const now = Date.now();
      restarts.current = restarts.current.filter((t) => now - t < 5000);
      restarts.current.push(now);
      if (restarts.current.length > 6) {
        micOn.current = false;
        setError("Voice recognition keeps stopping. Please tap the mic again or type your order.");
        return refresh();
      }
      setTimeout(() => restartRef.current(), 250);
    };
    return r;
  }, [bargeIn, logFailure, refresh]);

  useEffect(() => {
    restartRef.current = () => {
      if (!micOn.current) return;
      const next = createRecognition();
      rec.current = next ?? null;
      try 
      {
        next?.start();
      } 
      catch 
      {
      }
    };
  }, [createRecognition]);

  const start = useCallback(() => {
    if (!getRecognitionCtor()) {
      setError("Voice input is not supported in this browser. Use Chrome or Edge, or type your order.");
      return;
    }
    setError(null);
    micOn.current = true;
    restarts.current = [];
    const r = createRecognition();
    rec.current = r ?? null;
    try 
    {
      r?.start();
    } 
    catch 
    {
    }
    refresh();
  }, [createRecognition, refresh]);

  const stop = useCallback(() => {
    micOn.current = false;
    rec.current?.abort();
    rec.current = null;
    setInterim("");
    refresh();
  }, [refresh]);

  useEffect(
    () => () => {
      micOn.current = false;
      rec.current?.abort();
      cancelSpeech();
    },
    [],
  );

  return { state, error, interim, supported, failures, start, stop, speak, stopSpeaking, clearError: () => setError(null) };
}

export type VoiceApi = ReturnType<typeof useVoice>;
