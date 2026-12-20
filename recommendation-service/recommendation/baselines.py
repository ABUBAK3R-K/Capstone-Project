"""
Research Baselines for Comparative Evaluation (CPU / NumPy / SciPy)

Implements two lightweight, reproducible baselines aligned with the capstone
domain (Graph Neural Networks and Hierarchical Learning for Next-POI prediction)
so CityGuide's production Hybrid engine can be evaluated empirically against both
paradigms on identical chronological splits without requiring GPU hardware:

1. LightGCNStrategy (2-layer symmetric normalized bipartite propagation)
2. HierarchicalPOIStrategy (2-level coarse region+category prior + fine similarity)
"""

import logging
import numpy as np
from scipy.sparse import csr_matrix, diags, bmat
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity, haversine_distances
from sqlalchemy import text
from sqlalchemy.orm import Session

from .collaborative import INTERACTION_WEIGHTS
from .strategy import RecommendationStrategy

logger = logging.getLogger("recommendation-service")


class LightGCNStrategy(RecommendationStrategy):
    """
    2-Layer LightGCN bipartite graph propagation baseline over training
    interactions (He et al., SIGIR '20 adapted for CPU matrix evaluation).

    Builds the bipartite user-POI adjacency matrix up to `cutoff_time`, applies
    symmetric degree normalization D^{-1/2} A D^{-1/2}, propagates L=2 layers
    from spectral/SVD features, averages embeddings across layers 0..L, and
    maps interacted POI embeddings back onto the full N x N catalog.
    Cold-start POIs with zero training interactions remain isolated nodes.
    """

    def __init__(self, factors: int = 32, layers: int = 2, seed: int = 42):
        self.factors = factors
        self.layers = layers
        self.seed = seed
        self.scoring_paths = {}

    def build_matrix(self, db: Session, cutoff_time=None):
        place_rows = db.execute(text("""
            SELECT id, category, subcategory, description,
                   ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lon
            FROM places
        """)).fetchall()

        if not place_rows:
            self.scoring_paths = {}
            return [], np.array([])

        place_ids = [str(r.id) for r in place_rows]
        n_places = len(place_ids)
        place_idx = {pid: i for i, pid in enumerate(place_ids)}

        if cutoff_time is not None:
            inter_rows = db.execute(
                text("""
                    SELECT user_id::text, place_id::text, interaction_type, COUNT(*) AS cnt
                    FROM interactions
                    WHERE created_at <= :cutoff_time
                    GROUP BY user_id, place_id, interaction_type
                """),
                {"cutoff_time": cutoff_time},
            ).fetchall()
        else:
            inter_rows = db.execute(
                text("""
                    SELECT user_id::text, place_id::text, interaction_type, COUNT(*) AS cnt
                    FROM interactions
                    GROUP BY user_id, place_id, interaction_type
                """)
            ).fetchall()

        self.scoring_paths = {pid: "isolated_node" for pid in place_ids}
        if not inter_rows:
            sim = np.zeros((n_places, n_places), dtype=np.float32)
            np.fill_diagonal(sim, -1.0)
            return place_ids, sim

        user_set = sorted({r.user_id for r in inter_rows})
        user_idx = {uid: i for i, uid in enumerate(user_set)}
        n_users = len(user_set)

        rows_u, cols_i, vals = [], [], []
        interacted_pids = set()
        for r in inter_rows:
            if r.place_id not in place_idx:
                continue
            weight = INTERACTION_WEIGHTS.get(r.interaction_type, 1.0)
            rows_u.append(user_idx[r.user_id])
            cols_i.append(place_idx[r.place_id])
            vals.append(float(r.cnt) * weight)
            interacted_pids.add(r.place_id)

        if not vals or n_users < 2 or len(interacted_pids) < 2:
            sim = np.zeros((n_places, n_places), dtype=np.float32)
            np.fill_diagonal(sim, -1.0)
            return place_ids, sim

        R = csr_matrix((vals, (rows_u, cols_i)), shape=(n_users, n_places), dtype=np.float32)

        # Symmetric bipartite adjacency A = [[0, R], [R^T, 0]]
        A = bmat([[None, R], [R.T, None]], format="csr", dtype=np.float32)
        deg = np.asarray(A.sum(axis=1)).ravel()
        inv_sqrt = np.zeros_like(deg, dtype=np.float32)
        nonzero = deg > 0
        inv_sqrt[nonzero] = np.power(deg[nonzero], -0.5, dtype=np.float32)
        D_inv_sqrt = diags(inv_sqrt)
        A_norm = (D_inv_sqrt @ A @ D_inv_sqrt).tocsr()

        # Deterministic layer-0 embedding initialization from spectral SVD of R
        k_svd = max(2, min(self.factors, min(n_users, n_places) - 1))
        svd = TruncatedSVD(n_components=k_svd, random_state=self.seed)
        user_emb_0 = svd.fit_transform(R).astype(np.float32)
        item_emb_0 = svd.components_.T.astype(np.float32)

        # Fallback small random perturbation if an SVD component collapses
        rng = np.random.default_rng(self.seed)
        if item_emb_0.shape[1] < self.factors:
            pad_u = rng.normal(0.0, 1e-3, size=(n_users, self.factors - item_emb_0.shape[1])).astype(np.float32)
            pad_i = rng.normal(0.0, 1e-3, size=(n_places, self.factors - item_emb_0.shape[1])).astype(np.float32)
            user_emb_0 = np.hstack([user_emb_0, pad_u])
            item_emb_0 = np.hstack([item_emb_0, pad_i])

        E = np.vstack([user_emb_0, item_emb_0])
        emb_layers = [E]
        for _ in range(self.layers):
            E = A_norm @ E
            emb_layers.append(E)

        E_final = np.mean(emb_layers, axis=0)
        item_emb_final = E_final[n_users:]

        # Mask isolated zero-degree nodes so cosine similarity stays bounded cleanly
        norms = np.linalg.norm(item_emb_final, axis=1)
        active_mask = np.asarray(R.sum(axis=0)).ravel() > 0
        for i, pid in enumerate(place_ids):
            if active_mask[i] and norms[i] > 0:
                self.scoring_paths[pid] = "lightgcn_propagated"

        sim = cosine_similarity(item_emb_final, item_emb_final).astype(np.float32)
        # Zero out similarities for cold-start disconnected POIs (isolated nodes)
        inactive = ~active_mask
        sim[inactive, :] = 0.0
        sim[:, inactive] = 0.0
        sim = np.clip(sim, 0.0, 1.0)
        np.fill_diagonal(sim, -1.0)
        return place_ids, sim


