const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('overlay', {
  onMarker: (cb) => ipcRenderer.on('marker', (_e, m) => cb(m)),
  onCursor: (cb) => ipcRenderer.on('cursor', (_e, m) => cb(m)),
});
