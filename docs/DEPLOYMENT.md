# Deploying CityGuide

Everything here runs on a free tier. Order matters: the database first, then the two Python services,
then the mobile app (which needs the services' URLs baked in at build time).

| Piece | Where | Cost | Config in this repo |
|---|---|---|---|
| Database, auth, storage | Supabase Cloud | free | `supabase/migrations/` |
| Recommendation service | Render (Docker web service) | free | `render.yaml`, `recommendation-service/Dockerfile` |
| Admin dashboard | Streamlit Community Cloud | free | `admin-dashboard/requirements.txt` |
| Mobile app | Expo Go (demo) or EAS Build APK | free | `mobile/eas.json` |

---

## 1. Supabase

The connected Android preview uses a dedicated Supabase project. Keep the session pooler URI
in the Render environment group named `Cityguides_credentials` alongside `SUPABASE_URL` and
`SUPABASE_ANON_KEY` (the publishable key). The group belongs to the Capstone-Project
environment named `DATABASE_URL`. Never include the database password in the app.

The root Dockerfile runs `recommendation-service/initialize_cityguide.py` before serving traffic.
It verifies the target and stops if it finds pre-existing application tables, users or storage.
On the empty project it applies migrations 001 through 012 and 200 unverified Overture listings
in a single transaction. A private marker prevents this step from repeating on restarts.
Do not run the seed or migrations again on the connected project. Apply future migrations
separately after reviewing the changes and taking a backup.

Grant a dashboard operator the authority role only after verifying the signed-up user's UUID.
Use `scripts/acceptance/db.mjs` for disposable database role tests.

## 2. Recommendation service on Render

The Blueprint in `render.yaml` references the existing environment group and generates
`ADMIN_API_KEY`. The service uses the root Dockerfile. For code changes use **Manual Deploy**
on the existing service and check [health](https://cityguide-recommendations.onrender.com/health).
Verify that `database_connected` is true, then test nearby search and recommendations.

Notes:
- **Free instances sleep after ~15 minutes idle** and take ~30–60 s to wake. Open `/health` a minute
  before a demo. While it's waking, the app's "Similar places" row shows its retry state; nothing else
  in the app depends on the service.
- **Memory.** The similarity cache is an N×N float32 matrix (a few copies exist briefly during a
  rebuild). ~2,000 places is comfortably inside the free 512 MB; beyond ~5,000, use a paid instance or
  seed a smaller bounding box.
- The service rebuilds its cache every `REFRESH_INTERVAL_MINUTES` (30 by default), so new community
  places and approved businesses pick up recommendations without manual action.

## 3. Admin dashboard → Streamlit Community Cloud

1. <https://share.streamlit.io> → **Create app** → this repo, branch `main`, main file
   `admin-dashboard/app.py`. Under **Advanced settings** pick Python 3.11.
2. **Secrets** (TOML — Streamlit exposes top-level keys as environment variables, which is what the
   dashboard reads):

   ```toml
   DATABASE_URL = "postgresql://postgres.<ref>:<encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres"
   SUPABASE_URL = "https://<ref>.supabase.co"
   SUPABASE_ANON_KEY = "<anon key>"
   SUPABASE_SERVICE_ROLE_KEY = "<service_role key>"
   RECOMMENDATIONS_URL = "https://<service>.onrender.com"
   ADMIN_API_KEY = "<the key Render generated>"
   SKIP_AUTH = "false"
   ```

   Never set `SKIP_AUTH = "true"` on a public deployment — it removes the login.
3. Sign in with the account you promoted to `authority` in section 1.

## 4. Mobile app

The app reads `EXPO_PUBLIC_*` values at **build/bundle time**, so they must point at the deployed
services before you start or build it.

### Option A — Expo Go (fastest for a live demo)

```bash
cd mobile
# .env: EXPO_PUBLIC_RECOMMENDATIONS_URL=https://<service>.onrender.com, plus Supabase URL/key and tile URL
npx expo start --clear --tunnel
```

`--tunnel` makes the dev server reachable from phones on any network, not only your Wi-Fi. Audience
members install **Expo Go** and scan the QR code. Your laptop must stay on with the dev server running.

### Option B — Installable Android APK (no laptop needed)

```bash
cd mobile
npx eas-cli@latest build --platform android --profile preview
```

The project is already linked to the Expo team. The preview profile contains the public
Supabase settings and Render URL. Keep the existing signing key for upgrades. The evaluator
profile is a separate offline replay. Never bundle server credentials with either profile.

## Post-deploy checklist

- [ ] Run the role tests on a disposable database
- [ ] `/health` → `database_connected: true`
- [ ] Dashboard login works with the authority account; a test report appears on its map
- [ ] In the app: sign up, open a place (Similar places loads), Save it, add a place, file a report
- [ ] `curl -X POST https://<service>.onrender.com/recommendations/refresh -H "X-Admin-Key: <key>"` → 200
