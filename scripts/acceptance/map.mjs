import { chromium } from 'playwright-core';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
const dir = 'mobile/src/features/map/';
const demo = JSON.parse(readFileSync(dir + 'replay.json', 'utf8'));
const src = readFileSync(dir + 'StopMap.tsx', 'utf8');
const leaflet = JSON.parse(readFileSync(dir+'leaflet.json','utf8'));
const html = src
  .split('const html = `')[1]
  .split('`;')[0]
  .replace('${leaflet.css}',()=>leaflet.css)
  .replace('${leaflet.js}',()=>leaflet.js)
  .replace(/\$\{literal\(env.mapTileUrl.*?\)\}/, '"https://tiles.test/{z}/{x}/{y}.png"')
  .replace(/\$\{env.mapTileUrl .*?256\}/, '256')
  .replace(/\$\{env.mapTileUrl .*?0\}/, '0');
const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 360, height: 260 } });
  let outage = false;
  await page.route('**/*', (r) => {
    const url = new URL(r.request().url());
    if (url.hostname === 'unpkg.com')
      return r.fulfill({
        path: 'scripts/acceptance/node_modules/leaflet/dist/' + url.pathname.split('/').pop(),
      });
    if (outage) return r.abort();
    return r.fulfill({
      contentType: 'image/svg+xml',
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"/>',
    });
  });
  await page.evaluate(() => {
    window.messages = [];
    window.ReactNativeWebView = { postMessage: (m) => messages.push(JSON.parse(m)) };
  });
  await page.setContent(html);
  const pins = demo.places
    .slice(0, 4)
    .map(({ lat, lng, id, name }, i) => ({ lat, lng, id, name, label: i ? String(i) : 'Start' }));
  const state = { pins, fit: true, key: 'first', phone: null };
  await page.evaluate((s) => window.update(s), state);
  assert.equal(await page.locator('.stop').count(), 4);

  await page.locator('.stop').filter({ hasText: '2' }).dispatchEvent('click');
  assert.equal(await page.evaluate(() => messages.at(-1).id), pins[2].id);
  await page.evaluate((s) => window.update(s), { ...state, active: pins[2].id });
  assert.equal(await page.locator('.stop.active').textContent(), '2');
  assert.equal(await page.locator('.leaflet-overlay-pane path').count(), 0);
  assert.equal(await page.locator('.place').textContent(), pins[2].name);
  assert.equal(await page.locator('.leaflet-control-zoom-in').count(), 1);
  const preview = JSON.parse(readFileSync(dir + 'preview.json', 'utf8'));
  assert.equal(preview.places.length,200);
  const dense = JSON.parse(
    readFileSync('recommendation-service/benchmarks/bengaluru_places.json', 'utf8'),
  ).map((p) => ({ ...p, lng: p.lon, label: '' }));
  for (const items of [demo.places, preview.places, dense]) {
    const ms = await page.evaluate((items) => {
      const t = performance.now();
      for (let i = 0; i < 20; i++)
        window.update({ pins: items, key: i, center: items[i % items.length], fit: false });
      return performance.now() - t;
    }, items);
    console.log(items.length, 'points, 20 desktop JS updates (ms)', ms);
    assert((await page.locator('.stop').count()) > 0);
  }
  outage = true;
  await page.evaluate(()=> window.update({pins:[{lat:14.5,lng:74.4,id:'offline',label:'1'}],key:'offline',center:{lat:14.5,lng:74.4},fit:false}));
  await page.evaluate(() => map.setView([14.5, 74.4], 16, { animate: false }));
  await page.waitForFunction(() => messages.some((m) => m.tileError), null, { timeout: 5000 });
  assert((await page.locator('.stop').count()) > 0);
  console.log('Map markers, selection and tile failure signal passed');
} finally {
  await browser.close();
}
