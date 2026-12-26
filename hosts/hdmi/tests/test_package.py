"""Ace: HDMI as someone else's badge has it: the packed app, the game in the app store's folder,
firmware without the gamepad.   python3 hosts/hdmi/tests/test_package.py"""
import asyncio
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HDMI = os.environ.get("HDMI_REPO", os.path.join(os.path.dirname(REPO), "rp2350-hdmi-draw"))
sys.path[:0] = [os.path.join(REPO, "tests"), os.path.join(REPO, "hosts", "hdmi"), os.path.join(REPO, "tools"),
                os.path.join(HDMI, "firmware/monitor/tests")]
import badge_stubs as bs
import build_hdmi
import build_mpy
from sim import Screen

OLD = "27aa588"         # Ace Commander 1.3.0
STORE = "Corteil_ace_commander"
real_time = importlib.import_module("time")

# what is packed: everything each file imports from beside it is there too
names = set(build_hdmi.FILES + build_hdmi.SHARED)
for f in names:
    if f.endswith(".py"):
        folder = "hosts/pi" if f in build_hdmi.SHARED else "hosts/hdmi/app"
        text = open(os.path.join(REPO, folder, f)).read()
        need = re.findall(r'here \+ "\.(\w+)"', text) + re.findall(r'\[0\] \+ "\.(\w+)"', text)
        for line in re.findall(r"^\s*from \. import ([\w, ]+)", text, re.M):
            need += [n.strip() for n in line.split(",")]
        need += re.findall(r"^\s*from \.(\w+) import", text, re.M)
        for n in need:
            assert n + ".py" in names, (f, "needs", n)
if os.path.exists(build_mpy.PI_MPY_CROSS):
    out = build_hdmi.build(small=True)
    assert sorted(os.listdir(out)) == ["README.md", "ace_hdmi"]
    made = os.listdir(os.path.join(out, "ace_hdmi"))
    assert "pad.json" not in made and "badge.txt" not in made, "an update keeps the player's settings"
    assert [f for f in made if f.endswith(".py")] and sorted(f for f in made if f.endswith(".py")) == ["__init__.py", "app.py"]

ROOT = tempfile.mkdtemp(prefix="ace_hdmi_")
APPS = os.path.join(ROOT, "apps")
os.makedirs(os.path.join(APPS, "ace_hdmi"))
open(os.path.join(APPS, "__init__.py"), "w").close()
for f in names:
    shutil.copy2(os.path.join(REPO, "hosts/pi" if f in build_hdmi.SHARED else "hosts/hdmi/app", f),
                 os.path.join(APPS, "ace_hdmi"))
sys.path.insert(0, ROOT)


