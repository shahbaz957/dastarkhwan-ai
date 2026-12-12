# Voice module (Hafiz Talal)

**Choice (Day 1):** STT = browser Web Speech API (free, streaming, gives interim results for barge-in); TTS = browser `speechSynthesis` (free fallback, no key, no cost).
**Why / next:** this is the always-available fallback. Final STT choice (Deepgram vs Whisper vs Web Speech) is decided by the 20-sentence test in `VoiceTestHarness.tsx`; result goes here after the test.

## Use (Faizan)
```tsx
import { useVoice, VoiceButton } from "@/features/voice";

const voice = useVoice({
  onTranscript: async (text, { interrupted }) => {
    const res = await sendChat({ message: text, channel: "voice", interrupted }); // Faizan's single POST /chat
    voice.speak(res.reply_text);
  },
});
<VoiceButton voice={voice} />
```
`voice.state` is `idle | listening | speaking`. Voice never calls `/chat` itself. If voice is unsupported or fails, `VoiceButton` shows a message and text ordering is untouched.

## Barge-in
Mic stays on while the agent speaks. When the customer starts talking, TTS stops and the next transcript arrives with `interrupted: true`. A Stop button is always shown while speaking. Echo of the agent's own voice is filtered, but headphones work best on laptops.

## Test alone
1. `python3 mock_server.py`
2. Temporarily add `web/src/app/voice-test/page.tsx` (do not commit) rendering `VoiceTestHarness`
3. `cd web && npm run dev`, open `/voice-test` in Chrome, say "do chicken burger"

## Limits
Web Speech works in Chrome and Edge, not Firefox. Urdu quality may be weak: compare `ur-PK` and `en-IN` in the test.
