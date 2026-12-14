export type VoiceInputLang = "ur-PK" | "en-IN" | "en-US";
export type VoiceOutputLang = "ur-PK" | "en-IN" | "en-US";

export const VOICE_INPUT_LANG_KEY = "dastarkhwan_voice_input_lang";
export const VOICE_OUTPUT_LANG_KEY = "dastarkhwan_voice_output_lang";

export const VOICE_INPUT_OPTIONS: { value: VoiceInputLang; label: string }[] = [
  { value: "ur-PK", label: "Urdu (speak)" },
  { value: "en-IN", label: "English — India" },
  { value: "en-US", label: "English — US" },
];

export const VOICE_OUTPUT_OPTIONS: { value: VoiceOutputLang; label: string }[] = [
  { value: "ur-PK", label: "Urdu (agent voice)" },
  { value: "en-IN", label: "English — India" },
  { value: "en-US", label: "English — US" },
];

export function readVoiceInputLang(): VoiceInputLang {
  if (typeof window === "undefined") return "ur-PK";
  const v = localStorage.getItem(VOICE_INPUT_LANG_KEY);
  if (v === "en-IN" || v === "en-US" || v === "ur-PK") return v;
  return "ur-PK";
}

export function readVoiceOutputLang(): VoiceOutputLang {
  if (typeof window === "undefined") return "ur-PK";
  const v = localStorage.getItem(VOICE_OUTPUT_LANG_KEY);
  if (v === "en-IN" || v === "en-US" || v === "ur-PK") return v;
  return "ur-PK";
}

/** Backend chat `reply_language` / whisper short code */
export function toApiSpeechLang(tag: VoiceInputLang | VoiceOutputLang): "ur" | "en" {
  return tag.toLowerCase().startsWith("en") ? "en" : "ur";
}

export function whisperLangFromInput(tag: VoiceInputLang): string {
  return tag.toLowerCase().startsWith("en") ? "en" : "ur";
}