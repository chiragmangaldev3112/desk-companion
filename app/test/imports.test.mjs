// A fresh clone only has the files git knows about. This fails when the app loads a file that an ignore rule left out
// (for example a `demo/` rule that also matches src/renderer/demo/).
import assert from 'node:assert';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const shipped = new Set(
  execFileSync('git', ['ls-files', '--cached', '--others', '--exclude-standard'], { cwd: repo, encoding: 'utf8' })
    .split('\n')
    .filter(Boolean),
);

const OPTIONAL = /^app\/(assets|node_modules)\//; // downloaded or installed by the user, not part of the repository
const REFERENCES = [
  /\bfrom\s+['"]([^'"]+)['"]/g, // import ... from '...'
  /\bimport\(\s*['"]([^'"]+)['"]\s*\)/g, // import('...')
  /\brequire\(\s*['"]([^'"]+)['"]\s*\)/g, // require('...')
  /<script[^>]*\ssrc=["']([^"']+)["']/g, // <script src="...">
];

function sources() {
  return [...shipped].filter((file) => /^app\/src\/.*\.(js|mjs|html)$/.test(file));
}

function resolve(from, target) {
  const base = path.posix.normalize(path.posix.join(path.posix.dirname(from), target));
  return [base, `${base}.js`, `${base}/index.js`].find((candidate) => shipped.has(candidate)) ?? base;
}

test('every relative file the app loads is part of the repository', () => {
  const missing = [];
  for (const file of sources()) {
    const text = readFileSync(path.join(repo, file), 'utf8');
    for (const pattern of REFERENCES) {
      for (const [, target] of text.matchAll(pattern)) {
        if (!target.startsWith('.')) continue; // packages and electron modules
        const resolved = resolve(file, target);
        if (!shipped.has(resolved) && !OPTIONAL.test(resolved)) missing.push(`${file} loads ${resolved}`);
      }
    }
  }
  assert.deepStrictEqual(missing, []);
});

test('the check sees the files it is meant to protect', () => {
  assert.ok(shipped.has('app/src/renderer/app.js'));
  assert.ok(shipped.has('app/src/renderer/demo/runner.js'), 'runner.js must not be ignored');
});
