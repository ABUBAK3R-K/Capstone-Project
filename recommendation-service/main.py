import asyncio
import os
import logging
from contextlib import asynccontextmanager, suppress
from typing import Literal
from uuid import UUID
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import text

from database import get_db, engine as db_engine
from security import require_admin_key, require_user_id
from recommendation.strategy import ContentProximityStrategy
from recommendation.collaborative import CollaborativeFilteringStrategy, HybridStrategy
from recommendation.service import RecommendationService

# --- Logging Setup ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("recommendation-service")

# Initialize Recommendation Service with Hybrid Strategy (Phase 2)
content_strategy = ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0)
def collaborative_model(profile: str):
    """Keep the original serving configuration unless the paper run is requested."""
    if profile == "paper":
        return CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10)
    if profile == "default":
        return CollaborativeFilteringStrategy(factors=50, iterations=15, regularization=0.01)
    raise ValueError("CITYGUIDE_MODEL must be default or paper")


collab_strategy = collaborative_model(os.getenv("CITYGUIDE_MODEL", "default"))
hybrid_strategy = HybridStrategy(content_strategy, collab_strategy, blend=0.5)
rec_service = RecommendationService(strategy=hybrid_strategy)

# Periodic background rebuild, so places added after startup (community
# contributions, newly approved businesses) start getting recommendations
# without anyone calling /refresh. 0 or unset disables it.
REFRESH_INTERVAL_MINUTES = float(os.getenv("REFRESH_INTERVAL_MINUTES", "0") or 0)


def _refresh_with_new_session() -> int:
    db = next(get_db())
    try:
        return rec_service.refresh_cache(db)
    finally:
        db.close()


async def _refresh_periodically(interval_seconds: float):
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            # The O(N^2) build is CPU/DB-bound; keep it off the event loop so
            # requests are still served while it runs.
            count = await asyncio.to_thread(_refresh_with_new_session)
            logger.info(f"Periodic refresh: rebuilt for {count} places.")
        except Exception as e:
            logger.error(f"Periodic refresh failed - {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: prepopulate cache
    try:
        if os.getenv("DATABASE_URL"):
            count = _refresh_with_new_session()
            logger.info(f"Startup: Cached recommendations for {count} places.")
        else:
            logger.warning("Startup: DATABASE_URL not set, skipping cache prepopulation.")
    except Exception as e:
        logger.error(f"Startup: Failed to prepopulate cache - {e}")

    refresher = None
    if REFRESH_INTERVAL_MINUTES > 0 and os.getenv("DATABASE_URL"):
        refresher = asyncio.create_task(_refresh_periodically(REFRESH_INTERVAL_MINUTES * 60))
        logger.info(f"Startup: periodic refresh every {REFRESH_INTERVAL_MINUTES:g} min.")

    yield

    if refresher:
        refresher.cancel()
        with suppress(asyncio.CancelledError):
            await refresher

# Initialize FastAPI application
app = FastAPI(
    title="CityGuide Recommendation Service",
    description="Hybrid content + collaborative recommendation engine",
    version="0.3.0",
    lifespan=lifespan
)

# Enable CORS for local cross-origin development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    # Auth is a bearer token in the Authorization header, never a cookie, so
    # credentialed CORS isn't needed — and must not be combined with "*".
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Pydantic Models ---
class InteractionRequest(BaseModel):
    # No user_id: it comes from the verified bearer token (see security.py).
    place_id: UUID
    interaction_type: Literal["view", "favorite", "visit"]  # mirrors the DB check constraint


@app.get("/")
def read_root():
    return {
        "message": "Welcome to the CityGuide Recommendation Service API. Visit /docs for Swagger documentation."
    }

@app.get("/health")
def health_check():
    """
    Actually pings the database rather than just checking that DATABASE_URL is
    set — a set-but-wrong connection string (bad host, expired pooler creds)
    would otherwise report "healthy" while every /recommendations call 404s
    from an empty, never-populated cache.
    """
    db_configured = bool(os.getenv("DATABASE_URL"))
    db_connected = False

    if db_configured and db_engine is not None:
        try:
            with db_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_connected = True
        except Exception as e:
            logger.error(f"Health check: database ping failed - {e}")

    payload = {
        "status": "healthy" if db_connected else "degraded",
        "database_configured": db_configured,
        "database_connected": db_connected,
        "service": "recommendation-service",
        "version": "0.3.0",
        "strategy": "hybrid (content + collaborative)",
    }
    return JSONResponse(content=payload, status_code=200 if db_connected else 503)


@app.post("/interactions")
def log_interaction(
    interaction: InteractionRequest,
    user_id: str = Depends(require_user_id),
    db: Session = Depends(get_db),
):
    """
    Logs a user-place interaction into the interactions table, attributed to
    the user who owns the bearer token. Called by the mobile app whenever a
    user opens a place detail screen.
    """
    try:
        db.execute(
            text("""
                INSERT INTO interactions (user_id, place_id, interaction_type)
                VALUES (:user_id, :place_id, :interaction_type)
            """),
            {
                "user_id": user_id,
                "place_id": str(interaction.place_id),
                "interaction_type": interaction.interaction_type,
            }
        )
        db.commit()

        logger.info(
            f"INTERACTION | user={user_id} | place={interaction.place_id} | type={interaction.interaction_type}"
        )

        return {"status": "ok"}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=404, detail="Place not found.")
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to log interaction: {e}")
        raise HTTPException(status_code=500, detail="Failed to log interaction.")


