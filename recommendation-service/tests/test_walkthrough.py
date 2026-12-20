"""Replay generation exercises the production ASGI route with isolated rows."""
import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

import main
from conftest import FakeSession, row
from recommendation.service import RecommendationService

ROOT = Path(__file__).resolve().parents[2]


def catalogue():
    with (ROOT / "supabase/seed/bhatkal_places-review.csv").open(encoding="utf8") as f:
        selected = {"bus_station": "Transport", "restaurant": "Food", "clothes": "Shops",
                    "motel": "Lodging", "fuel": "Services"}
        return [row(id=r["place_id"], name=r["name"], category=selected[r["subcategory"]],
                    subcategory=r["subcategory"], description=r["description"],
                    lat=float(r["latitude"]), lon=float(r["longitude"]), lng=float(r["longitude"]),
                    address=None, images=[]) for r in csv.DictReader(f) if r["subcategory"] in selected]


def session(places, count):
    events = [row(user_id=str(i), place_id=p.id, interaction_type="view", cnt=1)
              for i in range(count) for p in [places[0], places[2+i%2]]]
    return FakeSession([
        ("WHERE id::text", lambda params: [p for p in places if p.id in params.values()]),
        ("FROM places", places),
        ("GROUP BY user_id", events),
        ("GROUP BY place_id", [row(place_id=places[0].id, cnt=count)] if places else []),
    ])


def test_walkthrough(monkeypatch):
    places = catalogue()
    tuned = main.collaborative_model("paper")
    service = RecommendationService(main.HybridStrategy(main.content_strategy, tuned, blend=0.5))
    assert main.collaborative_model("default").factors == 50
    with pytest.raises(ValueError):
        main.collaborative_model("typo")
    monkeypatch.setattr(main, "rec_service", service)
    monkeypatch.setattr(main.app, "dependency_overrides", {main.get_db: lambda: db})
    client = TestClient(main.app)
    db = session([],0)
    assert service.refresh_cache(db) == 0
    assert client.get("/recommendations?place_id=missing").status_code == 404
    replay = {"generated": datetime.now(timezone.utc).isoformat(),
              "places": [dict(vars(p), source="OSM") for p in places]}
    for count in [0,4,5]:
        db = session(places,count)
        service.refresh_cache(db)
        results = {}
        for p in places:
            res = client.get("/recommendations", params={"place_id": p.id})
            assert res.status_code == 200
            data = res.json()
            items = data["recommendations"]
            assert len(items) == len(places)-1
            assert all(r["place_id"] != p.id and r["distance_m"] > 0 for r in items)
            assert [r["rank"] for r in items] == list(range(1,len(places)))
            results[p.id] = data
        result = results[places[0].id]
        assert result["scoring_path"] == ("blended" if count == 5 else "content_only")
        assert result["model"]["configured_als"] == dict(factors=16, regularization=.10, iterations=15)
        if count == 5:
            if os.getenv("WRITE_REPLAY") == "1":
                assert result["model"]["collaborative_backend"] == "implicit_als"
            assert {r["scoring_path"] for r in result["recommendations"]} == {"blended","content_only"}
        if count != 4:
            replay["warm" if count else "cold"] = results
    times = []
    for i in range(30):
        start = time.perf_counter()
        assert client.get("/recommendations",params={"place_id":places[i%len(places)].id}).status_code == 200
        times.append((time.perf_counter()-start)*1000)
    print("ASGI p95 ms",sorted(times)[28])
    if os.getenv("WRITE_REPLAY") == "1":
        path = ROOT / "mobile/src/features/map/replay.json"
        path.write_text(json.dumps(replay,indent=2,ensure_ascii=False),encoding="utf8")


def test_ties_self_duplicate_failed_refresh():
    class Fixed:
        ids = ["z","b","a"]

        def build_matrix(self,*args):
            return self.ids, np.ones((3,3))
    service = RecommendationService(Fixed())
    service.refresh_cache(None)
    initial = service.get_similar_places("z")
    assert [r["place_id"] for r in initial.recommendations] == ["a","b"]
    service.strategy.ids = ["a","a"]
    with pytest.raises(ValueError):
        service.refresh_cache(None)
    assert initial == service.get_similar_places("z")
