#!/usr/bin/env python3
"""Make what goes on a PicoSystem: build/picosystem/ (gitignored).

    python3 hosts/picosystem/build_picosystem.py                # the game's own ships
    python3 hosts/picosystem/build_picosystem.py --elite        # with your own ship_data.py
                                                    # (your PicoSystem only: don't publish it)
    python3 hosts/picosystem/build_picosystem.py --copy auto    # and copy it with mpremote
                                                    # (or a port: --copy /dev/ttyACM0)
    ... --main      # it starts at switch-on: also written as main.py. With --copy this
                    # replaces a main.py already on the PicoSystem

    ... --uf2       # one file with Pimoroni's firmware (their release, downloaded once into
                    # build/firmware/, or --uf2 FILE: one you have) and the game on its
                    # drive, starting at switch-on: build/ace_commander-picosystem.uf2, to copy to the
                    # RPI-RP2 drive, from a phone too. IT ERASES what is on the PicoSystem

build/picosystem/ holds ace_commander.py, which goes in the PicoSystem's root for its launcher
to list, and the folder ace_app: the host's modules, the game's cut down to combat practice
(trim.py), all compiled (the PicoSystem hasn't the memory to compile them itself), and the
ships as ships_pico.jsonl. The best scores are in /ace_commander.json, which a copy doesn't touch.

Needs mpy-cross for MicroPython 1.29 (the PicoSystem's v2.0.0 firmware), as the Tufty's and
the Presto's builds: pip install 'mpy-cross==1.29.*'. --uf2 also needs littlefs-python.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import urllib.request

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
LICENSES = "FIRMWARE_LICENSES.txt"      # goes with the firmware, on the .uf2's drive
FIRMWARE = "pimoroni-picosystem-v2.0.0-micropython.uf2"
FIRMWARE_URL = "https://github.com/pimoroni/picosystem/releases/download/v2.0.0/" + FIRMWARE
FIRMWARE_SHA256 = "2cca1de9412e99a44e7b3a50aec4aad72a3ab18c62d51ffccc9ccd08cbfc77cf"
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


# where the firmware keeps its files: the last 15 MB of the 16 MB flash (mpconfigboard.h), a
# littlefs, as MicroPython's rp2 port makes it (modules/_boot.py)
DRIVE = 0x10100000
BLOCK = 4096
BLOCKS = 15 * 1024 * 1024 // BLOCK
SMALL = 64                      # the part of it the .uf2 writes (256 KB)
UF2 = (0x0A324655, 0x9E5D5157, 0x0AB16F30)      # its three magic numbers
RP2040 = 0xE48BFF56


def uf2_pages(data):
    """{address: 256 bytes} of an RP2040 .uf2 file."""
    out = {}
    if not data or len(data) % 512:
        raise SystemExit("not a .uf2 file")
    for i in range(0, len(data), 512):
        a, b, flags, addr, size, n, total, family = struct.unpack("<8I", data[i:i + 32])
        if (a, b) != UF2[:2] or size != 256 or family != RP2040:
            raise SystemExit("not an RP2040 .uf2 file")
        out[addr] = data[i + 32:i + 288]
    return out


def make_uf2(pages):
    """The .uf2 file of {address: 256 bytes}. Every 4 KB sector it touches is written whole:
    the RP2040 erases a sector at a time."""
    addrs = []
    for s in sorted(set(a // BLOCK for a in pages)):
        addrs += range(s * BLOCK, (s + 1) * BLOCK, 256)
    out = []
    for n, a in enumerate(addrs):
        head = struct.pack("<8I", UF2[0], UF2[1], 0x2000, a, 256, n, len(addrs), RP2040)
        out.append(head + pages.get(a, b"\xff" * 256).ljust(476, b"\0") + struct.pack("<I", UF2[2]))
    return b"".join(out)


# boot.py imports "launcher" if A is held at switch-on. That is one of Pimoroni's example files, not
# part of the firmware: without it boot.py stops there and main.py never runs (a blank screen)
LAUNCHER = b"# A was held at switch-on: nothing to do, main.py starts the game next\n"


def drive(folder):
    """{address: page} of a new drive holding folder's files, and LAUNCHER."""
    import littlefs
    # made small, so the files are together at its start, then grown to the whole drive
    fs = littlefs.LittleFS(block_size=BLOCK, block_count=SMALL, read_size=32, prog_size=256,
                           cache_size=1024, lookahead_size=32, disk_version=0x00020000)
    for root, dirs, files in os.walk(folder):
        rel = os.path.relpath(root, folder)
        rel = "" if rel == "." else rel + "/"
        for d in sorted(dirs):
            fs.mkdir(rel + d)
        for f in sorted(files):
            with open(os.path.join(root, f), "rb") as h, fs.open(rel + f, "wb") as out:
                out.write(h.read())
    with fs.open("launcher.py", "wb") as out:
        out.write(LAUNCHER)
    fs.fs_grow(BLOCKS)
    data = bytes(fs.context.buffer)[:SMALL * BLOCK]
    # with its blank blocks: littlefs keeps a folder in two blocks and reads the newer,
    # so one left from what was on the PicoSystem before could be taken for ours
    return {DRIVE + a: data[a:a + 256] for a in range(0, len(data), 256)}