@app.get("/interactions/stats")
def interaction_stats(db: Session = Depends(get_db)):
    """
    Returns interaction volume stats for Phase 2 monitoring.
    """
    try:
        result = db.execute(text("""
            SELECT 
                COUNT(*) as total,
                COUNT(DISTINCT user_id) as unique_users,
                COUNT(DISTINCT place_id) as unique_places
            FROM interactions
        """)).fetchone()

        # Also show how many places have enough data for blended scoring
        collab_ready = db.execute(text(f"""
            SELECT COUNT(*) as cnt FROM (
                SELECT place_id FROM interactions
                GROUP BY place_id HAVING COUNT(*) >= 5
            ) sub
        """)).fetchone()

        return {
            "total_interactions": result.total,
            "unique_users": result.unique_users,
            "unique_places": result.unique_places,
            "collab_ready_places": collab_ready.cnt,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/recommendations")
def get_recommendations(
    place_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Get top-N similar places for a given place_id.
    Returns fully hydrated place data with scoring path info.
    """
    result = rec_service.get_similar_places(place_id, limit=limit)
    raw_results = result.recommendations
    scoring_path = result.scoring_path

    if not raw_results:
        raise HTTPException(status_code=404, detail="Place not found in cache or cache is empty.")
    
    logger.info(f"RECOMMENDATION | place={place_id} | path={scoring_path} | results={len(raw_results)}")

    # Hydrate: fetch full place details for the recommended IDs
    rec_ids = [r["place_id"] for r in raw_results]
    evidence = {r["place_id"]: r for r in raw_results}

    placeholders = ", ".join([f":id_{i}" for i in range(len(rec_ids))])
    params = {f"id_{i}": pid for i, pid in enumerate(rec_ids)}

    rows = db.execute(
        text(f"""
            SELECT
                id, name, category, subcategory, description,
                ST_Y(location::geometry) as lat,
                ST_X(location::geometry) as lng,
                address, images
            FROM places
            WHERE id::text IN ({placeholders})
        """),
        params
    ).fetchall()

    row_map = {str(r.id): r for r in rows}
    hydrated = []
    for rec_id in rec_ids:
        row = row_map.get(rec_id)
        if row:
            hydrated.append({
                "place_id": str(row.id),
                "name": row.name,
                "category": row.category,
                "subcategory": row.subcategory,
                "description": row.description,
                "lat": row.lat,
                "lng": row.lng,
                "address": row.address,
                "images": row.images,
                **evidence[rec_id],
            })

    return {
        "place_id": place_id,
        "scoring_path": scoring_path,
        "recommendations": hydrated,
        "model": result.model,
        "cache_version": result.version,
    }


@app.post("/recommendations/refresh", dependencies=[Depends(require_admin_key)])
def refresh_recommendations(db: Session = Depends(get_db)):
    """
    Manually triggers a rebuild of the recommendation similarity matrix cache.
    Requires the X-Admin-Key header (see security.py).
    """
    try:
        count = rec_service.refresh_cache(db)
        logger.info(f"Cache refresh: rebuilt for {count} places.")
        return {"status": "success", "message": f"Cache rebuilt for {count} places.", "cached_places_count": count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
