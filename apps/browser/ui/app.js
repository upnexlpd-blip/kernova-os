(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  const ui = Object.fromEntries([
    'browser-body', 'tabs', 'new-tab', 'go-back', 'go-forward', 'reload',
    'reload-symbol', 'address-form', 'address', 'address-symbol', 'bookmark-page',
    'toggle-ai', 'open-settings', 'notice', 'notice-text', 'dismiss-notice',
    'page-slot', 'home-view', 'home-search-form', 'home-search', 'home-bookmarks',
    'wallpaper-tools', 'wallpaper-picker', 'wallpaper-motion', 'choose-wallpaper',
    'page-error', 'page-error-message', 'page-error-url', 'retry-page', 'bridge-error',
    'side-panel', 'close-panel', 'model-badge', 'model-badge-text', 'model-local-label', 'ai-status-dot',
    'clear-chat', 'ai-offline', 'ai-offline-title', 'ai-offline-copy', 'check-ollama',
    'page-context', 'clear-page', 'context-url', 'context-size',
    'messages', 'chat-empty', 'message-list', 'ai-working', 'ai-error', 'ask-form',
    'capture-page', 'ask-input', 'send-ask', 'send-symbol', 'bookmarks-list',
    'bookmarks-empty', 'history-count', 'clear-history', 'history-list', 'history-empty',
    'search-engine', 'theme-dark', 'theme-light', 'settings-ai-status', 'model-select',
    'model-help', 'settings-check-ollama', 'downloads', 'download-list',
  ].map((id) => [id, byId(id)]));

  const bridge = window.kernova;
  let state = null;
  let selectedPanel = 'ask';
  let previousActiveId = null;
  let localNotice = '';
  let viewportFrame = null;
  let lastViewport = '';
  let asking = false;
  let capturing = false;
  let followMessages = true;
  let messageSignature = '';
  let bookmarksSignature = '';
  let historySignature = '';
  let modelsSignature = '';
  let eventRevision = 0;
  const tabNodes = new Map();
  const messageNodes = new Map();
  const downloadNodes = new Map();
  const panelButtons = [...document.querySelectorAll('[data-panel]')];
  const promptStarters = [...document.querySelectorAll('[data-prompt]')];
  const wallpaperButtons = [...ui['wallpaper-picker'].querySelectorAll('[data-wallpaper]')];
  const systemDark = matchMedia('(prefers-color-scheme: dark)');
  const modeButtons = [...document.querySelectorAll('[data-mode]')];
  const accentGrid = byId('accent-grid');
  const customColour = byId('custom-colour');
  const colours = [
    ['Sky', '#2765ca'], ['Graphite', '#667078'], ['Denim', '#526fa4'], ['Slate', '#626e8a'],
    ['Mist', '#647e82'], ['Teal', '#008b82'], ['Leaf', '#4e8839'], ['KERNOVA green', ''],
    ['Gold', '#ac8610'], ['Amber', '#b76420'], ['Clay', '#926c57'], ['Rose', '#b7516b'],
    ['Dusty rose', '#936c72'], ['Orchid', '#a35b9a'], ['Violet', '#8868ad'],
  ];
  for (const [name, colour] of colours) {
    const tile = document.createElement('button');
    tile.type = 'button';
    tile.className = 'colour-tile';
    tile.title = name;
    tile.setAttribute('aria-label', name);
    tile.dataset.colour = colour;
    tile.style.setProperty('--tile', colour || '#6d8267');
    tile.append(element('span', 'colour-disc'));
    tile.addEventListener('click', () => void command('setAccent', {color:colour || null}));
    accentGrid.insertBefore(tile, customColour.parentElement);
  }
  for (const button of modeButtons) {
    button.addEventListener('click', () => void command('setTheme', {theme:button.dataset.mode}));
  }
  customColour.addEventListener('change', () => void command('setAccent', {color:customColour.value}));
  systemDark.addEventListener('change', () => { if (state) renderSettings(); });
  for (const button of document.querySelectorAll('[data-assistant]')) {
    button.addEventListener('click', () => void command('openAssistantTerminal', {provider:button.dataset.assistant}));
  }
  const svgNamespace = 'http://www.w3.org/2000/svg';

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function icon(name, className = 'icon') {
    const svg = document.createElementNS(svgNamespace, 'svg');
    svg.setAttribute('class', className);
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS(svgNamespace, 'use');
    use.setAttribute('href', `#i-${name}`);
    svg.append(use);
    return svg;
  }

  function activeTab() {
    return state?.tabs?.find((tab) => tab.id === state.activeTabId) || null;
  }

  function isWebPage(tab) {
    return Boolean(tab?.url && /^https?:\/\//i.test(tab.url));
  }

  function displayHost(value) {
    try {
      return new URL(value).hostname.replace(/^www\./, '');
    } catch {
      return String(value || '');
    }
  }

  function formatBytes(value) {
    const bytes = Math.max(0, Number(value) || 0);
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`;
  }

  async function command(action, payload) {
    if (!bridge || typeof bridge.command !== 'function') return { ok: false };
    try {
      const result = await bridge.command(action, payload);
      if (!result?.ok) {
        localNotice = result?.error || 'This action could not be completed. Please try again.';
        renderNotice();
      }
      return result || { ok: false };
    } catch (error) {
      localNotice = error instanceof Error ? error.message : 'The browser could not complete this action.';
      renderNotice();
      return { ok: false, error: localNotice };
    }
  }

  function navigate(value) {
    const text = String(value || '').trim();
    if (!text) return;
    localNotice = '';
    renderNotice();
    void command('navigate', { value: text });
  }

  function focusAddress() {
    ui.address.focus();
    ui.address.select();
  }

  function reportViewport() {
    viewportFrame = null;
    if (!bridge || typeof bridge.viewport !== 'function') return;
    const tab = activeTab();
    const rect = ui['page-slot'].getBoundingClientRect();
    const visible = Boolean(tab?.url && !tab.error);
    const bounds = visible ? {
      x: Math.round(rect.x),
      y: Math.round(rect.y),
      width: Math.max(0, Math.floor(rect.width)),
      height: Math.max(0, Math.floor(rect.height)),
    } : { x: 0, y: 0, width: 0, height: 0 };
    const serialized = JSON.stringify(bounds);
    if (serialized !== lastViewport) {
      lastViewport = serialized;
      bridge.viewport(bounds);
    }
  }

  function scheduleViewport() {
    if (viewportFrame === null) viewportFrame = requestAnimationFrame(reportViewport);
  }

  function renderNotice() {
    const message = localNotice || state?.notice || '';
    ui.notice.hidden = !message;
    ui['notice-text'].textContent = message;
    scheduleViewport();
  }

  function selectPanel(name, open = true) {
    if (!['ask', 'saved', 'history', 'settings'].includes(name)) return;
    selectedPanel = name;
    renderPanel();
    if (open && state && !state.panelOpen) void command('setPanelOpen', { open: true });
    if (name === 'ask') requestAnimationFrame(scrollMessages);
  }

  function renderPanel() {
    const open = Boolean(state?.panelOpen);
    ui['side-panel'].hidden = !open;
    ui['browser-body'].classList.toggle('panel-open', open);
    ui['toggle-ai'].setAttribute('aria-pressed', String(open));
    ui['toggle-ai'].setAttribute('aria-label', open ? 'Close sidebar' : 'Open AI sidebar');
    for (const button of panelButtons) {
      const selected = button.dataset.panel === selectedPanel;
      button.setAttribute('aria-selected', String(selected));
      button.tabIndex = selected ? 0 : -1;
      byId(`panel-${button.dataset.panel}`).hidden = !selected;
    }
    scheduleViewport();
  }

  function createTabNode(tab) {
    const wrapper = element('div', 'browser-tab');
    wrapper.setAttribute('role', 'presentation');
    const activate = element('button', 'tab-activate');
    activate.type = 'button';
    activate.setAttribute('role', 'tab');
    const indicator = element('span', 'tab-indicator');
    const title = element('span', 'tab-title');
    activate.append(indicator, title);
    activate.addEventListener('click', () => void command('activateTab', { id: tab.id }));
    activate.addEventListener('auxclick', (event) => {
      if (event.button === 1) {
        event.preventDefault();
        void command('closeTab', { id: tab.id });
      }
    });
    const close = element('button', 'tab-close');
    close.type = 'button';
    close.append(icon('close'));
    close.addEventListener('click', () => void command('closeTab', { id: tab.id }));
    wrapper.append(activate, close);
    return { wrapper, activate, indicator, title, close, indicatorKey: '' };
  }

  function renderTabs() {
    const ids = new Set(state.tabs.map((tab) => tab.id));
    for (const [id, nodes] of tabNodes) {
      if (!ids.has(id)) {
        nodes.wrapper.remove();
        tabNodes.delete(id);
      }
    }
    ui.tabs.querySelector('.starting-label')?.remove();
    state.tabs.forEach((tab, index) => {
      let nodes = tabNodes.get(tab.id);
      if (!nodes) {
        nodes = createTabNode(tab);
        tabNodes.set(tab.id, nodes);
      }
      if (ui.tabs.children[index] !== nodes.wrapper) ui.tabs.insertBefore(nodes.wrapper, ui.tabs.children[index] || null);
      const active = tab.id === state.activeTabId;
      const title = String(tab.title || (tab.url ? displayHost(tab.url) : 'New tab'));
      nodes.wrapper.classList.toggle('active', active);
      nodes.activate.setAttribute('aria-selected', String(active));
      nodes.activate.setAttribute('aria-label', `${title}${tab.loading ? ', loading' : ''}`);
      nodes.activate.title = tab.url ? `${title}\n${tab.url}` : title;
      nodes.activate.tabIndex = active ? 0 : -1;
      nodes.title.textContent = title;
      nodes.close.setAttribute('aria-label', `Close ${title}`);
      nodes.close.title = `Close ${title}`;
      const indicatorKey = tab.loading ? 'loading' : tab.url ? 'globe' : 'kernova';
      if (nodes.indicatorKey !== indicatorKey) {
        nodes.indicatorKey = indicatorKey;
        nodes.indicator.replaceChildren(indicatorKey === 'loading' ? element('span', 'tab-spinner') : icon(indicatorKey, indicatorKey === 'kernova' ? 'brand-mark' : 'icon'));
      }
    });
  }

  function renderNavigation(tab, activeChanged) {
    ui['go-back'].disabled = !tab?.canGoBack;
    ui['go-forward'].disabled = !tab?.canGoForward;
    ui.reload.disabled = !tab?.url;
    ui['reload-symbol'].setAttribute('href', tab?.loading ? '#i-close' : '#i-reload');
    ui.reload.setAttribute('aria-label', tab?.loading ? 'Stop loading page' : 'Reload page');
    ui.reload.title = tab?.loading ? 'Stop loading (Esc)' : 'Reload (Ctrl+R)';
    if (activeChanged || document.activeElement !== ui.address) ui.address.value = tab?.url || '';
    ui['address-symbol'].setAttribute('href', !tab?.url ? '#i-search' : /^https:\/\//i.test(tab.url) ? '#i-lock' : '#i-globe');
    const bookmarked = Boolean(tab?.url && state.bookmarks.some((item) => item.url === tab.url));
    ui['bookmark-page'].disabled = !isWebPage(tab);
    ui['bookmark-page'].classList.toggle('active', bookmarked);
    ui['bookmark-page'].setAttribute('aria-pressed', String(bookmarked));
    ui['bookmark-page'].setAttribute('aria-label', bookmarked ? 'Remove this bookmark' : 'Bookmark this page');
    ui['bookmark-page'].title = bookmarked ? 'Remove bookmark (Ctrl+D)' : 'Bookmark page (Ctrl+D)';
    ui['home-view'].hidden = Boolean(tab?.url);
    if (tab?.url && !ui['wallpaper-picker'].hidden) toggleWallpaperPicker(false);
    ui['page-error'].hidden = !tab?.error;
    ui['page-error-message'].textContent = tab?.error || '';
    ui['page-error-url'].textContent = tab?.url || '';
    ui['home-search'].placeholder = `Search ${state.settings.searchEngine === 'duckduckgo' ? 'DuckDuckGo' : 'Google'} or enter a URL`;
  }

  function scrollMessages() {
    if (followMessages && selectedPanel === 'ask') ui.messages.scrollTop = ui.messages.scrollHeight;
  }

  function renderMessages(ai) {
    const nextSignature = JSON.stringify(ai.messages);
    if (nextSignature === messageSignature) return;
    messageSignature = nextSignature;
    const ids = new Set(ai.messages.map((message) => message.id));
    for (const [id, nodes] of messageNodes) {
      if (!ids.has(id)) {
        nodes.article.remove();
        messageNodes.delete(id);
      }
    }
    ai.messages.forEach((message, index) => {
      let nodes = messageNodes.get(message.id);
      if (!nodes) {
        const role = message.role === 'user' ? 'user' : 'assistant';
        const article = element('article', `message ${role}`);
        const header = element('div', 'message-header');
        if (role === 'assistant') header.append(icon('kernova', 'brand-mark'));
        header.append(element('span', '', role === 'user' ? 'YOU' : 'KERNOVA AI'));
        const body = element('p', 'message-body');
        article.append(header, body);
        if (role === 'assistant' && message.source) {
          const { title, url } = message.source;
          const source = element('button', 'context-url message-source', `[1] ${title || displayHost(url)}`);
          source.type = 'button';
          source.title = url;
          source.addEventListener('click', () => void command('openSource', { id: message.id }));
          article.append(source);
        }
        nodes = { article, body };
        messageNodes.set(message.id, nodes);
      }
      if (ui['message-list'].children[index] !== nodes.article) ui['message-list'].insertBefore(nodes.article, ui['message-list'].children[index] || null);
      if (nodes.body.textContent !== message.text) nodes.body.textContent = message.text || '';
      nodes.article.hidden = !message.text;
    });
    ui['chat-empty'].hidden = ai.messages.length > 0;
    requestAnimationFrame(scrollMessages);
  }

  function renderComposer() {
    if (!state) return;
    const ai = state.ai;
    const busy = ai.busy || asking;
    const model = ai.model || state.settings.model;
    const available = Boolean(ai.connected && ai.models.includes(model));
    const hasDraft = Boolean(ui['ask-input'].value.trim());
    for (const starter of promptStarters) starter.disabled = busy || hasDraft;
    ui['send-ask'].disabled = !busy && (!available || !hasDraft);
    ui['send-ask'].classList.toggle('is-stop', busy);
    ui['send-ask'].setAttribute('aria-label', busy ? 'Stop generating answer' : 'Send message');
    ui['send-ask'].title = busy ? 'Stop generating' : available ? 'Send message' : 'Connect an Ollama model in Settings';
    ui['send-symbol'].setAttribute('href', busy ? '#i-stop' : '#i-send');
    const tab = activeTab();
    ui['capture-page'].disabled = capturing || busy || !isWebPage(tab) || Boolean(tab?.loading || tab?.error);
    ui['capture-page'].title = !isWebPage(tab) ? 'Open a webpage to attach its text' : tab.loading ? 'Wait for the page to finish loading' : capturing ? 'Reading the current page…' : 'Read and attach the current page; this does not send a message';
    ui['clear-chat'].hidden = !ai.messages.length && !ai.context;
    ui['clear-chat'].disabled = busy;
    ui['clear-page'].disabled = busy;
  }

  function renderAi() {
    const ai = state.ai;
    const model = ai.model || state.settings.model;
    const available = ai.connected && ai.models.includes(model);
    ui['ai-status-dot'].classList.toggle('connected', Boolean(available));
    ui['ai-status-dot'].classList.toggle('checking', ai.checking);
    ui['model-badge-text'].textContent = ai.checking ? 'Checking Ollama…' : available ? model : ai.connected ? 'Choose a model' : 'Ollama offline';
    ui['model-local-label'].hidden = !available;
    ui['ai-offline'].hidden = Boolean(available);
    ui['ai-offline-title'].textContent = ai.checking ? 'Connecting to Ollama…' : ai.connected ? 'No model available' : 'Ollama is offline';
    ui['ai-offline-copy'].textContent = ai.connected ? 'Install a local model, then refresh the list.' : 'Start Ollama on this computer to send a message.';
    ui['check-ollama'].disabled = ai.checking || ai.busy;
    ui['check-ollama'].textContent = ai.checking ? 'Checking…' : 'Check connection';
    ui['page-context'].hidden = !ai.context;
    if (ai.context) {
      ui['context-url'].textContent = ai.context.title || displayHost(ai.context.url);
      ui['context-url'].title = ai.context.url;
      ui['context-size'].textContent = `Page attached · ${Number(ai.context.characters || 0).toLocaleString('en-US')} characters`;
    }
    renderMessages(ai);
    ui['ai-working'].hidden = !ai.busy;
    const last = ai.messages[ai.messages.length - 1];
    ui['ai-working'].lastElementChild.textContent = last?.role === 'assistant' && last.text ? 'Writing…' : 'Thinking…';
    // The connection card already explains an unavailable local service.
    ui['ai-error'].hidden = !ai.error || (!ai.connected && ai.messages.length === 0);
    ui['ai-error'].textContent = ai.error || '';
    ui['settings-ai-status'].textContent = ai.checking ? 'Checking…' : ai.connected ? 'Connected' : 'Not connected';
    ui['settings-ai-status'].classList.toggle('connected', ai.connected);
    ui['settings-check-ollama'].disabled = ai.checking || ai.busy;
    const modelKey = JSON.stringify(ai.models);
    if (modelKey !== modelsSignature) {
      modelsSignature = modelKey;
      const options = ai.models.length ? ai.models.map((name) => {
        const option = element('option', '', name);
        option.value = name;
        return option;
      }) : [element('option', '', 'No local models found')];
      if (!ai.models.length) options[0].value = '';
      ui['model-select'].replaceChildren(...options);
    }
    ui['model-select'].disabled = !ai.connected || !ai.models.length || ai.busy;
    ui['model-select'].value = ai.models.includes(model) ? model : '';
    ui['model-help'].textContent = !ai.connected ? 'Start Ollama on this computer, then refresh your model list.' : !ai.models.length ? 'Ollama is running. Install a model in Ollama, then refresh this list.' : 'AI replies run through your local Ollama model. Choose the model that fits your computer.';
    renderComposer();
  }

  function makeSavedItem(item, history = false) {
    const button = element('button', 'workspace-item');
    button.type = 'button';
    button.title = `Open inside KERNOVA: ${item.url}`;
    button.append(icon(history ? 'history' : 'bookmark'));
    const copy = element('span', 'workspace-item-copy');
    copy.append(element('strong', '', item.title || displayHost(item.url)), element('span', '', item.url));
    if (history && item.at) {
      const date = new Date(item.at);
      if (!Number.isNaN(date.getTime())) {
        const time = element('time', '', date.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }));
        time.dateTime = date.toISOString();
        copy.append(time);
      }
    }
    button.append(copy);
    button.addEventListener('click', () => {
      if (history) navigate(item.url);
      else void command('openBookmark', { url: item.url });
    });
    return button;
  }

  const bookmarkStrip = byId('bookmark-strip');
  const moreBookmarks = byId('bookmark-more');
  let visibleBookmarks = 0;
  function fitBookmarks() {
    const buttons = [...bookmarkStrip.children];
    moreBookmarks.hidden = true;
    for (const button of buttons) button.hidden = false;
    if (!buttons.length) { visibleBookmarks = 0; return; }
    moreBookmarks.hidden = bookmarkStrip.scrollWidth <= bookmarkStrip.clientWidth;
    const edge = bookmarkStrip.getBoundingClientRect().right;
    visibleBookmarks = buttons.findIndex(button => button.getBoundingClientRect().right > edge + 0.5);
    if (visibleBookmarks < 0) visibleBookmarks = buttons.length;
    for (let i = visibleBookmarks; i < buttons.length; i++) buttons[i].hidden = true;
  }
  const barObserver = new ResizeObserver(() => requestAnimationFrame(fitBookmarks));
  barObserver.observe(byId('bookmark-bar'));
  moreBookmarks.addEventListener('click', () => void command('bookmarksMenu', {from:visibleBookmarks}));
  byId('all-bookmarks').addEventListener('click', () => selectPanel('saved'));
  byId('browser-menu').addEventListener('click', () => void command('browserMenu'));
  function makeShortcut(item) {
    const button = element('button', 'bookmark-shortcut');
    button.type = 'button';
    const host = displayHost(item.url);
    button.title = item.title + '\n' + item.url;
    let mark = element('span', 'bookmark-glyph', host.slice(0, 1).toUpperCase());
    if (item.icon) {
      mark = element('img', 'bookmark-glyph');
      mark.alt = '';
      mark.src = item.icon;
    }
    button.append(mark, element('span', 'label', item.title || host));
    button.addEventListener('click', () => void command('openBookmark', {url:item.url}));
    return button;
  }

  function renderCollections() {
    const bookmarkKey = JSON.stringify(state.bookmarks);
    if (bookmarkKey !== bookmarksSignature) {
      bookmarksSignature = bookmarkKey;
      bookmarkStrip.replaceChildren(...state.bookmarks.map(makeShortcut));
      fitBookmarks();
      ui['bookmarks-list'].replaceChildren(...state.bookmarks.map((item) => makeSavedItem(item)));
    }
    ui['bookmarks-empty'].hidden = state.bookmarks.length > 0;
    const historyKey = JSON.stringify(state.history);
    if (historyKey !== historySignature) {
      historySignature = historyKey;
      ui['history-list'].replaceChildren(...state.history.map((item) => makeSavedItem(item, true)));
    }
    ui['history-empty'].hidden = state.history.length > 0;
    ui['history-count'].textContent = `${state.history.length} ${state.history.length === 1 ? 'page' : 'pages'}`;
    ui['clear-history'].disabled = state.history.length === 0;
  }

  function renderSettings() {
    const mode = state.settings.theme;
    const effective = mode === 'device' ? (systemDark.matches ? 'dark' : 'light') : mode;
    const root = document.documentElement;
    root.dataset.theme = effective;
    for (const button of modeButtons) button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
    const accent = state.settings.accent;
    root.toggleAttribute('data-custom-accent', Boolean(accent));
    if (accent) root.style.setProperty('--chosen-colour', accent);
    else root.style.removeProperty('--chosen-colour');
    let preset = false;
    for (const tile of accentGrid.querySelectorAll('button')) {
      const selected = (tile.dataset.colour || null) === accent;
      tile.setAttribute('aria-pressed', String(selected));
      if (selected) preset = true;
    }
    customColour.parentElement.classList.toggle('selected', !preset);
    if (accent) customColour.value = accent;
    customColour.parentElement.style.setProperty('--tile', customColour.value);
    ui['search-engine'].value = state.settings.searchEngine === 'duckduckgo' ? 'duckduckgo' : 'google';
    const wallpaper = state.settings.wallpaper || 'default';
    const animate = state.settings.animateWallpaper !== false;
    ui['home-view'].dataset.wallpaper = wallpaper;
    ui['home-view'].dataset.animateWallpaper = String(animate);
    ui['wallpaper-motion'].checked = animate;
    for (const button of wallpaperButtons) button.setAttribute('aria-pressed', String(button.dataset.wallpaper === wallpaper));
  }

  function toggleWallpaperPicker(open, returnFocus = false) {
    ui['wallpaper-picker'].hidden = !open;
    ui['choose-wallpaper'].setAttribute('aria-expanded', String(open));
    if (open) ui['wallpaper-picker'].querySelector('[aria-pressed="true"]')?.focus();
    else if (returnFocus) ui['choose-wallpaper'].focus();
  }

  let showEmptyDownloads = false;
  let suppressDownloadList = null;
  byId('hide-downloads').addEventListener('click', () => {
    showEmptyDownloads = false;
    suppressDownloadList = state.downloads?.[0]?.id ?? null;
    ui.downloads.hidden = true;
    scheduleViewport();
  });
  function renderDownloads() {
    const downloads = state.downloads || [];
    ui.downloads.hidden = !showEmptyDownloads && (!downloads.length || downloads[0].id === suppressDownloadList);
    byId('empty-downloads').hidden = downloads.length > 0;
    const ids = new Set(downloads.map((download) => download.id));
    for (const [id, nodes] of downloadNodes) {
      if (!ids.has(id)) {
        nodes.wrapper.remove();
        downloadNodes.delete(id);
      }
    }
    downloads.forEach((download, index) => {
      let nodes = downloadNodes.get(download.id);
      if (!nodes) {
        const wrapper = element('div', 'download-item');
        const copy = element('div', 'download-copy');
        const name = element('strong');
        const status = element('span');
        const progress = element('progress');
        progress.max = 100;
        progress.setAttribute('aria-label', 'Download progress');
        copy.append(name, status, progress);
        const cancel = element('button', 'icon-button');
        cancel.type = 'button';
        cancel.append(icon('close'));
        cancel.addEventListener('click', () => void command('downloadCancel', { id: download.id }));
        wrapper.append(icon('download'), copy, cancel);
        nodes = { wrapper, name, status, progress, cancel };
        downloadNodes.set(download.id, nodes);
      }
      if (ui['download-list'].children[index] !== nodes.wrapper) ui['download-list'].insertBefore(nodes.wrapper, ui['download-list'].children[index] || null);
      nodes.name.textContent = download.name;
      nodes.name.title = download.name;
      const progressing = download.state === 'progressing';
      nodes.cancel.hidden = !progressing;
      nodes.cancel.setAttribute('aria-label', `Cancel download: ${download.name}`);
      nodes.cancel.title = 'Cancel download';
      nodes.progress.hidden = !progressing;
      if (download.total > 0) nodes.progress.value = Math.min(100, download.received / download.total * 100);
      else nodes.progress.removeAttribute('value');
      nodes.status.textContent = progressing ? `${formatBytes(download.received)}${download.total > 0 ? ` of ${formatBytes(download.total)}` : ''}` : download.state === 'completed' ? `Complete · ${formatBytes(download.received)}` : download.state === 'cancelled' ? 'Cancelled' : download.state === 'interrupted' ? 'Interrupted' : download.state;
    });
  }

  function render(nextState) {
    if (!nextState || !Array.isArray(nextState.tabs) || !nextState.ai || !nextState.settings) return;
    state = nextState;
    const activeChanged = previousActiveId !== state.activeTabId;
    ui['bridge-error'].hidden = true;
    renderTabs();
    renderNavigation(activeTab(), activeChanged);
    renderPanel();
    renderAi();
    renderCollections();
    renderSettings();
    renderDownloads();
    renderNotice();
    if (activeChanged) {
      previousActiveId = state.activeTabId;
      requestAnimationFrame(() => tabNodes.get(state.activeTabId)?.wrapper.scrollIntoView({ block: 'nearest', inline: 'nearest' }));
    }
    scheduleViewport();
  }

  async function submitAsk() {
    if (!state) return;
    if (state.ai.busy || asking) {
      await command('cancelAi');
      return;
    }
    const message = ui['ask-input'].value.trim();
    if (!message || !state.ai.connected || !state.ai.models.includes(state.ai.model || state.settings.model)) return;
    asking = true;
    followMessages = true;
    ui['ask-input'].value = '';
    renderComposer();
    const result = await command('ask', { message });
    asking = false;
    if (!result?.ok && !ui['ask-input'].value) ui['ask-input'].value = message;
    renderComposer();
  }

  ui['address-form'].addEventListener('submit', (event) => {
    event.preventDefault();
    navigate(ui.address.value);
    ui.address.blur();
  });
  ui.address.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      ui.address.value = activeTab()?.url || '';
      ui.address.blur();
    }
  });
  ui['home-search-form'].addEventListener('submit', (event) => {
    event.preventDefault();
    navigate(ui['home-search'].value);
  });
  for (const button of document.querySelectorAll('[data-navigate]')) button.addEventListener('click', () => navigate(button.dataset.navigate));
  ui['home-bookmarks'].addEventListener('click', () => selectPanel('saved'));
  ui['choose-wallpaper'].addEventListener('click', () => toggleWallpaperPicker(ui['wallpaper-picker'].hidden));
  for (const button of wallpaperButtons) {
    button.addEventListener('click', () => void command('setWallpaper', { wallpaper: button.dataset.wallpaper }));
  }
  ui['wallpaper-motion'].addEventListener('change', () => void command('setWallpaperMotion', { animate: ui['wallpaper-motion'].checked }));
  document.addEventListener('pointerdown', (event) => {
    if (!ui['wallpaper-picker'].hidden && !ui['wallpaper-tools'].contains(event.target)) toggleWallpaperPicker(false);
  });
  ui['wallpaper-tools'].addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || ui['wallpaper-picker'].hidden) return;
    event.preventDefault();
    toggleWallpaperPicker(false, true);
  });
  ui['new-tab'].addEventListener('click', () => void command('newTab'));
  ui['go-back'].addEventListener('click', () => void command('back'));
  ui['go-forward'].addEventListener('click', () => void command('forward'));
  ui.reload.addEventListener('click', () => void command(activeTab()?.loading ? 'stop' : 'reload'));
  ui['retry-page'].addEventListener('click', () => void command('reload'));
  ui['bookmark-page'].addEventListener('click', () => void command('toggleBookmark'));
  ui['toggle-ai'].addEventListener('click', () => {
    if (!state?.panelOpen) selectedPanel = 'ask';
    void command('setPanelOpen', { open: !state?.panelOpen });
  });
  ui['close-panel'].addEventListener('click', async () => {
    const result = await command('setPanelOpen', { open: false });
    if (result?.ok) ui['toggle-ai'].focus();
  });
  ui['open-settings'].addEventListener('click', () => selectPanel('settings'));
  byId('find-bar').addEventListener('submit', e => { e.preventDefault(); void command('findText', {text:byId('find-text').value}); });
  function closeFind() { byId('find-bar').hidden = true; void command('findText', {text:''}); }
  byId('close-find').addEventListener('click', closeFind);
  byId('find-bar').addEventListener('keydown', e => { if(e.key === 'Escape') closeFind(); });
  ui['model-badge'].addEventListener('click', () => selectPanel('settings'));
  ui['dismiss-notice'].addEventListener('click', () => {
    localNotice = '';
    void command('dismissNotice');
    renderNotice();
  });
  panelButtons.forEach((button, index) => {
    button.addEventListener('click', () => selectPanel(button.dataset.panel));
    button.addEventListener('keydown', (event) => {
      let target = null;
      if (event.key === 'ArrowRight') target = (index + 1) % panelButtons.length;
      if (event.key === 'ArrowLeft') target = (index - 1 + panelButtons.length) % panelButtons.length;
      if (event.key === 'Home') target = 0;
      if (event.key === 'End') target = panelButtons.length - 1;
      if (target !== null) {
        event.preventDefault();
        selectPanel(panelButtons[target].dataset.panel);
        panelButtons[target].focus();
      }
    });
  });
  ui.tabs.addEventListener('keydown', (event) => {
    if (!state || !event.target.matches('.tab-activate')) return;
    const index = state.tabs.findIndex((tab) => tab.id === state.activeTabId);
    let target = null;
    if (event.key === 'ArrowRight') target = (index + 1) % state.tabs.length;
    if (event.key === 'ArrowLeft') target = (index - 1 + state.tabs.length) % state.tabs.length;
    if (event.key === 'Home') target = 0;
    if (event.key === 'End') target = state.tabs.length - 1;
    if (target !== null && state.tabs[target]) {
      event.preventDefault();
      const id = state.tabs[target].id;
      void command('activateTab', { id, keepTabFocus: true }).then(() => tabNodes.get(id)?.activate.focus());
    }
  });
  ui['check-ollama'].addEventListener('click', () => void command('checkOllama'));
  ui['settings-check-ollama'].addEventListener('click', () => void command('checkOllama'));
  ui['clear-chat'].addEventListener('click', () => {
    followMessages = true;
    void command('clearChat');
  });
  ui['capture-page'].addEventListener('click', async () => {
    capturing = true;
    renderComposer();
    await command('capturePage');
    capturing = false;
    renderComposer();
  });
  ui['clear-page'].addEventListener('click', () => void command('clearPage'));
  ui['context-url'].addEventListener('click', () => navigate(state?.ai.context?.url));
  ui['ask-form'].addEventListener('submit', (event) => {
    event.preventDefault();
    void submitAsk();
  });
  ui['ask-input'].maxLength = 4000;
  ui['ask-input'].addEventListener('input', renderComposer);
  for (const starter of promptStarters) {
    starter.addEventListener('click', () => {
      const input = ui['ask-input'];
      const prompt = starter.dataset.prompt;
      input.value = prompt;
      input.focus();
      input.setSelectionRange(prompt.indexOf('['), prompt.indexOf(']') + 1);
      renderComposer();
    });
  }
  ui['ask-input'].addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!state?.ai.busy && !asking) void submitAsk();
    }
  });
  ui.messages.addEventListener('scroll', () => {
    followMessages = ui.messages.scrollHeight - ui.messages.scrollTop - ui.messages.clientHeight < 90;
  }, { passive: true });
  ui['clear-history'].addEventListener('click', () => void command('clearHistory'));

  ui['search-engine'].addEventListener('change', () => void command('setSearchEngine', { engine: ui['search-engine'].value }));
  ui['model-select'].addEventListener('change', () => void command('setModel', { model: ui['model-select'].value }));
  window.addEventListener('resize', scheduleViewport);
  const observer = new ResizeObserver(scheduleViewport);
  observer.observe(ui['page-slot']);
  observer.observe(ui['browser-body']);

  async function initialize() {
    if (!bridge || typeof bridge.getState !== 'function' || typeof bridge.onState !== 'function') {
      ui['bridge-error'].hidden = false;
      ui['home-view'].hidden = true;
      ui['side-panel'].hidden = true;
      ui.tabs.querySelector('.starting-label').textContent = 'KERNOVA Browser';
      return;
    }
    const unsubscribeState = bridge.onState((nextState) => {
      eventRevision += 1;
      render(nextState);
    });
    const unsubscribeShortcut = bridge.onShortcut((name) => {
      if (name === 'focus-address') focusAddress();
      if (['ask', 'saved', 'history', 'settings'].includes(name)) selectPanel(name);
      if (name === 'find') { byId('find-bar').hidden = false; byId('find-text').focus(); byId('find-text').select(); }
      if (name === 'downloads') { showEmptyDownloads = true; suppressDownloadList = null; renderDownloads(); scheduleViewport(); }
    });
    window.addEventListener('beforeunload', () => {
      unsubscribeState?.();
      unsubscribeShortcut?.();
      observer.disconnect();
    }, { once: true });
    try {
      const revision = eventRevision;
      const initialState = await bridge.getState();
      if (eventRevision === revision) render(initialState);
      if (!activeTab()?.url) focusAddress();
    } catch {
      ui['bridge-error'].hidden = false;
      ui['home-view'].hidden = true;
      localNotice = 'KERNOVA could not connect to the browser process. Restart the desktop app to reconnect.';
      renderNotice();
    }
  }

  void initialize();
})();
