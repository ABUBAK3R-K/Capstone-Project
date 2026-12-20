"""Smoke test on a dedicated Android virtual device. No real user credentials or writes."""
import argparse
import re
import subprocess
import time
from pathlib import Path
from xml.etree import ElementTree

PACKAGE = "com.cityguide.app"
BUILD = Path("build")
ADB = BUILD / "android/platform-tools/adb.exe"


def adb(*args, check=True):
    return subprocess.run(
        [str(ADB), "-s", device, *args], text=True, encoding="utf8",
        errors="replace", capture_output=True, check=check, timeout=180
    ).stdout.strip()


def shell(*args):
    return adb("shell", *args)


def capture(name):
    target = "/data/local/tmp/cityguide.png"
    shell("screencap", "-p", target)
    adb("pull", target, str(BUILD / (name + ".png")))


def screen():
    path = "/data/local/tmp/cityguide.xml"
    reply = shell("uiautomator", "dump", path)
    if "dumped" not in reply:
        return []
    root = ElementTree.fromstring(shell("cat", path))
    return [(n.get("text") or n.get("content-desc"), n.get("bounds"))
            for n in root.iter("node") if n.get("package") == PACKAGE]


def locate(label, timeout=90):
    end = time.monotonic() + timeout
    items = []
    while time.monotonic() < end:
        time.sleep(2)
        items = screen()
        for name, rect in items:
            if name and label.lower() in name.lower():
                return [int(x) for x in re.findall(r"[0-9]+", rect)]
        if not adb("shell","pidof",PACKAGE,check=False) and time.monotonic() > end - 15:
            break
    capture("android-failure")
    print("Visible labels", [name[:60] for name,_ in items if name][:16])
    raise RuntimeError("Missing screen element: " + label)


def tap(label):
    x1,y1,x2,y2=locate(label)
    shell("input","tap",str((x1+x2)//2),str((y1+y2)//2))


def start():
    shell("am","force-stop",PACKAGE)
    time.sleep(3)
    print(shell("am","start","-W","-n",PACKAGE+"/.MainActivity"),flush=True)
    locate("Explore Bhatkal taluk")
    print("Welcome rendered",flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--device",default="emulator-5570")
    parser.add_argument("--install",type=Path)
    parser.add_argument("--tour",action="store_true")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    device=args.device
    if not re.fullmatch(r"emulator-\d+",device):
        raise ValueError("Use the dedicated Android emulator")
    if args.install:
        result=adb("install","-r",str(args.install))
        print(result,flush=True)
        if "Success" not in result:
            raise RuntimeError("Android installation failed")
    shell("input","keyevent","82")
    if not args.resume:
        start()
        time.sleep(5)
        start()
    if not args.resume or args.tour:
        locate("Research demo")
        capture("android-home")
    if args.tour:
        tap("Research demo")
        locate("Compare")
        capture("android-replay")
        print("Replay ready",flush=True)
        tap("Research")
        locate("How do we suggest")
        capture("android-research")
        print("Research ready",flush=True)
        tap("Close")
        tap("Exit")
        tap("Explore Bhatkal taluk")
        locate("Search places")
        capture("android-catalogue")
        tap("List")
        locate("Axis Bank")
        capture("android-list")
        tap("Exit")
        print("Catalogue ready",flush=True)
        tap("Continue as guest")
        locate("Search places")
        capture("android-guest")
        print("Replay, research, catalogue and guest navigation passed")
    if args.live:
        if not args.resume and not args.tour:
            tap("Continue as guest")
        locate("Use my location")
        locate("Services",120)
        capture("live-ready")
        tap("Search places")
        time.sleep(2)
        shell("input","text","Blackbean")
        locate("Blackbean Restaurant")
        if "mInputShown=true" in shell("dumpsys","input_method"):
            shell("input","keyevent","4")
        tap("Blackbean Restaurant")
        locate("Start here")
        capture("live-choice")
        print("Live search and selection passed",flush=True)
        tap("Start here")
        locate("Continue from here",150)
        capture("live-result")
        tap("Why this place?")
        locate("The model compares")
        capture("live-reason")
        print("Live next stops and explanation passed",flush=True)
