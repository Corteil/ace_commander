"""Ace Commander on a monitor: the badge's game, with the Pi's cockpit on the HDMI hexpansion.

It runs the game that is installed (find_game), with its save, on a different platform. The
game reads its settings (config.py) as it loads, so this gives it its own copy of the modules
and puts the badge game's back whenever it isn't in front: both can be started in one session.
"""
import asyncio
import gc
import json
import sys
import time

import app

APPS = "/apps"
# as copied by hand, and as the app store names it
FOLDERS = ("ace_commander", "Corteil_ace_commander")
GAME = "apps." + FOLDERS[0]         # find_game() sets it
STEPS = ("ship_data", "game_data", "config", "layout", "content", "commander", "galaxy", "market", "ships",
         "equipment", "rules", "game", "cockpit", "chart", "find", "screens", "title", "viewer", "describe",
         "missions", "briefing", "optmenu", "docked", "controls", "platform_tildagon", "ace")
OPTIONAL = ("ship_data", "game_data")
DATA_DIR = None         # another folder for the save, for tests


def find_game():
    """The game's package: the newest, if it is there twice. Its save is in its own folder."""
    best = None
    for name in FOLDERS:
        try:
            with open(APPS + "/" + name + "/metadata.json") as f:
                version = [int(n) for n in json.load(f)["version"].split(".")]
        except OSError:
            continue
        except (ValueError, KeyError, AttributeError):
            version = []
        if best is None or version > best[0]:
            best = (version, name)
    if best is None:
        raise OSError("Ace Commander isn't on the badge: install it from the app store first")
    return "apps." + best[1]


SYSTEM_KEEP = 420 * 1024        # what more_memory() leaves the badge's firmware: Wi-Fi and the rest