def game(folder, commit=None, version=None):
    d = os.path.join(APPS, folder)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if commit:
        tar = subprocess.run(["git", "-C", REPO, "archive", commit], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", d], input=tar, check=True)
    else:
        for f in build_mpy.release_files():
            os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
            shutil.copy2(os.path.join(REPO, f), os.path.join(d, f))
    open(os.path.join(d, "__init__.py"), "w").close()   # (on a computer it loads the whole game at once)
    if version:
        p = os.path.join(d, "metadata.json")
        m = json.load(open(p))
        m["version"] = version
        json.dump(m, open(p, "w"))


class I2C:
    def __init__(self, port):
        assert port == 2

    def readfrom_mem(self, addr, at, n, addrsize=8):
        return I2C.says[:n]

    def writeto_mem(self, addr, at, data, addrsize=8):
        I2C.mode = data


class SPI:
    def __init__(self, *a, **k):
        self.screen = SPI.screen = Screen()

    def write(self, data):
        self.screen.take(bytes(data))
        SPI.sent += 1

    def deinit(self):
        SPI.open = False


class Pin:
    OUT = 1

    def init(self, *a, **k):
        pass

    def value(self, *a):
        pass


def badge(slots, mirror=True):
    """The firmware's modules, with no usbhost. mirror: False for the ordinary firmware."""
    for k in [k for k in sys.modules if k == "apps" or k.startswith("apps.")]:
        del sys.modules[k]
    importlib.invalidate_caches()
    bs.install()
    machine = sys.modules.get("machine") or types.ModuleType("machine")
    machine.I2C, machine.SPI, machine.Pin = I2C, SPI, Pin
    sys.modules["machine"] = machine
    for m in ("system", "system.hexpansion"):
        sys.modules.setdefault(m, types.ModuleType(m))
    sys.modules["system.hexpansion.util"] = types.SimpleNamespace(get_slots_by_vid_pid=lambda v, p: list(slots))
    sys.modules["system.hexpansion.config"] = types.SimpleNamespace(
        HexpansionConfig=lambda p: types.SimpleNamespace(pin=[Pin() for _ in range(4)]))
    sys.modules["display"] = types.SimpleNamespace(get_ctx=lambda: bs.CountCtx(), end_frame=lambda c: None)
    if mirror:
        sys.modules["display"].attach_mirror = sys.modules["display"].detach_mirror = lambda *a, **k: None
    sys.modules.pop("usbhost", None)
    I2C.says, I2C.mode, SPI.sent, SPI.open = b"DRW1" + bytes(12), None, 0, True
    sys.print_exception = lambda e: None
    # MicroPython's clock
    t = real_time
    t.ticks_ms = lambda: int(t.monotonic() * 1000)
    t.ticks_us = lambda: int(t.monotonic() * 1000000)
    t.ticks_diff = lambda a, b: a - b
    t.sleep_ms = lambda n: None
    t.sleep_us = lambda n: None
    asyncio.sleep_ms = lambda n: asyncio.sleep(0)


class Enough(Exception):
    pass


def run(slots=(2,), pictures=5, each=None):
    """Start it from the badge's menu. Returns the app, after some pictures or its error message.
    each(app, picture): called after every picture."""
    badge(slots)
    mod = importlib.import_module("apps.ace_hdmi.app")
    mod.APPS = APPS
    a = mod.__app_export__()
    sched = types.SimpleNamespace(app_is_foregrounded=lambda x: True, on_top_stack=[],
                                  render_needed=types.SimpleNamespace(set=lambda: None))
    sys.modules["system.scheduler"] = types.SimpleNamespace(scheduler=sched)
    frame, count = a.frame, [0]

    def counted(ms):
        frame(ms)
        count[0] += 1
        if each is not None:
            each(a, count[0])
        if count[0] >= pictures:
            raise KeyboardInterrupt
    a.frame = counted
    seen = [0]

    async def render_update():
        a.draw(bs.CountCtx())
        if a.error is not None:
            seen[0] += 1
            if seen[0] > 2:
                raise Enough
    try:
        asyncio.run(a.run(render_update))
    except (Enough, KeyboardInterrupt):
        pass
    a.count = count[0]
    return a, mod


# from the app store, with firmware that has no gamepad support
game(STORE)
a, mod = run()
assert a.error is None and a.count == 5, a.error
assert mod.GAME == "apps." + STORE
ace = a.ours["apps." + STORE + ".ace"]
assert ace.SAVE_PATH.startswith(os.path.join(APPS, STORE)), ace.SAVE_PATH
assert a.pads.ours is False and SPI.sent > 5 and SPI.open is False and I2C.mode == b"\x00"
print("in the app store's folder, no gamepad firmware: runs, with that game's save, and closes the monitor: ok")

# leaving with the badge's own buttons, no gamepad (Brian, 2026-12-25: there was no way to quit)
def presses(names, at=20):
    todo = list(names)

    def each(a, n):
        if a.leaving:
            raise KeyboardInterrupt
        if n >= at and n % 6 == 0:
            bs.press([todo.pop(0)] if todo else [])
        elif n % 6 == 3:
            bs.press([])
    return each


a, mod = run(pictures=200, each=presses(["F"]))
assert a.leaving, "F leaves the title without a gamepad"
steps = [0]


def to_quit(a, n):
    if a.leaving:
        raise KeyboardInterrupt
    if n >= 20 and n % 6 == 0:
        real = a.real
        bs.press(["C"] if real.choices()[real.menu] == "QUIT" else ["JOYRIGHT"])
        steps[0] += 1
    elif n % 6 == 3:
        bs.press([])


a, mod = run(pictures=300, each=to_quit)
assert a.leaving and steps[0] > 2, "the joystick reaches QUIT, C picks it"


# the hints: the badge's letters, or a gamepad's names (and as the Pi names them)
import re
sys.path[:0] = [os.path.join(REPO, "hosts", "pi"), os.path.join(REPO, "hosts", "hdmi", "app")]
import ctx_pygame
import hints
import pad_core
for f in ("ace", "docked", "screens", "chart", "title", "briefing", "optmenu", "cockpit"):
    for s in re.findall(r'"([^"\n]*:[^"\n]*)"', open(os.path.join(REPO, f + ".py")).read()):
        for names in (pad_core.BADGE_LABELS, pad_core.SCREEN_LABELS):
            assert hints.relabel(s, names) == ctx_pygame.relabel(s, names), s
assert hints.relabel("C, D or F: back   ABC: x  C", pad_core.BADGE_LABELS) == "A, X or B: back   ABC: x  C"


def said(pad, lost=False):
    """What the title screen writes on the monitor."""
    words = []

    def each(a, n):
        if pad:
            a.pads.last = {1: b""}
        a.pads.lost = lambda: lost
        if n == 30:
            real = a.monitor.ctx
            import apps.ace_hdmi.monitor as m
            old = m.Ctx.text
            m.Ctx.text = lambda self, s: (words.append(s), old(self, s))[1]
            del real.text           # (the app's wrapping, made again round the one that listens)
            a.hints.wrap(real, a._labels)
        if n == 40:
            raise KeyboardInterrupt
    run(pictures=60, each=each)
    return set(words)


w = said(False)
assert "< > choose   C: select   F: quit" in w and "GAMEPAD LOST" not in w, w
w = said(True)
assert "< > choose   A: select" in w and not [s for s in w if "C:" in s or "F:" in s], w
assert "GAMEPAD LOST" in said(False, lost=True)
print("hints: the badge's letters or the gamepad's, as on the Pi; a lost gamepad is said: ok")


def padded(a, n):
    a.pads.last = {1: b""}      # a gamepad: a stray B is the badge's F
    if n == 24:
        bs.press(["F"])
    elif n == 27:
        bs.press([])


a, mod = run(pictures=60, each=padded)
assert not a.leaving and a.count == 60, "with a gamepad only QUIT leaves"
print("quit: F without a gamepad, QUIT with the badge's joystick and C, not a stray B on a pad: ok")

# both copies: the newest
game("ace_commander", version="9.0.0")
assert run()[1].GAME == "apps.ace_commander"
game("ace_commander", version="1.0.0")
assert run()[1].GAME == "apps." + STORE
print("two copies: the newest one: ok")

# what can be missing, each said on the badge
shutil.rmtree(os.path.join(APPS, "ace_commander"))
game(STORE, OLD)
a, mod = run()
assert "1.4.0" in a.error and a.count == 0 and SPI.open is False, a.error
shutil.rmtree(os.path.join(APPS, STORE))
a, mod = run()
assert "app store" in a.error and I2C.mode is None, a.error
game(STORE)
assert "no HDMI hexpansion" in run(slots=())[0].error
real_badge = badge


def old_firmware(slots):
    real_badge(slots)
    I2C.says = b"TXT1" + bytes(12)


badge = old_firmware
a, mod = run()
assert "no draw mode" in a.error and I2C.mode is None, a.error
badge = lambda slots: real_badge(slots, mirror=False)
a, mod = run()
assert a.error is None and a.count == 5 and SPI.sent > 5, a.error
assert SPI.open is False and I2C.mode == b"\x00"
print("the badge's ordinary firmware (no mirror, no usbhost): runs, and closes the monitor: ok")
print("no game, an old game, no hexpansion, old hexpansion firmware: each says so: ok")
shutil.rmtree(ROOT, ignore_errors=True)
print("ALL PACKAGE TESTS PASSED")
