"""Ace Commander's fighting on a Pimoroni PicoSystem (its MicroPython v2.0.0): combat practice's
waves, or a multiplayer mode against computer pilots (pico_match.py). The rules and the 3D view
are the game's own (game.py, cockpit.py, ships.py), cut down by trim.py when the build is
made: the galaxy, trading, docking and the radio's multiplayer don't fit in its memory.

In flight: the D-pad steers, A fires, B fires a missile once locked, X is faster, Y slower,
X and Y together open the menu. main() runs until the player leaves.

Leaving: hold the power button; there is nothing to save but the best scores, kept as they
are made. start() is the PicoSystem's frame loop: it looks for update and draw in this module, shows
each frame and collects garbage after it. button, pressed, pen and the rest are its builtins.
"""
import gc
import json
import math
import sys
import time

import config
import layout


class Layout(layout.Layout):
    """The 3D view above the dashboard, in the canvas's units (two a pixel)."""
    view_hh = 92


config.layout = Layout()        # read as the next ones load
config.perf_log = 0
import cockpit
import ctx_pico
import dash_pico
import game
import letters
import pico_match
import ships
from rules import GameRules
from sound_pico import Sound, VOLUMES

FOLDER = __file__.rsplit("/", 1)[0] + "/" if "/" in __file__ else ""
SAVE = "/ace_commander.json"
LEVELS = ("EASY", "NORMAL", "HARD")
LINES = ("mode", "size", "ship", "level", "volume", "pitch")
MENU = ("RESUME", "ENERGY BOMB", "VOLUME", "DEBUG", "END FLIGHT")
# DEBUG, cheats for testing, as the badge's (take "DEBUG" out of MENU to be without it)
CHEATS = ("INVINCIBLE", "DAMAGE", "FULL SHIELDS", "MISSILES", "ADD A BOMB", "KILL ENEMIES",
          "ADD AN ENEMY", "NEXT WAVE", "FRAME RATE")
DAMAGE = (("HALF", 0.5), ("NORMAL", 1.0), ("DOUBLE", 2.0))
# battery() is the battery's voltage as a straight line, 2.8 V (0) to 4.1 V (100), but a lithium one
# is nearly empty by 3.4 V: the least it reads for 1, 2, 3 and 4 bars (3.45, 3.6, 3.75, 3.9 V)
BARS = (50, 62, 73, 85)
TOP_LINE = 59           # the title screen's first line of settings


