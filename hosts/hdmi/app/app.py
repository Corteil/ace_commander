"""Ace Commander on a monitor: the badge's game, with the Pi's cockpit on the HDMI hexpansion.

It runs the game installed in /apps/ace_commander, with its save, on a different platform. The
game reads its settings (config.py) as it loads, so this gives it its own copy of the modules
and puts the badge game's back whenever it isn't in front: both can be started in one session.
"""
import asyncio
import gc
import sys
import time

import app

GAME = "apps.ace_commander"
STEPS = ("ship_data", "game_data", "config", "layout", "content", "commander", "galaxy", "market", "ships",
         "equipment", "rules", "game", "cockpit", "chart", "find", "screens", "title", "viewer", "describe",
         "missions", "briefing", "optmenu", "docked", "controls", "platform_tildagon", "ace")
OPTIONAL = ("ship_data", "game_data")
DATA_DIR = None         # another folder for the save, for tests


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
        self.ours = {}          # our copy of the game's modules, while it isn't in use
        self.theirs = {}        # the badge game's
        self.inside = False
        self.rate = None
        self.pads = None        # the gamepad (pad_usb.UsbPads)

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
        self.rate = platform_hdmi.Rate()
        pad_usb = __import__(here + ".pad_usb", None, None, ["x"])
        self.pads = pad_usb.UsbPads(lambda: self.real)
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
                m.title_quit = True         # as on the Pi: QUIT leaves, and a stray B or F doesn't
                m.title_cancel = False
                m.perf_log = 0              # its PERF lines: 28 ms each time (Rate has our own)
                if DATA_DIR:
                    m.data_dir = DATA_DIR
            elif name == "cockpit":
                self._import("config").layout = layout_hdmi.HdmiLayout(m, dash, globe, wire)
            elif name == "platform_tildagon":
                self._import("config").platform = platform_hdmi.make(m, self)
            gc.collect()
            await asyncio.sleep(0)
        self.said = None
        self.legal_name = self._import("game").legal_name
        self.hold_used = self._import("market").hold_used

    def _open(self):
        monitor = __import__(__name__.rsplit(".", 1)[0] + ".monitor", None, None, ["x"])
        layout = __import__(__name__.rsplit(".", 1)[0] + ".layout_hdmi", None, None, ["x"])
        self.monitor = monitor.Monitor()
        self.port = self.monitor.port
        self.monitor.split(layout.SPLIT)
        self._canvas()
        if self.pads is not None:       # (the first time: once the game has loaded)
            self.pads.start()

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
        await render_update()
        self._enter()
        try:
            if AceCockpit.room is None:
                AceCockpit.room = more_memory()
            self._open()
            await self._load(render_update)
            self.real = self._import("ace").AceCommander(self)
            self.pads.start()
            await self.real.run(render_update)
        except Exception as e:
            sys.print_exception(e)
            self.error = str(e) or type(e).__name__
        finally:
            self._close()
            self._leave()
        while True:             # the reason stays up until F
            await render_update()

    def frame(self, ms):
        """One frame: the game's update, its drawing, and the picture sent."""
        us = time.ticks_us
        a = us()
        self.pads.poll(ms)
        self.real.update(ms)
        b = us()
        c = self._canvas()
        self.real.draw(c)
        d = us()
        if self.monitor is not None:
            self.monitor.show()
        self.rate.add(a, b, d, us())

    async def frames(self, game, render_update):
        from system.scheduler import scheduler
        self.real = game
        last = lcd = drawn = time.ticks_ms()
        self.page = None
        await render_update()
        while True:
            if self.leaving or not scheduler.app_is_foregrounded(self):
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
                self._open()
                last = time.ticks_ms()
            now = time.ticks_ms()
            self.frame(min(250, time.ticks_diff(now, last)))
            last = now
            if time.ticks_diff(now, lcd) > 1000:    # the badge's own screen, if it has changed
                lcd = now
                page = self.badge_page.page(self, self.legal_name, self.hold_used)
                if page != self.page or time.ticks_diff(now, drawn) > 15000:   # (or something drew over it)
                    self.page = page
                    drawn = now
                    scheduler.render_needed.set()
            # no more pictures than the monitor shows; the badge's other tasks get the time
            await asyncio.sleep_ms(max(0, 17 - time.ticks_diff(time.ticks_ms(), now)))

    # ---- the badge's own screen ----------------------------------------------------
    def update(self, delta):
        if self.error is not None:
            from events.input import Buttons, BUTTON_TYPES
            if not hasattr(self, "buttons"):
                self.buttons = Buttons(self)
            if self.buttons.get(BUTTON_TYPES["CANCEL"]):
                self.buttons.clear()
                self.minimise()

    def draw(self, ctx):
        ctx.save()
        if self.error is None and self.page is not None:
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
            ctx.rgb(0.6, 0.6, 0.6).move_to(0, 0).text("on the monitor")
        ctx.restore()


__app_export__ = AceCockpit
