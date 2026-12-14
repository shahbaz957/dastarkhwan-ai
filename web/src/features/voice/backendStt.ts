export type BackendSttSession = { stop: () => void };

type Opts = {
  apiBase: string;
  lang: string;
  isSpeaking: () => boolean;
  onSpeechStart: () => void;
  onResult: (finalText: string, interimText: string) => void;
  onError: (code: string, message: string) => void;
  /** Fired when a speech segment ended and upload/transcribe starts (mic should leave "Listening"). */
  onUtteranceEnd?: () => void;
  /** After the user speaks once, do not open the mic again until they tap Voice (default true). */
  singleUtterance?: boolean;
};

/** Pure helper for tests — when to rotate an idle recorder vs hold for transcribe. */
export function shouldRestartRecorderAfterSegment(
  hadSpeech: boolean,
  stopped: boolean,
  singleUtterance: boolean
): boolean {
  if (stopped) return false;
  if (hadSpeech && singleUtterance) return false;
  return true;
}

const SPEECH_RMS_THRESHOLD = 0.035;
const BARGE_IN_RMS_THRESHOLD = 0.062;
const MIN_PEAK_RMS = 0.048;
const MIN_PEAK_RMS_AFTER_TTS = 0.058;
const MIN_SPEECH_FRAMES = 4;
const MIN_BARGE_FRAMES = 5;
const MIN_BLOB_BYTES = 2200;
const TTS_COOLDOWN_MS = 750;

/** Exported for unit tests — detect user speech over agent TTS. */
export function shouldTriggerBargeIn(
  rms: number,
  frames: number,
  agentPlaying: boolean
): boolean {
  if (!agentPlaying) return false;
  if (rms < BARGE_IN_RMS_THRESHOLD) return false;
  return frames >= MIN_BARGE_FRAMES;
}

