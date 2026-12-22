"""Ace Commander on a Pimoroni Presto (its firmware v2.0.0, MicroPython 1.29): the
game, unchanged, on the Presto's platform (platform_presto), drawing (ctx_presto) and
sound (sound_presto). Its 240 x 240 canvas is the badge's, so it has the badge's round
layout.

Played with a pad on the Qw/ST port: a Pimoroni Qw/ST Pad or an Adafruit Mini I2C
Gamepad (hosts/i2c_pads.py). With none the game waits, and carries on when one is
plugged in. The pad's map and hints are the Tufty's (controls_tufty).

play_ace_commander.py, which the Presto's launcher lists, calls main().
"""
import os
import time

import controls_tufty
import fit_core
import i2c_pads
import platform_presto
from ctx_presto import Ctx

try:
    _ms = time.ticks_ms
    _diff = time.ticks_diff
except AttributeError:      # a PC (the tests)
    def _ms():
        return int(time.perf_counter() * 1000)

    def _diff(a, b):
        return a - b

GAME = "ace_commander"          # the game's package in the app folder
# the loading screen imports these one a frame (each after the ones it needs)
STEPS = ("letters", "original_ships", "ship_data", "game_data", "config", "layout", "content", "commander", "galaxy",
         "market", "ships", "equipment", "rules", "game", "cockpit", "chart", "find", "screens",
         "title", "viewer", "describe", "missions", "briefing", "docked", "controls", "ace")
OPTIONAL = ("ship_data", "game_data")   # made from your own copy of Elite: may be missing
GREEN = (0.3, 1, 0.4)
GREY = (0.6, 0.6, 0.6)
DIM = (0.15, 0.3, 0.18)
WHITE = (1, 1, 1)
LOAD_HOLD = 3000        # ms the loading screen stays at least, to see the ship (as the Tufty's)
DATA_DIR = "/state/ace_commander"   # the save and options: kept when the game is updated
PAD_SDA, PAD_SCL = 40, 41           # the Qw/ST port, I2C0
LOOK_EVERY = 500        # ms between looks for a pad while there is none


def _module(name):
    return __import__(GAME + "." + name, None, None, ("x",))


def _mkdirs(path):
    part = ""
    for p in path.strip("/").split("/"):
        part += "/" + p
        try:
            os.mkdir(part)
        except OSError:
            pass        # there already


def _text(ctx, s, x, y, size, rgb):
    ctx.font_size = size
    ctx.text_align = ctx.CENTER
    ctx.text_baseline = ctx.MIDDLE
    ctx.rgb(*rgb).move_to(x, y).text(s)


