"use client";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getRecognitionCtor, type SpeechRecognitionLike } from "./speechRecognition";
import { DEEPGRAM_KEY, startDeepgram, type DgSession } from "./deepgramStt";
import { startBackendStt, type BackendSttSession } from "./backendStt";
import { cancelQueuedSpeech } from "./ttsQueue";
import { cancelSpeech, speakText, ttsSupported } from "./tts";
import { cancelStreamingTts, isStreamingTtsActive } from "./ttsStream";
import { cancelSyncedChunkTts, isSyncedChunkPlaybackActive } from "./syncedChunkTts";
import { API_BASE_URL, USE_MOCKS } from "@/lib/api";
import { shouldSendVoiceTranscript } from "./voiceTranscript";

export type VoiceState = "idle" | "listening" | "speaking";
export type TranscriptMeta = { interrupted: boolean };
export type VoiceFailure = { at: number; kind: "no-speech" | "error"; detail?: string };

export type UseVoiceOptions = {

  onTranscript: (text: string, meta: TranscriptMeta) => void;

  sttLang?: string;
  ttsLang?: string;

  engine?: "auto" | "backend" | "deepgram" | "browser";
  /** Keep mic open after each utterance so user can barge in during agent TTS */
  duplex?: boolean;
  onFailure?: (f: VoiceFailure) => void;
};

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();

const agentAudioActive = () =>
  isStreamingTtsActive() || isSyncedChunkPlaybackActive();

