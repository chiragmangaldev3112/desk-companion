// Questions the page asks the main process.
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { app, ipcMain } = require('electron');
const backend = require('./backend');
const { APP_DIR, DEMO_DIR, PORT } = require('./config');

/** assets/live2d/<persona>/*.model3.json -> { persona: 'file:///.../x.model3.json' } */
function live2dModels() {
  const dir = path.join(APP_DIR, 'assets', 'live2d');
  const models = {};
  if (!fs.existsSync(dir)) return models;
  for (const persona of fs.readdirSync(dir)) {
    const folder = path.join(dir, persona);
    if (!fs.statSync(folder).isDirectory()) continue;
    const file = fs.readdirSync(folder).find((name) => name.endsWith('.model3.json'));
    if (file) models[persona] = pathToFileURL(path.join(folder, file)).href;
  }
  return models;
}

function register() {
  ipcMain.handle('config', () => ({ port: PORT, platform: process.platform, demo: Boolean(DEMO_DIR), token: backend.authToken() }));
  ipcMain.handle('list-live2d', live2dModels);
  ipcMain.on('quit', () => app.quit());
}

module.exports = { register };
