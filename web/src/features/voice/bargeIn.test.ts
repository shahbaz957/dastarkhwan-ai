import assert from "node:assert/strict";
import test from "node:test";
import {
  shouldRestartRecorderAfterSegment,
  shouldTriggerBargeIn,
} from "./backendStt";

test("shouldTriggerBargeIn during agent TTS", () => {
  assert.equal(shouldTriggerBargeIn(0.05, 10, true), false);
  assert.equal(shouldTriggerBargeIn(0.07, 3, true), false);
  assert.equal(shouldTriggerBargeIn(0.07, 5, true), true);
  assert.equal(shouldTriggerBargeIn(0.07, 5, false), false);
});

test("duplex keeps recorder after utterance", () => {
  assert.equal(shouldRestartRecorderAfterSegment(true, false, false), true);
  assert.equal(shouldRestartRecorderAfterSegment(true, false, true), false);
});