# Hafiz Talal — Voice (STT + TTS + Interruption)

You own the voice only. The customer speaks, you produce text. The agent replies, you speak it out. The agent's brain is Abdullah's work, not yours.

## Your responsibility
- Capture voice from the browser mic (STT)
- Speak the agent's reply (TTS)
- If the customer speaks over the agent, stop the agent immediately (barge-in)
- Hear Urdu-English mix correctly, for example "do chicken burger do, ek spicy"

## Goal (by end of Day 3)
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
- Faizan first puts a fake button. On Day 2 your real module replaces it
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

## Day-by-day
- **Day 1:** Choose STT/TTS. On a standalone test page, voice→text and text→voice both work. Test against the mock backend
- **Day 2:** Put your module into Faizan's chat UI. Barge-in / stop button. Fix latency
- **Day 3:** Give Shahbaz your 20-sentence test result (how many heard correctly). Bug fixes only

## How to test alone (wait for nobody)
- Run the mock backend: `python3 mock_server.py`
- Point your test page at the mock `POST /chat`
- Say "do chicken burger" — the mock replies, you speak the reply
- Even if Abdullah's backend is not ready, your work can be fully tested
- Moving to the real backend is handled by Faizan's API switch, not by you

## Integration
- Day 1 evening: test against Abdullah's real API through Faizan's chat
- Day 2: final module inside Faizan's UI, run the full demo together
- Day 3: no new features, fixes only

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
