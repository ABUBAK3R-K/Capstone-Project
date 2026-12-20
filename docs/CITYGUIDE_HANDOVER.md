# CityGuide · local acceptance, 19 December 2026

> Historical snapshot. See [Android demo and website](ANDROID_DEMO.md) for the current connected release and checks.

See [the updated production plan](PRODUCTION_PLAN.md) for the 200-place preview and the separate tuned model.

**Release decision — hold.** The local walkthrough uses recorded FastAPI responses. There is no verified APK, named device run, independently verified town inventory or hosted download. No remote database was inspected or changed. The optional sequence study stays outside the release.

## Phase evidence

| Phase | Finding and change | Verification and outstanding work |
|---|---|---|
| 0 | Main had uncommitted research, paper and benchmark changes. The supplied file was `new-plan (1).md`. The old journey ran through PlaceDetail, useSimilarPlaces, lib/recommendations, FastAPI and a second place query. The map was Leaflet in a WebView. It hid Leaflet attribution, used a fallback point as a device fix, and opened without ranked stops. The configured development API used loopback. There was no public site. | Read manifests, role policies 001–011, seed, navigation, auth, cache and build settings. Did not start services with the existing machine credentials. |
| 1 | `supabase/seed/catalogue.py`, intake, review, coverage and upsert files add a local review workflow. `mobile/src/lib/env.ts` supports opting into the Metro LAN host. | Six isolated records inserted twice, six retained. Favourite references preserved. PostGIS search returned KSRTC. All 43 source candidates are pending review. No active inventory claimed. |
| 2 | `recommendation-service/main.py` and `recommendation/` now retain candidate paths through hydration, attach snapshot metadata, use stable ties and reject duplicate catalogue IDs before replacing the cache. | 77 service tests passed. Empty, unknown, 0, 4 and 5 events, missing factors, self-exclusion, ties and failed rebuild exercised. Model build and hydration use isolated rows in the API tests. |
| 3 | `mobile/src/features/map`, navigation, location and hooks move discovery to Explore. Map remains the route for Explore. The legacy Home tab key now opens Saved. Place details, report, search, add-place and merchant stacks remain. The app queries favourites per account. | Type checking and 68 mobile tests pass. Device persistence across restarts, rapid taps, OS permission dialogs, screen readers, large fonts and account changes need a real device. |
| 4 | StopMap keeps Leaflet flat. Grid clustering limits visible markers. Attribution, fallback list, retry and manual centre are separate from the device point. | Chrome checked pin selection, highlight and simulated tile outage. Twenty synchronous map updates took about 90 ms for six places and 888 ms for 3,002 Bengaluru entries in one run. Desktop JS timings exclude real tiles and Android rendering. No phone baseline, native MapLibre, tilt, footprint verification, frame rate, network, memory or APK comparison. Verify provider rights and quotas before a public release. |
| 5 | `tests/test_walkthrough.py` generates `mobile/src/features/map/replay.json` from six OSM candidates and isolated synthetic interactions. Demo controls never submit marks, reports or visits. | Six source IDs queried for each snapshot. In-process FastAPI p95 was 26 ms over 30 warm requests in one run. This excludes a real DB, network, cold start and screen rendering. The welcome entry is replay-only. |
| 6 | `supabase/migrations/012_explore.sql`, mobile report, order and profile files and dashboard auth and triage add a separate private photo bucket, coordinate confirmation, report list, status precondition, account checks and retry guards. Existing public URLs remain public. | 15 dashboard tests passed. SQL suite and additional private media checks passed with simulated Auth and Storage schemas in PGlite. No actual file transfer, expired login, phone-to-authority round trip, complete order checkout or live merchant review was exercised. Profile shows the status timeline recorded from migration 012 onward. No missing historical dates are inferred. |
| 7 | `mobile/eas.json`, `mobile/app.config.ts`, `scripts/release.py` preserve com.cityguide.app and add a standalone profile and verification gate. | Expo Android JS export succeeded. No local Android SDK tools, signing identity, reachable release endpoint or install device established. No APK or manifest generated. |
| 8 | `website/`, `scripts/site.py` provide static landing, download and privacy pages. The landing example is a recorded filtered list. | Headless Chrome passed at 360 and 1366 px with keyboard focus, no overflow, missing manifest and missing artifact. See [phone preview](landing-360.png), [desktop](landing-1366.png), [download](download-360.png) and [privacy](privacy-360.png). Device captures, real checksum transfer, approved public origin and QR remain outstanding. |
| 9 | `scripts/acceptance/` runs temporary DB, Leaflet and web checks. | Local checks only. Installation through first result, release failure rehearsal and a timed device walkthrough remain open. |