export async function startBackendStt({
  apiBase,
  lang,
  isSpeaking,
  onSpeechStart,
  onUtteranceEnd,
  onResult,
  onError,
  singleUtterance = true,
}: Opts): Promise<BackendSttSession | null> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    onError("unsupported", "Microphone capture is not supported in this browser.");
    return null;
  }

  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
  } catch (e) {
    const name = (e as DOMException).name;
    if (name === "NotFoundError") onError("audio-capture", "No microphone found.");
    else onError("not-allowed", "Microphone permission denied.");
    return null;
  }

  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  const audioCtx = AudioCtx ? new AudioCtx() : null;
  const analyser = audioCtx ? audioCtx.createAnalyser() : null;
  let source: MediaStreamAudioSourceNode | null = null;
  if (audioCtx && analyser) {
    analyser.fftSize = 1024;
    source = audioCtx.createMediaStreamSource(stream);
    source.connect(analyser);
  }
  const pcmBuffer = analyser ? new Float32Array(analyser.fftSize) : null;

  const mimeType =
    typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";

  let stopped = false;
  let recorder: MediaRecorder | null = null;
  let chunks: BlobPart[] = [];
  let speechDetected = false;
  let speechFrames = 0;
  let peakRms = 0;
  let speechStartedAt = 0;
  let lastVoiceAt = 0;
  let segmentStartedAt = 0;
  let lastSpeakingAt = 0;
  let rotating = false;
  let bargeFrames = 0;
  let bargeTriggered = false;

  const uploadSegment = async (blob: Blob, hadSpeech: boolean) => {
    if (stopped) return;
    if (!hadSpeech || blob.size < MIN_BLOB_BYTES) {
      onResult("", "");
      return;
    }
    onResult("", "سمجھ رہا ہوں...");
    try {
      const form = new FormData();
      form.append("file", blob, "speech.webm");
      form.append("lang", lang);
      const res = await fetch(`${apiBase}/voice/transcribe`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) {
        let detail = `Transcription failed (${res.status})`;
        try {
          const err = (await res.json()) as { detail?: string };
          if (err.detail) detail = err.detail;
        } catch {
          // ignore parse errors
        }
        onError("backend-stt-error", detail);
        return;
      }
      const data = (await res.json()) as { text?: string };
      const text = (data.text ?? "").trim();
      if (stopped) return;
      if (!text) { onError("no-speech", "I did not catch that. Tap Voice to try again."); return; }
      onResult(text, "");
    } catch {
      if (!stopped) onError("network", "Could not reach voice transcription server.");
    }
  };

  const startRecorder = () => {
    if (stopped) return;
    chunks = [];
    speechDetected = false;
    speechFrames = 0;
    peakRms = 0;
    speechStartedAt = 0;
    lastVoiceAt = 0;
    segmentStartedAt = Date.now();
    rotating = false;

    const r = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    recorder = r;
    r.ondataavailable = (ev) => {
      if (ev.data.size > 0) chunks.push(ev.data);
    };
    r.onstop = () => {
      const blob = new Blob(chunks, { type: mimeType || "audio/webm" });
      const recentlyAgentAudio = Date.now() - lastSpeakingAt < TTS_COOLDOWN_MS + 500;
      const peakRequired = recentlyAgentAudio ? MIN_PEAK_RMS_AFTER_TTS : MIN_PEAK_RMS;
      const hadSpeech = speechDetected && peakRms >= peakRequired;
      chunks = [];
      if (hadSpeech && !stopped) {
        onUtteranceEnd?.();
      }
      void uploadSegment(blob, hadSpeech);
      if (shouldRestartRecorderAfterSegment(hadSpeech, stopped, singleUtterance)) {
        startRecorder();
      }
    };
    r.start(200);
  };

  startRecorder();

  const vadTimer = window.setInterval(() => {
    if (stopped || !analyser || !pcmBuffer) return;
    const now = Date.now();

    analyser.getFloatTimeDomainData(pcmBuffer);
    let sumSq = 0;
    for (let i = 0; i < pcmBuffer.length; i++) {
      sumSq += pcmBuffer[i] * pcmBuffer[i];
    }
    const rms = Math.sqrt(sumSq / pcmBuffer.length);
    const agentPlaying = isSpeaking();

    if (agentPlaying) {
      lastSpeakingAt = now;
      if (rms > BARGE_IN_RMS_THRESHOLD) bargeFrames += 1;
      else bargeFrames = 0;
      if (
        !bargeTriggered &&
        shouldTriggerBargeIn(rms, bargeFrames, true)
      ) {
        bargeTriggered = true;
        bargeFrames = 0;
        onSpeechStart();
      }
      if (!bargeTriggered) {
        return;
      }
    } else {
      bargeTriggered = false;
      bargeFrames = 0;
      if (now - lastSpeakingAt < TTS_COOLDOWN_MS && !speechDetected) {
        return;
      }
    }

    if (rms > SPEECH_RMS_THRESHOLD) {
      speechFrames += 1;
      if (rms > peakRms) peakRms = rms;
      if (!speechDetected && speechFrames >= MIN_SPEECH_FRAMES) {
        speechDetected = true;
        speechStartedAt = now;
        onSpeechStart();
        onResult("", "سن رہا ہوں...");
      }
      if (speechDetected) {
        lastVoiceAt = now;
      }
    } else {
      speechFrames = 0;
    }

    if (speechDetected && recorder?.state === "recording" && !rotating) {
      const silenceMs = now - lastVoiceAt;
      const utterMs = now - speechStartedAt;
      if ((silenceMs >= 950 && utterMs >= 400) || utterMs >= 15000) {
        rotating = true;
        recorder.stop();
      }
    } else if (!speechDetected && now - segmentStartedAt >= 5000 && recorder?.state === "recording" && !rotating) {
      // Discard idle buffer periodically so speaker echo/noise never accumulates
      rotating = true;
      recorder.stop();
    }
  }, 60);

  return {
    stop: () => {
      if (stopped) return;
      stopped = true;
      window.clearInterval(vadTimer);
      try {
        if (recorder && recorder.state !== "inactive") {
          // If user tapped stop without finishing a speech segment, discard incomplete noise
          if (!speechDetected || peakRms < MIN_PEAK_RMS) {
            speechDetected = false;
          }
          recorder.stop();
        }
      } catch {
        // ignore stop errors
      }
      source?.disconnect();
      void audioCtx?.close().catch(() => {});
      stream.getTracks().forEach((t) => t.stop());
    },
  };
}
