import { chromium } from 'playwright-core';

import assert from 'node:assert/strict';
const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  for (const width of [360, 1366]) {
    const page = await browser.newPage({ viewport: { width, height: 800 } });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (route) => {
      const { pathname } = new URL(route.request().url());
      const path = pathname.endsWith('/') ? pathname + 'index.html' : pathname;
      if (
        ['/index.html', '/download/index.html', '/privacy/index.html', '/style.css', '/release.js'].includes(
          path,
        )
      )
        return route.fulfill({ path: 'website' + path });
      return route.fulfill({ status: 404 });
    });
    for (const path of ['/', '/download/', '/privacy/']) {
      await page.goto('https://cityguide.test' + path);
      assert.equal(await page.locator('h1').count(), 1);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(() => document.activeElement.tagName), 'A');
      assert.equal(await page.locator('button').count(), 0);
      await page.locator('a:focus').blur();
      await page.screenshot({
        path: 'docs/' + (path.split('/')[1] || 'landing') + '-' + width + '.png',
        fullPage: true,
      });
    }
    await page.route('**/release.json', (r) =>
      r.fulfill({
        json: {
          package: 'com.cityguide.app',
          version: 'test',
          date: 'test',
          minSdk: 24,
          url: 'https://cityguide.test/missing.apk',
          bytes: 500,
          sha256: 'a'.repeat(64),
          notes: 'test',
        },
      }),
    );
    await page.goto('https://cityguide.test/download/', { waitUntil: 'networkidle' });
    assert.equal(await page.locator('button').count(), 0);
    // A same-length corrupt response must never be handed to the browser.
    await page.route('**/missing.apk', route => route.fulfill({
      headers:{'content-length':'500','content-type':'application/vnd.android.package-archive'},
      body:route.request().method()==='HEAD'?'':'x'.repeat(500)
    }));
    await page.reload({waitUntil:'networkidle'});
    await page.getByRole('button').click({timeout:5000});
    await page.getByText(/failed verification/).waitFor({timeout:5000});
    assert.deepEqual(errors, []);
    console.log('Pages passed at', width);
  }
} finally {
  await browser.close();
}
