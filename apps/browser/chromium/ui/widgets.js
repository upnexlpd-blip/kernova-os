'use strict';

const tileRow = document.querySelector('#widget-tiles');
const widgetPicker = document.querySelector('#widget-picker');
const customize = document.querySelector('#configure-widgets');
const widgetPosition = document.querySelector('#widget-positions');
const widgetTemplate = document.querySelector('#widget-card-template');
const iconTemplate = document.querySelector('#widget-icon-template');
const cityForm = document.querySelector('#widget-weather-search');
const cityInput = document.querySelector('#widget-city');
const cityResults = document.querySelector('#widget-city-results');
const cityStatus = document.querySelector('#widget-city-status');

const widgetKey = 'kernova-visible-widgets';
const orderKey = 'kernova-widget-order';
const locationKey = 'kernova-widget-weather-city';
const weatherKey = 'kernova-widget-weather-cache';
const refreshTime = 15 * 60 * 1000;
const weatherSchema = 2;
const weatherCacheLimit = 12;

function setIcon(container, name) {
  container.querySelector('use').setAttribute('href', '#icon-' + name);
}

function createIcon(name) {
  const icon = iconTemplate.content.firstElementChild.cloneNode(true);
  setIcon(icon, name);
  return icon;
}
const widgets = new Map();
for (const [kind, title] of [['clock', 'Clock'], ['date', 'Date'], ['weather', 'Weather']]) {
  const card = widgetTemplate.content.firstElementChild.cloneNode(true);
  card.dataset.widget = kind;
  const icon = kind === 'weather' ? 'cloud' : kind;
  setIcon(card, icon);
  card.querySelector('h2').textContent = title;
  tileRow.append(card);

  const label = document.createElement('label');
  const toggle = document.createElement('input');
  toggle.type = 'checkbox';
  toggle.addEventListener('change', () => {
    const settings = Object.fromEntries([...widgets].map(([key, item]) => [key, item.toggle.checked]));
    localStorage.setItem(widgetKey, JSON.stringify(settings));
    restoreWidgetVisibility();
    refreshWeatherWidget();
  });
  label.append(toggle, createIcon(icon), title);
  const item = document.createElement('div');
  item.className = 'widget-option';
  const earlier = document.createElement('button');
  earlier.type = 'button';
  earlier.append(createIcon('up'));
  earlier.setAttribute('aria-label', 'Move ' + title + ' earlier');
  earlier.addEventListener('click', () => {
    const order = widgetOrder();
    const index = order.indexOf(kind);
    if (index <= 0) return;
    [order[index - 1], order[index]] = [order[index], order[index - 1]];
    localStorage.setItem(orderKey, JSON.stringify(order));
    restoreWidgetVisibility();
    const focus = earlier.disabled ? toggle : earlier;
    focus.focus();
  });
  item.append(label, earlier);
  widgetPosition.append(item);

  let value = card.querySelector('.home-widget-value');
  let metrics = null;
  if (kind === 'weather') {
    const reading = document.createElement('p');
    reading.className = value.className;
    value.replaceWith(reading);
    value = reading;
    metrics = document.querySelector('#widget-weather-metrics-template').content.firstElementChild.cloneNode(true);
    card.append(metrics);
  }
  const primary = document.createElement('span');
  primary.className = 'widget-primary';
  const suffix = document.createElement('span');
  suffix.className = 'widget-suffix';
  value.append(primary, suffix);
  const detail = card.querySelector('.home-widget-detail');
  widgets.set(kind, { card, toggle, item, earlier, value, primary, suffix, detail, metrics });
}

function widgetOrder() {
  const saved = loadWidgetData(orderKey);
  const kinds = [...widgets.keys()];
  const preferred = Array.isArray(saved) ? saved.filter((kind) => widgets.has(kind)) : [];
  return [...new Set([...preferred, ...kinds])];
}

