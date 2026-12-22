"""Ace Commander on a Tufty 2350 (Badgeware v3): the game, unchanged, on the
Tufty's platform (platform_tufty), controls (controls_tufty), flight layout
(layout_tufty, dash_tufty) and drawing (ctx_tufty). Build 109: this replaces
Corteil/tufty_ace_commarder's vendored copy of the game, its patches and its
firmware stand-ins.

The app folder (/system/apps/ace_commander, made by build_tufty.py) holds
these files and the game as the package ace_commander. Its __init__.py calls
start(globals()) and hands update() to Badgeware's run(). Saves and options go
in DATA_DIR (the app's folder can't be written from MicroPython).
"""
import os
import time

import controls_tufty
import fit_core
import i2c_pads
import platform_tufty
from ctx_tufty import Ctx
from layout_tufty import TuftyLayout

try:
    _ms = time.ticks_ms
    _diff = time.ticks_diff
except AttributeError:      # a PC (the tests)
    def _ms():
        return int(time.perf_counter() * 1000)

    def _diff(a, b):
        return a - b

GAME = "ace_commander"          # the game's package in the app folder
# the loading screen imports these one a frame, as the badge's app.py does (each
# after the ones it needs; letters first, to draw the name with)
STEPS = ("letters", "original_ships", "ship_data", "game_data", "config", "layout", "content", "commander", "galaxy",
         "market", "ships", "equipment", "rules", "game", "cockpit", "chart", "find", "screens",
         "title", "viewer", "describe", "missions", "briefing", "docked", "controls", "ace")
OPTIONAL = ("ship_data", "game_data")   # made from your own copy of Elite: may be missing
GREEN = (0.3, 1, 0.4)
GREY = (0.6, 0.6, 0.6)
DIM = (0.15, 0.3, 0.18)
LOAD_HOLD = 3000        # ms the loading screen stays at least, to see the ship (Brian)
DATA_DIR = "/state/ace_commander"
SCREEN_W, SCREEN_H = 320, 240
WIDE = True             # the badge's screens fitted to the Tufty's width (fit_core; Brian: on by default)
ASPECT = SCREEN_W / SCREEN_H    # at most this much wider than tall: the game's config.wide
HINT_SIZE = 11          # the hint row's game text size
SMALL = 11              # fitted screens: no smaller font than this size's (Brian: the smallest,
                        # "desert", is almost unreadable; there is room for the next one up)
# Qw/ST Pad (0x21) or Adafruit Mini I2C Gamepad (0x50): I2C0 on GP4 / GP5 (G1, 2026-11-19). Never GP6 / GP7: BUTTON_A
# is GPIO7, and opening I2C there dropped the Tufty off USB.
PAD_SDA, PAD_SCL = 4, 5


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


