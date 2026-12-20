"""Offline gate. Requires existing Android SDK tools and an independently known signer."""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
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


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("apk",type=Path)
    parser.add_argument("--signer",required=True)
    parser.add_argument("--url",required=True)
    parser.add_argument("--notes",required=True)
    parser.add_argument("--install-tested",action="store_true",required=True)
    args=parser.parse_args()
    url=urlsplit(args.url)
    if url.scheme!="https" or not url.hostname or url.username or url.query or url.fragment or not url.path.endswith(".apk"):
        parser.error("A stable public HTTPS APK URL is required")
    record=inspect(args.apk,args.signer)
    record.update(date=datetime.date.today().isoformat(),url=args.url,notes=args.notes)
    out=Path(__file__).resolve().parents[1]/"website"
    data=json.dumps(record,indent=2)
    with (out/f'release-{record["code"]}.json').open("x") as f:
        f.write(data)
    (out/"release.json").write_text(data)
