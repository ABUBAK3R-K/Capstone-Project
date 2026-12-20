from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
import threading
from dataclasses import dataclass, field

import numpy as np
from sqlalchemy.orm import Session
from .strategy import RecommendationStrategy


@dataclass(frozen=True)
class SimilarityCache:
    """One immutable build of the similarity matrix.

    Everything a lookup needs lives in a single object that is swapped in with
    one attribute assignment, so a request running while a refresh completes
    sees either the old build or the new one — never the new index map paired
    with the old matrix (which returned the wrong row, or raised IndexError
    when the catalogue had grown).
    """

    place_ids: list = field(default_factory=list)
    similarity_matrix: np.ndarray = field(default_factory=lambda: np.array([]))
    place_index_map: dict = field(default_factory=dict)
    coordinates: dict = field(default_factory=dict)
    factors: frozenset | None = None
    version: str = ""
    model: dict = field(default_factory=dict)
    scoring_paths: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SimilarPlacesResult:
    recommendations: list
    scoring_path: str
    version: str = ""
    model: dict = field(default_factory=dict)


class RecommendationService:
    def __init__(self, strategy: RecommendationStrategy):
        """
        Initializes the service with a specific recommendation strategy.
        """
        self.strategy = strategy
        self._cache = SimilarityCache()
        # Builds are serialized: HybridStrategy mutates its scoring_paths while
        # building, so two overlapping refreshes (startup, /refresh, the
        # periodic task) could otherwise interleave. Reads never take the lock.
        self._build_lock = threading.Lock()

    @property
    def cached_place_ids(self) -> list:
        return list(self._cache.place_ids)

    def refresh_cache(self, db: Session, cutoff_time=None):
        """
        Recomputes the similarity matrix using the injected strategy.
        Should be called on app startup and via the /refresh endpoint.

        `cutoff_time` is forwarded to the strategy and, for strategies that
        read `interactions`, restricts training data to rows created at or
        before that timestamp. Production callers (startup, /refresh) omit it
        to use the full dataset; evaluate.py sets it to the training cutoff.
        """
        with self._build_lock:
            place_ids, sim_matrix = self.strategy.build_matrix(db, cutoff_time)
            # HybridStrategy records blended/content_only per place during the
            # build; snapshot it alongside the matrix it describes.
            scoring_paths = dict(getattr(self.strategy, "scoring_paths", {}) or {})

            if len(set(place_ids)) != len(place_ids):
                raise ValueError("Duplicate catalogue ID")
            content = getattr(self.strategy, "content_strategy", self.strategy)
            config = {"strategy": type(self.strategy).__name__}
            for obj, keys in [(content, ("text_weight","geo_weight","geo_decay_km")),
                              (self.strategy, ("blend","normalize_rows"))]:
                config.update({k: getattr(obj,k) for k in keys if hasattr(obj,k)})
            collab = getattr(self.strategy, "collab_strategy", None)
            if collab is not None and hasattr(collab, "backend"):
                config["collaborative_backend"] = collab.backend if place_ids else "inactive"
                config["configured_als"] = {
                    "factors": collab.factors,
                    "regularization": collab.regularization,
                    "iterations": collab.iterations,
                }
            self._cache = SimilarityCache(
                place_ids=list(place_ids),
                similarity_matrix=sim_matrix,
                place_index_map={pid: idx for idx, pid in enumerate(place_ids)},
                scoring_paths=scoring_paths,
                coordinates=dict(getattr(content,"coordinates",{})),
                factors=getattr(self.strategy,"factor_ids",None),
                model=config,
                version=datetime.now(timezone.utc).isoformat(),
            )
        return len(place_ids)

    def get_similar_places(self, place_id: str, limit: int = 10) -> SimilarPlacesResult:
        """
        Retrieves the top-N similar places for a given place_id using the cached
        matrix, plus which scoring path (blended vs content_only) served it.
        The path is returned per call rather than stored on the service, so
        concurrent requests can't overwrite each other's answer.
        """
        cache = self._cache  # one read: every lookup below uses the same build

        if place_id not in cache.place_index_map:
            return SimilarPlacesResult(recommendations=[], scoring_path="unknown")

        scoring_path = cache.scoring_paths.get(place_id, "content_only")
        idx = cache.place_index_map[place_id]

        # O(1) lookup for this place's similarity row
        similarities = cache.similarity_matrix[idx]

        # Stable IDs break exact ties regardless of database row order.
        candidates = (i for i, score in enumerate(similarities) if i != idx and score >= 0)
        top = sorted(candidates, key=lambda i: (-similarities[i], cache.place_ids[i]))
        results = []
        for i in top[:max(0, limit)]:
            target = cache.place_ids[i]
            path = scoring_path
            if path == "blended" and cache.factors is not None and target not in cache.factors:
                path = "content_only"
            evidence = {}
            if place_id in cache.coordinates and target in cache.coordinates:
                a, b = map(radians, cache.coordinates[place_id])
                c, d = map(radians, cache.coordinates[target])
                h = sin((a-c)/2)**2 + cos(a)*cos(c)*sin((b-d)/2)**2
                evidence["distance_m"] = round(12742000 * asin(sqrt(min(1,h))))
                evidence["reason_codes"] = ["metadata", "distance"]
                if path == "blended":
                    evidence["reason_codes"].append("collaborative_blend")
            results.append({
                "place_id": target,
                "rank": len(results)+1,
                "similarity_score": round(float(similarities[i]), 4),
                "scoring_path": path,
                **evidence,
            })
        return SimilarPlacesResult(results, scoring_path, cache.version, cache.model)
