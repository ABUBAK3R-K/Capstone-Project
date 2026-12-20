"""Generate static pages from a recorded API response and optional signed release."""
import argparse
import json
from html import escape
from pathlib import Path
from urllib.parse import urlparse

root = Path(__file__).resolve().parents[1]
out = root / "website"
parser = argparse.ArgumentParser()
parser.add_argument("--origin")
args = parser.parse_args()
qr = ""
if args.origin:
    import qrcode
    import qrcode.image.svg
    url = urlparse(args.origin)
    if url.scheme != "https" or not url.hostname or url.path not in ("","/") or url.query or url.fragment:
        parser.error("Supply a public HTTPS origin")
    qrcode.make(args.origin.rstrip("/")+"/download",image_factory=qrcode.image.svg.SvgPathImage).save(str(out/"download.svg"))
    qr = '<img src="/download.svg" alt="Scan to open this download page" width="184">'


def page(folder,title,body):
    path = out / folder
    path.mkdir(exist_ok=True)
    (path/"index.html").write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | CityGuide</title><link href="/style.css" rel="stylesheet"></head>
<body><header><a class="brand" href="/">CityGuide</a><nav><a href="/download">Android</a><a href="/privacy">Privacy</a></nav></header>
<main>{body}</main><footer>CityGuide · Bhatkal <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors · ODbL</a></footer></body></html>""",encoding="utf8")


demo = json.loads((root/"mobile/src/features/map/replay.json").read_text(encoding="utf8"))
start = demo["places"][0]
stops = demo["cold"][start["id"]]["recommendations"]
cards = "".join(f'<li><div><strong>{escape(r["name"])}</strong><br>{escape(r["category"])} · {r["distance_m"]} m</div></li>' for r in [s for s in stops if s["category"] not in ("Transport","Services")][:3])
page("", "Explore Bhatkal", f"""<section class="hero"><div><small>BHATKAL &nbsp; / &nbsp; KARNATAKA</small>
<h1>Where should you go next in Bhatkal?</h1>
<p>Pick a landmark and see three suggestions nearby. Check the distance, see why each stop came up and keep exploring from there.</p>
<a class="cta" href="/download">Download for Android →</a></div>
<aside><small>RECORDED DEMO · LEISURE · {demo["generated"][:10]}</small><h2>From {escape(start["name"])}</h2>
<ol>{cards}</ol><small>Straight-line distances · Map candidates awaiting local review</small></aside></section>
<section class="steps"><div><h2>01 / Choose</h2>Search for a starting place or tap a pin. You can leave GPS off.</div>
<div><h2>02 / Compare</h2>Open “Why this place?” to check which signals shaped a suggestion.</div>
<div><h2>03 / Continue</h2>Make a suggestion your new start. Undo takes you back one stop.</div></section>
<h2>How new places get suggestions</h2><p>Even with no visits, a place can be matched by category, description and distance. Once enough activity is available, some matches also use patterns across interactions.</p>
<p>Sign in to find favourite places in Saved or send a photo and confirmed coordinates through Report.</p>""")
page("download","Android",f"""<article><small>CITYGUIDE FOR ANDROID</small><h1>Download CityGuide</h1>
<div id="release" role="status">No verified Android build is currently available.</div>{qr}
<h2>Installation</h2><p>When a release is available, compare its SHA-256 checksum before opening the APK. Allow installation from your browser only for this install, then turn that permission off.</p>
<p>If installation fails, check available storage and the minimum Android version. Keep your current installation if Android reports a signature conflict.</p>
<h2>Permissions</h2><p>Location centres the map and pins civic reports. Camera or photo access lets you attach evidence. Browse manually without granting GPS access.</p>
<a href="/privacy">Read about your data</a></article><script src="/release.js"></script>""")
page("privacy","Privacy","""<article><h1>Privacy</h1><p>Manual browsing is available. Location-based searches send coordinates to the place service. Map tile providers receive requests for the area you view. Directions open an external maps service.</p>
<p>Supabase handles sign-in and stores profiles, favourite places, views, marked visits, contributions, business applications, verification documents, bookings and orders. The ranking service receives the selected place ID. Changing your start does not mark a visit.</p>
<p>Civic reports include a photo, coordinates and your account ID. Authorised reviewers can access them. Older report images may still be accessible through public URLs. Avoid including personal details or identifiable bystanders.</p>
<p>The replay uses recorded map candidates and synthetic interactions. It does not add to your account history. Contact the project operator for account or data requests.</p></article>""")
