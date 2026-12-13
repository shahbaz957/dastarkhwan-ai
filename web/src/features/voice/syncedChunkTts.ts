/**
 * Plays one MP3 blob per text chunk (sentence) as the server streams them.
 */

let sessionToken = 0;
let activeChunks: Uint8Array[] = [];
let activeIndex = -1;
let playing = false;
let playChain: Promise<void> = Promise.resolve();

export function cancelSyncedChunkTts(): void {
  sessionToken++;
  activeChunks = [];
  activeIndex = -1;
  playChain = Promise.resolve();
}

export function isSyncedChunkPlaybackActive(): boolean {
  return playing || activeIndex >= 0;
}

export function beginSyncedChunk(index: number): void {
  activeIndex = index;
  activeChunks = [];
}

export function appendSyncedChunkAudio(data: ArrayBuffer): void {
  if (activeIndex < 0) return;
  activeChunks.push(new Uint8Array(data));
}

async function playMerged(index: number, chunks: Uint8Array[]): Promise<void> {
  const token = sessionToken;
  const total = chunks.reduce((n, c) => n + c.byteLength, 0);
  if (total === 0) return;

  playing = true;
  const merged = new Uint8Array(total);
  let offset = 0;
  for (const c of chunks) {
    merged.set(c, offset);
    offset += c.byteLength;
  }
  const url = URL.createObjectURL(new Blob([merged], { type: "audio/mpeg" }));
  try {
    const audio = new Audio(url);
    await new Promise<void>((resolve) => {
      audio.onended = () => resolve();
      audio.onerror = () => resolve();
      audio.play().catch(() => resolve());
    });
  } finally {
    URL.revokeObjectURL(url);
    if (token === sessionToken) {
      playing = false;
      if (activeIndex === index) activeIndex = -1;
    }
  }
}

export function endSyncedChunk(index: number): void {
  const chunks = activeChunks;
  activeChunks = [];
  playChain = playChain.then(() => playMerged(index, chunks)).catch(() => {});
}

export function waitSyncedChunkPlayback(): Promise<void> {
  return playChain;
}