'use strict';

const WALLPAPERS = Object.freeze(['default', 'space', 'nature', 'city']);
const THEMES = Object.freeze(['light', 'dark', 'device']);
function validAccent(value) {
  return typeof value === 'string' && /^#[a-f0-9]{6}$/i.test(value);
}
const ENGINES = Object.freeze({
  google: 'https://www.google.com/search?q=',
  duckduckgo: 'https://duckduckgo.com/?q=',
});

function safeWebUrl(value) {
  if (typeof value !== 'string' || value.length > 8192) return null;
  try {
    const url = new URL(value);
    if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return null;
    return url.href;
  } catch { return null; }
}

function navigationTarget(input, engine = 'google') {
  if (typeof input !== 'string' || !input.trim() || input.length > 2048) throw new Error('Enter a web address or search up to 2,048 characters.');
  const value = input.toWellFormed().trim();
  if (/^[a-z][a-z\d+.-]*:\/\//i.test(value) || /^(?:javascript|data|file|vbscript|kernova|about|chrome|mailto|tel):/i.test(value)) {
    const url = safeWebUrl(value);
    if (!url) throw new Error('This browser opens HTTP and HTTPS web addresses.');
    return url;
  }
  // An address with no scheme defaults to HTTPS. Text with spaces is a search.
  if (!/\s/.test(value) && /^(?:localhost(?::\d+)?|(?:[\p{L}\p{N}-]+\.)+[\p{L}\p{N}-]+(?::\d+)?|\[[a-f\d:]+\](?::\d+)?)(?:[/?#].*)?$/iu.test(value)) {
    const url = safeWebUrl(`https://${value}`);
    if (url) return url;
  }
  return (ENGINES[engine] || ENGINES.google) + encodeURIComponent(value);
}

function validBookmarkIcon(value) {
  return typeof value === 'string' && value.length <= 4096 && /^data:image\/png;base64,iVBORw0KGgo[A-Za-z0-9+/]*={0,2}$/.test(value);
}

function cleanTitle(value, fallback = 'Untitled page') {
  return typeof value === 'string' && value.trim() ? value.replace(/[\x00-\x1f\x7f]/g, '').trim().slice(0, 180) : fallback;
}

function sanitizeStore(input) {
  const data = input && typeof input === 'object' ? input : {};
  const settings = data.settings && typeof data.settings === 'object' ? data.settings : {};
  const validItem = item => item && safeWebUrl(item.url) && typeof item.title === 'string';
  return {
    settings: {
      theme: THEMES.includes(settings.theme) ? settings.theme : 'dark',
      accent: validAccent(settings.accent) ? settings.accent.toLowerCase() : null,
      searchEngine: settings.searchEngine === 'duckduckgo' ? 'duckduckgo' : 'google',
      wallpaper: WALLPAPERS.includes(settings.wallpaper) ? settings.wallpaper : 'default',
      animateWallpaper: settings.animateWallpaper !== false,
      model: typeof settings.model === 'string' && settings.model.length <= 200 ? settings.model : 'qwen3:8b',
    },
    bookmarks: Array.isArray(data.bookmarks) ? data.bookmarks.filter(validItem).slice(0, 500).map(item => {
      const bookmark = {url:safeWebUrl(item.url), title:cleanTitle(item.title)};
      if (validBookmarkIcon(item.icon)) bookmark.icon = item.icon;
      return bookmark;
    }) : [],
    history: Array.isArray(data.history) ? data.history.filter(item => validItem(item) && Number.isFinite(item.at) && item.at > 0 && item.at <= 8.64e15).slice(0, 1000).map(item => ({url:safeWebUrl(item.url), title:cleanTitle(item.title), at:item.at})) : [],
  };
}

module.exports = { safeWebUrl, navigationTarget, cleanTitle, sanitizeStore, WALLPAPERS, THEMES, validAccent, validBookmarkIcon };
