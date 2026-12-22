#!/usr/bin/env python3
"""Make what goes on a Presto: build/presto/ (gitignored).

    python3 hosts/presto/build_presto.py            # the game's own content only
    python3 hosts/presto/build_presto.py --mpy      # compiled: smaller, quicker to load
    python3 hosts/presto/build_presto.py --elite    # with your own Elite files (your Presto only)
    python3 hosts/presto/build_presto.py --mpy --copy auto      # and copy it with mpremote
                                                # (or a port: --copy /dev/ttyACM0)

build/presto/ holds play_ace_commander.py, which goes in the Presto's root for its launcher to
list, and the folder ace_commander_app: the host's modules and the game as the package
ace_commander. The save and options are in /state/ace_commander, which a copy doesn't touch.
Nothing else on the Presto is changed.

--mpy needs mpy-cross for MicroPython 1.29 (the Presto's v2.0.0 firmware), as the Tufty's
build: pip install 'mpy-cross==1.29.*'.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTS = os.path.dirname(HERE)
REPO = os.path.dirname(HOSTS)
sys.path.insert(0, os.path.join(HOSTS, "tufty"))
import build_tufty      # noqa: E402  (which game files, and compiling them)

OUT = os.path.join(REPO, "build", "presto")
APP = "ace_commander_app"
START = "play_ace_commander.py"
HOST_FILES = ("host_presto.py", "platform_presto.py", "ctx_presto.py", "sound_presto.py",
              "fonts_presto.py")
SHARED_FILES = ("fit_core.py", "i2c_pads.py", "tufty/ctx_tufty.py", "tufty/controls_tufty.py",
                "tufty/buzzer_tufty.py")       # from hosts/


def build(elite=False, mpy=False):
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    app = os.path.join(OUT, APP)
    pkg = os.path.join(app, "ace_commander")
    os.makedirs(pkg)
    for f in HOST_FILES:
        shutil.copy2(os.path.join(HERE, f), app)
    for f in SHARED_FILES:
        shutil.copy2(os.path.join(HOSTS, f), app)
    for f in build_tufty.game_files(elite):
        shutil.copy2(os.path.join(REPO, f), os.path.join(pkg, f))
    if mpy:
        build_tufty.compile_all(app)
    shutil.copy2(os.path.join(HERE, START), OUT)
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    print("%s: %d KB" % (OUT, size // 1024))
    return OUT


def copy(port):
    """The build onto the Presto, the old app folder removed first (else an old .py would
    be imported instead of the .mpy that replaces it)."""
    mp = ["mpremote", "connect", port]
    # (rm -r fails when there is nothing there yet: the first copy)
    subprocess.run(mp + ["fs", "rm", "-r", ":" + APP], check=False)
    subprocess.run(mp + ["fs", "cp", "-r", os.path.join(OUT, APP), os.path.join(OUT, START), ":"],
                   check=True)
    print("copied: reset the Presto and choose Ace Commander")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--elite", action="store_true", help="add your own Elite files")
    ap.add_argument("--mpy", action="store_true", help="compiled (MicroPython 1.29's mpy-cross)")
    ap.add_argument("--copy", metavar="PORT", help="copy with mpremote (auto, or the port)")
    a = ap.parse_args()
    build(a.elite, a.mpy)
    if a.copy:
        copy(a.copy)


if __name__ == "__main__":
    main()
