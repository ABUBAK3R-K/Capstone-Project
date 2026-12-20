import { chromium } from "playwright-core";

import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { server } from "../serve-site.mjs";
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = "http://127.0.0.1:" + server.address().port;
import { createHash } from "node:crypto";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  for (const width of [360, 1366, 768, 320]) {
    const page = await browser.newPage({ viewport: { width, height: 800 } });
    page.setDefaultTimeout(90000);
    const errors = [];
    page.on("response", (res) => {
      if (
        res.status() >= 400 &&
        !res.url().includes("CityGuide-test.apk") &&
        !res.url().endsWith("/release.json")
      )
        errors.push(res.url());
    });
    page.on("pageerror", (e) => errors.push(e.message));
    for (const path of ["/", "/download/", "/privacy/"]) {
      await page.goto(origin + path);
      assert(
        await page.evaluate(() =>
          Array.from(document.images).every(
            (img) => img.complete && img.naturalWidth > 0,
          ),
        ),
        "Missing image at " + path,
      );
      assert.equal(await page.locator("h1").count(), 1);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await page.keyboard.press("Tab");
      assert.equal(
        await page.evaluate(() => document.activeElement.tagName),
        "A",
      );
      if (path === "/") {
        await page.locator("a:focus").blur();
        await page.screenshot({ path: "build/hero-" + width + ".png" });
        await page.locator("#suggestions li").first().waitFor();
        assert.equal(await page.locator("#suggestions li").count(), 3);
        await page.selectOption("select", { label: "Sea View Resort" });
        assert.equal(
          await page.locator("#suggestions b").first().textContent(),
          JSON.parse(readFileSync("website/stops.json", "utf8"))[1].results[0]
            .name,
        );
        for (const pdf of ["CityGuide-Report", "CityGuide-Research-Paper"]) {
          assert.equal(
            await page.locator('a[href="/' + pdf + '.pdf"]').count(),
            2,
          );
          const saved = page.waitForEvent("download");
          await page.locator('a[download][href="/' + pdf + '.pdf"]').click();
          const got = await saved;
          assert.equal(got.suggestedFilename(), pdf + ".pdf");
          assert.ok(
            readFileSync(await got.path()).equals(
              readFileSync("website/" + pdf + ".pdf"),
            ),
          );
        }
      }
      await page.evaluate(() =>
        window.scrollTo({ top: 0, behavior: "instant" }),
      );
      await page.evaluate(() => document.activeElement.blur());
      await page.screenshot({
        path:
          "build/" + (path.split("/")[1] || "landing") + "-" + width + ".png",
        fullPage: true,
      });
    }
    await page.route("**/release.json", (r) =>
      r.fulfill({
        json: {
          package: "com.cityguide.app",
          version: "test",
          date: "test",
          minSdk: 24,
          url: "/CityGuide-test.apk",
          bytes: 500,
          sha256: "a".repeat(64),
          notes: "test",
        },
      }),
    );
    await page.goto(origin + "/download/", { waitUntil: "networkidle" });
    assert.equal(await page.locator("button").count(), 0);
    // A same-length corrupt response must never be handed to the browser.
    await page.route("**/CityGuide-test.apk", (route) =>
      route.fulfill({
        headers: {
          "content-length": "500",
          "content-type": "application/vnd.android.package-archive",
        },
        body: route.request().method() === "HEAD" ? "" : "x".repeat(500),
      }),
    );
    await page.reload({ waitUntil: "networkidle" });
    await page.getByRole("button").click({ timeout: 60000 });
    await page.getByText(/failed verification/).waitFor({ timeout: 5000 });
    if (existsSync("website/release.json") && [360, 1366].includes(width)) {
      await page.unroute("**/release.json");
      await page.reload({ waitUntil: "networkidle" });
      const ready = page.waitForEvent("download", { timeout: 120000 });
      await page.getByRole("button").click();
      const result = await ready;
      const release = JSON.parse(readFileSync("website/release.json", "utf8"));
      assert.equal(
        result.suggestedFilename(),
        "CityGuide-" + release.version + ".apk",
      );
      assert.equal(
        createHash("sha256")
          .update(readFileSync(await result.path()))
          .digest("hex"),
        release.sha256,
      );
    }
    assert.deepEqual(errors, []);
    await page.close();
    console.log("Pages passed at", width);
  }
} finally {
  server.close();
  await browser.close();
}