def fetch_firmware():
    """Pimoroni's firmware, downloaded the first time; its checksum looked at every time."""
    path = os.path.join(REPO, "build", "firmware", FIRMWARE)
    if not os.path.exists(path):
        print("downloading", FIRMWARE_URL)
        with urllib.request.urlopen(FIRMWARE_URL, timeout=60) as r:
            data = r.read()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
    with open(path, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != FIRMWARE_SHA256:
            raise SystemExit("%s isn't Pimoroni's v2.0.0 file: delete it and try again" % path)
    return path


def one_file(firmware=None):
    """The firmware's .uf2 (Pimoroni's if none is given) with the build (OUT) on its drive."""
    firmware = firmware or fetch_firmware()
    shutil.copy2(os.path.join(HERE, LICENSES), OUT)
    with open(firmware, "rb") as f:
        pages = uf2_pages(f.read())
    if min(pages) != 0x10000000 or max(pages) >= DRIVE:
        raise SystemExit("not the PicoSystem's firmware: it reaches into its drive")
    pages.update(drive(OUT))
    path = os.path.join(REPO, "build", "ace_commander-picosystem.uf2")
    with open(path, "wb") as f:
        f.write(make_uf2(pages))
    print("%s: %d KB" % (path, os.path.getsize(path) // 1024))
    return path


def copy(port):
    """The build onto the PicoSystem, the old app folder removed first."""
    mp = ["mpremote", "connect", port]
    # (rm -r fails when there is nothing there yet: the first copy)
    subprocess.run(mp + ["fs", "rm", "-r", ":" + APP], check=False)
    subprocess.run(mp + ["fs", "cp", "-r"] + [os.path.join(OUT, f) for f in sorted(os.listdir(OUT))]
                   + [":"], check=True)
    print("copied. With Pimoroni's launcher.py on the PicoSystem: hold A while switching it on and "
          "choose ace_commander.py. Without it, use --main")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--elite", action="store_true", help="your own Elite ships (ship_data.py)")
    ap.add_argument("--main", action="store_true", help="also as main.py: starts at switch-on")
    ap.add_argument("--copy", metavar="PORT", help="copy with mpremote (auto, or the port)")
    ap.add_argument("--uf2", metavar="FIRMWARE", nargs="?", const="",
                    help="one .uf2: Pimoroni's firmware (or this file) and the game")
    a = ap.parse_args()
    build(a.elite, a.main or a.uf2 is not None)
    if a.uf2 is not None:
        one_file(a.uf2)
    if a.copy:
        copy(a.copy)


if __name__ == "__main__":
    main()
