'use strict';

// Run with Electron in an interactive desktop session. Use a disposable profile.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const files = require('node:fs/promises');
const { createServer } = require('node:http');
const os = require('node:os');
const path = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');
const { app, BrowserWindow, dialog, Menu, webContents } = require('electron');

const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'kernova-native-'));
app.setPath('userData', profile);
const requests = [];
const choices = [];
const prompts = [];
let chatRequests = 0;
const offline = process.env.KERNOVA_TEST_OFFLINE_OLLAMA === '1';
const realFetch = globalThis.fetch;
globalThis.fetch = (...args) => {
  if (args[0] === 'http://127.0.0.1:11434/api/chat') chatRequests++;
  if (offline && args[0] === 'http://127.0.0.1:11434/api/tags') {
    return Promise.reject(new TypeError('Simulated unavailable Ollama service'));
  }
  return realFetch(...args);
};
const realPrompt = dialog.showMessageBoxSync;
dialog.showMessageBoxSync = (owner, options) => {
  if (options.title !== 'Unsaved changes') return realPrompt(owner, options);
  prompts.push(options.message);
  assert.ok(choices.length, 'Unexpected beforeunload prompt');
  return choices.shift();
};

const server = createServer(async (request, response) => {
  let body = '';
  for await (const chunk of request) body += chunk;
  requests.push({ url: request.url, method: request.method, referrer: request.headers.referer, body });
  if (request.url.startsWith('/download')) {
    response.writeHead(200, { 'Content-Type': 'application/octet-stream', 'Content-Disposition': 'attachment; filename="kernova-fixture.txt"' });
    response.end('KERNOVA download fixture');
    return;
  }
  response.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  if (request.url.split('?')[0] !== '/fixture') {
    response.end(`<title>${request.url.slice(1)}</title><main><h1>Destination page</h1><input id="destination"></main>`);
    return;
  }
  response.end(`<!doctype html><title>Native fixture</title>
    <style>a, input, button { display: block; margin: 8px; width: 180px; height: 24px; }</style>
    <main><h1>Native fixture</h1><p>The test observatory is called Mint Harbor.</p>
    <a id="banner" target="_blank" href="/banner"><img alt="Open banner"></a>
    <a id="restricted" target="_blank" href="mailto:fixture@example.test">Blocked protocol</a>
    <button id="opener" onclick="window.open('/opener', 'fixture')">Open with opener</button>
    <form method="post" target="_blank" action="/post"><input type="hidden" name="message" value="popup body"><button id="post">POST</button></form>
    <input id="draft"><a id="download" href="/download">Download</a></main>
    <script>
      window.addEventListener('beforeunload', event => {
        if (document.querySelector('#draft').value) { event.preventDefault(); event.returnValue = true; }
      });
    </script>`);
});

async function until(read, label, timeout = 12000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await read();
    if (value) return value;
    await delay(30);
  }
  assert.fail(`Timed out waiting for ${label}`);
}

async function permission(contents, label, expression) {
  return Promise.race([
    contents.executeJavaScript(expression, true),
    delay(5000).then(() => assert.fail(`No response to ${label} permission request`)),
  ]);
}

