// Scripted recording mode: the window plays a scenario; we save what Atlas says and a timeline.
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const { BrowserWindow, ipcMain, screen } = require('electron');
const { DEMO_DIR } = require('./config');
const characterWindow = require('./window');

const inDemoDir = (name) => path.join(DEMO_DIR, name);

function scenario() {
  const text = fs.readFileSync(process.env.COMPANION_DEMO_SCENARIO, 'utf8');
  return JSON.parse(text.replace(/\{digit\}/g, process.env.COMPANION_DEMO_DIGIT || '6'));
}

/** Hide (not quit) a named app, so a private window does not stay on screen. */
function hideApp(name) {
  if (!/^[\w .-]{1,40}$/.test(String(name))) return;
  spawn('osascript', ['-e', `tell application "System Events" to set visible of process "${name}" to false`], { stdio: 'ignore' });
}

/** A plain full-screen window so desktop icons and widgets are never filmed. Apps the demo opens appear above it. */
function showBackdrop(bounds) {
  const backdrop = new BrowserWindow({ ...bounds, frame: false, focusable: false, backgroundColor: '#10141c', hasShadow: false });
  backdrop.setIgnoreMouseEvents(true);
}

function onReady() {
  const display = screen.getPrimaryDisplay();
  showBackdrop(display.workArea);
  characterWindow.current().moveTop();
  const geometry = { window: characterWindow.current().getBounds(), display: display.bounds, work: display.workArea };
  fs.writeFileSync(inDemoDir('ready.json'), JSON.stringify(geometry));
  const timer = setInterval(() => {
    if (!fs.existsSync(inDemoDir('go'))) return; // wait for the recorder
    clearInterval(timer);
    characterWindow.send('demo-run', scenario());
  }, 150);
}

function register() {
  if (!DEMO_DIR) return;
  ipcMain.on('demo-audio', (_e, m) => fs.writeFileSync(inDemoDir(`audio_${Number(m.at)}.wav`), Buffer.from(String(m.b64), 'base64')));
  ipcMain.on('demo-log', (_e, m) => fs.appendFileSync(inDemoDir('timeline.jsonl'), `${JSON.stringify(m)}\n`));
  ipcMain.on('demo-hide', (_e, name) => hideApp(name));
  ipcMain.on('demo-ready', onReady);
  ipcMain.on('demo-done', () => fs.writeFileSync(inDemoDir('done'), String(Date.now())));
}

module.exports = { register };