function restoreWidgetVisibility() {
  const saved = loadWidgetData(widgetKey);
  for (const [index, kind] of widgetOrder().entries()) {
    const widget = widgets.get(kind);
    if (tileRow.children[index] !== widget.card) tileRow.insertBefore(widget.card, tileRow.children[index] ?? null);
    if (widgetPosition.children[index] !== widget.item) {
      widgetPosition.insertBefore(widget.item, widgetPosition.children[index] ?? null);
    }
    widget.earlier.disabled = index === 0;
    widget.toggle.checked = typeof saved?.[kind] === 'boolean' ? saved[kind] : kind !== 'weather';
    widget.card.hidden = !widget.toggle.checked;
  }
  cityForm.hidden = !widgets.get('weather').toggle.checked;
}

function setCustomize(open) {
  widgetPicker.hidden = !open;
  customize.setAttribute('aria-expanded', String(open));
  if (open) widgetPosition.querySelector('input').focus();
  else customize.focus();
}

customize.addEventListener('click', () => setCustomize(widgetPicker.hidden));
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !widgetPicker.hidden) setCustomize(false);
});

function loadWidgetData(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

function validCity(city) {
  return city && typeof city.label === 'string' && city.label.length > 0 &&
    city.label.length <= 200 && Number.isFinite(city.latitude) &&
    Math.abs(city.latitude) <= 90 && Number.isFinite(city.longitude) &&
    Math.abs(city.longitude) <= 180;
}

const formatClock = new Intl.DateTimeFormat(undefined, {hour: 'numeric', minute: '2-digit'});
const formatZone = new Intl.DateTimeFormat(undefined, {hour: 'numeric', timeZoneName: 'short'});
const formatDay = new Intl.DateTimeFormat(undefined, {day: 'numeric'});
const formatWeekday = new Intl.DateTimeFormat(undefined, {weekday: 'long'});
const formatMonth = new Intl.DateTimeFormat(undefined, {month: 'long', year: 'numeric'});

function updateWidgetTime() {
  const now = new Date();
  const clock = widgets.get('clock');
  const date = widgets.get('date');
  const parts = formatClock.formatToParts(now);
  clock.primary.textContent = parts.filter((part) => part.type !== 'dayPeriod')
    .map((part) => part.value).join('').trim();
  clock.suffix.textContent = parts.find((part) => part.type === 'dayPeriod')?.value || '';
  clock.value.dateTime = now.toISOString();
  clock.detail.textContent = formatZone.formatToParts(now)
    .find((part) => part.type === 'timeZoneName')?.value || '';
  date.primary.textContent = formatDay.format(now);
  date.value.dateTime = now.toISOString();
  date.detail.textContent = formatWeekday.format(now) + ' · ' + formatMonth.format(now);
}
let weatherSequence = 0;
const pendingWeather = new Map();

window.kernovaWidgetWeatherResponse = (id, payload) => {
  pendingWeather.get(id)?.(payload);
};

function weatherJson(message, parameters, signal) {
  return new Promise((resolve, reject) => {
    const request = AbortSignal.any([signal, AbortSignal.timeout(10000)]);
    request.throwIfAborted();
    const id = ++weatherSequence;
    const abort = () => {
      pendingWeather.delete(id);
      reject(request.reason);
    };
    request.addEventListener('abort', abort, {once: true});
    pendingWeather.set(id, (payload) => {
      pendingWeather.delete(id);
      request.removeEventListener('abort', abort);
      if (payload) resolve(payload);
      else reject(new Error('Weather service unavailable'));
    });
    chrome.send(message, [id, ...parameters]);
  });
}
function showCityStatus(message) {
  cityStatus.hidden = !message;
  cityStatus.textContent = message;
}

let citySearch;
cityForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const term = cityInput.value.trim();
  if (term.length < 2) return;
  citySearch?.abort();
  const search = new AbortController();
  citySearch = search;
  cityResults.replaceChildren();
  showCityStatus('Finding cities…');
  try {
    const payload = await weatherJson('kernovaWidgetCity', [term], search.signal);
    if (search.signal.aborted) return;
    for (const result of Array.isArray(payload.results) ? payload.results : []) {
      const city = {
        label: [result.name, result.admin1, result.country].filter(Boolean)
          .filter((part, index, parts) => parts.indexOf(part) === index).join(', '),
        latitude: result.latitude,
        longitude: result.longitude,
      };
      if (!validCity(city)) continue;
      const choose = document.createElement('button');
      choose.type = 'button';
      choose.textContent = city.label;
      choose.addEventListener('click', () => {
        localStorage.setItem(locationKey, JSON.stringify(city));
        cityResults.replaceChildren();
        showCityStatus('Selected: ' + city.label);
        cityInput.focus();
        refreshWeatherWidget();
      });
      cityResults.append(choose);
    }
    showCityStatus(cityResults.childElementCount ? 'Choose your city.' : 'No matching cities.');
  } catch {
    if (!search.signal.aborted) showCityStatus('City search is unavailable. Try again.');
  }
});

