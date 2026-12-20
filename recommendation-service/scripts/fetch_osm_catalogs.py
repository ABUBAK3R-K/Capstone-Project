"""
Fetch and cache real OpenStreetMap POI catalogs for Bhatkal (Tier-3 coastal city)
and Central Bengaluru (Tier-1 urban baseline) using the exact categorization logic
from supabase/seed/seed_places.py.
"""

import json
import sys
from pathlib import Path
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "supabase" / "seed"))


def categorize(tags):
    if "shop" in tags:
        return "Shops", tags.get("shop")
    if tags.get("amenity") == "place_of_worship":
        return "Religious", tags.get("religion")
    if "tourism" in tags:
        return "Tourism", tags.get("tourism")
    if tags.get("leisure") == "park":
        return "Public Parks", None
    if "amenity" in tags:
        return "Public Services", tags.get("amenity")
    return "Other", None


def fetch_osm(bbox, expand_amenities=False):
    amenity_block = (
        'node["amenity"]({bbox});\n      way["amenity"]({bbox});\n'
        if expand_amenities
        else 'node["amenity"="place_of_worship"]({bbox});\n      node["amenity"="hospital"]({bbox});\n      node["amenity"="police"]({bbox});\n'
    ).format(bbox=bbox)

    query = f"""[out:json][timeout:60];
(
  node["shop"]({bbox});
  way["shop"]({bbox});
  {amenity_block}
  node["leisure"="park"]({bbox});
  way["leisure"="park"]({bbox});
  node["tourism"]({bbox});
  way["tourism"]({bbox});
);
out center;"""
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    ]
    last_err = None
    for ep in endpoints:
        try:
            print(f"Querying {ep} for {bbox}...")
            resp = requests.get(
                ep,
                params={"data": query},
                headers={"User-Agent": "CityGuideCapstoneResearch/1.0"},
                timeout=60,
            )
            if resp.ok:
                return resp.json()
            last_err = f"{ep} -> HTTP {resp.status_code}"
        except Exception as e:
            last_err = f"{ep} -> {e}"
    raise RuntimeError(f"All Overpass endpoints failed: {last_err}")


def normalize_places(osm_data):
    places = []
    seen = set()
    for el in osm_data.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None or lon is None:
            continue
        osm_id = f"{el['type']}/{el['id']}"
        if osm_id in seen:
            continue
        seen.add(osm_id)
        cat, subcat = categorize(tags)
        desc = tags.get("description") or f"{name} ({cat}{f' - {subcat}' if subcat else ''})"
        places.append({
            "id": osm_id,
            "osm_id": osm_id,
            "name": name,
            "category": cat,
            "subcategory": subcat,
            "description": desc,
            "lat": float(lat),
            "lon": float(lon),
        })
    return places


def main():
    out_dir = Path(__file__).resolve().parent.parent / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Tier-3 target city: Bhatkal Taluk / town coastal extent (~12km box)
    bhatkal_bbox = "13.9400,74.5000,14.0500,74.6100"
    bhatkal_raw = fetch_osm(bhatkal_bbox, expand_amenities=True)
    bhatkal_places = normalize_places(bhatkal_raw)
    (out_dir / "bhatkal_places.json").write_text(json.dumps(bhatkal_places, indent=2), encoding="utf-8")
    print(f"Bhatkal OSM POIs saved: {len(bhatkal_places)}")

    # Tier-1 urban comparison: exact seed_places.py bbox
    blr_bbox = "12.9500,77.5700,12.9900,77.6100"
    blr_raw = fetch_osm(blr_bbox, expand_amenities=True)
    blr_places = normalize_places(blr_raw)
    (out_dir / "bengaluru_places.json").write_text(json.dumps(blr_places, indent=2), encoding="utf-8")
    print(f"Bengaluru OSM POIs saved: {len(blr_places)}")


if __name__ == "__main__":
    main()
