# Hafiz Talal — Voice (STT + TTS + Interruption)

You own the voice only. The customer speaks, you produce text. The agent replies, you speak it out. The agent's brain is Abdullah's work, not yours.

## Your responsibility
- Capture voice from the browser mic (STT)
- Speak the agent's reply (TTS)
- If the customer speaks over the agent, stop the agent immediately (barge-in)
- Hear Urdu-English mix correctly, for example "do chicken burger do, ek spicy"

## Goal (by end of Day 2 — deadline is 2 days)
- Ordering by voice works and the cart is correct
- The agent's reply comes back as voice
- Interrupting stops the agent and the new request is heard
- If voice fails, text ordering still works

## Your place in the repo
- Only the `web/src/features/voice/` folder is yours
- Branch: `feat/talal-voice`
- Do not change Faizan's files. You only deliver your voice module
- Send your work as a PR. Shahbaz will review and merge

## Flow (this is all of it)
1. Customer presses the mic button and speaks
2. You convert voice to text (STT)
3. You hand the text to Faizan: `onTranscript(text, {interrupted})`
4. Faizan sends it to the backend and gives you back `reply_text`
5. You speak `reply_text` with TTS
6. If the customer interrupts, stop TTS, listen again, go to step 3

Important: you do NOT call `POST /chat` yourself in the integrated app. Faizan is the single sender for both text and voice transcripts, so duplicate orders cannot happen. For solo testing against the mock, calling it directly is fine.

## Interface with Faizan
- Faizan gives you: the mic button place and `session_id`
- You give Faizan: `onTranscript(text, {interrupted})` and voice state (listening / speaking / idle)
- Faizan first puts a fake button. On Day 1 evening your real module replaces it
- Integration is that one swap. Nothing else should need changing

## Interruption (your part)
- While the agent is speaking, keep listening (VAD)
- The moment the customer starts speaking, stop TTS immediately
- Send the new transcript with `interrupted: true`
- Changing the order is Abdullah's agent's job, not yours
- If real barge-in is too hard in time, add a stop button. That is acceptable. First make basic voice work, barge-in after

## STT / TTS choice is yours
You choose the models. Options:
- STT: Deepgram (Urdu + code-switch, streaming), Whisper API, or browser Web Speech (free, but Urdu may be weak)
- TTS: ElevenLabs, OpenAI TTS, or browser speechSynthesis (free fallback)

Before choosing, test:
- Speak 20 Urdu-English sentences. How many are heard correctly? For example "ek karahi half, kam mirch"
- How fast is the reply? Slow voice will make the demo look bad
- Any API key or cost problem?
- Write 2 lines in `web/src/features/voice/README.md` on what you chose and why
- Always keep a free fallback so voice does not fully die on demo day

## Features you must build (5)
- Mic on/off + listening state
- STT: voice → text, with Urdu-English mix
- TTS: reply_text → voice
- Barge-in, or a stop button
- Error handling: no mic permission or STT failure shows a clear message, page must not crash


## Complete voice flow (step by step)
1. Customer taps mic button in Faizan's chat. Your module asks mic permission. Denied → clear message, text ordering still works
2. State becomes **listening**. Customer speaks Urdu-English mix, for example "do chicken burger do, ek spicy"
3. Streaming STT converts voice to text. Show live partial text if your provider supports it, final text when customer stops speaking
4. You hand final text to Faizan: `onTranscript(text, {interrupted: false})`. Faizan sends it to the agent. You never call `/chat` yourself in the integrated app
5. State becomes **thinking** while agent replies. Faizan gives you `reply_text`
6. State becomes **speaking**. TTS speaks the reply. Numbers, totals, dates, and pickup codes must be spoken clearly
7. While speaking, VAD keeps listening. Customer starts speaking → TTS stops immediately, state back to listening, new transcript sent with `interrupted: true`. Agent cancels pending confirmation and applies the correction
8. Customer taps stop/mic-off → everything stops cleanly, state **idle**, no stuck audio
9. Connection drops mid-order → on reconnect, same session continues, agent offers recovered cart, voice works again without page refresh
10. After order completes, ask rating by voice ("Order kaisa raha, 1 se 5?") and pass the number to Faizan to submit

