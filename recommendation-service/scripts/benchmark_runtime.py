"""
Reproducible Multi-Seed Offline Accuracy, Runtime Latency & Memory Benchmark
for CityGuide Recommendation Engine + Research Baselines.

Evaluates 5 paradigms (and untuned vs tuned/row-normalized Hybrid variants) on:
  1. Real Bhatkal Town OpenStreetMap Catalog (N = 43 POIs, Tier-3 regime)
  2. Real Central Bengaluru OpenStreetMap Catalog (N = 300 deterministic subset,
     plus scalability stress runs at N = 300, 1000, 2000 from the 3,002 OSM capture)

Outputs exact reproducibility artifacts to benchmarks/benchmark_results.json.
"""

import json
import os
import platform
import random
import sys
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
from fastapi.testclient import TestClient

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

import evaluate  # noqa: E402
import main as api_main  # noqa: E402
from recommendation.baselines import HierarchicalPOIStrategy, LightGCNStrategy  # noqa: E402
from recommendation.collaborative import CollaborativeFilteringStrategy, HybridStrategy  # noqa: E402
from recommendation.service import RecommendationService  # noqa: E402
from recommendation.strategy import ContentProximityStrategy  # noqa: E402
from scripts import generate_synthetic_interactions as gen  # noqa: E402


SEEDS = [42, 43, 44, 45, 46]
K_VALUES = (5, 10)
N_HTTP_QUERIES = 500


class CutoffInMemorySession:
    """Deterministic local SQL-fragment emulator enforcing `created_at <= :cutoff_time`
    identically to PostgreSQL's `interactions` table."""

    def __init__(self, places_list, interactions_list):
        self.place_rows = [
            SimpleNamespace(
                id=p["id"],
                category=p.get("category"),
                subcategory=p.get("subcategory"),
                description=p.get("description"),
                lat=float(p["lat"]),
                lon=float(p["lon"]),
            )
            for p in places_list
        ]
        self.interactions = list(interactions_list)

    def execute(self, clause, params=None):
        sql = str(clause)
        params = params or {}
        cutoff = params.get("cutoff_time")

        class _Res:
            def __init__(self, rows):
                self._rows = rows

            def fetchall(self):
                return self._rows

            def fetchone(self):
                return self._rows[0] if self._rows else None

        if "FROM places" in sql:
            return _Res(self.place_rows)

        if "GROUP BY user_id, place_id, interaction_type" in sql:
            counts = defaultdict(int)
            for r in self.interactions:
                if cutoff is not None and r["created_at"] > cutoff:
                    continue
                counts[(r["user_id"], r["place_id"], r["interaction_type"])] += 1
            rows = [
                SimpleNamespace(user_id=uid, place_id=pid, interaction_type=itype, cnt=cnt)
                for (uid, pid, itype), cnt in counts.items()
            ]
            return _Res(rows)

        if "GROUP BY place_id" in sql:
            counts = defaultdict(int)
            for r in self.interactions:
                if cutoff is not None and r["created_at"] > cutoff:
                    continue
                counts[r["place_id"]] += 1
            return _Res([SimpleNamespace(place_id=pid, cnt=cnt) for pid, cnt in counts.items()])

        return _Res([])


def make_catalog_strategies(n_places: int):
    n_clusters = max(4, min(12, n_places // 4))
    return {
        "Content-Proximity": ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
        "Collab-ALS (f=50, g=0.01)": CollaborativeFilteringStrategy(factors=50, iterations=15, regularization=0.01),
        "Collab-ALS (f=16, g=0.10)": CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10),
        "LightGCN (L=2, f=32)": LightGCNStrategy(factors=32, layers=2, seed=42),
        "Hierarchical (2-Level)": HierarchicalPOIStrategy(n_clusters=n_clusters, geo_decay_km=2.0, seed=42),
        "Hybrid (Untuned b=0.5)": HybridStrategy(
            ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
            CollaborativeFilteringStrategy(factors=50, iterations=15, regularization=0.01),
            blend=0.5,
            normalize_rows=False,
        ),
        "Hybrid (Tuned Norm b=0.3)": HybridStrategy(
            ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
            CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10),
            blend=0.3,
            normalize_rows=True,
        ),
        "Hybrid (Tuned Norm b=0.5)": HybridStrategy(
            ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
            CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10),
            blend=0.5,
            normalize_rows=True,
        ),
        "Hybrid (Tuned Norm b=0.7)": HybridStrategy(
            ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
            CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10),
            blend=0.7,
            normalize_rows=True,
        ),
    }


