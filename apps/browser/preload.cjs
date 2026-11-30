'use strict';
const { contextBridge, ipcRenderer } = require('electron');
const actions = new Set(['newTab','closeTab','activateTab','navigate','back','forward','reload','stop','toggleBookmark','setPanelOpen','setTheme','setAccent','openAssistantTerminal','findText','browserMenu','bookmarksMenu','setSearchEngine','setWallpaper','setWallpaperMotion','setModel','clearHistory','capturePage','clearPage','ask','cancelAi','clearChat','checkOllama','openBookmark','openSource','downloadCancel','dismissNotice']);
contextBridge.exposeInMainWorld('kernova', Object.freeze({
  getState: () => ipcRenderer.invoke('kernova:state'),
  command: (action, payload) => actions.has(action) ? ipcRenderer.invoke('kernova:command', action, payload) : Promise.resolve({ok:false,error:'Unknown command.'}),
  viewport: bounds => ipcRenderer.send('kernova:viewport', bounds),
  onState: callback => {
    const listener = (_event, state) => callback(state);
    ipcRenderer.on('kernova:state', listener);
    return () => ipcRenderer.removeListener('kernova:state', listener);
  },
  onShortcut: callback => {
    const listener = (_event, name) => callback(name);
    ipcRenderer.on('kernova:shortcut', listener);
    return () => ipcRenderer.removeListener('kernova:shortcut', listener);
  },
}));
