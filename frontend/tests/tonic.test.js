import test from "node:test";
import assert from "node:assert/strict";
import { measureSteadySa } from "../src/lib/tonic.js";

for (const rate of [22050, 44100, 48000, 96000]) {
  test(`VI01 measures a stable tonic at ${rate} Hz without an API call`, () => {
    for (const freq of [110, 196, 220, 246.94, 261.63, 440]) {
      const samples = Float32Array.from({ length: 3 * rate }, (_, i) => {
        const phase = 2 * Math.PI * freq * i / rate;
        return 0.1 * Math.sin(phase) + 0.16 * Math.sin(2 * phase) + 0.08 * Math.sin(3 * phase);
      });
      const result = measureSteadySa(samples, rate);
      assert.ok(result && Math.abs(result.sa_freq / freq - 1) < 0.01);
      if (freq === 220) assert.equal(result.note_name, "A3");
      assert.ok(result.stability > 0.99);
    }
  });
}

test("silent, short and changing recordings fall through to server analysis", () => {
  const rate = 44100;
  assert.equal(measureSteadySa(new Float32Array(rate * 3), rate), null);
  assert.equal(measureSteadySa(new Float32Array(400), rate), null);
  const variable = Float32Array.from({ length: 3 * rate }, (_, i) =>
    0.3 * Math.sin(2 * Math.PI * (i < rate ? 220 : 247.5) * i / rate));
  assert.equal(measureSteadySa(variable, rate), null);
});
