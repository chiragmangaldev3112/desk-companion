// Live2D is optional: the app must start, and draw the built-in robots, when its runtime is not installed.
import assert from 'node:assert';
import { beforeEach, test } from 'node:test';

const CORE = '../../assets/live2dcubismcore.min.js';
const PLUGIN = '../../node_modules/pixi-live2d-display/dist/cubism4.min.js';

let requested;
let behaviour;

/** A page where each script either loads (and may define globals) or fails, by URL. */
function fakePage(scripts) {
  requested = [];
  behaviour = scripts;
  globalThis.window = globalThis;
  delete globalThis.Live2DCubismCore;
  globalThis.PIXI = {};
  globalThis.document = {
    createElement: () => ({}),
    head: {
      append(script) {
        requested.push(script.src);
        queueMicrotask(() => {
          const outcome = behaviour[script.src];
          if (outcome === 'ok') script.onload();
          else if (typeof outcome === 'function') {
            outcome();
            script.onload();
          } else script.onerror();
        });
      },
    },
  };
}

beforeEach(() => fakePage({}));

const { loadLive2D } = await import('../src/renderer/avatar/live2d.js');

test('without any model nothing is requested', async () => {
  assert.strictEqual(await loadLive2D(false), false);
  assert.deepStrictEqual(requested, []);
});

test('a model without the runtime falls back instead of throwing', async () => {
  fakePage({}); // the core file is not there
  assert.strictEqual(await loadLive2D(true), false);
  assert.deepStrictEqual(requested, [CORE]);
});

test('a plugin that loads without a working runtime is not used', async () => {
  fakePage({
    [CORE]: () => {
      globalThis.Live2DCubismCore = {};
    },
    [PLUGIN]: () => {
      globalThis.PIXI.live2d = {}; // half-defined, as the real plugin leaves it when it throws while loading
    },
  });
  assert.strictEqual(await loadLive2D(true), false);
});

test('a working runtime and plugin are used', async () => {
  fakePage({
    [CORE]: () => {
      globalThis.Live2DCubismCore = {};
    },
    [PLUGIN]: () => {
      globalThis.PIXI.live2d = { Live2DModel: {} };
    },
  });
  assert.strictEqual(await loadLive2D(true), true);
  assert.deepStrictEqual(requested, [CORE, PLUGIN]);
});
