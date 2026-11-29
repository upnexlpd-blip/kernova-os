'use strict';

const el = (id) => document.getElementById(id);
const send = (name, args = []) => chrome.send(name, args);
const panels = [...document.querySelectorAll('[data-panel]')];
const input = el('ask-input');
const sendButton = el('send-ask');
const modelSelect = el('model-select');
const matchDark = matchMedia('(prefers-color-scheme: dark)');
let activeTab = false;
let connected = false;
let busy = false;
let attachment = null;
let answer = null;

function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.classList.add('icon');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.append(use);
  return svg;
}

function openPanel(name) {
  for (const button of panels) {
    const selected = button.dataset.panel === name;
    button.setAttribute('aria-selected', String(selected));
    el('panel-' + button.dataset.panel).hidden = !selected;
  }
}

function renderComposer() {
  sendButton.disabled = !busy && (!connected || !modelSelect.value || !input.value.trim());
  sendButton.setAttribute('aria-label', busy ? 'Stop' : 'Send message');
  sendButton.title = busy ? 'Stop' : 'Send message';
  el('send-symbol').setAttribute('href', busy ? '#i-stop' : '#i-send');
  el('capture-page').disabled = !activeTab || busy;
  el('clear-chat').disabled = busy;
  modelSelect.disabled = !connected || busy;
  el('ai-working').hidden = !busy || !!answer?.textContent;
}

function error(message) {
  el('ai-error').textContent = message;
  el('ai-error').hidden = !message;
}

function renderModels(value) {
  connected = value.available;
  const previous = modelSelect.value || localStorage.getItem('kernova-model');
  modelSelect.replaceChildren(...value.models.map((name) => new Option(name, name)));
  if (!value.models.length) modelSelect.add(new Option('No local models found', ''));
  if (value.models.includes(previous)) modelSelect.value = previous;
  el('ai-offline').hidden = connected && value.models.length > 0;
  el('ai-offline-title').textContent = connected ? 'No installed local model was found.' : 'Start Ollama on this computer.';
  el('model-local-label').hidden = !modelSelect.value;
  el('settings-ai-status').textContent = connected ? 'Connected' : 'Not connected';
  el('ai-status-dot').classList.toggle('connected', connected && !!modelSelect.value);
  el('model-badge-text').textContent = modelSelect.value || 'Ollama';
  el('model-help').textContent = connected
    ? 'Only models installed in your local Ollama service are listed.'
    : 'Start Ollama on this computer, then refresh your model list.';
  renderComposer();
}

function renderAttachment(value) {
  attachment = value;
  el('page-context').hidden = !value;
  el('context-url').textContent = value?.title || '';
  el('context-url').title = value?.url || '';
  el('context-size').textContent = value ? 'Current page · ' + value.length.toLocaleString() + ' characters' : '';
}

function message(role, text, source) {
  const article = document.createElement('article');
  article.className = 'message ' + role;
  const header = document.createElement('div');
  header.className = 'message-header';
  if (role === 'assistant') header.append(icon('kernova'));
  header.append(role === 'assistant' ? 'KERNOVA' : 'You');
  const body = document.createElement('div');
  body.className = 'message-body';
  body.textContent = text;
  article.append(header, body);
  if (source) {
    const link = document.createElement('button');
    link.type = 'button';
    link.className = 'message-source';
    link.textContent = '[1] ' + source.title;
    link.title = source.url;
    link.addEventListener('click', () => send('kernovaOpenSource', [source.url]));
    article.append(link);
  }
  el('message-list').append(article);
  el('chat-empty').hidden = true;
  el('clear-chat').hidden = false;
  followChat();
  return body;
}

function followChat() {
  el('messages').scrollTop = el('messages').scrollHeight;
}

window.kernovaReceive = (event, payload) => {
  switch (event) {
    case 'tab':
      activeTab = payload;
      renderComposer();
      break;
    case 'models':
      renderModels(payload);
      break;
    case 'attachment':
      renderAttachment(payload);
      break;
    case 'started':
      busy = true;
      error('');
      message('user', payload.question);
      answer = message('assistant', '', payload.source);
      input.value = '';
      renderComposer();
      break;
    case 'delta':
      if (answer) answer.textContent += payload;
      renderComposer();
      followChat();
      break;
    case 'finished':
      if (busy && answer && !answer.textContent && !payload) answer.textContent = 'Stopped.';
      busy = false;
      answer = null;
      error(payload);
      renderComposer();
      break;
    case 'error':
      error(payload);
      renderComposer();
      break;
  }
};

function applyTheme() {
  const value = localStorage.getItem('kernova-panel-theme') || (matchDark.matches ? 'dark' : 'light');
  document.documentElement.dataset.theme = value;
  for (const theme of ['dark', 'light']) {
    el('theme-' + theme).setAttribute('aria-pressed', String(theme === value));
  }
}

for (const panel of panels) panel.addEventListener('click', () => openPanel(panel.dataset.panel));
for (const theme of ['dark', 'light']) {
  el('theme-' + theme).addEventListener('click', () => {
    localStorage.setItem('kernova-panel-theme', theme);
    applyTheme();
  });
}
for (const button of document.querySelectorAll('[data-browser-page]')) {
  button.addEventListener('click', () => send('kernovaBrowserPage', [button.dataset.browserPage]));
}
for (const starter of document.querySelectorAll('[data-prompt]')) {
  starter.addEventListener('click', () => {
    input.value = starter.dataset.prompt;
    input.focus();
    input.setSelectionRange(input.value.indexOf('['), input.value.indexOf(']') + 1);
    renderComposer();
  });
}
el('model-badge').addEventListener('click', () => openPanel('settings'));
for (const id of ['check-ollama', 'settings-check-ollama']) {
  el(id).addEventListener('click', () => send('kernovaModels'));
}
modelSelect.addEventListener('change', () => {
  localStorage.setItem('kernova-model', modelSelect.value);
  el('model-badge-text').textContent = modelSelect.value;
  renderComposer();
});
el('capture-page').addEventListener('click', () => send('kernovaCapture'));
el('clear-page').addEventListener('click', () => send('kernovaClearAttachment'));
el('context-url').addEventListener('click', () => {
  if (attachment) send('kernovaOpenSource', [attachment.url]);
});
el('close-panel').addEventListener('click', () => send('kernovaClose'));
el('clear-chat').addEventListener('click', () => {
  send('kernovaClearChat');
  el('message-list').replaceChildren();
  el('clear-chat').hidden = true;
  el('chat-empty').hidden = false;
  error('');
});
input.maxLength = 4000;
input.addEventListener('input', renderComposer);
input.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!busy && !sendButton.disabled) el('ask-form').requestSubmit();
  }
});
el('ask-form').addEventListener('submit', (event) => {
  event.preventDefault();
  if (busy) {
    send('kernovaStop');
  } else if (!sendButton.disabled) {
    send('kernovaAsk', [modelSelect.value, input.value.trim()]);
  }
});
matchDark.addEventListener('change', applyTheme);
applyTheme();
renderComposer();
send('kernovaReady');
