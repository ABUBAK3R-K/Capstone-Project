"""Local OSM staging. Never reads .env or connects to a remote database."""
import argparse
import csv
import datetime as dt
import difflib
import json
import math
import re
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = (ROOT / "intake.csv").read_text().splitlines()[0].split(",")
BOX = "13.95,74.50,14.05,74.60"


def extract():
    import requests
    tags = ['shop', 'amenity', 'healthcare', 'tourism', 'leisure', 'historic',
            'natural=beach', 'man_made=lighthouse', 'railway=station',
            'public_transport', 'building=mosque', 'boundary=administrative']
    query = ''.join(f'nwr[{tag}]({BOX});' for tag in tags)
    response = requests.get("https://overpass.kumi.systems/api/interpreter",
                            params={"data": f"[out:json][timeout:90];({query});out geom;"},
                            timeout=110)
    response.raise_for_status()
    raw = response.json()
    if raw.get("remark"):
        raise ValueError(raw["remark"])
    raw["retrieved"] = dt.datetime.now(dt.timezone.utc).isoformat()
    path = ROOT / ("raw-" + raw["retrieved"].replace(":", "-") + ".json")
    path.write_text(json.dumps(raw), encoding="utf8")
    print(path)


def near(a, b):
    similarity = difflib.SequenceMatcher(None, a["name"].casefold(), b["name"].casefold()).ratio()
    return similarity >= .8 and math.hypot((a["lat"]-b["lat"])*111200,
                                          (a["lon"]-b["lon"])*108000) <= 50


def review(rows):
    seen = set()
    pairs = []
    for i, r in enumerate(rows):
        if not (13.95 <= r["lat"] <= 14.05 and 74.50 <= r["lon"] <= 74.60):
            raise ValueError(f'Outside staging box: {r["osm_id"]}')
        if r["osm_id"] in seen:
            raise ValueError("duplicate source " + r["osm_id"])
        seen.add(r["osm_id"])
        pairs.extend((a["osm_id"], r["osm_id"]) for a in rows[:i] if near(a, r))
    print("Candidate counts", Counter(r["category"] for r in rows))
    print("Review within 50m", pairs)
    return pairs


def stage(path):
    data = json.loads(path.read_text(encoding="utf8"))
    if isinstance(data, list):
        rows = data
    else:
        rows = []
        for e in data["elements"]:
            tags = e.get("tags", {})
            if not tags.get("name") or e["type"] != "node":
                continue  # retain polygons only in raw file pending entrance review
            kind = next((k for k in tags if k in ("shop","amenity","tourism","healthcare",
                        "railway","natural","leisure","historic","man_made","public_transport","building")), None)
            if kind:
                rows.append(dict(name=tags["name"], osm_id="node/"+str(e["id"]), category=kind,
                                 subcategory=tags[kind], lat=e["lat"], lon=e["lon"]))
    review(rows)
    dest = ROOT / (path.stem + "-review.csv")
    with dest.open("x", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        for r in rows:
            url = "https://www.openstreetmap.org/" + r["osm_id"]
            writer.writerow(dict(place_id=uuid.uuid5(uuid.NAMESPACE_URL, url), name=r["name"],
                category=r["category"], subcategory=r["subcategory"], description=r.get("description",""),
                latitude=r["lat"], longitude=r["lon"], source="OSM", source_id=r["osm_id"],
                source_url=url, licence="ODbL 1.0", verification_status="pending"))


def validate(path):
    rows = []
    pending = []
    with path.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["verification_status"] != "verified":
                pending.append(r)
                continue
            required = "name category subcategory description locality source_id source_url licence access".split()
            if not all(r[k].strip() for k in required) or r["source"] != "OSM":
                raise ValueError(r["place_id"])
            if (not re.fullmatch(r"(node|way|relation)/[1-9][0-9]*", r["source_id"])
                    or r["source_url"] != "https://www.openstreetmap.org/" + r["source_id"]
                    or r["licence"] != "ODbL 1.0"):
                raise ValueError("Invalid OSM provenance")
            if r["area_scope"] not in ("town","nearby") or dt.date.fromisoformat(r["checked_on"]) > dt.date.today():
                raise ValueError("Review date or scope")
            rows.append(dict(r, id=str(uuid.UUID(r["place_id"])), osm_id=r["source_id"],
                             lat=float(r["latitude"]), lon=float(r["longitude"])))
    if len(set(r["id"] for r in rows)) != len(rows) or review(rows):
        raise ValueError("resolve duplicates before import")
    print("Pending or excluded", len(pending), Counter(r["category"] for r in pending))
    print("Verified", len(rows), Counter((r["area_scope"],r["category"]) for r in rows))
    return rows


def upsert(db, rows):
    with db.cursor() as c:
        c.execute("select osm_id,name,ST_Y(location::geometry),ST_X(location::geometry) from places")
        existing = [dict(osm_id=i,name=n,lat=y,lon=x) for i,n,y,x in c.fetchall()]
        print("Before",len(existing))
        for r in rows:
            if any(a["osm_id"] != r["osm_id"] and near(a,r) for a in existing if a["lat"] is not None):
                raise ValueError("Review existing match for " + r["name"])
            c.execute((ROOT / "upsert.sql").read_text(),r)
            if not c.fetchone():
                raise ValueError("protected listing")
        c.execute("select count(*) from places")
        print("After",c.fetchone()[0])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--extract",action="store_true")
    p.add_argument("--stage",type=Path)
    p.add_argument("--csv",type=Path,default=ROOT/"intake.csv")
    p.add_argument("--local",type=int,help="local test PostGIS port")
    args = p.parse_args()
    if args.extract:
        extract()
    elif args.stage:
        stage(args.stage)
    else:
        rows = validate(args.csv)
        if args.local and rows:
            import psycopg2
            with psycopg2.connect(host="127.0.0.1",hostaddr="127.0.0.1",port=args.local,
                                  user="postgres",dbname="cityguide_test") as db:
                upsert(db,rows)
