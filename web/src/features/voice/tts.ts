export function ttsSupported(): boolean
{
  return typeof window !== "undefined" && "speechSynthesis" in window;
}
export function prepareForSpeech(text: string): string
{
  return text
    .replace(/[*_`#]/g, "")
    .replace(/(code\s*:?\s*)(\d{3,})/gi, (_m, pre: string, digits: string) => pre + digits.split("").join(", "))
    .replace(/Rs\.?\s*([\d,]+)/gi, (_m, n: string) => `${n.replace(/,/g, "")} rupees`)
    .trim();
}
function splitSentences(text: string): string[]
{
  return text.match(/[^.!?\u06D4\n]+[.!?\u06D4]*/g)?.map((s) => s.trim()).filter(Boolean) ?? [text];
}
function pickVoice(lang: string): SpeechSynthesisVoice | undefined
{
  const voices = window.speechSynthesis.getVoices();
  const base = lang.split("-")[0].toLowerCase();
  return(
    voices.find((v) => v.lang.toLowerCase() === lang.toLowerCase()) ??
    voices.find((v) => v.lang.toLowerCase().startsWith(base))
  );
}
export function speakText(text: string, lang: string): Promise<void>
{
  return new Promise((resolve)=>{
    if (!ttsSupported()) return resolve();
    const synth = window.speechSynthesis;
    synth.cancel();
    const chunks = splitSentences(prepareForSpeech(text));
    if (chunks.length === 0) return resolve();
    const voice = pickVoice(lang);
    chunks.forEach((chunk, i) =>{
      const u = new SpeechSynthesisUtterance(chunk);
      u.lang = lang;
      if (voice) u.voice = voice;
      u.rate = 0.95;
      if (i === chunks.length - 1){
        u.onend = () => resolve();
        u.onerror = () => resolve();
      }
      synth.speak(u);
    });
  });
}
export function cancelSpeech(): void
{
  if (ttsSupported()) window.speechSynthesis.cancel();
}