class Host:
    def __init__(self, presto, find_pad, buzzer=None, data_dir=DATA_DIR):
        """find_pad(): a pad (i2c_pads.open_pad), or None if none is plugged in."""
        self.presto = presto
        self.display = presto.display
        self.black = self.display.create_pen(0, 0, 0)
        self.find_pad = find_pad
        self.buzzer = buzzer
        self.data_dir = data_dir
        self.feed = controls_tufty.Feed()
        self.ctx = Ctx(self.display)
        self.labels = self.labels_off = self.typing_hints = None
        self.pad = None
        self.looked = None      # when a pad was last looked for
        self._look()
        self.typed = set()      # the picker's buttons down last frame
        self.stale = set()      # pad buttons held when the picker closed: ignored until let go
        self.app = None         # the game, once loaded
        self.loaded = None      # the same, while the loading screen is held
        self.done = 0           # modules imported so far
        self.error = None
        self.letters = None
        self.ship = None
        self.t_load = _ms()
        self.last = _ms()

    # ---- the pad ---------------------------------------------------------
    def _look(self):
        """Look for a pad, every LOOK_EVERY ms."""
        now = _ms()
        if self.looked is not None and _diff(now, self.looked) < LOOK_EVERY:
            return
        self.looked = now
        self.pad = pad = self.find_pad()
        if pad is not None or self.labels is None:      # the hints name this pad's buttons
            self.labels = i2c_pads.named(controls_tufty.PAD_LABELS, pad)
            self.ctx.labels = self.labels_off = i2c_pads.named(controls_tufty.PAD_LABELS_OFF, pad)
            self.typing_hints = i2c_pads.named(controls_tufty.PAD_TYPING_HINTS, pad)

    def _read(self):
        """The names of the pad's buttons held, or None if it has gone."""
        try:
            return set([k for k, v in self.pad.read_buttons().items() if v])
        except Exception:
            self.pad = None
            self.looked = _ms()
            return None

    def _play(self, held, ms):
        """The pad's buttons to the game, or to the letter picker while it is open."""
        a = self.app
        p = a.platform
        if p.dialog is not None and p.dialog._result is None:
            self._typing(p.dialog, held, ms)
            self.feed.set_held(set())
            a.analog = None
            return
        if p.dialog is not None:        # just closed: what closed it waits to be let go
            p.dialog = None
            self.stale = set(held)
            self.typed = set()
        self.stale &= held
        in_flight = a.mode == "flight"
        steer = None
        if hasattr(self.pad, "steer") and i2c_pads.steering(a, fit_core.SCREENS):
            steer = self.pad.steer()    # the stick flies, not as a D-pad
        a.analog = steer
        m = controls_tufty.PAD_MAP if in_flight else controls_tufty.PAD_MAP_OFF
        self.ctx.labels = self.labels if in_flight and not a.paused else self.labels_off
        self.feed.set_held(set([m[k] for k in held if k in m and k not in self.stale
                                and not (steer is not None and k in "UDLR")]))

    def _typing(self, d, held, ms):
        """The pad's buttons to the letter picker: a press as it goes down, up / down
        repeating while held."""
        down = set([controls_tufty.PAD_TYPING[k] for k in held if k in controls_tufty.PAD_TYPING])
        d.hints = self.typing_hints
        for name in ("UP", "DOWN", "A", "B", "C"):
            if name in down and name not in self.typed:
                d.press(name)
        for name in ("UP", "DOWN"):
            if name in down and name in self.typed:
                d.hold(name, ms)
                break
        else:
            d.let_go()
        self.typed = down

    # ---- the loading screen ----------------------------------------------
    def _load_step(self):
        """Import the next module (STEPS), setting up after config what the game reads as
        it loads; after the last, make the game."""
        name = STEPS[self.done]
        try:
            m = _module(name)
        except ImportError:
            if name not in OPTIONAL:
                raise
            m = None
        if name == "letters":
            self.letters = m
        elif name == "original_ships" and m is not None and self.letters is not None:
            self.ship = self.letters.load_ship(m.SHIPS)
        elif name == "config":
            _mkdirs(self.data_dir)
            m.data_dir = self.data_dir
            m.more_hints = True         # a square screen: hints on the charts and title
            m.device_type = 1           # duel.DEV_RP2350
            m.platform = platform_presto
            m.input = self.feed.attach
        elif name == "layout":
            lay = m.Layout()            # the badge's round layout, but
            lay.leds = False            # the LEDs are behind it: show a hit on the screen too
            _module("config").layout = lay
        self.done += 1
        if self.done == len(STEPS):
            self.loaded = a = _module("ace").AceCommander()
            p = a.platform
            p.ck = _module("cockpit")
            p.presto = self.presto
            if self.buzzer is not None:
                p.buzzer = self.buzzer
                p.sound_ok = True
                a._apply_volume()       # options.json's VOLUME
            print("LOADED in %d ms" % _diff(_ms(), self.t_load))

    def _draw_loading(self):
        ctx = self.ctx
        L = self.letters
        bar = 42
        if L is not None:
            L.draw_name(ctx)
            bar = L.BAR_Y
            if self.ship is not None:
                title = L.draw_ship(ctx, self.ship, _diff(_ms(), self.t_load) / 1000.0)
                _text(ctx, title, 0, L.SHIP_Y + L.SHIP_SIZE + 8, 10, GREY)
        n = len(STEPS)
        ctx.rgb(*DIM).rectangle(-70, bar, 140, 6).fill()
        ctx.rgb(*GREEN).rectangle(-70, bar, 140 * self.done // n, 6).fill()
        if self.error:
            _text(ctx, "LOAD FAILED", 0, 60, 14, (1, 0.3, 0.2))
            _text(ctx, self.error[:40], 0, 84, 10, GREY)
        else:
            if self.done < n:
                _text(ctx, STEPS[self.done], 0, bar + 16, 10, GREY)
            _text(ctx, "LOADING", 0, 84, 13, GREEN)

    # ---- a frame -----------------------------------------------------------
    def _clear(self):
        self.display.set_pen(self.black)
        self.display.clear()
        self.ctx._pen_dirty = True

    def update(self):
        """One frame, drawn but not yet shown (presto.update()). True to leave the game."""
        if self.app is None:
            if self.error is None and self.loaded is None:
                try:
                    self._load_step()
                except Exception as e:
                    self.error = "%s: %s" % (STEPS[self.done], e)
                    print("LOAD FAILED", self.error)
            if self.loaded is not None and _diff(_ms(), self.t_load) >= LOAD_HOLD:
                self.app = self.loaded
                self.last = _ms()
            if self.app is None:
                self._clear()
                self._draw_loading()
                return False
        now = _ms()
        ms = max(1, min(100, _diff(now, self.last)))
        self.last = now
        if self.pad is None:
            self._look()
        held = self._read() if self.pad is not None else None
        a = self.app
        if held is None:            # no pad: the game waits
            self.feed.set_held(set())
            a.analog = None
            if a.platform.sound_ok:
                a.platform.sound_stop()
            self._clear()
            a.draw(self.ctx)
            ctx = self.ctx
            ctx.rgb(0, 0, 0).rectangle(-104, -34, 208, 68).fill()
            ctx.rgb(*GREEN).rectangle(-104, -34, 208, 68).stroke()
            _text(ctx, "PLUG IN A PAD", 0, -16, 17, WHITE)
            _text(ctx, "Qw/ST Pad or Adafruit", 0, 4, 12, GREY)
            _text(ctx, "Mini I2C Gamepad", 0, 19, 12, GREY)
            return False
        self._play(held, ms)
        a.update(ms)
        if a.platform.quit:
            return True
        self._clear()
        a.draw(self.ctx)
        return False

    def close(self):
        """Leaving: the LEDs and sound off, the screen black."""
        if self.app is not None:
            self.app.platform.leds_release()
            self.app.platform.sound_stop()
        self._clear()
        self.presto.update()


def main():
    """Play until QUIT, then restart into the Presto's launcher."""
    import machine
    from machine import I2C, Pin
    from presto import Presto
    import sound_presto
    presto = Presto(layers=1)       # 240 x 240; the game draws every frame whole
    i2c = I2C(0, sda=Pin(PAD_SDA), scl=Pin(PAD_SCL), freq=400000)
    host = Host(presto, lambda: i2c_pads.open_pad(i2c), sound_presto.open_buzzer())
    try:
        while not host.update():
            presto.update()
    finally:
        host.close()        # (after an error too: no note left sounding)
    machine.reset()
