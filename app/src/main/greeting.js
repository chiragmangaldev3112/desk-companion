// Greet at login and when the laptop is opened or unlocked, but not too often.
const { powerMonitor } = require('electron');
const { DEMO_DIR, GREET_GAP_MS, LOGIN_GREET_GAP_MS } = require('./config');
const jsonFile = require('./json-file');
const characterWindow = require('./window');

const STATE_FILE = 'last-greet.json';

function maybeGreet(reason, gapMs) {
  if (!characterWindow.current() || DEMO_DIR) return;
  if (Date.now() - (jsonFile.read(STATE_FILE)?.t || 0) < gapMs) return;
  jsonFile.write(STATE_FILE, { t: Date.now(), reason });
  characterWindow.send('greet', { reason });
}

function register(win) {
  win.webContents.once('did-finish-load', () => setTimeout(() => maybeGreet('login', LOGIN_GREET_GAP_MS), 4000));
  powerMonitor.on('resume', () => setTimeout(() => maybeGreet('wake', GREET_GAP_MS), 6000));
  powerMonitor.on('unlock-screen', () => setTimeout(() => maybeGreet('unlock', GREET_GAP_MS), 1500));
}

module.exports = { register };
