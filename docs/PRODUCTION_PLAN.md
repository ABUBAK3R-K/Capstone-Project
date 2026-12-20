# CityGuide · evaluator build and public release

> Historical snapshot. See [Android demo and website](ANDROID_DEMO.md) for the current connected release and checks.

20 December 2026 · Android 17 first · Local work only

## Release decision

Target [Android 17](https://developer.android.com/about/versions/17) on a real device. Android 18 is in beta and is a secondary compatibility check. Prepare two builds. The first milestone is an installable, self-contained demonstration for a second phone. A public release follows after real service, data, privacy and device checks. Both should open from the Android launcher with the development machine switched off. No build has been signed, shared or deployed.

| Build | What the evaluator can do | Required before delivery |
|---|---|---|
| Evaluator APK | Search a local Bhatkal-area sample, select a start, inspect ranked results, continue, undo, reset, and compare a controlled experiment. The list and research data live inside the APK. The basemap currently needs connectivity. | Android package and signer continuity, authorised build environment, working tile access and an independent phone test |
| Full staging APK | Use the same Explore journey with a hosted catalogue and API, sign in, save, explicitly visit, report, submit a business and book. Use isolated accounts for each role. | Isolated Supabase project, HTTPS FastAPI service, protected dashboard, media storage, provider configuration and approved staging deployment |
| Public release | Use verified listings and services with monitoring, backups and support | Verification below, owner approval for production changes, validated signed download or store distribution |

Use the existing React Native 0.88.1, React 19.3 and Expo SDK 58.1 family as the baseline. Expo Go is optional. The project already has native build profiles. Check the [SDK compatibility table](https://docs.expo.dev/versions/) and run an online Expo dependency check before locking a release. Upgrade one SDK family at a time on a separate branch, retesting Android, camera, authentication and map behaviour. Keep PostGIS, Supabase Auth and Storage, FastAPI and the current dashboard. No concrete need for a database rewrite has been demonstrated.

## What is ready locally

- The **Explore Bhatkal** entry is an isolated review preview. It uses 200 Overture candidates and the existing content/proximity model. All 199 other candidates per source are precomputed, with no fake activity. The app filters for leisure and displays up to three. Search, category filtering and changing start stay local.
- **Research demo** is a separate six-place OSM experiment. The comparison holds the catalogue fixed while changing synthetic inputs. An ALS backend check prevents saving a replay from a different factorizer. The paper settings are opt-in with `CITYGUIDE_MODEL=paper`. The default service keeps its existing 50 factors and 0.01 regularization. The paper profile uses 16 factors and 0.10 regularization. Both use a 0.5 blend. The API records configured factors and actual backend with each cache snapshot.
- The Research panel explains the similarity model and offline Precision@10. The existing service ranks related places. Its input is one selected place. It has no ordered session input.
- The map has numbered stops, clustering, a scale, zoom controls, selected-place labels and a list fallback. The evaluator profile hides account workflows and disables session restoration. It never needs a production login.

## 1. Package the evaluator build

1. Confirm Android model, OS, evaluation date, network availability, and whether an earlier APK of com.cityguide.app has been distributed. Reuse the existing signing key for upgrades. Use a fresh device or a separate test application ID if an incumbent installation has a different signer. Never uninstall an existing user's copy to force an upgrade.
2. Choose local Android Studio/SDK and Gradle with release signing, or [EAS internal distribution](https://docs.expo.dev/review/overview/). EAS requires a signed-in account and sends project source to a remote builder. Before authorising it, inspect the upload archive and exclude .env files, key stores, original manuscripts, research datasets and raw exports. Assess available quota first. Do not send passwords, service-role keys or keystores in chat.
3. The EAS command after approval is `eas build --platform android --profile evaluator` from mobile. Check the package ID, signing certificate, Android minimum version, version code, bytes and SHA-256. Keep the signing fingerprint separately. Test a clean install and an upgrade with the development computer off, then test a cold launch and browsing with airplane mode on. A successful JS export alone does not pass this gate.
4. Share only the tested APK or a private authorised link. Publish the website and its download QR only when the owner approves. Retain the previous APK, manifest and database backup. See [handover](CITYGUIDE_HANDOVER.md) for verification commands.

## 2. Reach 200 verified places

The 2026-12-16.0 [Overture places](https://docs.overturemaps.org/guides/places/) extract covers 74.42–74.82 E, 13.89–14.19 N. Of 608 records, 495 fell inside the [Karnataka subdistrict reference polygon](https://github.com/lokesh-krishna/india-shapefiles/blob/master/STATES/KARNATAKA/KARNATAKA_SUBDISTRICTS.geojson) for Bhatkal, LGD 5488. This reference can be outdated. Confirm current limits with the local authority. Of the 200 selected, 81 are more than 3.5 km from the Bhatkal reference point. This distance is a coverage diagnostic, not a definition of town limits. The review includes Shirali and Murudeshwar area candidates.

The preview screens names, source confidence, licence, conflicting localities, repeated coordinates and similar nearby names. It keeps the highest source-confidence eligible records up to 200. It does not automatically merge neighbours, verify operating status or prove public access. Locations and category labels can be inaccurate.

| Candidate category | Rows |
|---|---:|
| Shops | 25 |
| Food | 12 |
| Lodging | 22 |
| Recreation | 14 |
| Health | 6 |
| Worship | 41 |
| Learning | 30 |
| Transport | 4 |
| Services | 46 |
| **Preview total** | **200** |

Keep the original 43 OSM rows separate. The two datasets overlap, including Hotel Kola. Do not add their counts. All 200 are pending review. Zero have been promoted by this work. Replace rejected entries with reviewed reserves from the same taluk.

- Use the [200-place review sheet](../supabase/seed/bhatkal-taluk-200.csv) for field checks. It includes coordinate links and space for corrections. Review [the local ledger](../supabase/seed/overture-review.csv) and [OSM candidates](../supabase/seed/bhatkal_places-review.csv). All communities in the taluk count. Record the town or village and flag disputed boundaries. Verify name, subtype, public access, entrance coordinates, closure status, review date, photograph permissions and duplicate branches. Prioritise markets, restaurants, beaches, transport and heritage. Keep private homes and restricted entrances out.
- Introduce a source mapping table keyed by provider and external ID before importing Overture into PostGIS. The current reviewed CSV importer accepts OSM only. Cross-check similar names and nearby points with existing rows. Preserve place IDs, bookmarks and visit references. Archive confirmed closures. Reject repeated imports that change counts or detach user data.
- Promote only reviewed records into staging. Rebuild the ranking cache, verify every newly active ID, compare totals by area and category and inspect samples. Require explicit production approval before any later promotion.

Recreate the local read-only sample with Python, PyArrow and overturemaps 2.2.0. The original extract, review ledger and boundary file are ignored local working data. The mobile snapshot contains only selected fields and the [licence](../supabase/seed/CDLA-Permissive-2.0.txt). Follow [source-specific attribution](https://docs.overturemaps.org/attribution/) for any broader distribution.

```python
import json
import requests
from overturemaps.core import record_batch_reader
import pyarrow.parquet as pq
release = "2026-12-16.0"
table = record_batch_reader("place", bbox=(74.42,13.89,74.82,14.19), release=release).read_all()
pq.write_table(table, f"supabase/seed/bhatkal-taluk-{release}.parquet")
url = "https://raw.githubusercontent.com/lokesh-krishna/india-shapefiles/master/STATES/KARNATAKA/KARNATAKA_SUBDISTRICTS.geojson"
data = requests.get(url, timeout=60)
data.raise_for_status()
polygon, = [f for f in data.json()["features"] if f["properties"]["Subdt_LGD"] == 5488]
with open("supabase/seed/bhatkal-review-boundary.geojson", "x") as f:
    json.dump(polygon, f)
```

Run `.venv/Scripts/python.exe supabase/seed/preview.py` from the root. Back up completed reviews first. Keep reviewer decisions in a separate durable ledger before re-extracting. The generator rebuilds the derived review file and preview JSON.

## 3. Make the map dependable

Use a licensed vector style with verified Bhatkal labels, road coverage, water, attribution, quotas and offline rights. Prototype [MapLibre Native](https://maplibre.org/maplibre-react-native/docs/setup/expo/) behind the existing map interface in a native build. Preserve the chosen place between list, flat and optional 35° tilt. Use actual building heights only. Fit visible pins above the sheet, avoid overlapping labels and give clusters accessible list equivalents. No paid provider or offline tile copying without permission.

On the evaluator phone compare both renderers with the 200-place preview and the dense Bengaluru sample. Test GPS denied, no network, broken tiles, large text and 20 rapid start changes. Measure cold launch separately, aim for at least 30 fps during pans and under one second warm p95 across 30 selections. Record memory, crashes, data transfer and APK size. Keep the flat fallback if the native prototype regresses.

## 4. Demonstrate the research accurately

The [paper](../paper/main.tex) reports Precision@10 of 0.0297 for content/proximity and 0.0516 for tuned hybrid on a simulated 300-place study with 80 users, seed 42. Their ratio is about 1.74. This is an offline comparison. Neither the 200-place review sample nor the six-place comparison reproduces that benchmark. Before claiming reproduction, freeze the original catalogue, simulator, timestamps, split and environment, rerun the submitted experiment and publish a comparison table with any differences.

### Additional simulated next-visit experiment

Run `.venv/Scripts/python.exe recommendation-service/scripts/next_visit_demo.py` after regenerating preview.json. It reuses the project's simulator, seed 42, 80 artificial users, eight groups, 90 days and a mean 120 interactions per user across 73 shopping, lodging, food and recreation candidates. Only visit events count. Visits are ordered per simulated person. Repeated consecutive visits to the same place are collapsed. The target is the next distinct simulated place, without real trip boundaries.

The first 712 transitions provide the training counts. The final 179 from 72 simulated users are held out chronologically. For a selected source, rank by observed next-stop counts and break ties with the content/proximity score. All test sources appeared in training. No real-visitor performance or cold-source performance can be inferred.

| Method | Recall@3 | Mean reciprocal rank |
|---|---:|---:|
| Nearest | 0.0447 | 0.0846 |
| Popularity | **0.0894** | **0.1217** |
| Content and distance | 0.0726 | 0.0917 |
| Transition counts | 0.0615 | 0.0902 |

The transition model lost to popularity in this run. The simulator assigns random timestamps and group preferences. It does not simulate realistic travel. These results are a pipeline demonstration, separate from the paper. They are not a reason to replace the live recommender.

### Real pilot

For a new next-POI study, obtain opt-in visit sessions with pseudonymous participant, session ID, ordered place IDs and timestamps. Avoid background GPS collection. Allow withdrawal and deletion. Exclude views, browsing trails, saves and synthetic events from real test labels. The current one-time visit mark cannot represent repeat visits. Add a separate event table with per-retry IDs and participant-only access.

Given the last confirmed stop and prefix, predict the first subsequent confirmed place in the same session. Freeze chronological train, validation and test cutoffs before fitting. Compare nearest, popularity, current hybrid and a smoothed first-order transition model. Measure Recall@3, MRR, catalogue coverage, user count, eligible transitions and cold starts on identical held-out prefixes. Report uncertainty by participant. If evidence is insufficient, keep the UI labelled Suggested next stops and show the research as experimental. Only consider a sequence neural network if it beats the simple baselines on unseen data.

## 5. Full product acceptance

- Verify customer sign-in, session expiry, account switching, retained saves after restart, add-place validation, booking, orders, cancellation and blocked duplicate submissions.
- Verify merchant registration, restricted document access, approval, public listing, service availability, booking response and rejected cross-account actions.
- Verify private photo upload and retry, coordinate confirmation, authority triage, reporter-visible timeline and unrelated-account denial. Audit access to legacy public photos separately before migration.
- Confirm TLS, least-privilege access, rate limits, backup restoration, scheduled cache refresh, stale-cache monitoring, crash reporting without personal data, privacy notice, retention and a rollback rehearsal. Record evidence by device and build. Owner approval remains required for deployment or production writes.
