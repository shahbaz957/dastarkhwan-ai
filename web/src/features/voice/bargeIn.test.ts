import assert from "node:assert/strict";
import test from "node:test";
import {
  shouldRestartRecorderAfterSegment,
  shouldTriggerBargeIn,
} from "./backendStt";

test("shouldTriggerBargeIn during agent TTS", () => {
  assert.equal(shouldTriggerBargeIn(0.04, 10, true), false);
  assert.equal(shouldTriggerBargeIn(0.06, 2, true), false);
  assert.equal(shouldTriggerBargeIn(0.06, 4, true), true);
  assert.equal(shouldTriggerBargeIn(0.06, 4, false), false);
});

test("duplex keeps recorder after utterance", () => {
  assert.equal(shouldRestartRecorderAfterSegment(true, false, false), true);
  assert.equal(shouldRestartRecorderAfterSegment(true, false, true), false);
});