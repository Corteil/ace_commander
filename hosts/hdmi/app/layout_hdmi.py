"""Flight on the monitor (layout.py's interface): the Pi's cockpit, a 3D view 320 x 180 over
its dashboard, 320 x 60 (dash_pi.py), at two monitor pixels a unit. Everything else in the game
is drawn on its 240 x 240 canvas in the middle, at the same scale."""
K = 2                   # monitor pixels a canvas unit
SPLIT = 360             # the dashboard has its own 16 colours from this line down
PAGES = ("status", "inventory", "market", "chart", "data")      # ace.SCREENS: instead of the flight


def colours(monitor, real):
    """Before a picture is drawn: the dashboard's own 16 colours only while it is there. On any
    other page a line of text across SPLIT had its lower half in the wrong ones, or in black."""
    dash = real.mode == "flight" and not real.paused and real.fsub not in PAGES
    want = SPLIT if dash else 480
    if monitor.ctx.split_at != want:
        monitor.ctx._still.clear()      # (packed for the other)
        monitor.split(want)


class HdmiLayout:
    view_hw = tunnel_hw = 160
    view_hh = 90
    tunnel_hh = 120
    dust_x = 667
    leds = False        # being hit shows on the monitor too, as a red frame

    def __init__(self, ck, dash, globe, wire):
        self.ck = ck
        # the game's own drawing, done quicker for this screen
        old = ck.draw_ship
        self.own = (ck._globe, old, ck.number)      # for the badge's own screen (badge_page.view)
        ck._globe = lambda ctx, *a: globe.draw(ctx, ck, *a)

        def draw_ship(ctx, o, rgb=None, wire_min=ck.WIRE_MIN, solid=False):
            return wire.draw(ctx, ck, old, o, rgb, wire_min, solid)
        ck.draw_ship = draw_ship
        self._number = ck.number        # digits: up to 7 rectangles each
        ck.number = self.number
        self.dash = dash
        self.places = dash.Layout(320)
        self.blips = dash.Layout(320)   # for the scanner and compass: only what moves
        self.blips.ring_out = self.blips.ring_in = self.blips.compass_ring = ()

    def number(self, ctx, value, x, y, font=None, align=0):
        """cockpit.number, packed again only when it changes."""
        font = font or self.ck._BIG
        value = int(value)
        self._num = (ctx, value, x, y, font, align)
        ctx.still((x, y), self._digits, (value, ctx._rgb, align, ctx.ox, ctx.oy, ctx.scale))
        w, h, t, rects = font
        return len(str(value)) * (w + t + 1) - (t + 1)

    def _digits(self):
        self._number(*self._num)

    def at(self, ctx, y, top, h):
        ctx.ox = 320
        ctx.oy = y * K
        ctx.clip(0, top * K, 640, h * K)

    def view(self, ctx):
        self.at(ctx, 90, 0, 180)

    def tunnel(self, ctx):
        self.at(ctx, 120, 0, 240)

    def hud(self, ctx, g, ms, ring):
        self.at(ctx, 90, 0, 180)
        self.dash.draw_view_overlay(ctx, self.ck, g, self.places, ms)
        self.at(ctx, 210, 180, 60)
        stick = g.auto_stick if getattr(g, "autodock", False) else (g.stick_pitch, g.stick_roll)
        self.dashboard(ctx, g, stick)
        self.at(ctx, 120, 0, 240)
        return True

    # ---- the dashboard, dash_pi's, with what never changes drawn once (ctx.still) -------
    def _still(self):
        ctx, ck, d, L = self._ctx, self.ck, self.dash, self.places
        ctx.rgb(*d.PANEL).rectangle(-L.hw, -d.DASH_H / 2.0, L.w, d.DASH_H).fill()
        ctx.rgb(*d.RULE).rectangle(-L.hw, -d.DASH_H / 2.0, L.w, 0.8).fill()
        for col, names in ((L.left, ("SH", "FU", "CT", "LT", "AL")), (L.right, ("SP", "RL", "DC", "1", "2", "3", "4"))):
            for row, name in enumerate(names):
                if name in ("RL", "DC"):
                    y = d._row_y(row)
                    ck.text(ctx, name, col[0], y + d.BAR_H / 2.0, d.LABEL, ck.GREY, -1)
                    ctx.rgb(*ck.DIM).rectangle(col[1], y, d.BAR_W, d.BAR_H).fill()
                    ctx.rgb(*d.RULE).rectangle(col[1] + d.BAR_W / 2.0 - 0.5, y, 1, d.BAR_H).fill()
                else:
                    d._bar(ctx, ck, col, row, name, 0, ck.DIM)
        ctx.rgb(*d.SCAN_RGB)
        for px, py in L.ring_out:
            ctx.rectangle(px - 0.6, py - 0.6, 1.2, 1.2).fill()
        for px, py in L.ring_in:
            ctx.rectangle(px - 0.4, py - 0.4, 0.8, 0.8).fill()
        ctx.rectangle(-L.sc_rx, d.SC_Y - 0.3, 2 * L.sc_rx, 0.6).fill()
        ctx.rectangle(-0.3, d.SC_Y - d.SC_RY, 0.6, 2 * d.SC_RY).fill()
        for x, y in L.lamps:
            d._lamp(ctx, ck, x, y, "S" if x == L.lamps[0][0] else "E", False, ck.GREEN)

    def _ring(self):
        ctx, d = self._ctx, self.dash
        ctx.rgb(*d.SCAN_RGB)
        for px, py in self.places.compass_ring:
            ctx.rectangle(px - 0.6, py - 0.6, 1.2, 1.2).fill()

    def _level(self, ctx, col, row, frac, rgb):
        if frac > 0:
            d = self.dash
            ctx.rgb(*rgb).rectangle(col[1], d._row_y(row), d.BAR_W * min(1.0, frac), d.BAR_H).fill()

    def dashboard(self, ctx, g, stick):
        ck, d, L = self.ck, self.dash, self.places
        self._ctx, self._g = ctx, g
        ctx.still("dash", self._still)
        # what seldom changes, to a pixel of its bar: packed again when it does
        sp = g.space
        fmax = getattr(g, "fuel_max", 70) or 0
        self._fuel = (g.fuel / float(fmax)) if (fmax and g.fuel is not None) else 0.0
        self._alt = d.altitude(ck, g)
        self._team = ck.team_mark(g)
        self._flag = ck.flag_lamp(g)
        px = 2 * d.BAR_W
        ctx.still("gauges", self._gauges, (
            int(g.shield * px) // 100, int(self._fuel * px), int(g.cabin), int(self._alt[0] * px),
            self._alt[1], int(g.hull * 5), g.missiles, getattr(g, "max_missiles", 4),
            getattr(g, "locked", False), getattr(g, "armed", False) or getattr(g, "lock", None) is not None,
            sp is not None and sp.safe, g.ecm_t > 0, self._team, self._flag, g.hull <= 30, self._fuel < 0.25))
        level = self._level
        level(ctx, L.left, 3, g.heat, ck.RED if g.hot else ck.YELLOW)
        right = L.right
        level(ctx, right, 0, g.speed / float(getattr(g, "max_speed", 40.0) or 40.0),
              ck.CYAN if g.jumping else ck.GREEN)
        ctx.rgb(*ck.YELLOW)
        for row, v in ((1, stick[1]), (2, stick[0])):
            v = max(-1.0, min(1.0, v))
            ctx.rectangle(right[1] + d.BAR_W / 2.0 + v * (d.BAR_W / 2.0 - 2) - 1.5, d._row_y(row) - 1, 3, d.BAR_H + 2).fill()
        d._scanner(ctx, ck, g, self.blips)
        t = ck.compass_target(g)
        if t is not None:
            ctx.still("compass", self._ring)
            d._compass(ctx, ck, t, self.blips)

    def _gauges(self):
        ctx, g, ck, d, L = self._ctx, self._g, self.ck, self.dash, self.places
        left, right, level = L.left, L.right, self._level
        level(ctx, left, 0, g.shield / 100.0, ck.CYAN)
        fuel = self._fuel
        level(ctx, left, 1, fuel, ck.RED if fuel < 0.25 else ck.GREEN)
        level(ctx, left, 2, (g.cabin - ck.COOL_CABIN) / (255.0 - ck.COOL_CABIN), ck.ct_colour(g.cabin))
        frac, rgb = self._alt
        level(ctx, left, 4, frac, rgb)
        team = self._team
        if team is not None:
            d._team(ctx, ck, left, team)
        rgb = ck.RED if g.hull <= 30 else ck.GREEN
        for i in range(4):
            level(ctx, right, 3 + i, (g.hull - (3 - i) * 25.0) / 25.0, rgb)
        d._missiles(ctx, ck, g, L)
        sp = g.space
        (sx, sy), (ex, ey) = L.lamps
        if sp is not None and sp.safe:
            d._lamp(ctx, ck, sx, sy, "S", True, ck.GREEN)
        if g.ecm_t > 0:
            d._lamp(ctx, ck, ex, ey, "E", True, d.ECM_RGB)
        lamp = self._flag
        if lamp is not None:
            d._lamp(ctx, ck, sx - 14, sy, "F", bool(lamp), lamp or ck.DIM)

    def done(self, ctx):
        self.at(ctx, 120, 0, 240)
