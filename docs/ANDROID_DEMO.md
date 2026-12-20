# CityGuide Android demonstration

The connected Android preview uses package `com.cityguide.app` and the existing Expo signing identity. The current tested download is identified by [the release manifest](../website/release.json). Version 1.0.0 failed before the React Native entry point during WorkManager initialization. Do not distribute that file. Install the new APK as an update to retain app data.

## Three-minute walkthrough

1. Open [the backend health check](https://cityguide-recommendations.onrender.com/health) a minute before the session. Look for a healthy response with a connected database. A free Render instance can start slowly.
2. Choose **Explore as a guest**, search for Blackbean Restaurant, select it and tap **Start here**. Open **Why this place?** to explain the ranking. The guest flow does not need a new account.
3. In **Research demo**, compare the initial ordering with synthetic activity. Open **Research** and scroll to **Next POI · simulation**. The six-stop replay and the separate simulated next-visit study answer different questions.
4. The simulated study has 712 training transitions and 179 test transitions. Popularity scored 8.94% recall at three versus 6.15% for transitions. Do not claim predictive accuracy for real users. The connected catalogue has 200 unverified Overture records and is separate from the study.
5. Open the website's project library to read or download the 65-page VTU report and 11-page paper. Both supplied PDFs are unchanged. The documents have their own claims and identifying information. Review those before any public hosting.

## Website and build checks

From the repository root run `node scripts/serve-site.mjs`. Visit [the local site](http://127.0.0.1:4173/) on this computer. The server binds only to loopback. Android APK binaries are excluded from Git. A website copy must include the matching signed file named in the manifest. Keep other APK versions outside a public distribution directory.

- `python scripts/site.py` rebuilds the HTML and examples from the app catalogue.
- `npm --prefix scripts/acceptance ci` installs the test and asset tools. Run `node scripts/acceptance/brand.cjs` to regenerate Android artwork and `npx --prefix scripts/acceptance esbuild scripts/acceptance/ui.mjs --bundle --minify --format=esm --outfile=website/ui.js` to rebuild the website JavaScript.
- `node scripts/acceptance/site.mjs` tests the server, layout, PDF downloads and APK integrity. `node scripts/acceptance/map.mjs` tests clustering, selection and tile failure handling.
- `npm --prefix mobile run typecheck` and `npm --prefix mobile test -- --runInBand` check mobile code.
- `python scripts/acceptance/android.py --device emulator-5570 --install build/CityGuide-VERSION.apk --tour --live` targets the dedicated Android test emulator using the local platform tools. Use a signed build with the original certificate. The live check reads public listings.
- `scripts/release.py` supports Android SDK verification or Google's apksig JAR via `--apksig`. Use `--local` to place the tested binary and its SHA-256 manifest together. Verify an upgrade and a cold start before using `--install-tested`.

## Public release checks still needed

Test a physical target phone and a representative slow network. Exercise signup, account recovery, bookings, report submission and admin review on staging with test data. Confirm ownership, privacy contacts, map hosting rights and capacity, place accuracy and the paper's claims before public distribution. The website remains local. No public website deployment or Play Store submission has been made.