## Components you must build
- `VoiceButton` — mic on/off, shows listening / thinking / speaking / idle state clearly
- STT adapter — one file wrapping your chosen provider, so provider can be swapped without touching UI
- TTS adapter — same, with free browser fallback if paid TTS fails
- VAD/barge-in logic — detect speech during TTS, stop audio fast, set interrupted flag
- Error handling — no mic, no permission, STT failure, TTS failure, network drop: clear message each time, page never crashes, text path always works
- Test page (temporary, for your solo testing against mock) — speak, see transcript, hear mock reply
- `README.md` in your folder — which STT/TTS you chose, why, cost/key needs, test result

## Your scenario checklist (test each one yourself)
- [ ] Simple voice order: "ek chicken biryani" → correct transcript, reply spoken
- [ ] Code-switch: "do chicken burger do, ek spicy" → quantity and spice heard correctly
- [ ] Urdu names: "karhai", "کڑاہی", "kam mirch", "kal 7 baje pickup" heard correctly
- [ ] Barge-in: agent speaking, customer interrupts "wait, ek spicy kar do" → TTS stops, correction sent with interrupted true
- [ ] Clarification by voice: agent asks "half ya full?", customer answers by voice, order continues
- [ ] Advance pickup confirmation spoken clearly with date, time, and pickup code
- [ ] Mic permission denied → clear message, text ordering still works
- [ ] STT/TTS provider failure → fallback works or clear error, page does not crash
- [ ] Disconnect and reconnect → voice works again, recovered cart offered
- [ ] 20-sentence Urdu-English test done, result given to Shahbaz
- [ ] Latency acceptable: reply starts speaking quickly after customer stops, no long silence

## Independence
- Your work does not depend on anyone. Start immediately against `mock_server.py` in the repo root. If Faizan's UI or Abdullah's backend is not ready, test voice on your own test page against the mock.
- Deadline is **2 days**. If you are blocked more than 30 minutes, build against the mock/fixture and tell Shahbaz. Never wait.

## Day-by-day
- **Day 1:** Choose STT/TTS in the first hour. Voice→text and text→voice working, barge-in or stop button. Evening: plug your module into Faizan's chat UI and test against Abdullah's real API
- **Day 2 morning:** Fix latency and recognition issues. Run the 20-sentence Urdu-English test
- **Day 2 afternoon:** Give Shahbaz your voice test result. Bug fixes only, demo rehearsal

## How to test alone (wait for nobody)
- Run the mock backend: `python3 mock_server.py`
- Point your test page at the mock `POST /chat`
- Say "do chicken burger" — the mock replies, you speak the reply
- Even if Abdullah's backend is not ready, your work can be fully tested
- Moving to the real backend is handled by Faizan's API switch, not by you

## Integration
- Day 1 evening: test against Abdullah's real API through Faizan's chat
- Day 2 morning: final module verified inside Faizan's UI
- Day 2 afternoon: feature freeze, fixes and rehearsal only

## Done checklist
- [ ] Voice order works and the cart is correct
- [ ] Agent reply comes back as voice
- [ ] Interrupting stops the agent (or stop button works)
- [ ] If voice fails, text order still works
- [ ] README says which models you chose and why


## Additional modules (all 12 are in scope — your part)
- **Module 1 Barge-in (your main module):** streaming STT + streaming TTS + VAD. Customer speaks during agent reply → stop TTS immediately, transcribe new speech, send `onTranscript(text, {interrupted: true})`. Demo case: "2 chicken burger" → agent starts replying → "Wait, ek spicy kar do"
- **Module 2 Session recovery:** if connection drops mid-voice-order, reconnect with same `session_id` (Faizan keeps it), agent offers recovered cart. Your job: voice works again after reconnect without page refresh
- **Module 11 Feedback/failure:** after order completes, ask by voice "Order kaisa raha, 1 se 5?" and pass rating to Faizan to submit. Log STT failures (heard wrong / heard nothing) so Shahbaz can count recognition errors
- Other modules reach you only through `reply_text` — substitution offers, ETA, scheduled confirmation, group read-back all come as text you speak. No extra work


## Advance pickup orders
- No new screen work. Agent reply will include pickup confirmation, for example "Kal 7 baje pickup ready hoga, code 4821" — you just speak `reply_text` clearly, especially date, time, and pickup code

---

# Tension ni leni bhai i Know deadline bht short ha and also i know ye mainly meri waja se hua to mazrat, but we can do it with unity InshAllah. Thanks for understanding , i will be very thankful to you, Sweet Hafiz Talal