export function useVoice({
  onTranscript,
  sttLang = "ur-PK",
  ttsLang = "ur-PK",
  engine = "auto",
  duplex = false,
  onFailure,
}: UseVoiceOptions) {
  const [state, setState] = useState<VoiceState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [interim, setInterim] = useState("");

  const supported = useSyncExternalStore(
    () => () => {},
    () =>
      getRecognitionCtor() !== null ||
      (typeof navigator !== "undefined" && Boolean(navigator.mediaDevices?.getUserMedia)),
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
  const langRef = useRef({ sttLang, ttsLang, engine });
  const dgRef = useRef<DgSession | null>(null);
  const backendRef = useRef<BackendSttSession | null>(null);
  const startBrowserRef = useRef<() => void>(() => {});
  const duplexRef = useRef(duplex);

  useEffect(() => {
    cbTranscript.current = onTranscript;
    cbFailure.current = onFailure;
    langRef.current = { sttLang, ttsLang, engine };
    duplexRef.current = duplex;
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
    cancelQueuedSpeech();
    cancelStreamingTts();
    cancelSyncedChunkTts();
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
      try {
        await speakText(text, langRef.current.ttsLang, {
          apiBase: USE_MOCKS ? undefined : API_BASE_URL,
        });
      } catch {
        setError("Voice playback failed. Reply is shown as text.");
      } finally {
        if (token === speakToken.current) {
          speaking.current = false;
          refresh();
        }
      }
    },
    [refresh],
  );

  const handleResultRef = useRef<(finalText: string, interimText: string) => void>(() => {});
  useEffect(() => {

    const isEcho = (t: string) => {
      const n = norm(t);
      return n.length > 0 && replyNorm.current.includes(n);
    };
    handleResultRef.current = (finalText, interimText) => {
      const heard = (finalText || interimText).trim();
      if (!micOn.current) return;
      if (!heard) {
        setInterim("");
        return;
      }
      setInterim(interimText.trim());
      const text = finalText.trim();
      const agentSpeaking = speaking.current || agentAudioActive();
      if (
        text.length >= 2 &&
        !isEcho(text) &&
        agentSpeaking &&
        (speaking.current ? Date.now() - speakStart.current > 500 : true)
      ) {
        bargeIn();
      }
      if (!text) {
        if (!interimText.trim() && backendRef.current === null && !micOn.current) {
          setError("I didn't catch that. Tap Voice and try again.");
        }
        return;
      }
      if (speaking.current && isEcho(text)) return;
      if (/[\u0900-\u097F]/.test(text)) { setError("Please select Urdu or English and repeat, or type your order."); micOn.current = false; backendRef.current?.stop(); backendRef.current = null; dgRef.current?.stop(); dgRef.current = null; rec.current?.abort(); setInterim(""); refresh(); return; }
      const wasInterrupted = interrupted.current;
      if (!shouldSendVoiceTranscript(text, wasInterrupted)) {
        interrupted.current = false;
        setInterim("");
        refresh();
        return;
      }
      const meta = { interrupted: wasInterrupted };
      interrupted.current = false;
      setInterim("");
      if (!duplexRef.current) {
        micOn.current = false;
        backendRef.current?.stop();
        backendRef.current = null;
      }
      refresh();
      cbTranscript.current(text, meta);
    };
  }, [bargeIn, refresh]);

  const createRecognition = useCallback(() => {
    const Ctor = getRecognitionCtor();
    if (!Ctor) return;
    const r = new Ctor();
    r.lang = langRef.current.sttLang;
    r.continuous = true;
    r.interimResults = true;

    r.onresult = (e) => {
      let finalText = "";
      let interimText = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i];
        if (res.isFinal) finalText += res[0].transcript;
        else interimText += res[0].transcript;
      }
      handleResultRef.current(finalText, interimText);
    };

    r.onerror = (e) => {
      switch (e.error) {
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
  }, [logFailure, refresh]);

  useEffect(() => {
    restartRef.current = () => {
      if (!micOn.current) return;
      const next = createRecognition();
      rec.current = next ?? null;
      try {
        next?.start();
      } catch {

      }
    };
  }, [createRecognition]);

  const startBrowser = useCallback(() => {
    if (!getRecognitionCtor()) {
      micOn.current = false;
      setError("Voice input is not supported in this browser. Use Chrome or Edge, or type your order.");
      refresh();
      return;
    }
    restarts.current = [];
    const r = createRecognition();
    rec.current = r ?? null;
    try {
      r?.start();
    } catch {

    }
    refresh();
  }, [createRecognition, refresh]);

  useEffect(() => {
    startBrowserRef.current = startBrowser;
  }, [startBrowser]);

  const start = useCallback(() => {
    setError(null);
    micOn.current = true;
    const { engine: eng, sttLang: lang } = langRef.current;
    const dgAvailable = DEEPGRAM_KEY !== "";
    const useDg = eng === "deepgram" || (eng === "auto" && dgAvailable);
    const useBackend =
      eng === "backend" || (eng === "auto" && !dgAvailable && !USE_MOCKS);

    const startBackend = () => {
      refresh();
      void startBackendStt({
        apiBase: API_BASE_URL,
        lang,
        singleUtterance: !duplex,
        isSpeaking: () =>
          speaking.current || isStreamingTtsActive() || isSyncedChunkPlaybackActive(),
        onSpeechStart: () => {
          if (speaking.current || agentAudioActive()) {
            bargeIn();
          }
        },
        onUtteranceEnd: () => {
          if (duplex) {
            setInterim("Transcribing...");
          } else {
            micOn.current = false;
          }
          refresh();
        },
        onResult: (f, i) => handleResultRef.current(f, i),
        onError: (code, message) => {
          backendRef.current?.stop();
          backendRef.current = null;
          micOn.current = false;
          setInterim("");
          logFailure("error", `backend:${code}`);
          setError(`${message} You can still type your order.`);
          refresh();
        },
      }).then((session) => {
        if (!session) return;
        if (!micOn.current) session.stop();
        else backendRef.current = session;
      });
    };

    if (useDg) {
      refresh();
      void startDeepgram({
        apiKey: DEEPGRAM_KEY,
        lang,
        onResult: (f, i) => handleResultRef.current(f, i),
        onError: (code, message) => {
          dgRef.current = null;
          logFailure("error", `deepgram:${code}`);
          if (code === "not-allowed" || code === "audio-capture") {
            micOn.current = false;
            setError(`${message} You can still type your order.`);
            refresh();
            return;
          }

          if (!micOn.current) return;
          if (!USE_MOCKS && eng !== "deepgram") {
            setError(`${message} Using server transcription instead.`);
            startBackend();
            return;
          }
          setError(`${message} Using browser voice instead.`);
          startBrowserRef.current();
        },
      }).then((session) => {
        if (!session) return;
        if (!micOn.current) session.stop();
        else dgRef.current = session;
      });
      return;
    }

    if (useBackend) {
      startBackend();
      return;
    }

    startBrowser();
  }, [startBrowser, refresh, logFailure, bargeIn]);

  const stop = useCallback(() => {
    micOn.current = false;
    backendRef.current?.stop();
    backendRef.current = null;
    dgRef.current?.stop();
    dgRef.current = null;
    rec.current?.abort();
    rec.current = null;
    setInterim("");
    refresh();
  }, [refresh]);

  useEffect(
    () => () => {
      micOn.current = false;
      backendRef.current?.stop();
      dgRef.current?.stop();
      rec.current?.abort();
      cancelSpeech();
    },
    [],
  );

  return { state, error, interim, supported, failures, start, stop, speak, stopSpeaking, clearError: () => setError(null) };
}

export type VoiceApi = ReturnType<typeof useVoice>;
