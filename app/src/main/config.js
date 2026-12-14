// Paths, ports and timings for the main process.
const path = require('path');

const APP_DIR = path.resolve(__dirname, '..', '..');
const ROOT = path.resolve(APP_DIR, '..');
const WIN = process.platform === 'win32';

module.exports = Object.freeze({
  APP_DIR,
  ROOT,
  RENDERER: path.resolve(__dirname, '..', 'renderer'), // works from src/ and from the Babel output in build/
  DATA_DIR: process.env.COMPANION_DATA || path.join(ROOT, 'data'),
  PORT: process.env.COMPANION_PORT || '8765',
  PYTHON: process.env.COMPANION_PYTHON || path.join(ROOT, 'backend', '.venv', WIN ? 'Scripts/python.exe' : 'bin/python'),
  DEMO_DIR: process.env.COMPANION_DEMO_DIR || '',
  GREET_GAP_MS: Number(process.env.GREET_GAP_MINUTES || 120) * 60 * 1000,
  LOGIN_GREET_GAP_MS: 20 * 60 * 1000,
  WINDOW: { width: 520, height: 780 },
});