function weatherCondition(code, day) {
  const night = day === false;
  if (code === 0 || code === 1) {
    const scene = typeof day === 'boolean' ? (night ? 'clear-night' : 'clear-day') : null;
    if (code === 0) return {icon: night ? 'moon' : 'sun', label: 'Clear', scene};
    return {icon: night ? 'moon-cloud' : 'partly-cloudy', label: 'Mainly clear', scene};
  }
  if (code === 2) {
    return {icon: night ? 'moon-cloud' : 'partly-cloudy', label: 'Partly cloudy', scene: 'cloudy'};
  }
  if (code === 3) return {icon: 'cloud', label: 'Overcast', scene: 'cloudy'};
  if ([45, 48].includes(code)) return {icon: 'fog', label: 'Fog', scene: 'fog'};
  if ([51, 53, 55, 56, 57].includes(code)) return {icon: 'rain', label: 'Drizzle', scene: 'rain'};
  if ([61, 63, 65, 66, 67, 80, 81, 82].includes(code)) {
    return {icon: 'rain', label: 'Rain', scene: 'rain'};
  }
  if ([71, 73, 75, 77, 85, 86].includes(code)) return {icon: 'snow', label: 'Snow', scene: 'snow'};
  if ([95, 96, 97, 99].includes(code)) {
    return {icon: 'storm', label: 'Thunderstorms', scene: 'storm'};
  }
  return {icon: 'cloud', label: 'Current conditions', scene: null};
}

function displayWeather(widget, city, sample, stale) {
  const condition = weatherCondition(sample.code, sample.day);
  widget.card.dataset.state = 'reading';
  if (condition.scene) widget.card.dataset.weatherScene = condition.scene;
  else delete widget.card.dataset.weatherScene;
  widget.card.toggleAttribute('data-weather-night', sample.day === false);
  setIcon(widget.card, condition.icon);
  widget.primary.textContent = String(Math.round(sample.temperature));
  widget.suffix.textContent = ' °C';
  const location = city.label.split(',')[0].trim() || city.label;
  widget.detail.textContent = location + ' · ' + condition.label +
    (stale ? ' · Last available' : '');
  widget.detail.title = city.label;
  renderWeatherMetrics(widget.metrics, sample);
}

function renderWeatherMetrics(metrics, sample) {
  let visible = false;
  for (const readout of metrics.querySelectorAll('[data-metric]')) {
    const key = readout.dataset.metric;
    const amount = sample[key];
    const available = Number.isFinite(amount);
    readout.textContent = available ? Math.round(amount) + (key === 'precipitation' ? '%' : '°') : '';
    readout.parentElement.hidden = !available;
    visible ||= available;
  }
  metrics.hidden = !visible;
}

