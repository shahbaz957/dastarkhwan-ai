/**
 * Deterministic WS TTS: buffer all MP3 chunks, then one continuous Audio playback.
 * (Incremental MediaSource caused stutter / “first line then long pauses”.)
 */

type StreamState = {
  token: number;
  chunks: Uint8Array[];
  playPromise: Promise<void> | null;
  resolvePlay: (() => void) | null;
  objectUrl: string | null;
  audio: HTMLAudioElement | null;
};

let active: StreamState | null = null;
let streamToken = 0;
let streamingActive = false;

export function isStreamingTtsActive(): boolean {
  return streamingActive;
}

function teardown(state: StreamState) {
  if (state.audio) {
    try {
      state.audio.pause();
      state.audio.src = "";
    } catch {
      // ignore
    }
  }
  if (state.objectUrl) {
    URL.revokeObjectURL(state.objectUrl);
  }
  if (active?.token === state.token) {
    active = null;
    streamingActive = false;
  }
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

export function beginStreamingTts(): void {
  cancelStreamingTts();
  const token = ++streamToken;
  active = {
    token,
    chunks: [],
    playPromise: null,
    resolvePlay: null,
    objectUrl: null,
    audio: null,
  };
  active.playPromise = new Promise<void>((resolve) => {
    active!.resolvePlay = resolve;
  });
}

export function appendStreamingTtsChunk(data: ArrayBuffer): void {
  const state = active;
  if (!state) return;
  state.chunks.push(new Uint8Array(data));
}

export async function endStreamingTts(opts?: { onStartPlay?: () => void }): Promise<void> {
  const state = active;
  if (!state) return;

  const token = state.token;
  const total = state.chunks.reduce((n, c) => n + c.byteLength, 0);
  if (total === 0) {
    state.resolvePlay?.();
    teardown(state);
    return;
  }

  const merged = new Uint8Array(total);
  let offset = 0;
  for (const c of state.chunks) {
    merged.set(c, offset);
    offset += c.byteLength;
  }

  const blob = new Blob([merged], { type: "audio/mpeg" });
  const url = URL.createObjectURL(blob);
  state.objectUrl = url;
  const audio = new Audio(url);
  state.audio = audio;

  streamingActive = true;
  opts?.onStartPlay?.();

  await new Promise<void>((resolve) => {
    audio.onended = () => resolve();
    audio.onerror = () => resolve();
    audio.play().catch(() => resolve());
  });

  if (active?.token === token) {
    state.resolvePlay?.();
    teardown(state);
  }
}

/** @deprecated MSE path removed — always buffer-then-play */
export function streamingMp3Supported(): boolean {
  return true;
}