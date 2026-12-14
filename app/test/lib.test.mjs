import assert from 'node:assert';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import * as L from '../src/renderer/lib.js';
import * as constants from '../src/shared/constants.js';

test('arcPath empty at 0 and large-arc flag flips past half', () => {
  assert.strictEqual(L.arcPath(100, 0), '');
  assert.match(L.arcPath(100, 0.25), /A 100 100 0 0 1 100\.00 0\.00$/); // 25% -> 3 o'clock
  assert.match(L.arcPath(100, 0.75), / 0 1 1 /); // large arc
  assert.doesNotMatch(L.arcPath(100, 1), /NaN/); // full circle clamps
});
test('rms: silence is 0, full-scale square ~1', () => {
  assert.strictEqual(L.rms(new Uint8Array(64).fill(128)), 0);
  const sq = new Uint8Array(64).map((_, i) => (i % 2 ? 255 : 0));
  assert.ok(L.rms(sq) > 0.95);
});
test('mouth: noise gate closes, speech opens, release is slower than attack', () => {
  assert.strictEqual(L.mouthTarget(0.01, 0), 0);
  const open = L.mouthTarget(0.3, 0);
  assert.ok(open > 0.5);
  const close = L.mouthTarget(0, 1);
  assert.ok(close > 0.7 && close < 1);
});
test('click-through: ignore only when not over UI and avatar pixel transparent', () => {
  assert.strictEqual(L.shouldIgnore(false, 0), true);
  assert.strictEqual(L.shouldIgnore(false, 255), false);
  assert.strictEqual(L.shouldIgnore(true, 0), false);
});
test('toPcm16k resamples length and clips', () => {
  const out = L.toPcm16k(new Float32Array(48000).fill(2), 48000);
  assert.strictEqual(out.length, 16000);
  assert.strictEqual(out[0], 32767);
});

test('segmenter: emits one utterance after speech + silence, ignores short blips and noise floor', () => {
  const sr = 16000,
    fr = 2048,
    mk = (a) => new Float32Array(fr).map((_, i) => a * Math.sin(i / 3));
  const seg = new L.Segmenter({ sr });
  let out = [];
  const feed = (a, n) => {
    for (let i = 0; i < n; i++) {
      const u = seg.push(mk(a));
      if (u) out.push(u);
    }
  };
  feed(0.001, 20); // quiet room
  feed(0.2, 8); // ~1s of speech
  feed(0.001, 10); // trailing silence -> utterance ends
  assert.strictEqual(out.length, 1);
  assert.ok(out[0].length / sr > 1.0 && out[0].length / sr < 2.0); // includes pre-roll, not the whole silence
  out = [];
  feed(0.2, 1);
  feed(0.001, 10); // 0.13s blip
  assert.strictEqual(out.length, 0);
  out = [];
  feed(0.003, 60); // steady quiet noise never triggers
  assert.strictEqual(out.length, 0);
});

test('message and tool names match the backend', () => {
  const py = readFileSync(new URL('../../backend/companion/constants.py', import.meta.url), 'utf8');
  const names = (cls) =>
    Object.fromEntries(
      [
        ...py
          .split(`class ${cls}(StrEnum):`)[1]
          .split('\nclass ')[0]
          .matchAll(/^ {4}([A-Z_]+) = "(\w+)"/gm),
      ].map((m) => [m[1], m[2]]),
    );
  for (const name of ['ClientMsg', 'ServerMsg', 'ToolName']) assert.deepStrictEqual({ ...constants[name] }, names(name));
});
