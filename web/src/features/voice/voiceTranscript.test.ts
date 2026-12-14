import assert from "node:assert/strict";
import test from "node:test";
import { shouldSendVoiceTranscript } from "./voiceTranscript";

test("rejects barge-in stutter fragments", () => {
  assert.equal(shouldSendVoiceTranscript("کے کے کے", true), false);
  assert.equal(shouldSendVoiceTranscript("ok ok ok", true), false);
});

test("accepts real barge-in utterances", () => {
  assert.equal(
    shouldSendVoiceTranscript("مینو کچھ اور بھی دکھاؤ", true),
    true
  );
});

test("accepts short normal confirmations", () => {
  assert.equal(shouldSendVoiceTranscript("ہاں", false), true);
});