class App:
    def __init__(self, save=SAVE):
        self.path = save
        self.ship = 0           # the ship flown: its place in ships.PLAY_SHIPS
        self.level = 1
        self.kind = 0           # the game: pico_match.NAMES,
        self.size = 0           # and how many pilots: pico_match.SIZES
        self.flip = False       # PITCH: FLIPPED: up on the D-pad dives
        self.best = [0, 0, 0]   # the best score on each level
        self.sound = Sound()
        self.load()
        self.ctx = ctx_pico.Ctx()
        self.game = g = pico_match.Fight(_ships(), self.level)
        g.practice_upgrades = True
        gc.collect()
        self.show = cockpit._Show(g.types[self.name()])
        self.mode = "title"     # "title", "flight", "paused" or "debug"
        self.sel = 0            # the line chosen, on the title and the menu
        self.angle = 0.0
        self.last = time.ticks_ms()
        self.hold = True        # A held on from a menu: not a shot until it is let go
        self.saved = True       # this flight's score has been looked at
        self.battery = battery()        # smoothed: it dips when the sound and screen draw more
        self.battery_ms = 0     # until it is read again,
        self.low_ms = 0         # and until BATTERY LOW is said again
        self.cheated = False    # a cheat used this flight: its score isn't kept as a best
        self.damage = 1         # DAMAGE's place
        self.rate = ""          # FRAME RATE: what it shows,
        self.show_rate = False
        self.frames = self.ms = 0       # and the frames counted so far, and in how long
        self.light = None

    # ---- what is kept ------------------------------------------------------
    def load(self):
        try:
            with open(self.path) as f:
                d = json.load(f)
            self.ship = int(d["ship"]) % len(ships.PLAY_SHIPS)
            self.level = int(d["level"]) % 3
            self.sound.volume = int(d["volume"]) % len(VOLUMES)
            self.flip = bool(d["flip"])
            self.kind = int(d.get("mode", 0)) % len(pico_match.NAMES)
            self.size = int(d.get("size", 0)) & 1
            self.best = [int(n) for n in d["best"]][:3]
            if len(self.best) < 3:
                self.best = [0, 0, 0]
        except Exception:       # none yet, or not readable: the defaults
            pass

    def store(self):
        try:
            with open(self.path, "w") as f:
                json.dump({"ship": self.ship, "level": self.level, "volume": self.sound.volume,
                           "flip": self.flip, "mode": self.kind, "size": self.size, "best": self.best}, f)
        except OSError as e:
            print("not saved:", e)

    def name(self):
        return ships.PLAY_SHIPS[self.ship]

    # ---- a flight ------------------------------------------------------------
    def fly(self):
        """A new flight: the ship and level chosen, all as new."""
        g = self.game
        if g.match is not None:
            g.match.end()
        g.set_level(self.level)
        g.energy_unit = g.navy = False
        g.bombs = 0
        g.reset()
        g.rules = GameRules(False)
        g.ecm = True
        ships.fit_play(g, self.name(), "pulse")
        g.missiles = g.max_missiles
        if self.kind:
            pico_match.Match(g, self.kind, self.size)
        g.sounds = []
        self.mode = "flight"
        self.hold = True
        self.saved = False
        self.cheated = g.god or self.damage != 1

    def over(self):
        """The flight has ended: the best score kept."""
        if not self.saved:
            self.saved = True
            if (self.game.match is None and not self.cheated
                    and self.game.score > self.best[self.level]):
                self.best[self.level] = self.game.score
                self.store()

    def to_title(self):
        self.over()
        if self.game.match is not None:
            self.game.match.end()
        self.mode = "title"
        self.sel = 0
        self.show.bp = self.game.types[self.name()]

    def flight(self, dt):
        g = self.game
        a = button(A)
        if self.hold and not a:
            self.hold = False
        m = g.match
        if g.over if m is None else m.done:
            self.over()
            if pressed(A):
                self.fly()
                return
            if pressed(B):
                self.to_title()
                return
            if m is not None:       # a match ends there and then
                return
        x = button(X)
        y = button(Y)
        if x and y and (pressed(X) or pressed(Y)) and (m is not None or not g.over):
            self.mode = "paused"
            self.sel = 0
            return
        pitch = (1.0 if button(UP) else 0.0) - (1.0 if button(DOWN) else 0.0)
        if self.flip:
            pitch = -pitch
        roll = (1.0 if button(RIGHT) else 0.0) - (1.0 if button(LEFT) else 0.0)
        g.step(dt, pitch, roll, (1.0 if x else 0.0) - (1.0 if y else 0.0),
               a and not self.hold, pressed(B))
        if m is not None:
            m.step(dt)
        for s in g.sounds:
            self.sound.play(s)
        if g.sounds:
            g.sounds = []

    # ---- the menus -------------------------------------------------------------
    def change(self, line, by):
        if line == "mode":
            self.kind = (self.kind + by) % len(pico_match.NAMES)
        elif line == "size":
            self.size = 1 - self.size
        elif line == "ship":
            self.ship = (self.ship + by) % len(ships.PLAY_SHIPS)
            self.show.bp = self.game.types[self.name()]
        elif line == "level":
            self.level = (self.level + by) % 3
        elif line == "volume":
            self.sound.volume = max(0, min(len(VOLUMES) - 1, self.sound.volume + by))
        else:
            self.flip = not self.flip
        self.sound.play("tick")
        self.store()

    def label(self, line):
        if line == "mode":
            return pico_match.NAMES[self.kind]
        if line == "size":
            return pico_match.SIZES[self.kind][self.size]
        if line == "ship":
            return self.show.bp.title
        if line == "level":
            return LEVELS[self.level]
        if line == "volume":
            return "VOLUME %d" % self.sound.volume if self.sound.volume else "MUTED"
        return "PITCH FLIPPED" if self.flip else "PITCH NORMAL"

    def title(self, dt):
        self.angle += dt
        if pressed(UP):
            self.sel = (self.sel - 1) % len(LINES)
        if pressed(DOWN):
            self.sel = (self.sel + 1) % len(LINES)
        if pressed(LEFT):
            self.change(LINES[self.sel], -1)
        if pressed(RIGHT):
            self.change(LINES[self.sel], 1)
        if pressed(A):
            self.fly()

    def paused(self):
        n = len(MENU)
        if pressed(UP):
            self.sel = (self.sel - 1) % n
        if pressed(DOWN):
            self.sel = (self.sel + 1) % n
        what = MENU[self.sel]
        if what == "VOLUME" and (pressed(LEFT) or pressed(RIGHT)):
            self.change("volume", 1 if pressed(RIGHT) else -1)
        if pressed(B) or pressed(X) or pressed(Y):
            what = "RESUME"
        elif not pressed(A) or what == "VOLUME":
            return
        if what == "DEBUG":
            self.mode = "debug"
            self.sel = 0
            return
        if what == "END FLIGHT":
            self.to_title()
            return
        if what == "ENERGY BOMB":
            if not self.game.bombs:
                return
            self.game.energy_bomb()
        self.mode = "flight"
        self.hold = True

    # ---- DEBUG ------------------------------------------------------------------
    def cheat_ok(self, what):
        """False for a cheat that is only for practice's waves, in a match."""
        return self.game.match is None or what not in ("ADD AN ENEMY", "NEXT WAVE", "ADD A BOMB")

    def cheat_label(self, what):
        g = self.game
        if what == "INVINCIBLE":
            return "INVINCIBLE ON" if g.god else "INVINCIBLE OFF"
        if what == "DAMAGE":
            return "DAMAGE " + DAMAGE[self.damage][0]
        if what == "FRAME RATE":
            return "FRAME RATE ON" if self.show_rate else "FRAME RATE OFF"
        if what == "MISSILES":
            return "MISSILES %d" % g.missiles
        if what == "NEXT WAVE":
            return "NEXT WAVE %d" % (g.wave + 1)
        return what

    def cheat(self, what, by):
        g = self.game
        if what == "FRAME RATE":
            self.show_rate = not self.show_rate
            return
        self.cheated = True
        if what == "INVINCIBLE":
            g.god = not g.god
        elif what == "DAMAGE":
            self.damage = (self.damage + by) % len(DAMAGE)
            g.hits = DAMAGE[self.damage][1]
        elif what == "FULL SHIELDS":
            g.shield = g.hull = 100.0
        elif what == "MISSILES":
            g.missiles = g.max_missiles
        elif what == "ADD A BOMB":
            g.bombs = 1
        elif what == "KILL ENEMIES":
            for o in g.objs:
                if o.kind == "missile" or o.kind == "ship" and not o.friend:
                    g._kill(o)
        elif what == "ADD AN ENEMY":
            if g.n_objs() < game.MAX_OBJECTS:
                g._spawn_ship()
        else:
            g.wave += 1
            g.wave_kills = 0
            g.say("WAVE %d" % g.wave, 2.5)

    def debug(self):
        """The DEBUG page, over the stopped game: A does or changes a line, B goes back."""
        n = len(CHEATS)
        if pressed(B):
            self.mode = "paused"
            self.sel = MENU.index("DEBUG")
            return
        if pressed(X) or pressed(Y):
            self.mode = "flight"
            self.hold = True
            return
        if pressed(UP) or pressed(DOWN):
            by = 1 if pressed(DOWN) else -1
            self.sel = (self.sel + by) % n
            while not self.cheat_ok(CHEATS[self.sel]):
                self.sel = (self.sel + by) % n
        what = CHEATS[self.sel]
        side = pressed(LEFT) or pressed(RIGHT)
        if pressed(A) or side and what in ("INVINCIBLE", "DAMAGE", "FRAME RATE"):
            self.cheat(what, -1 if pressed(LEFT) else 1)
            self.sound.play("tick")

    def count(self, ms):
        """FRAME RATE: frames a second, and the memory free, looked at once a second."""
        self.frames += 1
        self.ms += ms
        if self.ms >= 1000:
            self.rate = "%d FPS" % ((self.frames * 1000 + self.ms // 2) // self.ms)
            if hasattr(gc, "mem_free"):
                self.rate += " %dK" % (gc.mem_free() // 1024)
            self.frames = self.ms = 0

    # ---- the battery ------------------------------------------------------------
    def bars(self):
        n = 0
        for v in BARS:
            if self.battery >= v:
                n += 1
        return n

    def check_battery(self, ms):
        """Read it every two seconds; BATTERY LOW in flight, once a minute."""
        self.battery_ms -= ms
        self.low_ms -= ms
        if self.battery_ms <= 0:
            self.battery_ms = 2000
            self.battery = (self.battery * 3 + battery()) / 4
            if self.mode == "flight" and self.low_ms <= 0 and not self.bars() and not self.game.over:
                self.low_ms = 60000
                self.game.say("BATTERY LOW", 2.0)

    def draw_battery(self, x, y):
        """A 17 x 7 battery of up to four bars."""
        n = self.bars()
        if n > 2:
            c = (5, 15, 6)
        elif n == 2:
            c = (15, 13, 3)
        else:
            c = (15, 4, 3)
        pen(*c)
        rect(x, y, 15, 7)
        frect(x + 15, y + 2, 2, 3)
        for i in range(n):
            frect(x + 2 + i * 3, y + 2, 2, 3)

    # ---- a frame ----------------------------------------------------------------
    def update(self):
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self.last)
        if self.show_rate:
            self.count(dt)
        self.check_battery(dt)
        dt /= 1000
        self.last = now
        if dt > 0.1:
            dt = 0.1
        if self.mode == "flight":
            self.flight(dt)
        elif self.mode == "paused":
            self.paused()
        elif self.mode == "debug":
            self.debug()
        else:
            self.title(dt)
        self.lights()

    def lights(self):
        """The LED: red when you are hit, violet for the ECM, dim red low on energy."""
        g = self.game
        c = (0, 0, 0)
        if self.mode == "flight":
            if g.flash > 0:
                c = (100, 0, 0)
            elif g.ecm_t > 0:
                c = (60, 0, 100)
            elif g.hull < game.ENERGY_LOW and not g.over:
                c = (20, 0, 0)
        if c != self.light:
            self.light = c
            led(*c)

    def draw(self):
        pen(0, 0, 0)
        clear()
        if self.mode == "title":
            self.draw_title()
            return
        g = self.game
        clip(0, 0, ctx_pico.VIEW_W, ctx_pico.VIEW_H)
        cockpit.draw_world(self.ctx, g)
        if g.match is not None:
            dash_pico.lasers(g)
        clip()
        dash_pico.draw(g, self.best[self.level])
        if self.show_rate:
            pen(11, 11, 12)
            text(self.rate, 2, 83)
        if self.mode == "paused":
            pen(0, 0, 0)
            frect(18, 14, 84, 63)
            pen(5, 15, 6)
            rect(18, 14, 84, 63)
            for i in range(len(MENU)):
                s = MENU[i]
                if s == "VOLUME":
                    s = "< " + self.label("volume") + " >"
                self.row(s, 20 + i * 11, i == self.sel, s != "ENERGY BOMB" or g.bombs)
            pen(0, 0, 0)
            frect(34, 79, 52, 11)
            self.draw_battery(37, 81)
            v = int(280 + self.battery * 1.3 + 0.5)     # in hundredths of a volt
            pen(11, 11, 12)
            text("%d.%02dV" % (v // 100, v % 100), 56, 81)
        elif self.mode == "debug":
            pen(0, 0, 0)
            frect(6, 1, 108, 89)
            pen(5, 15, 6)
            rect(6, 1, 108, 89)
            for i in range(len(CHEATS)):
                s = CHEATS[i]
                self.row(self.cheat_label(s), 5 + i * 9, i == self.sel, self.cheat_ok(s))

    def draw_title(self):
        c = self.ctx
        c.cy = 60               # the badge's title, at half size
        letters.draw_name(c)
        s = self.show
        z = max(200.0, s.bp.size * cockpit.FOCAL / 40)
        s.z = z
        s.y = 32 * z / cockpit.FOCAL
        ca = math.cos(self.angle)
        sa = math.sin(self.angle)
        s.m = [ca, -sa * 0.34, sa * 0.94, 0.0, 0.94, 0.34, -sa, -ca * 0.34, ca * 0.94]
        cockpit.draw_ship(c, s, cockpit.CYAN, 0)
        c.cy = ctx_pico.VIEW_H // 2
        for i in range(len(LINES)):
            s = self.label(LINES[i])
            on = i == self.sel
            self.row("< " + s + " >" if on else s, TOP_LINE + i * 8, on, True)
        s = "" if self.kind else "BEST %d" % self.best[self.level]
        pen(15, 13, 3)
        text(s, 2, 110)
        pen(11, 11, 12)
        text("A: fly", 118 - measure("A: fly")[0], 110)
        self.draw_battery(101, 3)

    @staticmethod
    def row(s, y, on, can):
        if on:
            pen(5, 15, 6)
        elif can:
            pen(11, 11, 12)
        else:
            pen(5, 5, 6)
        text(s, 60 - measure(s)[0] // 2, y)


def _ships():
    """The ships' shapes and stats, one at a time (ships_pico.jsonl, made by
    build_picosystem.py), numbers in tuples and equal ones shared: a third less memory."""
    seen = {}
    with open(FOLDER + "ships_pico.jsonl") as f:
        for s in f:
            e = json.loads(s)
            for i in range(1, 4):
                e[i] = tuple([seen.setdefault(t, t) for t in [tuple(v) for v in e[i]]])
            yield e
            del e, s
            gc.collect()


app = None


def update(tick):
    app.update()


def draw(tick):
    app.draw()


def main():
    global app
    pen(0, 0, 0)
    clear()
    flip()
    pen(5, 15, 6)
    text("LOADING", 60 - measure("LOADING")[0] // 2, 56)
    flip()
    try:
        app = App()
        start()     # until the power goes off
    except Exception as e:
        # on the screen as well as the console: there is seldom a computer plugged in
        sys.print_exception(e)
        led(40, 0, 0)
        clip()
        pen(0, 0, 0)
        clear()
        pen(15, 4, 3)
        text("GAME STOPPED", 2, 30)
        pen(15, 15, 15)
        s = "%s: %s" % (type(e).__name__, e)
        for i in range(0, min(len(s), 80), 18):
            text(s[i:i + 18], 2, 44 + i // 2)
        flip()
