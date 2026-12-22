#!/usr/bin/env python3
"""Make what goes on a PicoSystem: build/picosystem/ (gitignored).

    python3 hosts/picosystem/build_picosystem.py                # the game's own ships
    python3 hosts/picosystem/build_picosystem.py --elite        # with your own ship_data.py
                                                    # (your PicoSystem only: don't publish it)
    python3 hosts/picosystem/build_picosystem.py --copy auto    # and copy it with mpremote
                                                    # (or a port: --copy /dev/ttyACM0)
    ... --main      # it starts at switch-on: also written as main.py. With --copy this
                    # replaces a main.py already on the PicoSystem

build/picosystem/ holds ace_commander.py, which goes in the PicoSystem's root for its launcher
to list, and the folder ace_app: the host's modules, the game's cut down to combat practice
(trim.py), all compiled (the PicoSystem hasn't the memory to compile them itself), and the
ships as ships_pico.jsonl. The best scores are in /ace_commander.json, which a copy doesn't touch.

Needs mpy-cross for MicroPython 1.29 (the PicoSystem's v2.0.0 firmware), as the Tufty's and
the Presto's builds: pip install 'mpy-cross==1.29.*'.
"""
import argparse
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTS = os.path.dirname(HERE)
REPO = os.path.dirname(HOSTS)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HOSTS, "tufty"))
import build_tufty      # noqa: E402  (compiling)
import trim             # noqa: E402

OUT = os.path.join(REPO, "build", "picosystem")
APP = "ace_app"
START = "ace_commander.py"
HOST_FILES = ("pico_ace.py", "ctx_pico.py", "dash_pico.py", "sound_pico.py", "pico_match.py")
# what combat practice never shows: the stations, their craft, a mined rock's splinters
NOT_HERE = ("CORIOLIS", "DODO", "SHUTTLE", "TRANSPORTER", "SPLINTER", "PLATE")


def ships(elite=False):
    """The ship entries to take: the game's own, or your Elite file's."""
    path = os.path.join(REPO, "ship_data.py" if elite else "original_ships.py")
    if not os.path.exists(path):
        raise SystemExit("no ship_data.py: make it with tools/import_ships.py first")
    spec = importlib.util.spec_from_file_location("ships_source", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return [e for e in m.SHIPS if e[0] not in NOT_HERE] + [ring()]


def ring(n=12, r=480):
    """Capture Flag's ring: a flat hoop (every line always seen: its one face has no normal)."""
    out = [(round(k * math.cos(2 * math.pi * i / n)), round(k * math.sin(2 * math.pi * i / n)), 0)
           for k in (r, r - 70) for i in range(n)]
    lines = [(i, (i + 1) % n, 0, 0) for i in range(n)]
    lines += [(n + a, n + b, 0, 0) for a, b, _, _ in lines] + [(i, n + i, 0, 0) for i in range(0, n, 2)]
    return ("RING", out, lines, [(0, 0, 0)], None, "RING")


def write_sources(app, elite=False):
    """The app folder's files, not compiled (the tests run these on a PC)."""
    os.makedirs(app)
    for f in HOST_FILES:
        shutil.copy2(os.path.join(HERE, f), app)
    for name in trim.ROOTS:
        with open(os.path.join(REPO, name + ".py"), encoding="utf-8") as f:
            text, dropped = trim.trim(f.read(), name)
        with open(os.path.join(app, name + ".py"), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(app, "ships_pico.jsonl"), "w") as f:
        for e in ships(elite):
            f.write(json.dumps(e, separators=(",", ":")) + "\n")


def build(elite=False, main=False):
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    app = os.path.join(OUT, APP)
    write_sources(app, elite)
    build_tufty.compile_all(app)
    shutil.copy2(os.path.join(HERE, START), OUT)
    if main:
        shutil.copy2(os.path.join(HERE, START), os.path.join(OUT, "main.py"))
    print(OUT)
    return OUT


def copy(port):
    """The build onto the PicoSystem, the old app folder removed first."""
    mp = ["mpremote", "connect", port]
    # (rm -r fails when there is nothing there yet: the first copy)
    subprocess.run(mp + ["fs", "rm", "-r", ":" + APP], check=False)
    subprocess.run(mp + ["fs", "cp", "-r"] + [os.path.join(OUT, f) for f in sorted(os.listdir(OUT))]
                   + [":"], check=True)
    print("copied: hold A while switching the PicoSystem on and choose ace_commander.py")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--elite", action="store_true", help="your own Elite ships (ship_data.py)")
    ap.add_argument("--main", action="store_true", help="also as main.py: starts at switch-on")
    ap.add_argument("--copy", metavar="PORT", help="copy with mpremote (auto, or the port)")
    a = ap.parse_args()
    build(a.elite, a.main)
    if a.copy:
        copy(a.copy)


if __name__ == "__main__":
    main()
