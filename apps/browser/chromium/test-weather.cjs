'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {runInNewContext} = require('node:vm');

const source = readFileSync(path.join(__dirname, 'ui/widgets.js'), 'utf8');
const refreshTime = 15 * 60 * 1000;
const city = (latitude) => ({label: `City ${latitude}`, latitude, longitude: 1});
const forecast = {current: {temperature_2m: 20, weather_code: 0, is_day: 1}};
const flush = () => new Promise(setImmediate);

function loadWidget({selected, cache, hidden = false, request}) {
  const data = new Map([['city', selected], ['cache', cache]]);
  const listeners = new Map();
  const timers = new Map();
  const requests = [];
  const state = {now: 1000, visible: null};
  const document = {hidden, addEventListener: (name, callback) => listeners.set(name, callback)};
  const widget = {card: {hidden: false}};
  let timerId = 0;

  // Run the actual scheduling, cache, and visibility code with an injected
  // clock and forecast transport. No network or real timers are needed.
  runInNewContext(source.slice(source.indexOf('function cachedForecasts()')), {
    document,
    window: {addEventListener: (name, callback) => listeners.set(name, callback)},
    Date: {now: () => state.now},
    AbortController,
    setTimeout(callback, delay) {
      timers.set(++timerId, {at: state.now + delay, callback});
      return timerId;
    },
    clearTimeout: (id) => timers.delete(id),
    setInterval() {},
    widgets: {get: () => widget},
    restoreWidgetVisibility() {},
    updateWidgetTime() {},
    refreshTime,
    weatherSchema: 2,
    weatherCacheLimit: 12,
    locationKey: 'city',
    weatherKey: 'cache',
    widgetKey: 'widgets',
    orderKey: 'order',
    loadWidgetData: (key) => data.get(key),
    localStorage: {setItem: (key, value) => data.set(key, JSON.parse(value))},
    validCity: (selectedCity) => Boolean(selectedCity),
    displayWeather: (_widget, selectedCity, reading, stale) => {
      state.visible = {name: selectedCity.label, temperature: reading.temperature, stale};
    },
    weatherStatus: (_widget, status) => { state.visible = status; },
    weatherJson: (_message, coordinates, signal) => {
      requests.push({coordinates: Array.from(coordinates), at: state.now, signal});
      return request(state, signal);
    },
  });

  return {
    state, data, timers, requests,
    select(selectedCity) {
      data.set('city', selectedCity);
      listeners.get('storage')({key: 'city'});
    },
    setHidden(hiddenState) {
      document.hidden = hiddenState;
      listeners.get('visibilitychange')();
    },
  };
}

test('refresh happens 15 minutes after the forecast completes', async () => {
  const widget = loadWidget({selected: city(1), async request(state) {
    state.now += 1000;
    return forecast;
  }});
  await flush();
  assert.equal(widget.requests.length, 1);
  const [next] = widget.timers.values();
  assert.equal(next.at, 2000 + refreshTime);
  widget.state.now = next.at;
  next.callback();
  await flush();
  assert.deepEqual(widget.requests.map(({at}) => at), [1000, 2000 + refreshTime]);
});

test('legacy cache survives a city change and restores that city offline', async () => {
  const legacy = {location: '1,1', schema: 2, updated: 0, temperature: 13};
  let online = true;
  const widget = loadWidget({selected: city(2), cache: legacy, async request() {
    if (!online) throw new Error('Offline');
    return forecast;
  }});
  await flush();
  assert.deepEqual(widget.data.get('cache').map(({location}) => location), ['2,1', '1,1']);

  widget.state.now += refreshTime;
  online = false;
  widget.select(city(1));
  await flush();
  assert.deepEqual(widget.state.visible, {name: 'City 1', temperature: 13, stale: true});

  online = true;
  for (let i = 3; i <= 13; i++) {
    widget.select(city(i));
    await flush();
  }
  assert.equal(widget.data.get('cache').length, 12);
  assert.equal(widget.data.get('cache')[0].location, '13,1');
  assert.equal(widget.data.get('cache').at(-1).location, '2,1');
});

test('hidden docks ignore city changes and cancel pending refreshes', async () => {
  let respond;
  const widget = loadWidget({selected: city(1), hidden: true,
    request: () => new Promise((resolve) => { respond = resolve; })});
  widget.select(city(2));
  assert.equal(widget.requests.length, 0);

  widget.setHidden(false);
  assert.deepEqual(widget.requests[0].coordinates, [2, 1]);
  widget.setHidden(true);
  assert.equal(widget.requests[0].signal.aborted, true);
  respond(forecast);
  await flush();
  assert.equal(widget.data.get('cache'), undefined);
  assert.equal(widget.timers.size, 0);
});
