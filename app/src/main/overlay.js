// The full-screen, click-through layer that draws a ring where Atlas is about to click.
const path = require('path');
const { BrowserWindow, screen } = require('electron');
const { RENDERER } = require('./config');

let overlay = null;
let haloUntil = 0; // recordings only: a glow follows the cursor until then
let origin = { x: 0, y: 0 };

function create(firstMarker) {
  const bounds = screen.getPrimaryDisplay().bounds;
  origin = { x: bounds.x, y: bounds.y };
  overlay = new BrowserWindow({
    ...bounds,
    transparent: true,
    frame: false,
    hasShadow: false,
    focusable: false,
    resizable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    backgroundColor: '#00000000',
    webPreferences: {
      preload: path.join(__dirname, 'overlay-preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  overlay.setAlwaysOnTop(true, 'screen-saver');
  overlay.setIgnoreMouseEvents(true);
  overlay.loadFile(path.join(RENDERER, 'overlay.html'));
  overlay.webContents.once('did-finish-load', () => overlay.webContents.send('marker', firstMarker));
}

function showMarker(marker) {
  if (!overlay || overlay.isDestroyed()) return create(marker);
  return overlay.webContents.send('marker', marker);
}

function followCursor(point) {
  if (!overlay || overlay.isDestroyed() || Date.now() >= haloUntil) return;
  overlay.webContents.send('cursor', { x: point.x - origin.x, y: point.y - origin.y });
}

function haloFor(ms) {
  haloUntil = Date.now() + ms;
}

module.exports = { showMarker, followCursor, haloFor };