## Catalogue

The repository snapshot matches the report's count of 43 rows. It contains 28 Public Services, 7 Religious, 4 Shops and 4 Tourism, 40 nodes and three ways. No verified images are included. The bounding box includes nearby towns. It is not a municipal boundary. Verified additions by scope are zero town and zero nearby. The first 100 and target 150 remain unfilled. No field survey was performed. The initial Overpass request failed and the alternative returned HTTP 429.

| Review within 50 metres | IDs |
|---|---|
| Huli De Vana | node/5029475666 and node/5029520912 |
| Noor Masjid | node/1722528728 and way/339524437 |

Also review the two Cafe Downtown records just outside the distance threshold. No candidate was automatically merged. The [town map](https://mapcarta.com/14897812) and [Hotel Kola map](https://mapcarta.com/N5239586024) provide orientation only. Source data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. The review CSV preserves the source IDs and raw snapshot categories. Keep attribution and the licence with derivatives.

Run from the project root in PowerShell. The original seed script can target a remote project. Use only the following local workflow for this review.

```powershell
.venv/Scripts/python.exe supabase/seed/catalogue.py --csv supabase/seed/bhatkal_places-review.csv
# Optional new extraction. Stage the returned raw file path, keeping the original.
.venv/Scripts/python.exe supabase/seed/catalogue.py --extract
.venv/Scripts/python.exe supabase/seed/catalogue.py --stage supabase/seed/RAW_FILENAME.json
```

The stage command creates a fresh review CSV and refuses to overwrite one. New polygons remain in the raw export for entrance review. Check boundary, identity, access, subtype, factual description and coordinates before filling scope, locality, date and verification_status=verified. Maintain coverage.csv by street and category. Only for an isolated cityguide_test database on loopback with migrations installed, add `--local 54322` to the validation command. The importer updates matching osm_id rows in place and stops on conflicts. Auxiliary provenance stays in the review CSV. Restart the isolated API to rebuild. Never use production keys or import demo interactions.

## Repeat the checks

```powershell
npm.cmd --prefix scripts/acceptance ci
.venv/Scripts/python.exe -m pip install -r recommendation-service/requirements-dev.txt -r scripts/acceptance/requirements.txt
node scripts/acceptance/db.mjs
node scripts/acceptance/map.mjs
node scripts/acceptance/site.mjs
npm.cmd --prefix mobile run typecheck
npm.cmd --prefix mobile test -- --runInBand
Set-Location recommendation-service
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
../.venv/Scripts/python.exe -m pytest -p no:cacheprovider
# Regenerate the recorded demo only when needed
$env:WRITE_REPLAY='1'
../.venv/Scripts/python.exe -m pytest tests/test_walkthrough.py -s
Remove-Item Env:WRITE_REPLAY
Set-Location ../admin-dashboard
../.venv/Scripts/python.exe -m pytest -q tests
Set-Location ..
.venv/Scripts/python.exe scripts/site.py
.venv/Scripts/python.exe -m http.server 8080 --bind 127.0.0.1 --directory website
```

Use the existing project dependencies and Chrome. Preview [home](http://127.0.0.1:8080/) and [download](http://127.0.0.1:8080/download/). Serve only website, with directory indexes enabled. Supply `--origin https://YOUR-APPROVED-HOST` to site.py for a stable /download QR. Do not publish without approval.

For a standalone local replay set the following variables in a fresh PowerShell window. The dummy loopback configuration keeps existing remote credentials out of Expo. Use the demo entry only.

```powershell
Set-Location mobile
$env:EXPO_NO_DOTENV='1'
$env:EXPO_PUBLIC_SUPABASE_URL='http://127.0.0.1:54321'
$env:EXPO_PUBLIC_SUPABASE_ANON_KEY='offline-replay'
$env:EXPO_PUBLIC_DEV_SKIP_AUTH='false'
$env:EXPO_PUBLIC_RECOMMENDATIONS_URL=''
npm.cmd start -- --clear
```

For live local development use a separate isolated Supabase project with migrations 001–012 and a dedicated test user. Set DATABASE_URL, SUPABASE_URL and SUPABASE_ANON_KEY for the isolated API and dashboard only, SKIP_AUTH=false. In recommendation-service run `../.venv/Scripts/python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000` on a trusted LAN. In admin-dashboard run `../.venv/Scripts/python.exe -m streamlit run app.py`. Supply the isolated phone-reachable Supabase URL and anon key to Expo. Set EXPO_PUBLIC_RECOMMENDATIONS_URL to http://127.0.0.1:8000 and EXPO_PUBLIC_USE_METRO_HOST=true for LAN development, or set the phone-reachable API URL directly. Never put an admin key in Expo.

## Presenter notes and viva appendix

- 0–15 s. Choose Research demo. Name the KSRTC start and point out the recorded date and candidate status.
- 15–35 s. Open the second suggestion and expand Why this place. Distances are straight lines from the start. Map numbers follow the filtered list.
- 35–55 s. Tap Compare. Full-catalogue ranks include services. Lazeezo moves from fifth (0.1597) to second (0.3639) in the synthetic snapshot. Hotel Kola stays at 0.2768 because it lacks collaborative factors. Scores are not probabilities.
- 55–75 s. Continue, Undo, Reset. The trail is exploration. Marking a visit is separate in Details.
- 75–90 s. Switch to List and show the local download page. Explain the missing signed build. Do not present the replay as live traffic.

The submitted offline experiments and report are unchanged. The active local model uses 0.7 TF-IDF cosine plus 0.3 exponential proximity with 2 km decay, then a 0.5 blend for eligible pairs without row normalisation. Five source events are required. View, favourite and visit weights are 1, 2 and 3. The service suggests related places. It does not predict the next confirmed visit.

## Release and rollback

For bundling only, run `node_modules/.bin/expo.cmd export --platform android --output-dir .expo/acceptance --max-workers 2` inside mobile. For the eventual APK, use an authorised Android build environment with existing signing credentials and an approved HTTPS API. The standalone EAS profile selects APK. Verify version code continuity, clean install, upgrade over the previous signed version, offline boot, GPS denial and all roles before running the following gate from the root with Android build tools on PATH.

```powershell
.venv/Scripts/python.exe scripts/release.py PATH_TO_APK --signer KNOWN_CERT_SHA256 --url HTTPS_APK_URL --notes RELEASE_NOTES --install-tested
```

The install flag is an operator attestation. The script checks the local signature, package and metadata. The site requires HEAD and GET access, Content-Length and CORS for a separate artifact host. It checks SHA-256 before saving. Keep the previous APK and versioned manifest for rollback. Restore its release.json if needed.

No production rollback is required. Discard the in-memory test database by exiting the test. For a persistent test environment revert the client and dashboard together, then disable the guard_marks and guard_bookings triggers only if necessary. Preserve private objects and access policies. Do not drop user tables, clear interactions or reset the working tree. Preserve the pre-existing edits in collaborative.py, evaluate.py and paper.
