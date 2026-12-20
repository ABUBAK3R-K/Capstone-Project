"""Isolated next-distinct-visit simulation. No database or user sessions."""
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "recommendation-service"))
if __name__ == "__main__":
    os.environ["DATABASE_URL"] = ""

from scripts.generate_synthetic_interactions import generate_interactions, make_users

MAP = ROOT / "mobile/src/features/map"


def transitions(events):
    last = {}
    for row in sorted(events, key=lambda x: x["created_at"]):
        if row["interaction_type"] != "visit":
            continue
        user, target = row["user_id"], row["place_id"]
        source = last.get(user)
        if source and source != target:
            yield (row["created_at"], user, source, target)
        last[user] = target


def evaluate(catalogue, events):
    places = catalogue["places"]
    index = {p["id"]: i for i,p in enumerate(places)}
    ids = [p["id"] for p in places if p["category"] in {"Shops","Food","Lodging","Recreation"}]
    pairs = list(transitions(events))
    if len(pairs)<10:
        raise ValueError("Insufficient transitions")
    cutoff = pairs[int(len(pairs)*.8)][0]
    training = [p for p in pairs if p[0]<cutoff]
    tests = [p for p in pairs if p[0]>=cutoff]
    counts = defaultdict(Counter)
    popularity = Counter()
    for _,_,source,target in training:
        counts[source][target]+=1
        popularity[target]+=1

    rankings = {}
    for source in ids:
        content = [(places[i]["id"],d) for i,d in catalogue["ranking"][index[source]] if places[i]["id"] in ids]
        ordered = [target for target,_ in content]
        rankings[source] = {
            "Nearest": [t for t,_ in sorted(content,key=lambda r:r[1])],
            "Popular": sorted(ordered,key=lambda t:(-popularity[t],t)),
            "Place model": ordered,
            "Transitions": sorted(ordered,key=lambda t:-counts[source][t]),
        }
    metrics = {}
    for model in rankings[ids[0]]:
        ranks=[rankings[s][model].index(t)+1 for _,_,s,t in tests]
        metrics[model] = dict(recall3=round(sum(r<=3 for r in ranks)/len(ranks),4),
                              mrr=round(sum(1/r for r in ranks)/len(ranks),4))
    return dict(training=len(training),testing=len(tests),places=len(ids),metrics=metrics,
                users=len({u for _,u,_,_ in tests}),
                cold=sum(not counts[source] for _,_,source,_ in tests),
                predictions={source:dict(top=rankings[source]["Transitions"][:3],
                                         observations=sum(counts[source].values())) for source in ids})


def build():
    data=json.loads((MAP/"preview.json").read_text(encoding="utf8"))
    places=[p for p in data["places"] if p["category"] in {"Shops","Food","Lodging","Recreation"}]
    rng=random.Random(42)
    people=make_users(rng,places,80,8)
    events=generate_interactions(rng,places,people,120,90)
    result=evaluate(data,events)
    print({k:v for k,v in result.items() if k!="predictions"})
    (MAP/"simulation.json").write_text(json.dumps(result,indent=2),encoding="utf8")


if __name__=="__main__":
    build()
