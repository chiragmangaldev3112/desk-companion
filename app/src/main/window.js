// The character's window: transparent, always on top, click-through, draggable, remembers where it was.
const path = require('path');
const { BrowserWindow, ipcMain, screen } = require('electron');
const { DEMO_DIR, RENDERER, WINDOW } = require('./config');
const jsonFile = require('./json-file');
const overlay = require('./overlay');

const POSITION_FILE = 'window-pos.json';
let win = null;
let dragStart = null;

const current = () => (win && !win.isDestroyed() ? win : null);
const send = (channel, payload) => current()?.webContents.send(channel, payload);

/** Keep at least part of the window reachable on a currently connected display. */
function onScreen(position, width, height) {
  return screen.getAllDisplays().some(({ workArea: a }) => {
    const horizontal = position.x + width > a.x + 80 && position.x < a.x + a.width - 80;
    return horizontal && position.y + height > a.y + 80 && position.y < a.y + a.height - 80;
  });
}

/** The window is click-through, so the page never sees the mouse outside it: poll the cursor and forward it. */
function forwardCursor() {
  let last = '';
  setInterval(() => {
    if (!current()) return;
    const point = screen.getCursorScreenPoint();
    const bounds = win.getBounds();
    const message = { x: point.x - bounds.x, y: point.y - bounds.y, w: bounds.width, h: bounds.height };
    const key = `${message.x},${message.y}`;
    if (key !== last) {
      last = key;
      send('cursor', message);
    }
    if (DEMO_DIR) overlay.followCursor(point);
  }, 33);
}

function create() {
  const { workArea } = screen.getPrimaryDisplay();
  const width = WINDOW.width;
  const height = Math.min(WINDOW.height, workArea.height);
  win = new BrowserWindow({
    width,
    height,
    x: workArea.x + workArea.width - width,
    y: workArea.y + workArea.height - height,
    transparent: true,
    frame: false,
    hasShadow: false,
    resizable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    backgroundColor: '#00000000',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  const saved = jsonFile.read(POSITION_FILE);
  if (saved && onScreen(saved, width, height)) win.setPosition(Math.round(saved.x), Math.round(saved.y));
  win.on('moved', () => {
    const [x, y] = win.getPosition();
    jsonFile.write(POSITION_FILE, { x, y });
  });
  win.setAlwaysOnTop(true, 'screen-saver');
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  win.setIgnoreMouseEvents(true, { forward: true }); // click-through until the page says otherwise
  win.loadFile(path.join(RENDERER, 'index.html'));
  forwardCursor();
  if (process.env.COMPANION_DEBUG) win.webContents.openDevTools({ mode: 'detach' });
  return win;
}

/** Messages from the page about its own window. */
function registerIpc() {
  ipcMain.on('set-ignore-mouse', (_e, ignore) => {
    if (DEMO_DIR || !current()) return; // recording: always click-through
    if (ignore) win.setIgnoreMouseEvents(true, { forward: true });
    else win.setIgnoreMouseEvents(false);
  });
  ipcMain.on('drag-start', () => {
    dragStart = current()?.getPosition() ?? null;
  });
  ipcMain.on('drag-move', (_e, delta) => {
    // total cursor movement since drag-start, in screen px
    if (current() && dragStart) win.setPosition(Math.round(dragStart[0] + delta.dx), Math.round(dragStart[1] + delta.dy));
  });
  ipcMain.on('drag-end', () => {
    dragStart = null;
    current()?.emit('moved');
  });
  ipcMain.on('marker', (_e, m) => {
    if (DEMO_DIR) overlay.haloFor(4200);
    overlay.showMarker({ x: +m.x || 0, y: +m.y || 0, label: String(m.label || '').slice(0, 60) });
  });
}

module.exports = { create, current, send, registerIpc };
