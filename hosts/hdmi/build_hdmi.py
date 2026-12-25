#!/usr/bin/env python3
"""Make the badge app Ace: HDMI: build/hdmi/ (gitignored).

    python3 hosts/hdmi/build_hdmi.py            # keeps line numbers, for testing
    python3 hosts/hdmi/build_hdmi.py --small    # as a release

build/hdmi/ holds README.md and the folder ace_hdmi, which goes in the badge's /apps. It has
hosts/hdmi/app and the files it shares with hosts/pi, compiled with the badge's own mpy-cross
(tools/build_mpy.py). The game isn't in it: it runs the Ace Commander on the badge.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools"))
import build_mpy        # noqa: E402

OUT = os.path.join(REPO, "build", "hdmi")
APP = "ace_hdmi"
FILES = ("__init__.py", "app.py", "badge_page.py", "globe.py", "hints.py", "layout_hdmi.py", "metadata.json",
         "monitor.py", "pad_usb.py", "platform_hdmi.py", "wire.py")
SHARED = ("controls_pi.py", "dash_pi.py", "pad_core.py")        # from hosts/pi


def build(small=False, mpy_cross=None, any_compiler=False):
    cmd = build_mpy.compiler(argparse.Namespace(mpy_cross=mpy_cross, any_compiler=any_compiler))
    shutil.rmtree(OUT, ignore_errors=True)
    app = os.path.join(OUT, APP)
    os.makedirs(app)
    for folder, names in ((os.path.join(HERE, "app"), FILES), (os.path.join(REPO, "hosts", "pi"), SHARED)):
        for f in names:
            path = os.path.join(folder, f)
            if f.endswith(".py") and f not in build_mpy.KEEP_SOURCE:
                subprocess.run(cmd + ["-march=xtensawin"] + (["-O3"] if small else [])
                               + ["-o", os.path.join(app, f[:-3] + ".mpy"), path], check=True)
            else:
                shutil.copy2(path, app)
    shutil.copy2(os.path.join(HERE, "README.md"), OUT)
    shutil.copy2(os.path.join(REPO, "LICENSE"), app)
    size = sum(os.path.getsize(os.path.join(app, f)) for f in os.listdir(app))
    print("%s: %d files, %d KB" % (app, len(os.listdir(app)), size // 1024))
    return OUT


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--small", action="store_true", help="-O3 as a release: no line numbers")
    ap.add_argument("--mpy-cross", help="the badge's mpy-cross")
    ap.add_argument("--any-compiler", action="store_true", help="another version's (a check only)")
    a = ap.parse_args()
    build(a.small, a.mpy_cross, a.any_compiler)


if __name__ == "__main__":
    main()
