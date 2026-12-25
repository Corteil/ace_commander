"""The badge's own screen while the game is on the monitor. In flight: the view behind, or ahead
while the monitor looks another way, and ahead when paused (the pause menu's BADGE line changes
it to the status page, and paused to the gamepad's buttons).
Docked, and while the docking computer flies: the status page, what the cockpit has no room for.
Everywhere else, on the title say: what the gamepad's buttons do.

page(app) says what to show, as a tuple. A picture costs the game about 25 ms or more, so app.py
draws one only when that has changed."""
import math

GREEN, YELLOW, RED = (0.3, 1, 0.4), (1, 0.85, 0.2), (1, 0.25, 0.2)
CYAN, GREY, WHITE = (0.3, 0.9, 1), (0.6, 0.6, 0.65), (1, 1, 1)
RING = {"GREEN": GREEN, "YELLOW": YELLOW, "RED": RED, "DOCKED": CYAN}
# Game.condition() in words (Brian asked what GREEN meant). RED: a hostile ship or a missile near, or shields low
WORDS = {"GREEN": "ALL CLEAR", "YELLOW": "SHIPS NEAR", "RED": "DANGER"}

# pad_core.FLIGHT_MAP, in words
GUIDE = (("L STICK", "speed, yaw"), ("R STICK", "steer"), ("RT", "fire"), ("LT", "missile"),
         ("RB", "energy bomb"), ("A", "jump drive"), ("B", "dock computer"), ("X", "hyperspace"),
         ("Y", "screens"), ("D-PAD", "views"), ("START", "pause"))

LOST = "GAMEPAD LOST"
# the badge's own controls, without a pad
BADGE_GUIDE = (("JOYSTICK", "steer, choose"), ("C", "fire, select"), ("D", "missile"), ("B", "energy bomb"),
               ("F", "faster"), ("E", "slower"), ("A", "pause menu"))


