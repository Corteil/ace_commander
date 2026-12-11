#!/usr/bin/env python3
"""The Pi's multiplayer guide (MULTIPLAYER_GUIDE.pdf, 3 A4 pages: the flight screen, the
keys, the game modes) from tools/multiplayer_guide/guide.html, printed by headless Chromium.
Its screenshots are in tools/multiplayer_guide/img/ (made by shots.py there).

    python3 tools/make_multiplayer_guide.py [OUT.pdf]
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "multiplayer_guide")


def make(out):
    exe = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    if not exe:
        sys.exit("make_multiplayer_guide: needs Chromium (apt install chromium)")
    r = subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        "--virtual-time-budget=5000", "--print-to-pdf=" + os.path.abspath(out),
                        "file://" + os.path.join(HERE, "guide.html")],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(out):
        sys.exit("make_multiplayer_guide failed:\n%s%s" % (r.stdout, r.stderr))
    return out


if __name__ == "__main__":
    print(make(sys.argv[1] if len(sys.argv) > 1 else "MULTIPLAYER_GUIDE.pdf"))