async function run() {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  const fixture = `${base}/fixture`;
  require('../main.cjs');
  const win = await until(() => BrowserWindow.getAllWindows().find(window => window.isVisible()), 'native window');
  const shell = win.webContents;
  const exec = code => shell.executeJavaScript(code);
  const state = () => exec('window.kernova.getState()');
  const command = (action, payload) => exec(`window.kernova.command(${JSON.stringify(action)}, ${JSON.stringify(payload ?? {})})`);
  const shellClick = selector => exec(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const tabFor = async url => (await state()).tabs.find(tab => tab.url === url);
  const contentsAt = url => webContents.getAllWebContents().find(contents => contents.getURL() === url);
  async function loaded(url) {
    await until(async () => {
      const tab = await tabFor(url);
      return tab && !tab.loading && !tab.error && contentsAt(url);
    }, `native page ${url}`);
    return contentsAt(url);
  }
  function click(contents, selector) {
    return contents.executeJavaScript(`document.querySelector(${JSON.stringify(selector)}).click()`, true);
  }
  assert.equal(app.commandLine.hasSwitch('no-sandbox'), false);
  assert.equal(shell.getLastWebPreferences().sandbox, true);
  await until(async () => (await state()).tabs.length === 1, 'initial tab');
  assert.equal((await state()).panelOpen, false);
  await shellClick('#choose-wallpaper');
  for (const scene of ['space', 'city', 'nature']) {
    await shellClick(`#wallpaper-picker [data-wallpaper="${scene}"]`);
    await until(() => exec(`document.querySelector('#home-view').dataset.wallpaper === "${scene}"`), `${scene} selection`);
    const source = await exec(`(async () => {
      const photo = document.querySelector('.wallpaper-photo');
      const css = getComputedStyle(photo).backgroundImage;
      const image = new Image();
      image.src = css.slice(5, -2);
      await image.decode();
      return { path: new URL(image.src).pathname, width: image.naturalWidth, boxWidth: photo.clientWidth };
    })()`);
    assert.equal(source.path, `/assets/wallpapers/${scene}.jpg`);
    assert.ok(source.width >= 1920 && source.boxWidth > 300);
  }
  const wallpaperFrame = () => exec("getComputedStyle(document.querySelector('.wallpaper-photo')).transform");
  const firstFrame = await wallpaperFrame();
  await until(async () => (await wallpaperFrame()) !== firstFrame, 'photograph motion');
  await shellClick('#wallpaper-motion');
  await until(() => exec("document.querySelector('.wallpaper-photo').getAnimations()[0]?.playState === 'paused'"), 'wallpaper paused');
  await delay(50);
  const pausedFrame = await wallpaperFrame();
  await delay(150);
  assert.equal(await wallpaperFrame(), pausedFrame);
  assert.equal((await command('setWallpaper', { wallpaper: 'file:///secret' })).ok, false);
  await exec("document.querySelector('#wallpaper-motion').dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', bubbles:true}))");
  assert.equal(await exec("document.querySelector('#wallpaper-picker').hidden && document.activeElement.id === 'choose-wallpaper'"), true);
  console.log('PASS native wallpaper picker, local photo decoding, motion pause and restricted settings');
  await shellClick('#choose-wallpaper');
  await shellClick('#wallpaper-picker [data-mode="light"]');
  await until(() => exec("document.documentElement.dataset.theme === 'light'"), 'picker light theme');
  await shellClick('#accent-grid [aria-label="Violet"]');
  await until(async () => (await state()).settings.accent === '#8868ad', 'picker accent');
  await shellClick('#wallpaper-picker [data-mode="device"]');
  await until(async () => (await state()).settings.theme === 'device', 'device theme');
  assert.equal(await exec("document.querySelectorAll('#accent-grid button').length"), 15);
  assert.equal((await command('setAccent', {color:'url(https://invalid/)'})).ok, false);
  assert.equal((await command('openAssistantTerminal', {provider:'unlisted'})).ok, false);
  await exec("document.querySelector('#custom-colour').value='#8081fe'; document.querySelector('#custom-colour').dispatchEvent(new Event('change'))");
  await until(async () => (await state()).settings.accent === '#8081fe', 'custom colour');
  await shellClick('#choose-wallpaper');
  console.log('PASS appearance modes, swatches, custom colour, and assistant allowlist');
  await exec('document.activeElement.blur()');
  for (const selector of ['#choose-wallpaper', '#toggle-ai']) {
    const point = await exec(`(() => {
      const button = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();
      return { x: Math.round(button.x + button.width / 2), y: Math.round(button.y + button.height / 2) };
    })()`);
    shell.sendInputEvent({ type: 'mouseMove', ...point });
    const glow = () => exec(`(() => {
      const style = getComputedStyle(document.querySelector(${JSON.stringify(selector)}), '::before');
      return { opacity: Number(style.opacity), angle: style.getPropertyValue('--control-glow-angle') };
    })()`);
    await until(async () => (await glow()).opacity > 0.5, `${selector} hover glow`);
    const frame = await glow();
    await until(async () => (await glow()).angle !== frame.angle, `${selector} moving glow`);
    shell.sendInputEvent({ type: 'mouseMove', x: 40, y: 120 });
    await until(async () => (await glow()).opacity === 0, `${selector} hover exit`);
  }
  console.log('PASS native hover glow for wallpaper and AI controls');
  if (process.platform === 'win32') {
    await until(() => exec(`(() => {
      const overlay = navigator.windowControlsOverlay;
      const button = document.querySelector('#new-tab').getBoundingClientRect();
      return overlay?.visible && button.right <= overlay.getTitlebarAreaRect().right;
    })()`), 'tab controls beside Windows caption buttons');
  }
  await shellClick('#home-bookmarks');
  await until(() => exec("!document.querySelector('#side-panel').hidden && !document.querySelector('#panel-saved').hidden"), 'new-tab bookmarks shortcut');
  await shellClick('#close-panel');
  await until(async () => !(await state()).panelOpen, 'sidebar closed');
  await shellClick('#toggle-ai');
  await until(async () => (await state()).panelOpen, 'Ask panel open');
  const beforeDraft = chatRequests;
  await shellClick('[data-prompt]');
  assert.deepEqual(await exec(`(() => {
    const input = document.querySelector('#ask-input');
    return [input.value, input.value.slice(input.selectionStart, input.selectionEnd), document.activeElement === input];
  })()`), ['Explain [topic] in simple terms.', '[topic]', true]);
  assert.equal(chatRequests, beforeDraft);
  assert.equal((await state()).ai.context, null);
  assert.equal(await exec("[...document.querySelectorAll('[data-prompt]')].every(button => button.disabled)"), true);
  await exec("const input = document.querySelector('#ask-input'); input.value = ''; input.dispatchEvent(new Event('input'));");
  await shellClick('#close-panel');
  await until(() => exec("document.activeElement.id === 'toggle-ai' && document.querySelector('#side-panel').hidden"), 'focus returned to the sidebar toggle');
  console.log('PASS sidebar prompt starts an editable draft and keeps attachment and inference explicit');
  if (offline) {
    await until(async () => (await state()).ai.error?.includes('Start Ollama'), 'offline Ollama state');
    assert.equal((await state()).ai.connected, false);
  }
  assert.equal((await command('navigate', { value: fixture })).ok, true);
  const page = await loaded(fixture);
  const selected = (await state()).activeTabId;
  const properties = contents => {
    const prefs = contents.getLastWebPreferences();
    assert.equal(prefs.sandbox, true);
    assert.equal(prefs.contextIsolation, true);
    assert.equal(prefs.webSecurity, true);
    assert.equal(prefs.nodeIntegration, false);
    assert.equal(prefs.preload, undefined);
    assert.notEqual(contents.session, shell.session);
  };
  properties(page);
  assert.equal(await page.executeJavaScript('typeof window.kernova'), 'undefined');

  await click(page, '#banner');
  const banner = await loaded(`${base}/banner`);
  properties(banner);
  assert.equal(banner.session, page.session);
  assert.equal((await state()).activeTabId, (await tabFor(`${base}/banner`)).id);
  assert.equal(requests.find(item => item.url === '/banner').referrer, fixture);
  await until(() => banner.isFocused(), 'foreground popup focus');
  await command('closeTab', { id: (await state()).activeTabId });
  assert.equal((await state()).activeTabId, selected);
  await until(() => page.isFocused(), 'focus restored after tab closure');

  const initialCount = (await state()).tabs.length;
  await click(page, '#restricted');
  await until(async () => (await state()).notice?.includes('cannot open'), 'restricted popup blocked');
  assert.equal((await state()).tabs.length, initialCount);
  await command('dismissNotice');
  await click(page, '#opener');
  const opener = await loaded(`${base}/opener`);
  assert.equal(await opener.executeJavaScript('window.opener?.location.pathname'), '/fixture');
  await command('closeTab', { id: (await state()).activeTabId });
  await click(page, '#post');
  await loaded(`${base}/post`);
  assert.deepEqual(requests.find(item => item.url === '/post'), {
    url: '/post', method: 'POST', referrer: fixture, body: 'message=popup+body',
  });
  await command('closeTab', { id: (await state()).activeTabId });
  assert.equal(BrowserWindow.getAllWindows().length, 1);
  console.log('PASS native foreground banner, POST, referrer, opener and focus checks');

  await click(page, '#draft');
  await page.executeJavaScript("document.querySelector('#draft').value = 'unsaved edit'");
  await command('capturePage');
  choices.push(0);
  await command('closeTab', { id: selected });
  assert.equal(prompts.length, 1);
  assert.equal((await state()).activeTabId, selected);
  assert.equal((await state()).ai.context.url, fixture);
  assert.equal(contentsAt(fixture), page);
  assert.equal(await page.executeJavaScript("document.querySelector('#draft').value"), 'unsaved edit');
  choices.push(1);
  await command('closeTab', { id: selected });
  assert.equal(prompts.length, 2);
  assert.equal(page.isDestroyed(), true);
  assert.equal((await state()).ai.context, null);
  console.log('PASS native tab close Stay and Leave preserve or remove the same view and attachment');

  await command('navigate', { value: fixture });
  const dirty = await loaded(fixture);
  await click(dirty, '#draft');
  await dirty.executeJavaScript("document.querySelector('#draft').value = 'keep this draft'");
  const cleanUrl = `${base}/clean`;
  await command('newTab', { url: cleanUrl });
  const clean = await loaded(cleanUrl);
  const beforeQuit = await state();
  choices.push(0);
  win.close();
  await until(() => prompts.length === 3, 'shutdown prompt on background dirty tab');
  await until(async () => (await command('setTheme', { theme: 'light' })).ok, 'shutdown cancellation');
  assert.equal((await state()).activeTabId, beforeQuit.activeTabId);
  assert.deepEqual((await state()).tabs.map(tab => tab.id), beforeQuit.tabs.map(tab => tab.id));
  assert.equal(clean.isDestroyed(), false);
  assert.equal(dirty.isDestroyed(), false);
  assert.equal(await dirty.executeJavaScript("document.querySelector('#draft').value"), 'keep this draft');
  console.log('PASS native cancelled shutdown retains both live tabs, selection and dirty form');

  await browse({ base, win, shell, clean, dirty, fixture, click, command, state, exec, shellClick, loaded });
  assert.equal(choices.length, 0);
}

async function browse(driver) {
  const { base, win, command, state, clean, exec, shellClick, loaded } = driver;
  const cleanId = (await state()).activeTabId;
  await command('toggleBookmark');
  assert.equal((await state()).bookmarks[0].url, clean.getURL());
  await until(() => exec("Boolean(document.querySelector('#bookmark-strip .bookmark-shortcut'))"), 'saved site in bookmarks bar');
  await exec("document.querySelector('#bookmark-bar').style.width='125px'");
  await until(() => exec("!document.querySelector('#bookmark-more').hidden && document.querySelector('#bookmark-strip button').hidden"), 'bookmarks overflow');
  await exec("document.querySelector('#bookmark-bar').style.removeProperty('width')");
  await until(() => exec("document.querySelector('#bookmark-more').hidden && !document.querySelector('#bookmark-strip button').hidden"), 'bookmarks resize');
  await shellClick('#all-bookmarks');
  await until(() => exec("!document.querySelector('#panel-saved').hidden"), 'all bookmarks');
  await shellClick('#close-panel');
  assert.ok((await state()).history.some(item => item.url === clean.getURL()));

  const cleanUrl = clean.getURL();
  const nextUrl = `${base}/second`;
  await command('navigate', { value: nextUrl });
  assert.equal(await loaded(nextUrl), clean);
  await command('back');
  assert.equal(await loaded(cleanUrl), clean);
  await command('forward');
  assert.equal(await loaded(nextUrl), clean);
  const visits = requests.filter(item => item.url === '/second').length;
  await command('reload');
  await until(() => requests.filter(item => item.url === '/second').length > visits, 'reload HTTP request');
  await loaded(nextUrl);
  const view = win.contentView.children.find(child => child.webContents === clean);
  await shellClick('#toggle-ai');
  await until(async () => (await state()).panelOpen, 'sidebar shown for bounds checks');
  async function matchingBounds() {
    const slot = await exec(`(() => {
      const rect = document.getElementById('page-slot').getBoundingClientRect();
      return { x: Math.round(rect.x), y: Math.round(rect.y), width: Math.floor(rect.width), height: Math.floor(rect.height) };
    })()`);
    const bounds = view.getBounds();
    return Object.keys(bounds).every(key => bounds[key] === slot[key]) && bounds;
  }
  const beforeResize = await until(matchingBounds, 'aligned page and sidebar');
  await shellClick('#toggle-ai');
  await until(async () => {
    const bounds = await matchingBounds();
    return bounds && bounds.width > beforeResize.width;
  }, 'expanded page with closed sidebar');
  win.setSize(1100, 750);
  await shellClick('#toggle-ai');
  await until(async () => {
    const bounds = await matchingBounds();
    return bounds && bounds.width < beforeResize.width && bounds.height < beforeResize.height;
  }, 'aligned page after resize and sidebar reopen');

  assert.equal(await permission(clean, 'notifications', "Notification.requestPermission()"), 'denied');
  assert.equal(await permission(clean, 'camera', "navigator.permissions.query({name:'camera'}).then(result=>result.state)"), 'denied');
  assert.equal(await permission(clean, 'microphone', "navigator.permissions.query({name:'microphone'}).then(result=>result.state)"), 'denied');
  assert.equal(await permission(clean, 'geolocation', "navigator.permissions.query({name:'geolocation'}).then(result=>result.state)"), 'denied');
  assert.equal(await permission(clean, 'display capture', "navigator.mediaDevices.getDisplayMedia({video:true}).then(()=>false,error=>error.name==='NotAllowedError')"), true);

  const savePath = path.join(profile, 'fixture-download.txt');
  clean.session.once('will-download', (_event, item) => item.setSavePath(savePath));
  clean.downloadURL(`${base}/download?save`);
  await until(async () => (await state()).downloads.some(item => item.state === 'completed'), 'native download');
  assert.equal(fs.readFileSync(savePath, 'utf8'), 'KERNOVA download fixture');
  clean.session.once('will-download', (_event, item) => item.cancel());
  clean.downloadURL(`${base}/download?cancel`);
  await until(async () => (await state()).downloads.some(item => item.state === 'cancelled'), 'native download cancellation');
  console.log('PASS native Back, Forward, Reload, view bounds, sidebar, denied permissions and download save/cancel');

  const searches = [];
  clean.session.webRequest.onBeforeRequest({ urls: ['https://www.google.com/search*', 'https://duckduckgo.com/*'] }, (details, callback) => {
    if (details.resourceType !== 'mainFrame') { callback({}); return; }
    searches.push(details.url);
    callback({ redirectURL: `${base}/search-${searches.length}` });
  });
  const inferenceBeforeSearch = chatRequests;
  await command('setSearchEngine', { engine: 'google' });
  await exec("document.querySelector('#address').value = 'kernova ordinary address search'; document.querySelector('#address-form').requestSubmit()");
  await loaded(`${base}/search-1`);
  await command('newTab');
  await command('setSearchEngine', { engine: 'duckduckgo' });
  await exec("document.querySelector('#home-search').value = 'kernova ordinary new tab search'; document.querySelector('#home-search-form').requestSubmit()");
  await loaded(`${base}/search-2`);
  assert.deepEqual(searches.map(url => [new URL(url).hostname, new URL(url).searchParams.get('q')]), [
    ['www.google.com', 'kernova ordinary address search'], ['duckduckgo.com', 'kernova ordinary new tab search'],
  ]);
  await command('capturePage');
  await command('clearPage');
  assert.equal(chatRequests, inferenceBeforeSearch);
  if (offline) {
    assert.equal((await command('ask', { message: 'This must stay local to the app.' })).ok, false);
    assert.equal(chatRequests, 0);
    console.log('PASS native browsing and search with a simulated unreachable Ollama service');
  }
  console.log('PASS Google address search, DuckDuckGo new-tab search, navigation and capture generated zero inference requests');

  if (process.env.KERNOVA_TEST_LIVE_OLLAMA === '1') await liveOllama(driver);
  await command('activateTab', { id: cleanId });
  const expected = (await state()).settings;
  choices.push(1);
  const closed = new Promise(resolve => win.once('closed', resolve));
  // The application menu's Quit role calls app.quit() through this same path.
  assert.ok(Menu.getApplicationMenu().items[0].submenu);
  const rename = files.rename;
  let releaseWrite;
  const queued = new Promise(resolve => { releaseWrite = resolve; });
  let writing = false;
  files.rename = async (...args) => {
    writing = true;
    await queued;
    return rename(...args);
  };
  try {
    await command('setSearchEngine', { engine: 'google' });
    await until(() => writing, 'pending settings write');
    app.quit();
    await until(() => clean.isDestroyed(), 'shutdown commit');
    win.close();
    assert.equal(win.isDestroyed(), false, 'repeated close must wait for the write');
  } finally {
    releaseWrite();
    files.rename = rename;
  }
  await closed;
  const stored = JSON.parse(fs.readFileSync(path.join(profile, 'browser-state.json'), 'utf8'));
  assert.equal(stored.settings.searchEngine, 'google');
  assert.equal(stored.settings.theme, expected.theme);
  assert.equal(stored.settings.wallpaper, 'nature');
  assert.equal(stored.settings.animateWallpaper, false);
  assert.ok(stored.bookmarks.length);
  assert.ok(stored.history.length);
  console.log('PASS native confirmed Quit and persisted settings, bookmarks and history');
}

async function liveOllama({ base, command, state, exec, shellClick, loaded }) {
  const models = await until(async () => {
    const { ai } = await state();
    return ai.models.length && ai.models;
  }, 'installed local Ollama model list');
  const model = process.env.KERNOVA_TEST_OLLAMA_MODEL || models[0];
  assert.ok(models.includes(model));
  assert.equal((await command('setModel', { model })).ok, true);
  const source = `${base}/fixture?ai=1`;
  await command('newTab', { url: source });
  const sourceView = await loaded(source);
  await until(async () =>
    await exec("!document.querySelector('#panel-ask').hidden && !document.querySelector('#capture-page').disabled") &&
    await sourceView.executeJavaScript('innerWidth > 0 && innerHeight > 0'),
    'page capture control and visible source view');
  await shellClick('#capture-page');
  await until(async () => (await state()).ai.context?.url === source, 'explicit live page attachment');
  await until(() => exec(`(() => {
    const context = document.querySelector('.ask-input-wrap #page-context');
    return !context.hidden && context.querySelector('#context-url').textContent === 'Native fixture';
  })()`), 'source shown in the composer');
  const before = chatRequests;
  async function ask(question) {
    await exec(`(() => {
      const input=document.querySelector('#ask-input');
      input.value=${JSON.stringify(question)};
      input.dispatchEvent(new Event('input'));
      document.querySelector('#ask-form').requestSubmit();
    })()`);
    await until(async () => (await state()).ai.busy, 'live answer starts');
  }
  await ask('What is the observatory called? Begin with its exact name and [1], then give 12 short suggestions for a visitor.');
  await until(async () => {
    const { ai } = await state();
    return ai.busy && ai.messages.at(-1).role === 'assistant' && ai.messages.at(-1).text;
  }, 'partial live Ollama answer', 75000);
  const duringUrl = `${base}/during-inference`;
  const navigation = await command('navigate', { value: duringUrl });
  assert.equal(navigation.ok, true, navigation.error);
  await loaded(duringUrl);
  assert.equal((await state()).ai.busy, true);
  await until(async () => !(await state()).ai.busy, 'live stream completion', 95000);
  const { ai } = await state();
  assert.equal(ai.error, null);
  assert.equal(ai.context, null);
  assert.match(ai.messages.at(-1).text, /Mint Harbor/i);
  assert.deepEqual(ai.messages.at(-1).source, { title: 'Native fixture', url: source });
  await shellClick('.message-source');
  await loaded(source);
  assert.equal((await state()).ai.context, null);
  assert.equal(chatRequests, before + 1);

  await ask('Write an extended, numbered list of 150 suggestions about gardening.');
  await until(() => chatRequests === before + 2, 'second live inference request');
  await shellClick('#send-ask');
  await until(async () => (await state()).ai.error === 'Answer stopped.' && !(await state()).ai.busy, 'Stop in the native sidebar');
  const { chat } = require('../lib/ollama.cjs');
  await assert.rejects(chat({
    model: 'kernova-native-fixture-missing:latest',
    messages: [{ role: 'user', content: 'This local model should be absent.' }],
  }), { code: 'MODEL_NOT_FOUND' });
  console.log(`PASS real Ollama ${model} stream, concurrent browsing, retained source, internal source opening, Stop and real missing-model response`);
}

// Hold process exit until the shutdown assertions have run.
let finished = false;
app.on('will-quit', event => { if (!finished) event.preventDefault(); });
const watchdog = setTimeout(() => { console.error('Native acceptance exceeded its deadline'); app.exit(1); }, 240000);
run().then(() => {
  console.log(`PASS native ${process.platform}/${process.arch} desktop checks, Electron ${process.versions.electron}; ${chatRequests} Ollama chat requests`);
  finished = true;
  clearTimeout(watchdog);
  server.close();
  app.quit();
}, error => {
  console.error(error);
  app.exit(1);
});
