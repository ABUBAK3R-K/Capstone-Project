"""Generate the CityGuide pages and offline demonstration from the app catalogue."""
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parents[1]
site = root / "website"
data = json.loads((root/"mobile/src/features/map/preview.json").read_text(encoding="utf8"))
stops = []
for name in ("Jamia Masjid","Sea View Resort","Blackbean Restaurant","Netrani Scuba","Axis Bank"):
    i = next(i for i,p in enumerate(data["places"]) if p["name"] == name)
    results = []
    # Mirror the default leisure filter in mobile/src/lib/stops.ts.
    for j,meters in data["ranking"][i]:
        p = data["places"][j]
        if re.search(r"religious|worship|health|hospital|clinic|pharmacy|public services|learning|transport|^services\b|mosque|temple|church|bank|fuel", p["category"]+" "+(p.get("subcategory") or ""), re.I):
            continue
        if len(results) == 3:
            break
        results.append(dict(name=p["name"],category=p["category"],km=f"{meters/1000:.2f}"))
    stops.append(dict(name=name,results=results))
(site/"stops.json").write_text(json.dumps(stops),encoding="utf8")

def page(path,title,content):
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · CityGuide</title><meta name="theme-color" content="#fff9ed">
<meta name="description" content="Explore Bhatkal taluk with CityGuide. Try nearby recommendations, download the Android app and read the project research.">
<link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/style.css">
<script type="module" src="/ui.js"></script></head>
<body><a class="skip" href="#main">Skip to content</a>
<header class="wrap"><a class="brand" href="/"><img width="42" height="42" src="/mark.svg" alt="">CityGuide</a>
<nav><a href="/#explore">Explore</a><a href="/#research">Research</a><a href="/#library">Documents</a></nav>
<a class="pill" href="/download/"><i data-lucide="download"></i>Get the app</a></header>
<main id="main">{content}</main>
<footer class="wrap"><a class="brand" href="/"><img width="34" height="34" src="/mark.svg" alt="">CityGuide</a>
<span>Bhatkal, Karnataka · AITM capstone project</span><a href="/privacy/">Privacy</a><a href="/#library">Documents</a><a href="/credits.txt">Credits</a></footer>
</body></html>"""
    (site/path/"index.html").write_text(html,encoding="utf8")

sim = json.loads((root/"mobile/src/features/map/simulation.json").read_text(encoding="utf8"))
bars = "".join(
    f'<li><span>{name}</span><meter min="0" max="0.1" value="{m["recall3"]}"></meter><strong>{m["recall3"]:.2%}</strong></li>'
    for name,m in sorted(sim["metrics"].items(),key=lambda pair:-pair[1]["recall3"])
)
page("","Discover Bhatkal",f"""
<section class="hero wrap"><div class="copy">
<div class="eyebrow"><i data-lucide="map-pin"></i> BHATKAL TALUK &nbsp; / &nbsp; KARNATAKA</div>
<h1>Where next<br>in <em>Bhatkal?</em></h1>
<p>Pick a starting point and find three places to visit next. Explore the coast, save local favourites and report issues along the way.</p>
<div class="actions"><a class="pill primary" href="/download/"><i data-lucide="smartphone"></i>Download for Android</a>
<a class="under" href="#explore">Try it here <i data-lucide="arrow-down-right"></i></a></div>
</div>
<figure class="scene"><img width="900" height="680" src="/coast.svg" alt="Illustrated sunset over a lighthouse, fishing boat and palms on the Karnataka coast">
<figcaption><span>01 &nbsp; / &nbsp; KARAVALI COAST</span><span>13.99° N &nbsp; 74.55° E</span></figcaption></figure></section>
<section class="features wrap"><div><i data-lucide="compass"></i><h3>200 local listings</h3><p>Search the taluk catalogue, even when you lose signal.</p></div><div><i data-lucide="route"></i><h3>Three next stops</h3><p>Compare nearby places by category and distance.</p></div><div><i data-lucide="bookmark"></i><h3>Your own shortlist</h3><p>Sign in to save places, mark visits and track reports.</p></div></section>
<section id="explore" class="teal"><div class="wrap split"><div><div class="eyebrow">01 &nbsp; / &nbsp; TRY THE GUIDE</div><h2>Start with a place<br>you <em>know.</em></h2>
<p>Pick a place to see three suggestions from the app’s offline catalogue. The default filter favours leisure stops. Similar places can rank above closer ones. Distances are straight-line estimates.</p>
<p class="fine">The 200 Overture Maps listings are awaiting local verification. Confirm details before visiting. <a href="/data-licence.txt">Data licence</a></p></div>
<div class="sample"><label for="start">Your starting point</label><select id="start" disabled></select><ol aria-live="polite" id="suggestions"></ol><small>Catalogue preview · No location access required</small></div></div></section>
<section class="wrap split" id="research"><div><div class="eyebrow">02 &nbsp; / &nbsp; THE RESEARCH</div><h2>What makes a<br>good <em>next stop?</em></h2><p>For a new visitor, CityGuide ranks places by similarity and distance. Where interaction history is available, the recommendation service can also use collaborative filtering.</p>
<a href="#library" class="under">Read the research <i data-lucide="arrow-down-right"></i></a></div>
<div class="experiment"><h3>Next-visit experiment</h3><p>The Android research demo compares predictions on simulated visit sequences. The test asks whether the next simulated stop appears in the top three.</p>
<dl><div><dt>73</dt><dd>Places</dd></div><div><dt>712</dt><dd>Training examples</dd></div><div><dt>179</dt><dd>Test examples</dd></div></dl><h4>Next stop in the top three</h4><ul class="bars">{bars}</ul>
<p class="fine">The popularity baseline performed best on this simulation. Accuracy for real visitors remains unknown.</p></div></section>
<section class="wrap" id="library"><div class="eyebrow">03 &nbsp; / &nbsp; PROJECT LIBRARY</div><h2>Read the <em>work.</em></h2>
<div class="doc"><i data-lucide="book-open"></i><div><h3>VTU project report</h3><p>System design, implementation and evaluation · PDF · 65 pages</p></div><a href="/CityGuide-Report.pdf" target="_blank" rel="noopener">View report <i data-lucide="arrow-up-right"></i></a><a download href="/CityGuide-Report.pdf">Download <i data-lucide="download"></i></a></div>
<div class="doc"><i data-lucide="file-text"></i><div><h3>Research paper</h3><p>Geo-adaptive cold-start POI recommendation and crowdsourced civic triage · PDF · 11 pages</p></div><a href="/CityGuide-Research-Paper.pdf" target="_blank" rel="noopener">View paper <i data-lucide="arrow-up-right"></i></a><a download href="/CityGuide-Research-Paper.pdf">Download <i data-lucide="download"></i></a></div>
</section><section class="wrap last"><h2>Take Bhatkal <em>with you.</em></h2><a class="pill primary" href="/download/">Get CityGuide <i data-lucide="download"></i></a></section>
""")
page("download","Android download","""<article class="wrap prose install">
<div class="eyebrow">CITYGUIDE &nbsp; / &nbsp; ANDROID</div><h1>Get <em>CityGuide.</em></h1>
<img class="phone" src="/android-preview.png" alt="CityGuide welcome screen on Android with guest browsing, the Bhatkal catalogue and research demo" width="720" height="1520"><p>Install the standalone Android app. No Expo Go or laptop required.</p>
<div id="release" role="status">This release is undergoing launch testing. Please check back shortly.</div>
<h2>Installing the APK</h2><ol><li>Download the file on your Android phone and open it from Downloads.</li><li>If prompted, allow installation from this browser for this install, then switch that permission off again.</li><li>Choose Install or Update, then Open. Try Explore as a guest for live places or Research demo for the simulation.</li></ol>
<p>If Android reports a signature conflict, keep your installed copy and check the publisher. The offline preview includes listings and suggested stops. Map tiles, account features and live searches require internet access.</p>
<details><summary>Checking the service before a demonstration</summary><p>Open the <a href="https://cityguide-recommendations.onrender.com/health" target="_blank" rel="noopener">recommendation service health check</a> a minute before starting. Wait for “healthy” and a connected database. The free server can take a minute to start after inactivity. The research replay works independently.</p></details>
<a class="under" href="/privacy/">Permissions and privacy</a></article><script src="/release.js"></script>""")
page("privacy","Privacy","""<article class="wrap prose"><h1>Your <em>privacy.</em></h1>
<h2>Location and maps</h2><p>Browse manually or opt into location access. Nearby searches send coordinates to Supabase. Map providers receive tile requests for the area you view. Directions open an external maps service.</p>
<h2>Accounts and activity</h2><p>Supabase handles sign-in and stores profiles, favourites, views, marked visits, contributions, business applications, verification documents, bookings and orders. The Render recommendation service receives the starting place ID. The simulated research replay stays separate from your history.</p>
<h2>Civic reports</h2><p>Camera or photo access lets you attach evidence. Reports include a photo, coordinates and your account ID. Authorised reviewers can access them. Avoid personal information or identifiable bystanders. Contact the project team listed in the research paper for data requests.</p><a class="under" href="/#library">Project documents</a></article>""")
