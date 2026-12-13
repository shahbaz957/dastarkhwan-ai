/**
 * Play MP3 audio from WebSocket chunks via MediaSource (starts before full file arrives).
 */

const MPEG_MIME = "audio/mpeg";

export function streamingMp3Supported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof MediaSource !== "undefined" &&
    MediaSource.isTypeSupported(MPEG_MIME)
  );
}

type StreamState = {
  token: number;
  mediaSource: MediaSource | null;
  sourceBuffer: SourceBuffer | null;
  audio: HTMLAudioElement | null;
  objectUrl: string | null;
  pending: Uint8Array[];
  fallbackChunks: Uint8Array[];
  useFallback: boolean;
  started: boolean;
  ended: boolean;
  playPromise: Promise<void> | null;
  resolvePlay: (() => void) | null;
};

let active: StreamState | null = null;
let streamToken = 0;
let streamingActive = false;

export function isStreamingTtsActive(): boolean {
  return streamingActive;
}

function concatChunks(chunks: Uint8Array[]): Uint8Array {
  const total = chunks.reduce((n, c) => n + c.byteLength, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const c of chunks) {
    out.set(c, offset);
    offset += c.byteLength;
  }
  return out;
}

function teardown(state: StreamState) {
  if (state.audio) {
    try {
      state.audio.pause();
      state.audio.src = "";
      state.audio.removeAttribute("src");
    } catch {
      // ignore
    }
  }
  if (state.objectUrl) {
    URL.revokeObjectURL(state.objectUrl);
  }
  if (state.mediaSource && state.mediaSource.readyState === "open") {
    try {
      state.mediaSource.endOfStream();
    } catch {
      // ignore
    }
  }
  if (active?.token === state.token) {
    active = null;
    streamingActive = false;
  }
}

function flushPending(state: StreamState) {
  if (state.useFallback || !state.sourceBuffer || state.sourceBuffer.updating) return;
  while (state.pending.length > 0 && !state.sourceBuffer.updating) {
    const chunk = state.pending.shift()!;
    try {
      state.sourceBuffer.appendBuffer(chunk);
    } catch {
      state.useFallback = true;
      state.fallbackChunks.push(chunk, ...state.pending);
      state.pending = [];
      return;
    }
    if (!state.started && state.audio) {
      state.started = true;
      void state.audio.play().catch(() => {});
    }
    if (state.sourceBuffer.updating) break;
  }
}

function startFallbackPlayback(state: StreamState) {
  const blob = new Blob(state.fallbackChunks, { type: MPEG_MIME });
  const url = URL.createObjectURL(blob);
  state.objectUrl = url;
  const audio = new Audio(url);
  state.audio = audio;
  state.started = true;
  audio.onended = () => state.resolvePlay?.();
  audio.onerror = () => state.resolvePlay?.();
  void audio.play().catch(() => state.resolvePlay?.());
}

export function cancelStreamingTts(): void {
  streamToken++;
  streamingActive = false;
  if (active) {
    const s = active;
    active = null;
    teardown(s);
    s.resolvePlay?.();
  }
}

/** Call once per WS `tts_begin`. */
export function beginStreamingTts(): void {
  cancelStreamingTts();
  const token = ++streamToken;

  const state: StreamState = {
    token,
    mediaSource: null,
    sourceBuffer: null,
    audio: null,
    objectUrl: null,
    pending: [],
    fallbackChunks: [],
    useFallback: !streamingMp3Supported(),
    started: false,
    ended: false,
    playPromise: null,
    resolvePlay: null,
  };

  state.playPromise = new Promise<void>((resolve) => {
    state.resolvePlay = resolve;
  });

  active = state;
  streamingActive = true;

  if (state.useFallback) {
    return;
  }

  const mediaSource = new MediaSource();
  state.mediaSource = mediaSource;
  const objectUrl = URL.createObjectURL(mediaSource);
  state.objectUrl = objectUrl;
  const audio = new Audio(objectUrl);
  state.audio = audio;

  audio.onended = () => state.resolvePlay?.();
  audio.onerror = () => state.resolvePlay?.();

  mediaSource.addEventListener(
    "sourceopen",
    () => {
      if (active?.token !== token || !state.mediaSource) return;
      try {
        state.sourceBuffer = state.mediaSource.addSourceBuffer(MPEG_MIME);
        state.sourceBuffer.mode = "sequence";
        state.sourceBuffer.addEventListener("updateend", () => flushPending(state));
        flushPending(state);
      } catch {
        state.useFallback = true;
      }
    },
    { once: true }
  );
}

/** Append one binary frame from the WebSocket. */
export function appendStreamingTtsChunk(data: ArrayBuffer): void {
  const state = active;
  if (!state || state.ended) return;
  const chunk = new Uint8Array(data);
  if (state.useFallback) {
    state.fallbackChunks.push(chunk);
    return;
  }
  state.pending.push(chunk);
  flushPending(state);
}

/** Call on WS `tts_end`; resolves when playback finishes. */
export async function endStreamingTts(): Promise<void> {
  const state = active;
  if (!state) return;

  state.ended = true;
  const token = state.token;

  if (state.useFallback) {
    if (state.fallbackChunks.length === 0) {
      state.resolvePlay?.();
      if (active?.token === token) active = null;
      return;
    }
    if (!state.started) startFallbackPlayback(state);
    await state.playPromise;
    teardown(state);
    return;
  }

  const finalizeMse = () => {
    if (active?.token !== token || !state.mediaSource) return;
    if (state.sourceBuffer?.updating || state.pending.length > 0) {
      state.sourceBuffer?.addEventListener("updateend", finalizeMse, { once: true });
      flushPending(state);
      return;
    }
    if (!state.started && state.audio) {
      state.started = true;
      void state.audio.play().catch(() => state.resolvePlay?.());
    }
    if (state.mediaSource.readyState === "open") {
      try {
        state.mediaSource.endOfStream();
      } catch {
        // ignore
      }
    }
  };

  finalizeMse();
  flushPending(state);

  await state.playPromise;
  teardown(state);
}