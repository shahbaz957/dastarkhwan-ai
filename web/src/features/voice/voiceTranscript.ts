/** Filter noise / echo fragments before sending voice to chat. */

function wordCount(text: string): number {
  return text.trim().split(/\s+/).filter(Boolean).length;
}

/** e.g. "کے کے کے" from bad STT on room noise */
function isStutterToken(text: string): boolean {
  const parts = text.trim().split(/\s+/).filter(Boolean);
  if (parts.length < 2) return false;
  if (new Set(parts).size === 1 && parts[0].length <= 5) return true;
  return false;
}

export function shouldSendVoiceTranscript(
  text: string,
  interrupted: boolean
): boolean {
  const t = text.trim();
  if (!t) return false;
  if (isStutterToken(t)) return false;

  const chars = [...t].length;
  const words = wordCount(t);

  // Barge-in needs a clearer utterance — blocks speaker echo snippets
  if (interrupted && chars < 10 && words < 2) return false;
  if (chars < 3 && words < 1) return false;
  return true;
}