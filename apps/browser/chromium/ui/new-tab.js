'use strict';

const home = document.querySelector('#home-view');
const picker = document.querySelector('#wallpaper-picker');
const toggle = document.querySelector('#choose-wallpaper');
const motion = document.querySelector('#wallpaper-motion');
const options = [...picker.querySelectorAll('[data-wallpaper]')];
const theme = matchMedia('(prefers-color-scheme: dark)');

function applyTheme() {
  document.documentElement.dataset.theme = theme.matches ? 'dark' : 'light';
}

function showPicker(open, returnFocus = false) {
  picker.hidden = !open;
  toggle.setAttribute('aria-expanded', String(open));
  if (open) picker.querySelector('[aria-pressed="true"]').focus();
  if (!open && returnFocus) toggle.focus();
}

function applyWallpaper(scene, animated) {
  const choice = options.some((button) => button.dataset.wallpaper === scene) ? scene : 'default';
  home.dataset.wallpaper = choice;
  home.dataset.animateWallpaper = String(animated);
  motion.checked = animated;
  for (const option of options) {
    option.setAttribute('aria-pressed', String(option.dataset.wallpaper === choice));
  }
}

function readWallpaper() {
  applyWallpaper(localStorage.getItem('wallpaper'), localStorage.getItem('animate-wallpaper') !== 'false');
}

const navigate = (value) => {
  if (value.trim()) chrome.send('kernovaNavigate', [value]);
};

toggle.addEventListener('click', () => showPicker(picker.hidden));
picker.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    event.preventDefault();
    showPicker(false, true);
  }
});
document.addEventListener('click', (event) => {
  if (!picker.hidden && !event.target.closest('#wallpaper-tools')) showPicker(false);
});
for (const option of options) {
  option.addEventListener('click', () => {
    localStorage.setItem('wallpaper', option.dataset.wallpaper);
    readWallpaper();
  });
}
motion.addEventListener('change', () => {
  localStorage.setItem('animate-wallpaper', String(motion.checked));
  readWallpaper();
});
theme.addEventListener('change', applyTheme);
window.addEventListener('storage', readWallpaper);
document.querySelector('#home-search-form').addEventListener('submit', (event) => {
  event.preventDefault();
  navigate(document.querySelector('#home-search').value);
});
for (const shortcut of home.querySelectorAll('[data-navigate]')) {
  shortcut.addEventListener('click', () => navigate(shortcut.dataset.navigate));
}
document.querySelector('#home-bookmarks').addEventListener('click', () => {
  chrome.send('kernovaBrowserPage', ['bookmarks']);
});

applyTheme();
readWallpaper();
