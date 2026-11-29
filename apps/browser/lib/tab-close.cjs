'use strict';

// Electron 45 reports the native beforeunload result through this internal event
// before it commits to unloading. Keep the window-close check reversible until
// every tab has approved. Page.close dispatches even when there are no handlers.
const BEFORE_UNLOAD = '-before-unload-fired';

function requestTabClose(contents) {
  if (contents.isDestroyed()) return Promise.resolve(true);
  return new Promise((resolve, reject) => {
    const finish = (closed, error) => {
      contents.removeListener(BEFORE_UNLOAD, checked);
      contents.removeListener('destroyed', destroyed);
      if (error) reject(error);
      else resolve(closed);
    };
    const checked = (event, proceed) => {
      if (proceed) return;
      event.preventDefault();
      finish(false);
    };
    const destroyed = () => finish(true);
    contents.on(BEFORE_UNLOAD, checked);
    contents.once('destroyed', destroyed);
    try { contents.close({ waitForBeforeUnload: true }); }
    catch (error) { finish(false, error); }
  });
}

async function canCloseTab(contents) {
  if (contents.isDestroyed() || contents.isCrashed() || !contents.getURL()) return true;
  const inspected = contents.debugger;
  inspected.attach('1.3');
  try {
    return await new Promise((resolve, reject) => {
      const finish = (choice, error) => {
        contents.removeListener(BEFORE_UNLOAD, checked);
        contents.removeListener('destroyed', destroyed);
        contents.removeListener('render-process-gone', destroyed);
        inspected.removeListener('detach', detached);
        if (error) reject(error);
        else resolve(choice);
      };
      const checked = (event, proceed) => {
        event.preventDefault();
        finish(proceed);
      };
      const destroyed = () => finish(true);
      const detached = () => finish(false, new Error('The tab could not confirm it is safe to close.'));
      contents.once(BEFORE_UNLOAD, checked);
      contents.once('destroyed', destroyed);
      contents.once('render-process-gone', destroyed);
      inspected.once('detach', detached);
      // Leave the Page domain disabled so Electron still owns the native dialog.
      inspected.sendCommand('Page.close').catch(error => finish(false, error));
    });
  } finally {
    if (!contents.isDestroyed() && inspected.isAttached()) inspected.detach();
  }
}

module.exports = { requestTabClose, canCloseTab };