class Host:
    def __init__(self, screen, badge, color, shape, font, rect, buttons, pad=None,
                 data_dir=DATA_DIR, buzzer=None):
        """buttons: {"A": BUTTON_A, "B": ..., "C": ..., "UP": ..., "DOWN": ...}
        (Badgeware's constants). pad: a qwstpad.QwSTPad or an i2c_pads.SeesawPad, or None."""
        self.screen = screen
        self.badge = badge
        self.color = color
        self.rect = rect
        self.buttons = buttons
        self.pad = pad
        self.real_pad = pad     # the Pad found at start
        # the hints with its buttons' own names (START for +, on the Adafruit pad)
        self.pad_labels = i2c_pads.named(controls_tufty.PAD_LABELS, pad)
        self.pad_labels_off = i2c_pads.named(controls_tufty.PAD_LABELS_OFF, pad)
        self.pad_typing_hints = i2c_pads.named(controls_tufty.PAD_TYPING_HINTS, pad)
        self.buzzer = buzzer    # a buzzer found at start (_buzzer: SparkFun or Modulino), or None
        self.pad_off = False    # DEBUG > GAMEPAD OFF: the Pad ignored in combat practice
        self.waits = {}         # button -> when it went down alone (PAIR_WAIT), on self.clock
        self.typed = set()      # the buttons down last frame while typing (dialog_tufty)
        self.typed_own = set()  # the Tufty's own buttons among them
        self.typed_pad = set()  # and the Pad's
        self.stale = set()      # buttons held when the picker closed: ignored until let go
        self.stale_pad = set()
        self.pad_last = False   # the Pad was pressed last, not the Tufty's buttons (the hints)
        self.speed_mode = False     # in flight, UP / DOWN change speed (A + C toggles it)
        self.speed_game = None      # the flight it was set in
        self.both_down = False      # A + C held last frame (the toggle goes on the press)
        self.clock = 0          # ms of frames so far (the frame times update() is given)
        self.data_dir = data_dir
        self.feed = controls_tufty.Feed()
        self.ctx = Ctx(screen, color, shape, font, SCREEN_W // 2, SCREEN_H // 2)
        self.wide = WIDE
        self.rec = fit_core.Recorder() if WIDE else None    # whole-frame screens drawn into it
        self.placer = fit_core.Placer(ASPECT) if WIDE else None
        self.app = None         # the game, once the loading screen has imported it
        self.done = 0           # modules imported so far
        self.error = None       # why loading failed, if it did
        self.letters = None
        self.ship = None        # the loading screen's ship (an original_ships entry)
        self.loaded = None      # the game, loaded, while the screen is held (LOAD_HOLD)
        self.t_load = _ms()
        self.full = rect(0, 0, SCREEN_W, SCREEN_H)
        self.black = color.rgb(0, 0, 0)     # (color.black came out blue on v3: G1)
        self.last = _ms()
        self.last_level = -1.0
        self.frames = 0

    def _held(self):
        keys = set()
        b = self.badge
        m = controls_tufty.TUFTY
        held = set()
        for name, const in self.buttons.items():
            if b.held(const):
                held.add(name)
        if self.stale:              # held when the picker closed: not until let go
            self.stale &= held
            held -= self.stale
        a = self.app
        flying = a is not None and a.mode == "flight" and not a.paused
        if held:                    # the Tufty's own buttons used: their names in the hints
            self.pad_last = False
        in_flight = a is not None and a.mode == "flight"    # paused or not
        up, down = controls_tufty.MENU_PAIR
        if in_flight and up in held and down in held:     # UP + DOWN: the pause menu
            keys.add(controls_tufty.MENU)
            held.discard(up)
            held.discard(down)
        one, two = controls_tufty.SHIFT
        both = one in held and two in held
        if a is None or a.game is not self.speed_game:  # a new flight: UP / DOWN pitch again
            self.speed_mode = False
            self.speed_game = a.game if a is not None else None
        if both:                            # A + C: the speed toggle in flight, back off it
            held.discard(one)
            held.discard(two)
            if flying and not self.both_down:
                self.speed_mode = not self.speed_mode
                a.game.say("UP/DOWN: SPEED" if self.speed_mode else "UP/DOWN: PITCH", 1.5)
            elif not flying:
                keys.add(controls_tufty.BACK)
        self.both_down = both
        if flying and self.speed_mode:      # UP / DOWN are the speed buttons
            for name, key in controls_tufty.SHIFTED.items():
                if name in held:
                    keys.add(key)
                    held.discard(name)
        # A or C (and in flight UP or DOWN) held alone waits PAIR_WAIT ms for its partner
        waits = self.waits
        for name in ((one, two, up, down) if in_flight else (one, two)):
            if name in held:
                if name not in waits:
                    waits[name] = self.clock
                if self.clock - waits[name] < controls_tufty.PAIR_WAIT:
                    held.discard(name)
        for name in list(waits):
            if not b.held(self.buttons[name]):
                del waits[name]     # let go: the next press waits afresh
        for name in held:
            keys.add(m[name])
        if self.pad_last:           # the hints name what was pressed last (Brian, build 126)
            self.ctx.labels = self.pad_labels if flying else self.pad_labels_off
        else:
            self.ctx.labels = controls_tufty.LABELS if flying else controls_tufty.LABELS_OFF
        practising = a is not None and a.mode == "flight" and not a.career
        steer = None                # an analogue stick, flying (the Adafruit pad's)
        if self.pad is not None and not (self.pad_off and practising):  # (GAMEPAD OFF: practice)
            try:
                pads = self.pad.read_buttons()
                if hasattr(self.pad, "steer") and i2c_pads.steering(a, fit_core.SCREENS):
                    steer = self.pad.steer()
                if self.stale_pad:      # held when the picker closed: not until let go
                    self.stale_pad = set(k for k in self.stale_pad if pads.get(k))
                for k, v in pads.items():
                    pm = controls_tufty.PAD_MAP if in_flight else controls_tufty.PAD_MAP_OFF
                    if k in self.stale_pad or (steer is not None and k in "UDLR"):
                        continue
                    if v and k in pm:
                        keys.add(pm[k])
                        self.pad_last = True    # the Pad used: its names in the hints
            except Exception:
                self.pad = None             # unplugged: carry on with the Tufty's buttons
                steer = None
        if a is not None:
            a.analog = steer
        return keys

    def _typing(self, d, ms):
        """The Tufty's buttons to the letter picker (dialog_tufty): a press as
        it goes down, UP / DOWN repeating while held."""
        b = self.badge
        down = set()
        for name, const in self.buttons.items():
            if b.held(const):
                down.add(name)
        if down:
            self.pad_last = False   # the Tufty's buttons used
        pad_down = set()
        if self.pad is not None:    # the Pad as the same buttons (controls_tufty.PAD_TYPING)
            try:
                for k, v in self.pad.read_buttons().items():
                    if v:
                        pad_down.add(k)
                    if v and k in controls_tufty.PAD_TYPING:
                        down.add(controls_tufty.PAD_TYPING[k])
                        self.pad_last = True
            except Exception:
                self.pad = None
        d.hints = self.pad_typing_hints if self.pad_last else controls_tufty.TYPING_HINTS
        for name in ("UP", "DOWN", "A", "B", "C"):
            if name in down and name not in self.typed:
                d.press(name)
        held = [n for n in ("UP", "DOWN") if n in down and n in self.typed]
        if held:
            d.hold(held[0], ms)
        else:
            d.let_go()
        self.typed = down
        self.typed_own = set(n for n in self.buttons if b.held(self.buttons[n]))
        self.typed_pad = pad_down

    def _lights(self):
        """The case lights as bright as the brightest LED the game lit."""
        level = 0
        for rgb in platform_tufty.LEDS:
            for v in rgb:
                if v > level:
                    level = v
        level = level / 255.0
        if level != self.last_level:
            self.last_level = level
            try:
                self.badge.caselights(level)
            except Exception:
                pass

    # ---- the loading screen ---------------------------------------------
    def _load_step(self):
        """Import the next module (STEPS); after config and cockpit, set up
        what the game reads as it loads; after the last, start the game."""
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
            self._alone(m, self.pad is None)
            m.practice_upgrades = True  # practice waves drop upgrade canisters (build 113)
            m.laser_leds = False        # no laser colour on the LED border (Brian, build 113)
            m.more_hints = True         # a square screen: hints on the charts and title (build 129)
            m.device_type = 1           # duel.DEV_RP2350 (build 227: no DENSE field)
            if self.wide:
                m.wide = ASPECT         # the game's wide pages (charts, Shipyard, Hangar)
            self.ctx.labels = controls_tufty.LABELS     # hints name the Tufty's buttons
            m.platform = platform_tufty
            m.input = self.feed.attach
        elif name == "cockpit":
            _module("config").layout = TuftyLayout(self.screen, self.rect, m)
        self.done += 1
        if self.done == len(STEPS):
            self.ace = _module("ace")
            self.loaded = self.ace.AceCommander()     # started once LOAD_HOLD is up
            self.loaded.platform.ck = _module("cockpit")    # to draw the text entry
            if self.buzzer is not None:     # sound (builds 140, 146)
                self.loaded.platform.buzzer = self.buzzer
                self.loaded.platform.sound_ok = True
                self.loaded._apply_volume()     # options.json's VOLUME
            if self.real_pad is not None:   # DEBUG > DISPLAY > GAMEPAD can switch it
                self.loaded.platform.gamepad = True
                self.loaded.platform.host = self
            print("LOADED in %d ms" % _diff(_ms(), self.t_load))

    @staticmethod
    def _alone(config, alone):
        """The game as the five buttons alone need it (Brian, builds 111-112), or not."""
        config.practice_only = alone        # only combat practice,
        config.auto_missiles = alone        # missiles by themselves (no missile button),
        config.practice_missile = 1.0 if alone else None    # and one in every canister

    def set_gamepad(self, on):
        """DEBUG > DISPLAY > GAMEPAD (Brian, builds 115, 121): OFF plays combat
        practice as without the Pad (its buttons ignored there, missiles by
        themselves, one in every canister); the Pad still works everywhere
        else, and the whole game stays on the title screen."""
        on = bool(on) and self.real_pad is not None
        self.pad_off = not on
        config = _module("config")
        config.auto_missiles = not on               # (practice only: ace)
        config.practice_missile = None if on else 1.0
        if self.app is not None or self.loaded is not None:
            (self.app or self.loaded).platform.gamepad = on

    def _draw_loading(self):
        """The name where the title screen has it, a bar, the module being
        loaded and LOADING where the menu line will be (as the badge's app.py)."""
        s = self.screen
        s.clip = self.full
        s.pen = self.black
        s.clear()
        ctx = self.ctx
        ctx.ox = SCREEN_W // 2
        ctx.oy = SCREEN_H // 2
        if self.letters is not None:
            self.letters.draw_name(ctx)
        L = self.letters
        if self.ship is not None:
            title = L.draw_ship(ctx, self.ship, _diff(_ms(), self.t_load) / 1000.0)
            _text(ctx, title, 0, L.SHIP_Y + L.SHIP_SIZE + 8, 10, GREY)
        bar = L.BAR_Y if L is not None else 42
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

    def update(self):
        """One frame, for Badgeware's run(update): None to carry on, True to
        leave (the game's QUIT or F on the title screen)."""
        if self.app is None:        # still loading: a module a frame
            if self.error is None and self.loaded is None:
                try:
                    self._load_step()
                except Exception as e:
                    self.error = "%s: %s" % (STEPS[self.done], e)
                    print("LOAD FAILED", self.error)
            if self.loaded is not None and _diff(_ms(), self.t_load) >= LOAD_HOLD:
                self.app = self.loaded      # held long enough: the game takes over
                self.last = _ms()
            if self.app is None:
                self._draw_loading()
                return None
        now = _ms()
        ms = _diff(now, self.last)
        self.last = now
        if ms < 1:
            ms = 1
        elif ms > 100:
            ms = 100
        self.clock += ms
        d = self.app.platform.dialog
        if d is not None and d._result is None:     # typing: the buttons are the dialog's
            self._typing(d, ms)
            self.feed.set_held(set())
        else:
            if d is not None:       # it has just closed: what is still held (the + or A
                self.stale = set(self.typed_own)    # that closed it) waits to be let go
                self.stale_pad = set(self.typed_pad)
            self.app.platform.dialog = None
            self.feed.set_held(self._held())
        self.app.update(ms)
        if self.app.platform.quit:
            return True
        s = self.screen
        s.clip = self.full
        s.pen = self.black
        s.clear()
        ctx = self.ctx
        ctx.ox = SCREEN_W // 2
        ctx.oy = SCREEN_H // 2
        key = fit_core.screen_key(self.app) if self.wide else None
        if key is None:
            self.app.draw(ctx)
        else:
            self._draw_fitted(key)
        self._lights()
        self.frames += 1
        return None

    def _draw_fitted(self, key):
        """A whole-frame screen fitted to the Tufty's width (fit_core): drawn into
        the recorder, its hints in one row along the bottom, the rest spread over
        the width and the height left; the pixel fonts keep their sizes."""
        rec = self.rec
        rec.start()
        self.app.draw(rec)
        ops, tabs = fit_core.split_tabs(rec.ops)
        ops, banners = fit_core.split_banners(ops)  # over the top, no part of the layout (245)
        top = fit_core.tab_band(1) if tabs else 0
        ctx = self.ctx
        ctx.small = SMALL
        parts = fit_core.hint_parts(ops)
        rows = []
        if parts:
            row = fit_core.GAP.join(parts)
            if ctx.measure(row, HINT_SIZE)[0] <= SCREEN_W - 4 or len(parts) == 1:
                rows = [row]
            else:                       # too long for one row: two, half the hints each
                k = (len(parts) + 1) // 2
                rows = [fit_core.GAP.join(parts[:k]), fit_core.GAP.join(parts[k:])]
        lh = ctx.measure("Ag", HINT_SIZE)[1] if rows else 0
        hh = (lh + 1) * len(rows)
        row = " | ".join(rows)
        area = SCREEN_H - hh
        ext = fit_core.extents(ops, ctx.measure, fit_core.counts_paths(key))
        sx, sy, y0 = self.placer.place((key, row), ext, 1, SCREEN_W, area, top)
        nudge = fit_core.nudges(ext, sx, sy, y0, area)
        for n in nudge:
            nudge[n] = nudge[n] / sy        # pixels to canvas units
        ctx.ox = SCREEN_W // 2
        ctx.oy = 0
        fit_core.replay(ctx, ops, sx, sy, y0, nudge)
        if tabs:                        # the tab dots: one size and place on every screen
            k = fit_core.TAB_K
            fit_core.replay(ctx, tabs, k, k, fit_core.tab_offset(1))
        for b in banners:               # above their own x (FLYING: over the ship, build 245)
            fit_core.draw_banners(ctx, [b], b[2] * sx)
        ctx.font_size = HINT_SIZE
        ctx.text_align = ctx.CENTER
        ctx.text_baseline = "bottom"
        for i, r in enumerate(rows):
            ctx.rgb(*fit_core.GREY).move_to(0, SCREEN_H - 1 - (len(rows) - 1 - i) * (lh + 1)).text(r)
        ctx.small = 0
        ctx.oy = SCREEN_H // 2

    def on_exit(self):
        """HOME pressed (Badgeware calls this, then resets to the launcher)."""
        try:
            self.badge.caselights(0)
        except Exception:
            pass


def _text(ctx, s, x, y, size, rgb):
    ctx.font_size = size
    ctx.text_align = ctx.CENTER
    ctx.text_baseline = ctx.MIDDLE
    ctx.rgb(*rgb).move_to(x, y).text(s)


def _pad():
    try:
        from machine import I2C, Pin
        return i2c_pads.open_pad(I2C(0, sda=Pin(PAD_SDA), scl=Pin(PAD_SCL), freq=400000))
    except Exception:
        return None


def _buzzer():
    """A SparkFun Qwiic Buzzer or an Arduino Modulino Buzzer on the Qw/ST port
    (the Pad's bus), or None (builds 140, 146)."""
    try:
        from machine import I2C, Pin
        import buzzer_tufty
        i2c = I2C(0, sda=Pin(PAD_SDA), scl=Pin(PAD_SCL), freq=400000)
        b = buzzer_tufty.open_buzzer(i2c)   # SparkFun Qwiic or Arduino Modulino (build 146)
        if b is not None:
            print("%s on the Qw/ST port" % type(b).__name__)
        return b
    except Exception:
        pass
    return None


def start(ns):
    """ns: the app's globals. Badgeware's names come from there or builtins
    (it sets builtins.BUTTON_A and so on: MicroPython keeps those in an override
    table that a plain name finds but getattr(builtins, ...) doesn't, so eval)."""

    def get(name):
        if name in ns:
            return ns[name]
        return eval(name)
    try:
        get("badge").mode(get("HIRES"))     # 320 x 240
    except Exception:
        pass
    buttons = {"A": get("BUTTON_A"), "B": get("BUTTON_B"), "C": get("BUTTON_C"),
               "UP": get("BUTTON_UP"), "DOWN": get("BUTTON_DOWN")}
    return Host(get("screen"), get("badge"), get("color"), get("shape"), get("font"),
                get("rect"), buttons, _pad(), buzzer=_buzzer())
