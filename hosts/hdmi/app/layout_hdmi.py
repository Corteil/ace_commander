"""Flight on the monitor (layout.py's interface): the Pi's cockpit, a 3D view 320 x 180 over
its dashboard, 320 x 60 (dash_pi.py), at two monitor pixels a unit. Everything else in the game
is drawn on its 240 x 240 canvas in the middle, at the same scale."""
K = 2                   # monitor pixels a canvas unit
SPLIT = 360             # the dashboard has its own 16 colours from this line down


class HdmiLayout:
    view_hw = tunnel_hw = 160
    view_hh = 90
    tunnel_hh = 120
    dust_x = 667
    leds = False        # being hit shows on the monitor too, as a red frame

    def __init__(self, ck, dash):
        self.ck = ck
        self.dash = dash
        self.places = dash.Layout(320)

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
        self.dash.draw_dashboard(ctx, self.ck, g, self.places, stick)
        self.at(ctx, 120, 0, 240)
        return True

    def done(self, ctx):
        self.at(ctx, 120, 0, 240)
