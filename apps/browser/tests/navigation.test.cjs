'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {navigationTarget,safeWebUrl,sanitizeStore} = require('../lib/navigation.cjs');

test('ordinary search goes directly to a search engine with no AI dependency', () => {
  assert.equal(navigationTarget('weather in Ohrid'), 'https://www.google.com/search?q=weather%20in%20Ohrid');
  assert.equal(navigationTarget('Охрид lake', 'duckduckgo'), 'https://duckduckgo.com/?q=%D0%9E%D1%85%D1%80%D0%B8%D0%B4%20lake');
  assert.equal(navigationTarget('cats & dogs? #1'), 'https://www.google.com/search?q=cats%20%26%20dogs%3F%20%231');
  assert.equal(navigationTarget('offline AI is optional', 'invented'), 'https://www.google.com/search?q=offline%20AI%20is%20optional');
});

test('addresses preserve URL navigation while blocking privileged schemes and embedded credentials', () => {
  assert.equal(navigationTarget('wikipedia.org/wiki/Ohrid'), 'https://wikipedia.org/wiki/Ohrid');
  assert.equal(navigationTarget('https://example.com/a?q=1#part'), 'https://example.com/a?q=1#part');
  assert.equal(navigationTarget('http://localhost:8080'), 'http://localhost:8080/');
  for (const address of ['javascript:alert(1)','file:///etc/passwd','kernova://app/index.html','data:text/html,x','https://user:secret@example.com']) {
    assert.throws(() => navigationTarget(address));
    assert.equal(safeWebUrl(address), null);
  }
  for (const invalid of ['', null, {toString:null}, 'x'.repeat(2049)]) assert.throws(() => navigationTarget(invalid));
});

test('persisted browser state is bounded and malformed or unsafe history is discarded', () => {
  const clean=sanitizeStore({settings:{theme:'bad',searchEngine:'bad'},bookmarks:[{url:'file:///secret',title:'bad'},{url:'https://example.com',title:'Example'}],history:[{url:'https://example.com',title:'Example',at:10},{url:'https://bad.example',title:'Bad',at:Infinity}]});
  assert.equal(clean.settings.theme,'dark');
  assert.equal(clean.settings.searchEngine,'google');
  assert.equal(clean.settings.wallpaper,'default');
  assert.equal(clean.settings.animateWallpaper,true);
  assert.equal(clean.bookmarks.length,1);
  assert.equal(clean.history.length,1);
  assert.equal(clean.bookmarks[0].url,'https://example.com/');
});

test('appearance settings migrate and invalid local bookmark icons are discarded', () => {
  const legacy = sanitizeStore({settings:{theme:'light'}, bookmarks:[{title:'Site',url:'https://example.org',icon:'https://outside.example/pixel'}]});
  assert.equal(legacy.settings.accent, null);
  assert.equal(legacy.settings.theme,'light');
  assert.equal(legacy.bookmarks[0].icon,undefined);
  assert.equal(sanitizeStore({settings:{theme:'device',accent:'#A054FF'}}).settings.accent,'#a054ff');
  assert.equal(sanitizeStore({settings:{accent:'url(https://example.org)'}}).settings.accent,null);
});

test('wallpaper preferences accept only built-in scenes and a motion flag', () => {
  const wallpaperSettings = settings => sanitizeStore({settings}).settings;
  assert.equal(wallpaperSettings({wallpaper:'file:///private.png'}).wallpaper,'default');
  assert.equal(wallpaperSettings({wallpaper:'space',animateWallpaper:false}).animateWallpaper,false);
  assert.equal(wallpaperSettings({wallpaper:'city',animateWallpaper:'false'}).animateWallpaper,true);
  assert.equal(wallpaperSettings({wallpaper:'nature'}).wallpaper,'nature');
});
