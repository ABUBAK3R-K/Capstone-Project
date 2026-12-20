import math

import numpy as np
import pytest

import evaluate
from conftest import COLLAB_SQL, COUNTS_SQL, PLACES_SQL, FakeSession, interaction_group, place, row
from recommendation.baselines import HierarchicalPOIStrategy, LightGCNStrategy
from recommendation.collaborative import COLD_START_THRESHOLD, HybridStrategy
from recommendation.strategy import RecommendationStrategy


SAMPLE_PLACES = [
    place("p0", "Shops", 13.9980, 74.5570, "bakery", "fresh bread snacks"),
    place("p1", "Shops", 13.9985, 74.5574, "bakery", "bread pastries cakes"),
    place("p2", "Religious", 13.9990, 74.5580, "mosque", "historic coastal mosque"),
    place("p3", "Tourism", 13.9810, 74.5440, "beach", "bhatkal beach lighthouse"),
    place("p4", "Public Services", 14.0010, 74.5600, "hospital", "taluk government hospital"),
    place("p5", "Tourism", 13.9825, 74.5450, "park", "sea view lighthouse point"),
]

SAMPLE_GROUPS = [
    interaction_group("u0", "p0", "visit", 2),
    interaction_group("u0", "p1", "favorite", 1),
    interaction_group("u1", "p0", "view", 1),
    interaction_group("u1", "p1", "visit", 1),
    interaction_group("u2", "p3", "visit", 2),
    interaction_group("u2", "p5", "favorite", 1),
    interaction_group("u3", "p3", "view", 1),
    interaction_group("u3", "p5", "visit", 1),
]


def test_lightgcn_outputs_normalized_matrix_and_marks_isolated_nodes():
    # p2 and p4 have zero interactions -> remain isolated_node
    session = FakeSession([(PLACES_SQL, SAMPLE_PLACES), (COLLAB_SQL, SAMPLE_GROUPS)])
    strat = LightGCNStrategy(factors=4, layers=2, seed=42)
    ids, mat = strat.build_matrix(session)

    assert ids == [p.id for p in SAMPLE_PLACES]
    assert mat.shape == (6, 6)
    assert mat.dtype == np.float32
    assert np.all(np.diag(mat) == -1.0)
    assert strat.scoring_paths["p0"] == "lightgcn_propagated"
    assert strat.scoring_paths["p2"] == "isolated_node"
    assert strat.scoring_paths["p4"] == "isolated_node"
    # Isolated node row off-diagonals are zeroed cleanly
    assert np.all(mat[2, [0, 1, 3, 4, 5]] == 0.0)


def test_lightgcn_passes_cutoff_to_sql():
    session = FakeSession([(PLACES_SQL, SAMPLE_PLACES), (COLLAB_SQL, [])])
    LightGCNStrategy(factors=4, layers=2).build_matrix(session, cutoff_time="2026-06-01")
    inter_calls = [c for c in session.executed if COLLAB_SQL in c[0]]
    assert len(inter_calls) == 1
    assert "created_at <= :cutoff_time" in inter_calls[0][0]
    assert inter_calls[0][1] == {"cutoff_time": "2026-06-01"}


def test_hierarchical_poi_strategy_handles_clusters_and_cutoff():
    session = FakeSession([(PLACES_SQL, SAMPLE_PLACES), (COLLAB_SQL, SAMPLE_GROUPS)])
    strat = HierarchicalPOIStrategy(n_clusters=3, geo_decay_km=2.0, seed=42)
    ids, mat = strat.build_matrix(session, cutoff_time="2026-06-01")

    assert ids == [p.id for p in SAMPLE_PLACES]
    assert mat.shape == (6, 6)
    assert mat.dtype == np.float32
    assert np.all(np.diag(mat) == -1.0)
    # Near + same category pair (p0, p1) beats far different category (p0, p3)
    assert mat[0, 1] > mat[0, 3]
    inter_calls = [c for c in session.executed if COLLAB_SQL in c[0]]
    assert len(inter_calls) == 1 and inter_calls[0][1] == {"cutoff_time": "2026-06-01"}


def test_hierarchical_poi_handles_empty_catalog():
    ids, mat = HierarchicalPOIStrategy().build_matrix(FakeSession([(PLACES_SQL, [])]))
    assert ids == [] and mat.size == 0


def test_hybrid_normalize_rows_rescales_collaborative_and_content():
    class Fixed(RecommendationStrategy):
        def __init__(self, ids, matrix):
            self.ids, self.matrix = ids, matrix

        def build_matrix(self, db, cutoff_time=None):
            return list(self.ids), self.matrix.copy()

    ids = ["a", "b", "c"]
    # Content row 0 max is 0.4; Collab row 0 max is 0.8
    content = np.array([
        [-1.0, 0.4, 0.2],
        [0.4, -1.0, 0.1],
        [0.2, 0.1, -1.0],
    ], dtype=np.float32)
    collab = np.array([
        [-1.0, 0.2, 0.8],
        [0.2, -1.0, 0.4],
        [0.8, 0.4, -1.0],
    ], dtype=np.float32)
    counts = [row(place_id="a", cnt=COLD_START_THRESHOLD), row(place_id="b", cnt=COLD_START_THRESHOLD), row(place_id="c", cnt=COLD_START_THRESHOLD)]

    h = HybridStrategy(Fixed(ids, content), Fixed(ids, collab), blend=0.5, normalize_rows=True)
    _, out = h.build_matrix(FakeSession([(COUNTS_SQL, counts)]))

    # Row 0: content normalized [1.0, 0.5], collab normalized [0.25, 1.0] -> avg [0.625, 0.75]
    assert np.isclose(out[0, 1], 0.625, atol=1e-5)
    assert np.isclose(out[0, 2], 0.75, atol=1e-5)


def test_ndcg_and_mrr_metrics_match_analytical_values():
    class FixedRec(RecommendationStrategy):
        def build_matrix(self, db, cutoff_time=None):
            ids = ["q", "x1", "x2", "x3"]
            m = np.array([
                [-1.0, 0.9, 0.8, 0.7],
                [0.9, -1.0, 0.1, 0.1],
                [0.8, 0.1, -1.0, 0.1],
                [0.7, 0.1, 0.1, -1.0],
            ], dtype=np.float32)
            return ids, m

    # Recommended order for "q" is ["x1", "x2", "x3"]; test item is at rank 2 ("x2")
    metrics = evaluate.score_strategy(
        FakeSession(),
        FixedRec(),
        cutoff_time=None,
        train_users={"u1": {"q"}},
        test_users={"u1": {"x2"}},
        eval_users={"u1"},
        k_values=(3,),
        measure_runtime=True,
    )
    expected_ndcg = (1.0 / math.log2(3)) / 1.0
    assert metrics["ndcg@3"] == pytest.approx(expected_ndcg, rel=1e-6)
    assert metrics["mrr@3"] == pytest.approx(0.5, rel=1e-6)
    assert metrics["fit_seconds"] >= 0.0
    assert metrics["peak_ram_mb"] >= 0.0
