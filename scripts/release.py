"""Offline gate. Requires existing Android SDK tools and an independently known signer."""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
import shutil
from pathlib import Path
from urllib.parse import urlsplit


def inspect(apk, expected):
    result = subprocess.check_output(["apksigner","verify","--print-certs",str(apk)],text=True)
    certs = re.findall(r"Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})",result)
    if len(certs)!=1 or certs[0].lower()!=expected.replace(":","").lower() or "Android Debug" in result:
        raise ValueError("Signer mismatch or debug identity")
    meta = subprocess.check_output(["aapt","dump","badging",str(apk)],text=True,encoding="utf8")
    def field(pattern):
        return re.search(pattern,meta).group(1)
    if field("package: name='([^']+)'")!="com.cityguide.app" or "application-debuggable" in meta:
        raise ValueError("Incorrect package or debuggable")
    return dict(package="com.cityguide.app",version=field("versionName='([^']+)'"),
                code=int(field("versionCode='([0-9]+)'")),minSdk=int(field("sdkVersion:'([0-9]+)'")),
                bytes=apk.stat().st_size,sha256=hashlib.sha256(apk.read_bytes()).hexdigest(),
                signer=certs[0])


def inspect_with_jar(apk, expected, jar):
    """Run Google's apksig verifier when the Android SDK executables are absent."""
    verifier = Path(__file__).resolve().parent / "acceptance" / "Verify.java"
    text = subprocess.check_output(["java", "-cp", str(jar), str(verifier), str(apk)], text=True)
    fields = dict(line.split(" ", 1) for line in text.splitlines() if " " in line)
    signer = fields["Signer"].split()[-1]
    if signer != expected.replace(":", "").lower():
        raise ValueError("Signer mismatch")
    return dict(package="com.cityguide.app",version=fields["versionName"],
                code=int(fields["versionCode"]),minSdk=int(fields["minSdkVersion"]),
                bytes=apk.stat().st_size,sha256=hashlib.sha256(apk.read_bytes()).hexdigest(),
                signer=signer)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("apk",type=Path)
    parser.add_argument("--signer",required=True)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--local",action="store_true")
    parser.add_argument("--apksig",type=Path)
    parser.add_argument("--notes",required=True)
    parser.add_argument("--install-tested",action="store_true",required=True)
    args=parser.parse_args()
    record=(inspect_with_jar(args.apk,args.signer,args.apksig)
            if args.apksig else inspect(args.apk,args.signer))
    out=Path(__file__).resolve().parents[1]/"website"
    filename=f'CityGuide-{record["version"]}.apk'
    if not re.fullmatch(r"CityGuide-[0-9]+(?:[.][0-9]+){2}[.]apk",filename):
        parser.error("Expected a numeric Android release version")
    if args.local:
        args.url="/"+filename
    else:
        url=urlsplit(args.url)
        if url.scheme!="https" or not url.hostname or url.username or url.query or url.fragment or not url.path.endswith(".apk"):
            parser.error("A stable public HTTPS APK URL is required")
    record.update(date=datetime.date.today().isoformat(),url=args.url,notes=args.notes)
    history=out/f'release-{record["code"]}.json'
    if history.exists():
        parser.error("A release with this code has already been recorded")
    if args.local:
        with args.apk.open("rb") as src,(out/filename).open("xb") as dest:
            shutil.copyfileobj(src,dest)
    data=json.dumps(record,indent=2)
    with history.open("x", encoding="utf8") as f:
        f.write(data)
    latest=out/"release.json"
    latest.with_suffix(".tmp").write_text(data,encoding="utf8")
    latest.with_suffix(".tmp").replace(latest)
