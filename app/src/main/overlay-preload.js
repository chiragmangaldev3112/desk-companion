const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('overlay', {
  onMarker: (cb) => ipcRenderer.on('marker', (_e, m) => cb(m)),
  onAnnotate: (cb) => ipcRenderer.on('annotate', (_e, items) => cb(items)),
  onCursor: (cb) => ipcRenderer.on('cursor', (_e, m) => cb(m)),
});
