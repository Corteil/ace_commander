#!/usr/bin/env python3
"""The real game through monitor.py and the hexpansion's own drawing code, on a computer: the
pictures the monitor would show, and how long each list is.
    python3 hosts/hdmi/tests/shots.py OUT_DIR
Needs rp2350-hdmi-hexpansion's draw mode beside this repo (HDMI_REPO)."""
import importlib
import importlib.util
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HDMI = os.environ.get("HDMI_REPO", os.path.join(os.path.dirname(REPO), "rp2350-hdmi-draw"))
sys.path[:0] = [os.path.join(HDMI, "firmware/monitor/tests"), os.path.join(REPO, "hosts/hdmi/app"),
                os.path.join(REPO, "hosts/pi")]
import dash_pi
import globe
import wire
import layout_hdmi
import monitor
import platform_pi
from sim import Screen

random.seed(4)
PKG = "ace_commander"
spec = importlib.util.spec_from_file_location(PKG, os.path.join(REPO, "__init__.py"),
                                              submodule_search_locations=[REPO])
pkg = importlib.util.module_from_spec(spec)
sys.modules[PKG] = pkg
config = importlib.import_module(PKG + ".config")
config.data_dir = tempfile.mkdtemp()
config.platform = platform_pi
config.more_hints = True
config.debug_menu = False
config.perf_log = 0
pads = []
config.input = lambda controls, owner: pads.append(controls)
ck = importlib.import_module(PKG + ".cockpit")
config.layout = layout_hdmi.HdmiLayout(ck, dash_pi, globe, wire)
ace = importlib.import_module(PKG + ".ace")


class Fake(monitor.Monitor):
    def __init__(self):
        self.screen = Screen()
        self.sent = 0
        self.ctx = monitor.Ctx()
        self.ctx.on_full = self._part
        self.split(layout_hdmi.SPLIT)

    def _send(self, data):
        self.bytes = getattr(self, "bytes", 0) + len(data)
        self.screen.take(data)


class Run:
    def __init__(self):
        self.m = Fake()
        self.app = ace.AceCommander()
        self.pad = pads[0]
        self.sizes = []

    def frame(self, ms=50):
        self.app.update(ms)
        layout_hdmi.colours(self.m, self.app)
        c = self.m.ctx
        c.ox, c.oy, c.scale, c.line_width = 320, 240, 2, 1
        self.app.draw(c)
        self.m.bytes = 0
        self.m.show()
        self.sizes.append(self.m.bytes)

    def frames(self, n, ms=50):
        for _ in range(n):
            self.frame(ms)

    def tap(self, *names):
        self.pad.press("t", names)
        self.frame()
        self.pad.release("t")
        self.frame()


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    r = Run()
    r.frames(20)
    r.m.screen.png(out + "/1-title.png")
    r.app._start_flight(False)
    r.app.mode = "flight"
    r.sizes.clear()
    t = time.time()
    r.frames(60)
    r.m.screen.png(out + "/2-flight.png")
    r.pad.press("fly", ("j_left",))
    r.frames(120)
    r.pad.release("fly")
    r.frames(200)
    r.m.screen.png(out + "/3-flight.png")
    s = sorted(r.sizes)
    print("%d flight frames, %.2f ms each here; list bytes: middle %d, longest %d" % (
        len(s), (time.time() - t) * 1000 / len(s), s[len(s) // 2], s[-1]))
