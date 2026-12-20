"""Build a read-only review sample. Never connects to a database or signs in."""
import csv
import difflib
import json
import math
import re
import struct
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "supabase/seed"
sys.path.insert(0, str(ROOT / "recommendation-service"))
from recommendation.service import RecommendationService
from recommendation.strategy import ContentProximityStrategy

RELEASE = "2026-12-16.0"
LIMIT = 200
GROUPS = {
    "Worship": "worship|religious|mosque|temple|church",
    "Health": "diagnostics|senior_living|health|medical|hospital|clinic|dentist|pharmacy|doctor",
    "Food": "cafe|restaurant|eatery|bakery|coffee|ice_cream|juice|tea_house",
    "Lodging": "hotel|lodging|inn$|motel|resort",
    "Recreation": "stadium|beach|park$|sport|historic|tourist|museum|gym|recreation",
    "Learning": "school|college|learning|university|education|library",
    "Shops": "store|shopping|dealer|boutique|retail|market|jewelry",
    "Transport": "station|transport|bus_stop|fuel",
}


def category(kind):
    return next((key for key, pattern in GROUPS.items() if re.search(pattern,kind)), "Services")


def sanitize(name):
    return re.sub(r"[^\w]", "", name.lower().replace("bhatkal",""))


def contains(ring, x, y):
    inside = False
    for (x1,y1),(x2,y2) in zip(ring,ring[1:]):
        if (y1>y) != (y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1:
            inside = not inside
    return inside


def build():
    boundary = json.loads((HERE/"bhatkal-review-boundary.geojson").read_text())
    assert boundary["properties"]["Subdt_LGD"] == 5488
    assert boundary["geometry"]["type"] == "Polygon"
    outer,*holes = boundary["geometry"]["coordinates"]
    assert contains(outer,74.55441,13.98736) and not contains(outer,77.59,12.97)

    source = HERE / f"bhatkal-taluk-{RELEASE}.parquet"
    records = pq.read_table(source).to_pylist()
    def cell(record):
        x,y = struct.unpack("<BIdd",record["geometry"])[2:]
        return round(x,4),round(y,4)

    density = Counter(cell(record) for record in records)
    choices, review = [], []
    for r in sorted(records, key=lambda x: (-(x["confidence"] or 0),x["id"])):
        gid = r["id"]
        name = (r["names"]["primary"] or "").strip()
        addr = (r["addresses"] or [{}])[0]
        kind = r["basic_category"] or ""
        _, geom, lon, lat = struct.unpack("<BIdd", r["geometry"])
        assert geom == 1 and 13.89 <= lat <= 14.19 and 74.42 <= lon <= 74.82
        if re.search("pharma|opticals|nursing home",name,re.I):
            kind="health_service"
        if re.search("education trust|institute$",name,re.I):
            kind="education"
        km = math.hypot((lat-13.98736)*111, (lon-74.55441)*108)
        licenses = sorted({s["license"] for s in r["sources"]})
        status = ""
        in_taluk=contains(outer,lon,lat) and not any(contains(h,lon,lat) for h in holes)
        if not in_taluk:
            status = "outside taluk polygon"
        elif density[cell(r)]>1:
            status="check shared map point"
        elif licenses != ["CDLA-Permissive-2.0"]:
            status = "separate licence review"
        elif re.search(r"kundapur|bainduru|honnavar|honavar|sagar|udupi|bengaluru|karwar|nagpur|pernem|pune|junnar",addr.get("locality") or "",re.I):
            status = "check conflicting address"
        elif km<3.5 and re.search("mur[ud]+e?sh|shri chitrapur|^shirali|^bhatkal beach$",name,re.I):
            status = "check coordinates"
        elif re.search(r"gangolli|coupon|goa$|unofficial|^chattani$|gudda$|^hadavalli$|^shri chitrapur math$|rns motors|bata[ -]|lighthouse|light house|jali|^cars$|^aimca$|^sagar road|^team akfa|^the daily business|^anjumanpubhatkal|^pld bank|^hotel pai fish land|^islamic welfare soc$|^axis bank atm$|^wheel mart$",name,re.I):
            status = "check identity, locality or access"
        elif not name or not kind or len(sanitize(name))<3 or re.search(r"\d{8}|https?:|@",name):
            status = "check name or category"
        elif not r["confidence"] or r["confidence"]<.30:
            status = "low source confidence"
        for p in choices if not status else []:
            distance = math.hypot((p["lat"]-lat)*111000,(p["lng"]-lon)*108000)
            if (sanitize(name)==sanitize(p["name"]) or
                (distance<50 and difflib.SequenceMatcher(None,sanitize(name),sanitize(p["name"])).ratio()>=.72)):
                status = "compare with "+p["id"]
                break
        if not status and len(choices)>=LIMIT:
            status = "reserve"
        if not status:
            choices.append(dict(id=gid,name=name,category=category(kind),subcategory=kind.replace("_"," "),
                                lat=lat,lng=lon,source="Overture",images=None,description=None,address=None))
        review.append(dict(id=gid,name=name,category=category(kind),subtype=kind,latitude=lat,longitude=lon,
            inside_taluk=in_taluk,locality=addr.get("locality"),distance_km=round(km,3),confidence=round(r["confidence"] or 0,3),
            release=RELEASE,sources="|".join(s["dataset"] for s in r["sources"]),licence="|".join(licenses),
            review=status or "preview",verification_status="pending",area_scope="",access="",checked_on=""))
    ledger = HERE/"overture-review.csv"
    if ledger.exists():
        with ledger.open(encoding="utf8") as current:
            if any(row["verification_status"] != "pending" or row["area_scope"] or row["access"] or row["checked_on"]
                   for row in csv.DictReader(current)):
                raise ValueError("Archive manual decisions before refreshing the derived review ledger")
    with ledger.open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(review[0]))
        writer.writeheader()
        writer.writerows(review)
    print("Inside taluk",sum(r["inside_taluk"] for r in review),"beyond 3.5 km",sum(r["review"]=="preview" and r["distance_km"]>3.5 for r in review))
    print(len(records),len(choices),Counter(p["category"] for p in choices))
    assert len(choices)==len({p["id"] for p in choices})
    # Adapt already-loaded catalogue rows to the same unmodified scoring strategy as the API.
    objects=[SimpleNamespace(**p,lon=p["lng"]) for p in choices]
    db=SimpleNamespace(execute=lambda query:SimpleNamespace(fetchall=lambda:objects))
    service=RecommendationService(ContentProximityStrategy())
    service.refresh_cache(db)
    index={p["id"]:i for i,p in enumerate(choices)}
    ranking=[]
    for p in choices:
        result=service.get_similar_places(p["id"],len(choices)-1)
        ranking.append([[index[x["place_id"]],x["distance_m"]] for x in result.recommendations])
    data=dict(release=RELEASE,places=choices,ranking=ranking,licence=(HERE/"CDLA-Permissive-2.0.txt").read_text(encoding="utf8"))
    (ROOT/"mobile/src/features/map/preview.json").write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf8")


if __name__=="__main__":
    build()
