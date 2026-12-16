// The full-screen, click-through layer that draws a ring where Atlas is about to click and
// the highlights and notes it shows when it points something out.
const path = require('path');
const { BrowserWindow, screen } = require('electron');
const { RENDERER } = require('./config');

let overlay = null;
let haloUntil = 0; // recordings only: a glow follows the cursor until then
let origin = { x: 0, y: 0 };

function create(channel, firstPayload) {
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
  overlay.webContents.once('did-finish-load', () => overlay.webContents.send(channel, firstPayload));
}

function show(channel, payload) {
  if (!overlay || overlay.isDestroyed()) return create(channel, payload);
  return overlay.webContents.send(channel, payload);
}

const showMarker = (marker) => show('marker', marker);
const showAnnotations = (items) => show('annotate', items);

function followCursor(point) {
  if (!overlay || overlay.isDestroyed() || Date.now() >= haloUntil) return;
  overlay.webContents.send('cursor', { x: point.x - origin.x, y: point.y - origin.y });
}

function haloFor(ms) {
  haloUntil = Date.now() + ms;
}

module.exports = { showMarker, showAnnotations, followCursor, haloFor };