def _ly(d):
    return "%d.%d LY" % (d // 10, d % 10)


def page(app, legal_name, hold_used):
    """app: the AceCockpit. What to show: ("load", done), ("guide", pad) or
    ("status", pad, title, condition, rows); in flight also ("view", pad, which view, condition,
    a line: the target and how far, or the fuel). pad: "pad", "" for none, or "lost" for one that has
    just gone."""
    if app.said is not None or app.real is None:
        return ("load", app.done)
    a = app.real
    pad = "" if app.pads is None else "pad" if app.pads.last else "lost" if app.pads.lost() else ""
    g, c = a.game, a.cmdr
    flying = a.mode == "flight" and not a.paused and g is not None and not g.over
    see = app.badge_view and (
        (flying and not getattr(g, "autodock", False))
        or (a.mode == "flight" and a.paused and g is not None and not g.over))
    which = 0 if a.paused or (g is not None and g.view) else 1      # paused: always ahead
    if see and (not a.career or c is None or a.galaxy is None or c.system is None):
        return ("view", pad, which, g.condition(), "KILLS %d" % g.kills)
    if flying and not a.career:
        return ("status", pad, "PRACTICE", g.condition(),
                (("KILLS", str(g.kills), YELLOW), ("SCORE", str(g.score), CYAN), ("WAVE", str(g.wave), CYAN)))
    if not (see or flying or a.mode == "docked") or c is None or a.galaxy is None or c.system is None:
        return ("guide", pad)
    gal = a.galaxy
    if see:
        words = "FUEL " + _ly(c.fuel) if a.target is None else "%s %s" % (
            gal.system(a.target).name, _ly(gal.distance(c.system, a.target)))
        return ("view", pad, which, g.condition(), words)
    here = "WITCHSPACE" if flying and a.witch is not None else gal.system(c.system).name.upper()
    cond = g.condition() if flying else "DOCKED"
    if a.target is None:
        to = (("TO", "no target", GREY),)
    else:
        dist = gal.distance(c.system, a.target)
        far = CYAN if 0 < dist <= c.fuel else RED
        to = (("TO", gal.system(a.target).name, far), ("AWAY", _ly(dist), far))
    legal = legal_name(g.legal if flying else c.legal)
    return ("status", pad, here, cond, to + (
        ("FUEL", _ly(c.fuel), RED if c.fuel < 10 else CYAN), ("CASH", c.cash_text(), CYAN),
        ("CARGO", "%d of %d t" % (hold_used(c.cargo), c.hold), CYAN),
        ("LEGAL", legal, GREEN if legal == "CLEAN" else RED), ("RATING", c.rank(), YELLOW)))


def _text(ctx, s, x, y, size, rgb, align):
    ctx.font_size = size
    ctx.text_align = align
    ctx.rgb(*rgb).move_to(x, y).text(s)


class _Round:
    """layout.py's interface: the whole of the badge's screen."""
    view_hw = view_hh = tunnel_hw = tunnel_hh = 120

    def __init__(self, dust_x):
        self.dust_x = dust_x    # (the monitor's: the game spreads its stardust by it)

    def view(self, ctx):
        pass


def _world(ctx, ck, config, g, which):
    """The game's own 3D view, on the badge. Everything is put back as it was: the game doesn't
    see that its pilot looked round."""
    lay = config.layout
    quick = ck._globe, ck.draw_ship, ck.number
    size = ck.VIEW_HW, ck.VIEW_HH
    view, beam, auto = g.view, g.beam, g.autodock
    try:
        config.layout = _Round(lay.dust_x)
        ck._globe, ck.draw_ship, ck.number = lay.own    # (the quick ones are for the monitor)
        g.view = which
        g.autodock = False      # from your ship, not from behind it
        g.beam = 0.0            # your laser is the monitor's view's
        ck.draw_world(ctx, g)
    finally:
        g.view, g.beam, g.autodock = view, beam, auto
        ck._globe, ck.draw_ship, ck.number = quick
        ck.VIEW_HW, ck.VIEW_HH = size
        config.layout = lay


def view(ctx, p, ck, config, g):
    ctx.text_baseline = ctx.MIDDLE
    _world(ctx, ck, config, g, p[2])
    ctx.rgb(*RING[p[3]])        # (the ring itself takes 9 ms, these next to nothing)
    ctx.rectangle(-118, -30, 7, 60).fill()
    ctx.rectangle(111, -30, 7, 60).fill()
    if p[2] == 0:               # (the game writes REAR VIEW itself)
        _text(ctx, "FRONT VIEW", 0, -84, 11, GREY, ctx.CENTER)
    if p[1] == "lost":
        _text(ctx, LOST, 0, 82, 14, RED, ctx.CENTER)
    else:
        _text(ctx, p[4], 0, 82, 14, CYAN, ctx.CENTER)


def draw(ctx, p):
    ctx.text_baseline = ctx.MIDDLE
    ctx.rgb(0, 0, 0).rectangle(-120, -120, 240, 240).fill()
    C, L, R = ctx.CENTER, ctx.LEFT, ctx.RIGHT
    kind = p[0]
    rgb = RING[p[3]] if kind == "status" else YELLOW
    ctx.line_width = 5
    ctx.begin_path()
    ctx.rgb(*rgb).arc(0, 0, 116, 0, 2 * math.pi, 0).stroke()
    if kind == "load":
        _text(ctx, "ACE", 0, -44, 40, YELLOW, C)
        _text(ctx, "COMMANDER", 0, -10, 24, YELLOW, C)
        ctx.rgb(0.15, 0.3, 0.18).rectangle(-70, 24, 140, 8).fill()
        ctx.rgb(*GREEN).rectangle(-70, 24, 140 * p[1], 8).fill()
        _text(ctx, "HDMI enabled", 0, 56, 15, GREY, C)
        return
    if kind == "guide":
        pad = p[1] == "pad"
        lost = p[1] == "lost"
        _text(ctx, "GAMEPAD" if pad else LOST if lost else "CONTROLS", 0, -88, 14, RED if lost else YELLOW, C)
        y = -67
        for name, does in GUIDE if pad else BADGE_GUIDE:
            _text(ctx, name, -14, y, 14, WHITE, R)
            _text(ctx, does, -4, y, 14, CYAN, L)
            y += 14.5
        if not pad:
            _text(ctx, "Title screen: F quits", 0, 66, 14, YELLOW, C)
        return
    _text(ctx, p[2], 0, -84, 20, WHITE, C)
    _text(ctx, WORDS.get(p[3], p[3]), 0, -59, 20, rgb, C)
    y = -34
    for name, value, colour in p[4]:
        _text(ctx, name, -32, y, 13, GREY, R)
        _text(ctx, value, -24, y, 16, colour, L)
        y += 18
    if p[1] == "lost":
        _text(ctx, LOST, 0, 92, 13, RED, C)