def eval_city_multiseed(city_name: str, places: list, n_users: int, per_user: int, n_groups: int):
    print(f"\n=== Multi-seed Evaluation: {city_name} (N={len(places)}, users={n_users}, per_user={per_user}) ===")
    per_strategy_runs = defaultdict(list)

    for seed in SEEDS:
        rng = random.Random(seed)
        gen_places = [
            {"id": p["id"], "category": p["category"], "lat": p["lat"], "lng": p["lon"]}
            for p in places
        ]
        users = gen.make_users(rng, gen_places, n_users, n_groups)
        interactions = gen.generate_interactions(rng, gen_places, users, per_user, days=90)
        row_objs = [
            SimpleNamespace(
                user_id=r["user_id"],
                place_id=r["place_id"],
                interaction_type=r["interaction_type"],
                created_at=r["created_at"],
            )
            for r in interactions
        ]
        train_data, test_data = evaluate.temporal_split(row_objs, train_ratio=0.8)
        train_users = evaluate.build_user_items(train_data)
        test_users = evaluate.build_user_items(test_data)
        eval_users = set(train_users.keys()) & set(test_users.keys())
        cutoff_time = train_data[-1].created_at
        session = CutoffInMemorySession(places, interactions)

        strategies = make_catalog_strategies(len(places))
        for sname, strat in strategies.items():
            metrics = evaluate.score_strategy(
                session,
                strat,
                cutoff_time,
                train_users,
                test_users,
                eval_users,
                K_VALUES,
                measure_runtime=True,
            )
            per_strategy_runs[sname].append(metrics)

    summary = {}
    metric_keys = [
        "precision@5", "precision@10",
        "recall@5", "recall@10",
        "ndcg@5", "ndcg@10", "mrr@10",
        "coverage", "fit_seconds", "peak_ram_mb", "query_mean_ms", "query_p95_ms",
    ]
    for sname, runs in per_strategy_runs.items():
        agg = {}
        for k in metric_keys:
            vals = [float(r[k]) for r in runs]
            agg[k] = {
                "mean": round(float(np.mean(vals)), 4),
                "std": round(float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0, 4),
            }
        # Record path distribution from seed 42 (first run)
        agg["paths_seed42"] = runs[0]["paths"]
        summary[sname] = agg
        print(
            f"  {sname:28s} | P@5={agg['precision@5']['mean']:.4f} | P@10={agg['precision@10']['mean']:.4f} "
            f"| R@10={agg['recall@10']['mean']:.4f} | NDCG@10={agg['ndcg@10']['mean']:.4f} "
            f"| MRR@10={agg['mrr@10']['mean']:.4f} | Cov={agg['coverage']['mean']:.1f}% "
            f"| Fit={agg['fit_seconds']['mean']:.3f}s | RAM={agg['peak_ram_mb']['mean']:.2f}MB"
        )
    return summary