function weatherStatus(widget, value, detail) {
  widget.card.dataset.state = 'status';
  delete widget.card.dataset.weatherScene;
  widget.card.removeAttribute('data-weather-night');
  setIcon(widget.card, 'cloud');
  widget.primary.textContent = value;
  widget.suffix.textContent = '';
  widget.detail.textContent = detail;
  widget.detail.removeAttribute('title');
  widget.metrics.hidden = true;
}

function cachedForecasts() {
  const saved = loadWidgetData(weatherKey);
  // Earlier versions stored a single forecast. Keep it until a new reading
  // can migrate the cache without losing the last available temperature.
  const readings = Array.isArray(saved) ? saved : [saved];
  return readings.filter((sample) => typeof sample?.location === 'string' &&
    Number.isFinite(sample.temperature) && Number.isFinite(sample.updated)).slice(0, weatherCacheLimit);
}

let weatherRequest;
let weatherTimer;
async function refreshWeatherWidget() {
  clearTimeout(weatherTimer);
  const weather = widgets.get('weather');
  const city = loadWidgetData(locationKey);
  const location = validCity(city) ? city.latitude + ',' + city.longitude : '';
  if (document.hidden || weather.card.hidden || !location) {
    weatherRequest?.controller.abort();
    weatherRequest = null;
    if (!location) weatherStatus(weather, 'Choose a city', 'Set a location in Customize');
    return;
  }

  if (weatherRequest && weatherRequest.location !== location) {
    weatherRequest.controller.abort();
    weatherRequest = null;
  }

  const cache = cachedForecasts().find((sample) => sample.location === location);
  const age = cache ? Date.now() - cache.updated : Infinity;
  const fresh = cache?.schema === weatherSchema && age >= 0 && age < refreshTime;
  if (cache) displayWeather(weather, city, cache, !fresh);
  else {
    weatherStatus(weather, 'Loading…', city.label);
  }
  if (fresh) {
    weatherRequest?.controller.abort();
    weatherRequest = null;
    weatherTimer = setTimeout(refreshWeatherWidget, refreshTime - age);
    return;
  }
  if (weatherRequest) return;
  const request = { location, controller: new AbortController() };
  weatherRequest = request;
  try {
    const forecast = await weatherJson('kernovaWidgetForecast',
      [city.latitude, city.longitude], request.controller.signal);
    if (request.controller.signal.aborted || document.hidden) return;
    if (!Number.isFinite(forecast.current?.temperature_2m)) throw new Error('Missing temperature');
    const isDay = forecast.current.is_day;
    const sample = {
      location, schema: weatherSchema, updated: Date.now(),
      temperature: forecast.current.temperature_2m,
      code: forecast.current.weather_code,
      day: [0, 1].includes(isDay) ? isDay === 1 : null,
      feels: forecast.current.apparent_temperature,
      high: forecast.daily?.temperature_2m_max?.[0],
      low: forecast.daily?.temperature_2m_min?.[0],
      precipitation: forecast.daily?.precipitation_probability_max?.[0],
    };
    const others = cachedForecasts().filter((reading) => reading.location !== location);
    localStorage.setItem(weatherKey, JSON.stringify([sample, ...others.slice(0, weatherCacheLimit - 1)]));
    displayWeather(weather, city, sample, false);
  } catch {
    if (!request.controller.signal.aborted && !document.hidden && !cache) {
      weatherStatus(weather, 'Unavailable', city.label);
    }
  } finally {
    if (weatherRequest === request) {
      weatherRequest = null;
      if (!document.hidden) weatherTimer = setTimeout(refreshWeatherWidget, refreshTime);
    }
  }
}

window.addEventListener('storage', (event) => {
  if (event.key === null || [widgetKey, orderKey, locationKey, weatherKey].includes(event.key)) {
    restoreWidgetVisibility();
    refreshWeatherWidget();
  }
});
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) updateWidgetTime();
  refreshWeatherWidget();
});
setInterval(updateWidgetTime, 1000);
restoreWidgetVisibility();
updateWidgetTime();
refreshWeatherWidget();
