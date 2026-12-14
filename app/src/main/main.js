// Electron entry point: a transparent always-on-top character, backed by the local Python server.
const { app, globalShortcut, session, systemPreferences } = require('electron');
const backend = require('./backend');
const demo = require('./demo');
const greeting = require('./greeting');
const ipc = require('./ipc');
const characterWindow = require('./window');

app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
if (!app.requestSingleInstanceLock()) app.quit(); // login item + manual launch must not create two companions

/** The window only ever shows our own page, and only the microphone may be requested. */
function lockDown() {
  session.defaultSession.setPermissionRequestHandler((_wc, permission, callback, details) =>
    callback(permission === 'media' && !(details.mediaTypes || []).includes('video')),
  );
}
app.on('web-contents-created', (_e, contents) => {
  contents.on('will-navigate', (event) => event.preventDefault());
  contents.setWindowOpenHandler(() => ({ action: 'deny' }));
});

function registerShortcuts() {
  globalShortcut.register('CommandOrControl+Shift+X', () => characterWindow.send('emergency-stop')); // kill switch for screen control
  globalShortcut.register('CommandOrControl+Shift+Space', () => characterWindow.send('hotkey-talk'));
}

ipc.register();
characterWindow.registerIpc();
demo.register();

app.whenReady().then(async () => {
  lockDown();
  if (process.platform === 'darwin') await systemPreferences.askForMediaAccess('microphone').catch(() => {});
  await backend.start();
  greeting.register(characterWindow.create());
  registerShortcuts();
});
app.on('will-quit', () => {
  globalShortcut.unregisterAll();
  backend.stop();
});
app.on('window-all-closed', () => app.quit());
