export interface SRAlternative { transcript: string; confidence: number }
export interface SRResult { isFinal: boolean; length: number; [i: number]: SRAlternative }
export interface SREvent { resultIndex: number; results: { length: number; [i: number]: SRResult } }
export interface SRErrorEvent { error: string; message?: string }
export interface SpeechRecognitionLike
{
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: SREvent) => void) | null;
  onerror: ((e: SRErrorEvent) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type Ctor = new () => SpeechRecognitionLike;
export function getRecognitionCtor(): Ctor | null
{
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: Ctor; webkitSpeechRecognition?: Ctor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}