def run_scalability_and_http_benchmark(blr_all: list):
    print("\n=== Scalability & Runtime Latency Benchmark (N = 300, 1000, 2000 POIs) ===")
    scale_results = {}
    for n_pois in (300, 1000, 2000):
        subset = blr_all[:n_pois]
        rng = random.Random(42)
        gen_places = [
            {"id": p["id"], "category": p["category"], "lat": p["lat"], "lng": p["lon"]}
            for p in subset
        ]
        n_users = max(80, n_pois // 4)
        users = gen.make_users(rng, gen_places, n_users, 8)
        interactions = gen.generate_interactions(rng, gen_places, users, per_user=25, days=90)
        session = CutoffInMemorySession(subset, interactions)

        strats = {
            "Content-Proximity": ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
            "Collab-ALS (f=16)": CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10),
            "LightGCN (L=2, f=32)": LightGCNStrategy(factors=32, layers=2, seed=42),
            "Hierarchical (2-Level)": HierarchicalPOIStrategy(n_clusters=12, geo_decay_km=2.0, seed=42),
            "Hybrid (Tuned Norm b=0.3)": HybridStrategy(
                ContentProximityStrategy(text_weight=0.7, geo_weight=0.3, geo_decay_km=2.0),
                CollaborativeFilteringStrategy(factors=16, iterations=15, regularization=0.10),
                blend=0.3,
                normalize_rows=True,
            ),
        }
        scale_results[str(n_pois)] = {}
        query_ids = [p["id"] for p in subset]
        for sname, strat in strats.items():
            tracemalloc.start()
            t0 = time.perf_counter()
            svc = RecommendationService(strategy=strat)
            svc.refresh_cache(session)
            fit_s = time.perf_counter() - t0
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            lat_ms = []
            for q_idx in range(N_HTTP_QUERIES):
                pid = query_ids[q_idx % len(query_ids)]
                qt0 = time.perf_counter()
                svc.get_similar_places(pid, limit=10)
                lat_ms.append((time.perf_counter() - qt0) * 1000.0)

            matrix_mb = round((n_pois * n_pois * 4) / (1024.0 * 1024.0), 3)
            rec = {
                "fit_seconds": round(fit_s, 4),
                "peak_ram_mb": round(peak_bytes / (1024.0 * 1024.0), 3),
                "matrix_float32_mb": matrix_mb,
                "ram_query_mean_ms": round(float(np.mean(lat_ms)), 4),
                "ram_query_p95_ms": round(float(np.percentile(lat_ms, 95)), 4),
            }
            scale_results[str(n_pois)][sname] = rec
            print(
                f"  N={n_pois:4d} | {sname:26s} | fit={rec['fit_seconds']:.3f}s "
                f"| peak_RAM={rec['peak_ram_mb']:.2f}MB | mat={matrix_mb:.2f}MB "
                f"| query_mean={rec['ram_query_mean_ms']:.3f}ms | query_p95={rec['ram_query_p95_ms']:.3f}ms"
            )

    # Measure genuine local FastAPI ASGI endpoint latency (N=300 places, warm RAM cache, 500 HTTP calls)
    subset_300 = blr_all[:300]
    rng = random.Random(42)
    gen_places = [{"id": p["id"], "category": p["category"], "lat": p["lat"], "lng": p["lon"]} for p in subset_300]
    users = gen.make_users(rng, gen_places, 80, 8)
    interactions = gen.generate_interactions(rng, gen_places, users, per_user=30, days=90)
    sess_300 = CutoffInMemorySession(subset_300, interactions)
    api_main.rec_service.refresh_cache(sess_300)

    # Override get_db so FastAPI TestClient hydrates place names from local catalog cleanly without Postgres
    place_lookup = {
        p["id"]: SimpleNamespace(
            id=p["id"],
            name=p["name"],
            category=p["category"],
            subcategory=p["subcategory"],
            description=p["description"],
            images=[],
            source="osm_seed",
            lat=p["lat"],
            lon=p["lon"],
        )
        for p in subset_300
    }

    class _MockHydrateDB:
        def execute(self, clause, params=None):
            ids = (params or {}).get("ids", [])

            class _R:
                def fetchall(self_inner):
                    return [place_lookup[str(pid)] for pid in ids if str(pid) in place_lookup]

            return _R()

    def _override_get_db():
        yield _MockHydrateDB()

    api_main.app.dependency_overrides[api_main.get_db] = _override_get_db
    client = TestClient(api_main.app)
    http_lat_ms = []
    # 20 warmup calls
    for idx in range(20):
        client.get("/recommendations", params={"place_id": subset_300[idx]["id"], "limit": 10})
    for idx in range(N_HTTP_QUERIES):
        pid = subset_300[idx % 300]["id"]
        t0 = time.perf_counter()
        resp = client.get("/recommendations", params={"place_id": pid, "limit": 10})
        http_lat_ms.append((time.perf_counter() - t0) * 1000.0)
        assert resp.status_code == 200
    api_main.app.dependency_overrides.clear()

    http_stats = {
        "n_places": 300,
        "n_requests": N_HTTP_QUERIES,
        "fastapi_http_mean_ms": round(float(np.mean(http_lat_ms)), 3),
        "fastapi_http_p95_ms": round(float(np.percentile(http_lat_ms, 95)), 3),
    }
    print(
        f"  FastAPI TestClient GET /recommendations (N=300, 500 calls): "
        f"mean={http_stats['fastapi_http_mean_ms']}ms, p95={http_stats['fastapi_http_p95_ms']}ms"
    )
    return scale_results, http_stats


def main():
    bench_dir = SERVICE_ROOT / "benchmarks"
    bhatkal = json.loads((bench_dir / "bhatkal_places.json").read_text(encoding="utf-8"))
    bengaluru_all = json.loads((bench_dir / "bengaluru_places.json").read_text(encoding="utf-8"))

    # Use deterministic 300-place slice of Bengaluru OSM matching historical reference catalog size
    blr_300 = bengaluru_all[:300]

    bhatkal_summary = eval_city_multiseed("Bhatkal_OSM", bhatkal, n_users=40, per_user=20, n_groups=5)
    blr_summary = eval_city_multiseed("Bengaluru_OSM_300", blr_300, n_users=80, per_user=30, n_groups=8)
    scale_results, http_stats = run_scalability_and_http_benchmark(bengaluru_all)

    payload = {
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "seeds": SEEDS,
        },
        "datasets": {
            "bhatkal_osm_count": len(bhatkal),
            "bengaluru_osm_total_fetched": len(bengaluru_all),
            "bengaluru_eval_slice_count": len(blr_300),
        },
        "bhatkal_multiseed": bhatkal_summary,
        "bengaluru_multiseed": blr_summary,
        "scalability": scale_results,
        "fastapi_http_local": http_stats,
    }
    out_file = bench_dir / "benchmark_results.json"
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved complete benchmark results -> {out_file}")


if __name__ == "__main__":
    main()