def more_memory():
    """Give Python most of the memory the badge has spare, before the game loads. Each clean-up
    of old objects stops the game for 0.2 s, and comes when the free part is full: with this,
    about a third as often. The firmware grows the heap by doubling it, or by just enough for one
    big request: so one is made, while the heap is still small enough for that, and then cut to
    its first few bytes, which keep the new part from being handed back. Returns those (the part
    lasts as long as they do), or None."""
    try:
        import esp32
        gc.collect()
        spare = max([r[2] for r in esp32.idf_heap_info(esp32.HEAP_DATA)])
        size = spare - SYSTEM_KEEP
        total = gc.mem_alloc() + gc.mem_free() - spare      # (mem_free counts the spare too)
        if size < total + 65536:
            return None
        keep = [None] * ((size - size // 32) // 4)
        # Not to nothing: MicroPython takes a part of the heap with only its first 16 bytes in
        # use for an empty one, and frees it. Each pop() halves a list much longer than it needs.
        del keep[100:]
        while len(keep) > 80:
            keep.pop()
        gc.collect()
        return keep
    except (ImportError, AttributeError, MemoryError, ValueError):
        return None


PLUG_MS = 250           # between looks at whether the HDMI hexpansion is still plugged in
SETTLE_MS = 4500        # after it is plugged in, how long its own app may take to restart it and start the mirror
AGAIN_MS = 1000         # then between tries
F_UP_MS = 400           # F is up when it has been quiet this long: held, the badge says "pressed" every 200-300 ms
VIEW_MS = 250           # between pictures of the rear or front view on the badge's own screen
_SETTING = __file__.rsplit("/", 1)[0] + "/badge.txt"


def _badge_view(new=None):
    """The pause menu's BADGE line, kept in a file: True for the view, False for the status page."""
    try:
        if new is not None:
            with open(_SETTING, "w") as f:
                f.write("VIEW" if new else "STATUS")
        with open(_SETTING) as f:
            return f.read() != "STATUS"
    except OSError:
        return True if new is None else new


def _game_modules():
    return [k for k in sys.modules if k == GAME or k.startswith(GAME + ".")]


class AceCockpit(app.App):
    room = None             # see more_memory()

    def __init__(self):
        super().__init__()
        self.monitor = None
        self.port = None        # the monitor's
        self.real = None
        self.leaving = False
        self.error = None
        self.said = "STARTING"  # loading
        self.done = 0           # how much of it, 0 to 1
        self.page = None        # what the badge's own screen shows (badge_page.page)
        self.badge_page = None
        self.badge_view = _badge_view()     # in flight: the rear or front view (else the status page)
        self.ours = {}          # our copy of the game's modules, while it isn't in use
        self.theirs = {}        # the badge game's
        self.inside = False
        self.rate = None
        self.pads = None        # the gamepad (pad_usb.UsbPads)
        self.game_module = None     # ace.py
        self.hints = None

    # ---- the two copies of the game --------------------------------------------
    def _enter(self):
        if not self.inside:
            self.theirs = {k: sys.modules.pop(k) for k in _game_modules()}
            sys.modules.update(self.ours)
            self.inside = True

    def _leave(self):
        if self.inside:
            self.ours = {k: sys.modules.pop(k) for k in _game_modules()}
            sys.modules.update(self.theirs)
            self.inside = False

    def _menu_line(self, real):
        """BADGE: VIEW / STATUS in the pause menu, under the game's own VIEW line."""
        top, pick = real._fitems_top, real._fpick

        def items():
            got = top()
            got.insert(min(2, len(got)), "BADGE: " + ("VIEW" if self.badge_view else "STATUS"))
            return got

        def picked(item):
            if item.startswith("BADGE: "):
                self.badge_view = _badge_view(not self.badge_view)
            else:
                pick(item)
        real._fitems_top, real._fpick = items, picked

    # ---- start and stop ----------------------------------------------------------
    def _import(self, name):
        return __import__(GAME + "." + name, None, None, ["x"])

    async def _load(self, render_update):
        here = __name__.rsplit(".", 1)[0]
        platform_hdmi = __import__(here + ".platform_hdmi", None, None, ["x"])
        layout_hdmi = __import__(here + ".layout_hdmi", None, None, ["x"])
        dash = __import__(here + ".dash_pi", None, None, ["x"])
        globe = __import__(here + ".globe", None, None, ["x"])
        wire = __import__(here + ".wire", None, None, ["x"])
        self.colours = layout_hdmi.colours
        self.rate = platform_hdmi.Rate()
        pad_usb = __import__(here + ".pad_usb", None, None, ["x"])
        self.pads = pad_usb.UsbPads(lambda: self.real)
        self.hints = __import__(here + ".hints", None, None, ["x"])
        self.badge_page = __import__(here + ".badge_page", None, None, ["x"])
        for name in STEPS:
            self.said = name
            self._loading(STEPS.index(name))
            done = STEPS.index(name) * 4 // len(STEPS) / 4
            if done != self.done or self.page is None:      # (in quarters: each picture takes a while)
                self.done = done
                self.page = ("load", done)
                await render_update()
            try:
                m = self._import(name)
            except ImportError:
                if name not in OPTIONAL:
                    raise
                continue
            if name == "config":
                m.more_hints = True
                m.title_quit = True         # as on the Pi: QUIT leaves, and a stray B doesn't
                m.title_cancel = False      # (without a gamepad F does: frame())
                m.perf_log = 0              # its PERF lines: 28 ms each time (Rate has our own)
                if DATA_DIR:
                    m.data_dir = DATA_DIR
            elif name == "cockpit":
                self._import("config").layout = layout_hdmi.HdmiLayout(m, dash, globe, wire)
            elif name == "platform_tildagon":
                if not hasattr(m, "mirror_on"):         # (1.3.0 and before)
                    raise OSError("This needs Ace Commander 1.4.0 or newer: update it in the app store")
                self._import("config").platform = platform_hdmi.make(m, self)
            gc.collect()
            await asyncio.sleep(0)
        self.said = None
        self.legal_name = self._import("game").legal_name
        self.hold_used = self._import("market").hold_used
        self.cockpit = self._import("cockpit")
        self.config = self._import("config")

    def _open(self):
        monitor = __import__(__name__.rsplit(".", 1)[0] + ".monitor", None, None, ["x"])
        layout = __import__(__name__.rsplit(".", 1)[0] + ".layout_hdmi", None, None, ["x"])
        self.monitor = monitor.Monitor()
        self.port = self.monitor.port
        self.monitor.split(layout.SPLIT)
        self._canvas()
        if self.hints is not None:
            self.hints.wrap(self.monitor.ctx, self._labels)
        if self.pads is not None:       # (the first time: once the game has loaded)
            self.pads.start()

    def _slots(self):
        """The ports with an HDMI hexpansion in, or None if this firmware can't say."""
        try:
            from system.hexpansion.util import get_slots_by_vid_pid
            return get_slots_by_vid_pid(0x1969, 0x4544)
        except Exception:
            return None

    def _mirror(self, port):
        try:
            import display
            return bool(display.is_mirror_active(port))
        except Exception:
            return False

    def _lost(self):
        """Has the hexpansion gone? Out and in again quickly counts: its own app has then put the
        mirror back, on the wires that are being drawn over."""
        slots = self._slots()
        return slots is not None and (self.port not in slots or self._mirror(self.port))

    def _unplugged(self):
        """Let go of the port, and stop the game where it is (not a match: the others play on)."""
        m, self.monitor = self.monitor, None
        if m is not None:
            m._was_mirror = False       # no mirror on an empty port
            m.close()
        a = self.real
        if a.mode == "flight" and a.game is not None and not a.game.over and not a.dueling and not a.paused:
            a.paused = True             # as the pause button does
            a.fmenu = 0
            a.fsub = a.chart = a.d_t = None
            a.game.looking = True

    async def _no_monitor(self, scheduler):
        """Until the hexpansion is back and drawn on, or F, or another app is in front."""
        last = time.ticks_ms()
        self._f_pressed()
        self.buttons.clear()
        up = 0                      # F held to fly faster isn't F to leave: it must be let go first
        seen = shown = None
        settle = SETTLE_MS
        while self.monitor is None and not self.leaving and scheduler.app_is_foregrounded(self):
            now = time.ticks_ms()
            ms, last = min(250, time.ticks_diff(now, last)), now
            slots = self._slots()
            if slots is not None and not slots:
                seen, settle = None, SETTLE_MS
            elif seen is None:
                seen = now
            elif time.ticks_diff(now, seen) > settle or (settle == SETTLE_MS and slots and self._mirror(slots[0])):
                try:
                    self._open()
                    break
                except OSError as e:        # not answering yet
                    print("Ace: HDMI:", e)
                    self.monitor = None
                    seen, settle = now, AGAIN_MS
            if self.real.dueling:
                self.pads.poll(ms)
                self.real.update(ms)
            if not self._f_pressed():
                up += ms
            elif up < F_UP_MS:
                up = 0
            else:
                self.leaving = True
                self.minimise()
                break
            self.page = ("unplugged", seen is not None, bool(self.real.dueling))
            if self.page != shown:
                shown = self.page
                scheduler.render_needed.set()
            await asyncio.sleep_ms(50)
        self.real.pad.clear()      # what was pressed meanwhile wasn't for the game

    def _labels(self):
        """The gamepad's names for the badge's buttons, or None without one."""
        return self.pads.pads.labels() if self.pads.last else None

    def _close(self):
        if self.pads is not None:
            self.pads.stop()
        m, self.monitor = self.monitor, None
        if m is not None:
            m.close()

    def _canvas(self):
        c = self.monitor.ctx
        c.ox, c.oy, c.scale = 320, 240, 2
        c.line_width = 1
        return c

    def _loading(self, done):
        c = self._canvas()
        c.font_size, c.text_align, c.text_baseline = 28, c.CENTER, c.MIDDLE
        c.rgb(1, 0.85, 0.2).move_to(0, -40).text("ACE COMMANDER")
        c.rgb(0.15, 0.3, 0.18).rectangle(-100, 0, 200, 8).fill()
        c.rgb(0.3, 1, 0.4).rectangle(-100, 0, 200 * done // len(STEPS), 8).fill()
        self.monitor.show()

    async def run(self, render_update):
        """The game; when it couldn't start, or stopped, the reason stays up until F."""
        while True:
            await self._play(render_update)
            again = False
            while not again:
                self.update(50)         # (nothing else calls it: this is the app's own loop)
                # The badge keeps the app after F, so opening it once more comes back to here: if the
                # game never started, look again, as what was missing may be there now.
                again = await render_update() and self.real is None
            self.error = self.page = None
            self.ours = {}              # a newer game may have been put on since

    async def _play(self, render_update):
        global GAME
        await render_update()
        try:
            GAME = find_game()
            self._enter()
            if AceCockpit.room is None:
                AceCockpit.room = more_memory()
            self._open()
            await self._load(render_update)
            self.game_module = self._import("ace")
            self.real = self.game_module.AceCommander(self)
            self._menu_line(self.real)
            self.hints.wrap(self.monitor.ctx, self._labels)
            self.pads.start()
            await self.real.run(render_update)
        except Exception as e:
            sys.print_exception(e)
            self.error = str(e) or type(e).__name__
        finally:
            self._close()
            self._leave()

    def frame(self, ms):
        """One frame: the game's update, its drawing, and the picture sent."""
        us = time.ticks_us
        a = us()
        self.pads.poll(ms)
        self.game_module.TITLE_CANCEL = not self.pads.last      # no gamepad: the badge's F leaves the title
        self.real.update(ms)
        b = us()
        if self.monitor is not None:
            self.colours(self.monitor, self.real)
        c = self._canvas()
        self.real.draw(c)
        if self.pads.lost():
            self.hints.notice(c, "GAMEPAD LOST")
        d = us()
        if self.monitor is not None:
            self.monitor.show()
        self.rate.add(a, b, d, us())

    async def frames(self, game, render_update):
        import display
        from system.scheduler import scheduler
        self.real = game
        last = lcd = drawn = time.ticks_ms()
        half = None             # the badge's picture, drawn but not yet shown
        looked = last
        self.page = None
        await render_update()
        while True:
            if self.leaving or not scheduler.app_is_foregrounded(self):
                if half is not None:
                    display.end_frame(half)
                    half = None
                self._close()       # the mirror and the badge's game as they were
                self._leave()
                # minimise() only asks: until it has happened we still look like the app in front
                for _ in range(100):
                    if not self.leaving or not scheduler.app_is_foregrounded(self):
                        break
                    await asyncio.sleep(0.02)
                self.leaving = False
                while not scheduler.app_is_foregrounded(self):
                    await asyncio.sleep(0.2)
                self._enter()
                try:
                    self._open()
                except OSError as e:        # unplugged while another app was in front
                    print("Ace: HDMI:", e)
                    self._unplugged()
                last = time.ticks_ms()
            now = time.ticks_ms()
            if self.monitor is not None and time.ticks_diff(now, looked) > PLUG_MS:
                looked = now
                if self._lost():
                    self._unplugged()
            if self.monitor is None:
                if half is not None:
                    display.end_frame(half)
                    half = None
                await self._no_monitor(scheduler)
                self.page = None
                last = time.ticks_ms()
                continue
            self.frame(min(250, time.ticks_diff(now, last)))
            last = now
            if half is not None:
                display.end_frame(half)
                half = None
            seen = self.page is not None and self.page[0] == "view"
            if time.ticks_diff(now, lcd) > (VIEW_MS if seen else 1000):     # the badge's own screen
                lcd = now
                page = self.badge_page.page(self, self.legal_name, self.hold_used)
                if page != self.page or (page[0] == "view" and not self.real.paused) or time.ticks_diff(now, drawn) > 15000:   # (or something drew over it)
                    self.page = page
                    drawn = now
                    if page[0] == "view":
                        half = self._badge_now(scheduler, display.get_ctx())
                    else:
                        scheduler.render_needed.set()
            # no more pictures than the monitor shows; the badge's other tasks get the time
            await asyncio.sleep_ms(max(0, 17 - time.ticks_diff(time.ticks_ms(), now)))

    def _badge_now(self, scheduler, ctx):
        """A picture on the badge's own screen, not by the badge's usual way: that takes 100 ms, and
        this 45, half now and half (display.end_frame) after the monitor's next picture."""
        self.draw(ctx)
        for a in scheduler.on_top_stack:    # a notification, say
            a.draw(ctx)
        return ctx

    # ---- the badge's own screen ----------------------------------------------------
    def _f_pressed(self):
        from events.input import Buttons, BUTTON_TYPES
        if not hasattr(self, "buttons"):
            self.buttons = Buttons(self)
        if self.buttons.get(BUTTON_TYPES["CANCEL"]):
            self.buttons.clear()
            return True
        return False

    def update(self, delta):
        if self.error is not None and self._f_pressed():
            self.minimise()

    def draw(self, ctx):
        ctx.save()
        if self.error is None and self.page is not None and self.page[0] == "unplugged":
            _, back, match = self.page
            ctx.rgb(0, 0, 0).rectangle(-120, -120, 240, 240).fill()
            ctx.text_align = ctx.CENTER
            for y, size, rgb, s in ((-50, 22, (1, 0.85, 0.2), "HDMI found" if back else "HDMI unplugged"),
                                    (-10, 16, (1, 1, 1), "Starting..." if back else "Plug it back in"),
                                    (14, 16, (1, 1, 1), "The match goes on" if match else "to play on"),
                                    (85, 15, (0.6, 0.6, 0.6), "F: leave")):
                if not (back and s == "to play on"):
                    ctx.font_size = size
                    ctx.rgb(*rgb).move_to(0, y).text(s)
            ctx.restore()
            return
        if self.error is None and self.page is not None:
            if self.page[0] == "view" and self.inside:
                try:
                    self.badge_page.view(ctx, self.page, self.cockpit, self.config, self.real.game)
                except Exception as e:      # not worth the flight: the status page instead
                    sys.print_exception(e)
                    self.badge_view = False
            elif self.page[0] != "view":
                self.badge_page.draw(ctx, self.page)
            ctx.restore()
            return
        ctx.rgb(0, 0, 0).rectangle(-120, -120, 240, 240).fill()
        ctx.text_align = ctx.CENTER
        ctx.font_size = 22
        ctx.rgb(1, 0.85, 0.2).move_to(0, -50).text("ACE COMMANDER")
        ctx.font_size = 15
        if self.error is not None:
            ctx.rgb(1, 0.3, 0.2)
            words, line, y = self.error.split(" "), "", -10
            for w in words + [None]:
                if w is None or len(line) + len(w) > 24:
                    ctx.move_to(0, y).text(line)
                    line, y = "", y + 18
                if w is not None:
                    line = (line + " " + w).strip()
            ctx.rgb(0.6, 0.6, 0.6).move_to(0, 85).text("F: back")
        else:
            ctx.rgb(0.6, 0.6, 0.6).move_to(0, 0).text("HDMI enabled")
        ctx.restore()


__app_export__ = AceCockpit