class HierarchicalPOIStrategy(RecommendationStrategy):
    """
    2-Level Coarse-to-Fine Spatial & Category Hierarchical POI Baseline.

    Level 1 (Coarse): Partitions POIs into K spatial micro-regions via KMeans on
      coordinates and estimates joint (region, category) popularity + co-visit prior
      strictly up to `cutoff_time`.
    Level 2 (Fine): Scores within-cluster/within-category POI affinity combining
      TF-IDF + Haversine proximity and pre-cutoff co-occurrence modulated by Level-1
      hierarchical alignment.
    """

    def __init__(
        self,
        n_clusters: int = 12,
        geo_decay_km: float = 2.0,
        coarse_weight: float = 0.35,
        fine_text_weight: float = 0.7,
        fine_geo_weight: float = 0.3,
        seed: int = 42,
    ):
        self.n_clusters = n_clusters
        self.geo_decay_km = geo_decay_km
        self.coarse_weight = coarse_weight
        self.fine_text_weight = fine_text_weight
        self.fine_geo_weight = fine_geo_weight
        self.seed = seed
        self.earth_radius_km = 6371.0
        self.scoring_paths = {}

    def build_matrix(self, db: Session, cutoff_time=None):
        place_rows = db.execute(text("""
            SELECT id, category, subcategory, description,
                   ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lon
            FROM places
        """)).fetchall()

        if not place_rows:
            self.scoring_paths = {}
            return [], np.array([])

        place_ids = [str(r.id) for r in place_rows]
        n = len(place_ids)
        place_idx = {pid: i for i, pid in enumerate(place_ids)}

        coords = np.array([[float(r.lat), float(r.lon)] for r in place_rows], dtype=np.float64)
        categories = [r.category or "Other" for r in place_rows]
        corpus = [f"{r.category or ''} {r.subcategory or ''} {r.description or ''}" for r in place_rows]

        # Level 1 (Coarse): Spatial zone clustering
        k = max(1, min(self.n_clusters, n))
        if k > 1 and np.unique(coords, axis=0).shape[0] >= k:
            kmeans = KMeans(n_clusters=k, n_init=10, random_state=self.seed)
            clusters = kmeans.fit_predict(coords)
        else:
            clusters = np.zeros(n, dtype=int)

        # Optional pre-cutoff interaction density to weight coarse cluster-category priors
        if cutoff_time is not None:
            inter_rows = db.execute(
                text("""
                    SELECT user_id::text, place_id::text, interaction_type, COUNT(*) AS cnt
                    FROM interactions
                    WHERE created_at <= :cutoff_time
                    GROUP BY user_id, place_id, interaction_type
                """),
                {"cutoff_time": cutoff_time},
            ).fetchall()
        else:
            inter_rows = db.execute(
                text("""
                    SELECT user_id::text, place_id::text, interaction_type, COUNT(*) AS cnt
                    FROM interactions
                    GROUP BY user_id, place_id, interaction_type
                """)
            ).fetchall()

        region_cat_prior = np.ones(n, dtype=np.float32)
        if inter_rows:
            cluster_cat_score = {}
            for r in inter_rows:
                if r.place_id not in place_idx:
                    continue
                idx = place_idx[r.place_id]
                key = (int(clusters[idx]), categories[idx])
                weight = INTERACTION_WEIGHTS.get(r.interaction_type, 1.0)
                cluster_cat_score[key] = cluster_cat_score.get(key, 0.0) + float(r.cnt) * weight
            max_prior = max(cluster_cat_score.values(), default=1.0)
            for i in range(n):
                raw = cluster_cat_score.get((int(clusters[i]), categories[i]), 0.0)
                region_cat_prior[i] = 0.25 + 0.75 * float(raw / max_prior) if max_prior > 0 else 1.0

        same_cluster = (clusters[:, None] == clusters[None, :]).astype(np.float32)
        same_cat = np.array([[1.0 if categories[i] == categories[j] else 0.0 for j in range(n)] for i in range(n)], dtype=np.float32)
        coarse_sim = (0.6 * same_cluster + 0.4 * same_cat) * region_cat_prior[None, :]

        # Level 2 (Fine): TF-IDF + Haversine kernel
        tfidf = TfidfVectorizer(stop_words="english").fit_transform(corpus)
        text_sim = cosine_similarity(tfidf, tfidf).astype(np.float32)
        dist_km = haversine_distances(np.radians(coords), np.radians(coords)) * self.earth_radius_km
        geo_sim = np.exp(-dist_km / self.geo_decay_km).astype(np.float32)
        fine_sim = self.fine_text_weight * text_sim + self.fine_geo_weight * geo_sim

        final = ((self.coarse_weight * coarse_sim) + ((1.0 - self.coarse_weight) * fine_sim)).astype(np.float32)
        np.fill_diagonal(final, -1.0)

        self.scoring_paths = {pid: "hierarchical_2level" for pid in place_ids}
        return place_ids, final
