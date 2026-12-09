"""Two screens (hosts/pi/desk.py, build 246), headless: the director's desk and the output.
Shots and layouts, keys into PREVIEW and straight onto the output, SWAP, the mouse (drag a
source onto PREVIEW and onto PROGRAM, swap panes, click, right click, buttons, the wheel),
the keys guide, the output drawn, the server on two screens (the lobby and the countdown on
the output, E twice), the frame time, and the real second window when SDL can make one.

    python3 hosts/pi/tests/test_pi_desk.py [SHOTS_DIR]
"""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spectate_rig import Air, Link, Match, DT, NAMES, SHIPS, duel, game, rules   # noqa: E402

import types
import pygame               # noqa: E402

import desk                 # noqa: E402
import spectate_view as sv  # noqa: E402
import server_view          # noqa: E402

sv.HD = True
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


pygame.init()
W, H = 1280, 720
surf = pygame.Surface((W, H))


def lit(s, rect):
    n = 0
    for x in range(rect.left, rect.right, 3):
        for y in range(rect.top, rect.bottom, 3):
            c = s.get_at((x, y))
            if c.r or c.g or c.b:
                n += 1
    return n


def shot(s, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        pygame.image.save(s, os.path.join(SHOTS, name + ".png"))


class Ev:
    """A pretend mouse event."""

    def __init__(self, type, pos=None, button=1, y=0):
        self.type, self.pos, self.button, self.y = type, pos, button, y


def press(d, pos, button=1):
    d.mouse(Ev(pygame.MOUSEBUTTONDOWN, pos, button))


def drag(d, a, b):
    d.mouse(Ev(pygame.MOUSEBUTTONDOWN, a))
    mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
    d.mouse(Ev(pygame.MOUSEMOTION, mid))
    d.mouse(Ev(pygame.MOUSEMOTION, b))
    d.mouse(Ev(pygame.MOUSEBUTTONUP, b))


def frame(d, M, n=1):
    for _ in range(n):
        for d_, g_ in zip(M.d, M.g):
            if d_.flying:
                g_.step(DT, 0.0, 0.0, -1.0, False, False)
                d_.flight_step(g_, DT)
        d.step(DT)
    d.draw()


# ---- the parts ------------------------------------------------------------------------
R = pygame.Rect(0, 0, 1600, 900)
for lay in [l for l in desk.PANES if l != "PIP"]:     # (PIP's inset floats over the shot)
    rs = desk.layout_rects(lay, R)
    area = sum(r.w * r.h for r in rs)
    check("layout %s: %d panes covering the screen" % (lay, desk.PANES[lay]),
          len(rs) == desk.PANES[lay] and area == R.w * R.h and all(R.contains(r) for r in rs),
          (len(rs), area))
r = desk.desk_rects(W, H, 16 / 9.0)
check("desk: the monitors side by side, buttons and sources under them, all on the desk",
      r["pv"].right < r["pg"].left and r["buttons"][0][1].top > r["pv"].bottom
      and r["thumbs"][0].top > r["buttons"][0][1].bottom
      and all(pygame.Rect(0, 0, W, H).contains(t) for t in r["thumbs"])
      and len(r["thumbs"]) == desk.THUMB_COLS * desk.THUMB_ROWS)

# ---- a game, on the desk ----------------------------------------------------------------
M = Match(duel.FFA, 4)
out = desk.Output(window=False, size=(960, 540))
d = desk.Desk(M.s, SHIPS, surf, out=out, record=False)
frame(d, M, 6)
s = M.s
check("start: PROGRAM is FULL on AUTO, PREVIEW a QUAD of the players",
      d.program.layout == "FULL" and d.program.sources(s) == [("auto", None)]
      and d.preview.layout == "QUAD"
      and d.preview.sources(s) == [("follow", k) for k in sorted(s.roster)][:4])
check("sources: AUTO, OVERALL, MAP, SCORES and each player (no CONTROLS: Brian, 2026-12-09)",
      d.sources()[:4] == [("auto", None), ("overall", None), ("map", None), ("score", None)]
      and len(d.sources()) == 4 + len(s.roster))
check("output: drawn (the game on it)", lit(out.surf, out.surf.get_rect()) > 300)
check("desk: drawn: both monitors and the sources",
      lit(surf, d.rects["pv"]) > 100 and lit(surf, d.rects["pg"]) > 100
      and lit(surf, d.rects["thumbs"][4]) > 20)
shot(surf, "desk_start")
shot(out.surf, "desk_output_start")

# keys: into PREVIEW, SWAP
d.key(pygame.K_TAB)
d.key(pygame.K_3)
check("keys: Tab selects pane 2, 3 puts CAT in it", d.sel == 1
      and d.preview.source(1, s) == ("follow", 2))
d.key(pygame.K_m)
check("keys: M puts the map there", d.preview.source(1, s) == ("map", None))
d.key(pygame.K_l)
check("keys: L: PREVIEW's next layout (STRIP), the map kept", d.preview.layout == "STRIP"
      and d.preview.srcs[1] == ("map", None))
d.key(pygame.K_UP)
d.key(pygame.K_SPACE)
check("keys: Space swaps: the QUAD on air, FULL AUTO back in PREVIEW",
      d.program.layout == "QUAD" and d.preview.layout == "FULL"
      and d.program.source(1, s) == ("map", None))
frame(d, M)
shot(out.surf, "desk_output_quad")
d.key(pygame.K_c)
check("keys: C copies the output's shot to PREVIEW", d.preview.layout == "QUAD"
      and d.preview.srcs == d.program.srcs and d.preview is not d.program)
d.key(pygame.K_BACKSPACE)
check("keys: Backspace empties the selected pane", d.preview.srcs[d.sel] is None)
d.key(pygame.K_d)
check("keys: D turns the director off", not d.director.on)
d.key(pygame.K_d)

# the mouse
frame(d, M)
r = d.rects
pv_panes = dict(d._panes("pv"))
src_ann = r["thumbs"][4].center                 # (the first player: ANN)
src_map = r["thumbs"][2].center
drag(d, src_map, pv_panes[3].center)
check("mouse: drag MAP onto PREVIEW's pane 4", d.preview.source(3, s) == ("map", None)
      and d.sel == 3)
before = list(d.program.srcs)
drag(d, src_ann, dict(d._panes("pg"))[2].center)
check("mouse: drag ANN onto PROGRAM's pane 3: straight on air",
      d.program.source(2, s) == ("follow", sorted(s.roster)[0]) and d.program.srcs != before)
a, b = d.preview.source(0, s), d.preview.source(3, s)
drag(d, pv_panes[0].center, pv_panes[3].center)
check("mouse: drag a PREVIEW pane onto another: they swap",
      d.preview.source(0, s) == b and d.preview.source(3, s) == a)
press(d, pv_panes[2].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, pv_panes[2].center))
check("mouse: a click selects a pane", d.sel == 2)
press(d, r["thumbs"][1].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, r["thumbs"][1].center))
check("mouse: a click on a source puts it in the selected pane",
      d.preview.source(2, s) == ("overall", None))
press(d, pv_panes[2].center, 3)
check("mouse: a right click empties it", d.preview.srcs[2] is None)
d.mouse(Ev(pygame.MOUSEBUTTONDOWN, (5, H - 3)))
d.mouse(Ev(pygame.MOUSEBUTTONUP, (5, H - 3)))
check("mouse: a click on nothing changes nothing", d.drag is None)
buttons = dict(r["buttons"])
press(d, buttons["GRID"].center)
check("mouse: the GRID button: PREVIEW's layout", d.preview.layout == "GRID")
prog = d.program
press(d, buttons["SWAP"].center)
check("mouse: SWAP", d.preview is prog)
press(d, buttons["KEYS"].center)
check("mouse: KEYS opens the guide", d.guide)
frame(d, M)
shot(surf, "desk_guide")
press(d, (W // 2, H // 2))
check("mouse: a click closes it", not d.guide)
pygame.mouse.get_pos = lambda: r["pv"].center    # (the dummy driver has no pointer)
lay = d.preview.layout
d.mouse(Ev(pygame.MOUSEWHEEL, y=-1))
check("mouse: the wheel over PREVIEW: its layout", d.preview.layout != lay)
# a drag shows where it goes
d.mouse(Ev(pygame.MOUSEBUTTONDOWN, src_ann))
d.mouse(Ev(pygame.MOUSEMOTION, dict(d._panes("pv"))[0].center))
frame(d, M)
check("mouse: while dragging, the drag is drawn", d.drag is not None and d.drag["moved"])
shot(surf, "desk_drag")
d.mouse(Ev(pygame.MOUSEBUTTONUP, dict(d._panes("pv"))[0].center))

# keys: the guide; Shift straight on air; Esc
d.key(pygame.K_h)
check("keys: H opens the guide", d.guide)
d.key(pygame.K_ESCAPE)
check("keys: Esc closes the guide (and doesn't leave)", not d.guide and not d.esc_waiting())
real_mods = pygame.key.get_mods
pygame.key.get_mods = lambda: pygame.KMOD_LSHIFT
d.program = desk.Shot("FULL")
d.key(pygame.K_2)
pygame.key.get_mods = real_mods
check("keys: Shift + 2: BEN straight onto the output",
      d.program.source(0, s) == ("follow", sorted(s.roster)[1]))
d.key(pygame.K_v)
check("keys: V: first person (the View's)", d.first)
d.key(pygame.K_v)

# picking an output pane: on the desk's PROGRAM, not on the output window (Brian, 2026-12-08)
real_mine = d.out.mine
d.out.mine = lambda e: getattr(e, "out", False)
d.program = desk.Shot("QUAD", [("auto", None), ("map", None), None, None])
frame(d, M)
o_panes = desk.layout_rects("QUAD", out.surf.get_rect())
e = Ev(pygame.MOUSEBUTTONDOWN, o_panes[3].center)
e.out = True
d.mouse(e)
e = Ev(pygame.MOUSEBUTTONUP, o_panes[3].center)
e.out = True
d.mouse(e)
check("output window: takes no mouse", d.live_sel is None)
d.out.mine = real_mine
pg = dict(d._panes("pg"))
press(d, pg[3].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, pg[3].center))
check("desk: a click on a PROGRAM pane picks it", d.live_sel == 3)
check("focus: PROGRAM, its frame thick, the layout buttons work on it", d.focus() == "pg")
press(d, dict(d.rects["buttons"])["2-UP"].center)
check("focus: the 2-UP button changes PROGRAM's layout, not PREVIEW's",
      d.program.layout == "2-UP" and d.preview.layout != "2-UP" and d.live_sel < 2)
d.program = desk.Shot("QUAD", [("auto", None), ("map", None), None, None])
d.live_sel = 3
d.key(pygame.K_s)
check("desk: then S puts SCORES straight onto that output pane, PREVIEW untouched",
      d.program.srcs[3] == ("score", None) and d.preview.srcs[0] != ("score", None))
press(d, d.rects["thumbs"][2].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, d.rects["thumbs"][2].center))
check("desk: a click on a source goes there too", d.program.srcs[3] == ("map", None))
d.key(pygame.K_TAB)
check("desk: Tab goes back to PREVIEW", d.live_sel is None)
check("focus: back on PREVIEW", d.focus() == "pv")
for name, rc in d.rects["buttons"]:
    for label in (name, "DIRECTOR OFF", "3RD PERSON", "NAMES OFF", "REC 10:00"):
        if name in label.split()[0] or name == label:
            size = desk.fit_size(label, rc.w - 8, 99)
            if size * len(label) * desk.BUTTON_CHAR_W > rc.w:
                check("buttons: %s fits" % label, False, (size, rc.w))
check("buttons: every name fits its button (sized down if need be)", True)
small = pygame.Surface((320, 90))
sub = sv.fit43(small)
check("player views: a pane wider than 4:3 is filled", sub.get_size() == (320, 90))
sub = sv.fit43(pygame.Surface((300, 400)))
check("player views: 4:3 in a tall pane", abs(sub.get_width() / sub.get_height() - 4 / 3) < 0.02
      and sub.get_width() == 300)
d.program = desk.Shot("FULL", [("follow", sorted(s.roster)[0])])
frame(d, M)
W_o, H_o3 = out.surf.get_size()
bar = (W_o - int(H_o3 * 4 / 3)) // 2
check("player views: FULL on the (wider) output fills it",
      lit(out.surf, pygame.Rect(0, 0, bar - 2, H_o3)) > 5)
shot(out.surf, "desk_output_player_43")
# small panes: fewer stars, not a box full of them (Brian, 2026-12-09)
def stars_in(w, h):
    t = pygame.Surface((w, h))
    t.fill((0, 0, 0))
    d.draw_source(t, ("follow", sorted(s.roster)[0]), False)
    return len(d.scene.g.dust)


dense_small, dense_big = stars_in(160, 120), stars_in(640, 480)
check("stars: a small box draws far fewer stars than a big one", dense_small * 2.5 <= dense_big,
      (dense_small, dense_big))
d.program = desk.Shot("QUAD", [("auto", None), ("map", None), None, None])
press(d, pg[1].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, pg[1].center))
d.key(pygame.K_SPACE)
check("SWAP: back to PREVIEW's pane", d.live_sel is None)

# a double click on a pane: full screen; again: back (Brian, 2026-12-08)
tnow = [100.0]
real_clock = d.clock
d.clock = lambda: tnow[0]
d.preview = desk.Shot("QUAD", [None, ("map", None), None, None])
frame(d, M)
pv = dict(d._panes("pv"))
for _ in range(2):
    press(d, pv[1].center)
    d.mouse(Ev(pygame.MOUSEBUTTONUP, pv[1].center))
    tnow[0] += 0.2
check("double click: a PREVIEW pane goes FULL on its source", d.preview.layout == "FULL"
      and d.preview.source(0, s) == ("map", None))
frame(d, M)
pv0 = dict(d._panes("pv"))[0]
for _ in range(2):
    press(d, pv0.center)
    d.mouse(Ev(pygame.MOUSEBUTTONUP, pv0.center))
    tnow[0] += 0.2
check("double click again: back to the QUAD as it was", d.preview.layout == "QUAD"
      and d.preview.srcs[1] == ("map", None))
tnow[0] += 5
d.program = desk.Shot("2-UP", [("auto", None), ("score", None)])
frame(d, M)
pg = dict(d._panes("pg"))
press(d, pg[1].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, pg[1].center))
tnow[0] += 1.0
press(d, pg[1].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, pg[1].center))
check("two slow clicks: not a double click", d.program.layout == "2-UP")
tnow[0] += 0.1
press(d, pg[1].center)
d.mouse(Ev(pygame.MOUSEBUTTONUP, pg[1].center))
check("double click on PROGRAM: SCORES full screen on air", d.program.layout == "FULL"
      and d.program.source(0, s) == ("score", None))
frame(d, M)
shot(out.surf, "desk_output_scores_full")
H_o = out.surf.get_height()
check("SCORES full screen: no players listed along the bottom",
      lit(out.surf, pygame.Rect(0, H_o - 30, out.surf.get_width(), 26)) == 0)
d.clock = real_clock

check("no DIR layouts (Brian, 2026-12-09)", not any(l.startswith("DIR") for l in desk.LAYOUTS))
# every cell takes drops (Brian, 2026-12-09)
d.preview = desk.Shot("STRIP")
d.live_sel = None
frame(d, M)
pvp = dict(d._panes("pv"))
check("STRIP on the desk: a pane per cell (main and 4 players)", len(pvp) == 5)
drag(d, d.rects["thumbs"][2].center, pvp[3].center)
check("STRIP: MAP dropped onto a player's cell", d.preview.source(3, s) == ("map", None))
a_, b_ = d.preview.source(1, s), d.preview.source(0, s)
drag(d, pvp[1].center, pvp[0].center)
check("STRIP: cells swap by drag", d.preview.source(0, s) == a_ and d.preview.source(1, s) == b_)
d.program = desk.Shot("2 + CELLS")
frame(d, M)
pgp = dict(d._panes("pg"))
drag(d, d.rects["thumbs"][3].center, pgp[5].center)
check("2 + CELLS on PROGRAM: SCORES dropped onto a small cell, on air",
      d.program.source(5, s) == ("score", None))
drag(d, pvp[3].center, pgp[0].center)
check("across monitors: a PREVIEW cell dragged onto a PROGRAM cell", d.program.source(0, s) == ("map", None))
frame(d, M)
shot(out.surf, "desk_output_2_cells_edited")
# where STRIP's small cells go, a cell per player; 2 + CELLS; 4:3 + SCORES (Brian, 2026-12-09)
R9 = pygame.Rect(0, 0, 960, 540)
keep_n = desk.players_n
desk.players_n = 8
st = desk.Shot("STRIP")
check("STRIP: a small cell per player (8)", st.n() == 9)
rs = st.rects(R9)
check("STRIP RIGHT: the eight down the right", all(r.right == 960 for r in rs[1:]) and rs[0].x == 0)
st.side = "LEFT"
rs = st.rects(R9)
check("STRIP LEFT: down the left", all(r.x == 0 for r in rs[1:]) and rs[0].right == 960)
st.side = "BOTH SIDES"
rs = st.rects(R9)
check("STRIP BOTH SIDES: four left, the main in the middle, four right",
      sum(r.x == 0 for r in rs[1:]) == 4 and sum(r.right == 960 for r in rs[1:]) == 4
      and rs[0].x > 0 and rs[0].right < 960)
two = desk.Shot("2 + CELLS")
rs = two.rects(R9)
check("2 + CELLS, 8 players: two big cells over two rows of four", two.n() == 10
      and rs[0].w == 480 and rs[0].y == 0 and len({r.y for r in rs[2:]}) == 2
      and len([r for r in rs[2:] if r.y == rs[2].y]) == 4 and rs[-1].bottomright == (960, 540))
desk.players_n = 3
s3 = types.SimpleNamespace(roster={k: s.roster[k] for k in sorted(s.roster)[:3]})
rs = desk.Shot("2 + CELLS").rects(R9)
check("2 + CELLS, 3 players: one row of four (a blank), the big cells taller",
      len(rs) == 6 and len({r.y for r in rs[2:]}) == 1 and rs[0].h > 540 * 0.7
      and len({r.w for r in rs[2:]}) <= 2)
check("2 + CELLS, 3 players: the fourth small cell blank",
      desk.Shot("2 + CELLS").source(5, s3) == desk.BLANK)
st3 = desk.Shot("STRIP")
st3.side = "BOTH SIDES"
rs = st3.rects(R9)
check("STRIP, 3 players: four small cells (one blank), two each side",
      st3.n() == 5 and sum(r.x == 0 for r in rs[1:]) == 2 and st3.source(4, s3) == desk.BLANK)
desk.players_n = keep_n
rs = desk.Shot("4:3 + SCORES").rects(R9)
check("4:3 + SCORES: a full-height 4:3 on the left, the rest the scores",
      rs[0].size == (720, 540) and rs[1].x == 720 and rs[1].right == 960
      and desk.Shot("4:3 + SCORES").sources(s) == [("auto", None), ("score", None)])
d.program = desk.Shot("4:3 + SCORES")
frame(d, M)
shot(out.surf, "desk_output_43_scores")
d.program = desk.Shot("2 + CELLS")
frame(d, M)
shot(out.surf, "desk_output_2_cells")
d.program = desk.Shot("STRIP")
d.program.side = "BOTH SIDES"
frame(d, M)
shot(out.surf, "desk_output_strip_both")
d.live_sel = 0
d.key(pygame.K_b)
check("B: the focused shot's cells move on (PROGRAM: BOTH SIDES -> RIGHT)", d.program.side == "RIGHT")
frame(d, M)
press(d, dict(d.rects["buttons"])["CELLS"].center)
check("the CELLS button: LEFT", d.program.side == "LEFT")
bt = dict(d.rects["buttons"])
check("SWAP in the middle of its row", abs(bt["SWAP"].centerx - surf.get_width() // 2) <= 2)
d.preview = desk.Shot("QUAD")
d.program = desk.Shot("FULL", [("auto", None)])
d.live_sel = None
d.key(pygame.K_k)
check("keys: K does nothing now (CONTROLS left the desk)",
      all(x is None or x[0] != "controls" for x in d.preview.srcs + d.program.srcs))
d.key(pygame.K_n)
check("keys: N turns the names off", not sv.cockpit.SHOW_NAMES)
frame(d, M)
press(d, dict(d.rects["buttons"])["NAMES"].center)
check("mouse: the NAMES button turns them on again", sv.cockpit.SHOW_NAMES)
check("names: never hidden by rocks on the spectator", sv.cockpit.NAMES_THROUGH_ROCKS)

# Capture the Flag: the scoreboard gives each player's flags captured this round (2026-12-09)
keep_mode = s.mode
s.mode = duel.CTF
slot0 = sorted(s.roster)[0]
st0 = s.tally.stats.get(slot0) if s.tally is not None else None
if st0 is not None:
    st0.captures = 2
lines = [t for t, _, _ in sv.spectate_panes.score_lines(s)]
s.mode = keep_mode
check("scores: CTF: FLAGS on each player's line (2 for the first)",
      st0 is not None and any("FLAGS 2" in t for t in lines)
      and sum("FLAGS" in t for t in lines) == len(s.players_in()), lines)
if st0 is not None:
    st0.captures = 0

# the output (Brian, 2026-12-09): no game type, the clock top right (held at the round's
# end), the follow text in the middle at the top
said = []
real_t2 = sv.cockpit.text
sv.cockpit.text = lambda ctx, t, x, y, size, rgb, align=0: (said.append((t, x, align)),
                                                           real_t2(ctx, t, x, y, size, rgb, align))
d.program = desk.Shot("FULL", [("follow", sorted(s.roster)[0])])
frame(d, M)
sv.cockpit.text = real_t2
mode_name = duel.MODE_NAMES[s.mode]
check("output: no game type in its captions", not any(mode_name in t for t, x, a_ in said), said[:8])
heads = [(t, x, a_) for t, x, a_ in said if t.startswith("FOLLOWING ")]
check("output: FOLLOWING in the middle", heads and heads[0][1] == 0 and heads[0][2] == 0, heads)
clocks = [(t, a_) for t, x, a_ in said if t == d.clock_text()]
check("output: the clock, right-aligned", clocks and clocks[0][1] == 1, clocks)
keep_r, keep_mt = s.result, s.mtime
s.result = 1
held = d.clock_text()
s.mtime += 30
check("clock: held once the round is over", d.clock_text() == held, (held, d.clock_text()))
s.result, s.mtime = keep_r, keep_mt
d.clock_text()

# picture in picture, floating (Brian, 2026-12-09)
d.preview = desk.Shot("PIP")
d.live_sel = None
frame(d, M)
pvp = dict(d._panes("pv"))
check("PIP: the whole shot and an inset inside it",
      len(pvp) == 2 and pvp[0] == d.rects["pv"] and d.rects["pv"].contains(pvp[1])
      and pvp[1].w < pvp[0].w // 2)
check("PIP: AUTO underneath, the first player in the inset",
      d.preview.sources(s) == [("auto", None), ("follow", sorted(s.roster)[0])])
check("PIP: a click on the inset picks the inset (it is on top)", d.hit(pvp[1].center) == ("pv", 1))
was = pvp[1].copy()
drag(d, pvp[1].center, (pvp[1].centerx - 150, pvp[1].centery - 80))
frame(d, M)
now = dict(d._panes("pv"))[1]
check("PIP: dragging the inset moves it (it floats)",
      abs(now.x - (was.x - 150)) <= 2 and abs(now.y - (was.y - 80)) <= 2 and now.size == was.size,
      (was, now))
check("PIP: ... its source unchanged", d.preview.source(1, s) == ("follow", sorted(s.roster)[0]))
drag(d, now.center, (d.rects["pv"].x - 500, d.rects["pv"].y - 500))
frame(d, M)
inner = dict(d._panes("pv"))[1]
check("PIP: dragged off the monitor: back where it was", inner == now, (now, inner))
drag(d, d.rects["thumbs"][2].center, inner.center)
check("PIP: a source dropped onto the inset", d.preview.source(1, s) == ("map", None))
d.program = desk.Shot("FULL", [("auto", None)])
drag(d, inner.center, d.rects["pg"].center)
check("PIP: the inset dragged onto PROGRAM: its source goes on air", d.program.source(0, s) == ("map", None))
c = d.preview.copy()
check("PIP: a copy keeps where the inset is", c.pip == d.preview.pip)
frame(d, M)
d.program = d.preview.copy()
frame(d, M)
shot(out.surf, "desk_output_pip")

# DESTROYED shows for a second only (Brian, 2026-12-09)
p0 = s.roster[sorted(s.roster)[0]]
keep_f = p0.flags
p0.flags |= sv.spectate.netplay.DEAD
p0.dead_t = 0.0
check("destroyed: DESTROYED at first", sv.destroyed(p0))
s.step(0.6)
s.step(0.6)
check("destroyed: gone after a second (the spectator counts dead_t)", not sv.destroyed(p0), p0.dead_t)
p0.flags = keep_f
s.step(0.01)
check("destroyed: dead_t back to 0 when flying again", p0.dead_t == 0.0)

# the scoreboard: two columns over four players; its text fills the cell (Brian, 2026-12-09)
spots = []
real_t = sv.cockpit.text
sv.cockpit.text = lambda ctx, t, x, y, size, rgb, align=0: (spots.append((t, x, y, size * ctx.text_k)),
                                                          real_t(ctx, t, x, y, size, rgb, align))
fake = []
for k_ in range(6):
    fake.append(("PLAYER%d  0" % k_, (1, 1, 1), 11))
keep_sl = sv.spectate_panes.score_lines
sv.spectate_panes.score_lines = lambda spec, parts=False: ([("FREE FOR ALL", (1, 1, 1), 13)], fake, [])
big = pygame.Surface((960, 540))
bctx, bhw, bhh = d._ctx(big)
sv.spectate_panes.draw_score(bctx, s, bhw, bhh, feed=False)
xs = {x for t, x, y, z in spots if t.startswith("PLAYER")}
check("scores: six players in two columns", len(xs) == 2)
title = [z for t, x, y, z in spots if t == "FREE FOR ALL"][0]
check("scores: the text fills a big cell (bigger than its usual size)", title > 13 * 1.5, title)
fake[:] = fake[:3]
spots[:] = []
sv.spectate_panes.draw_score(bctx, s, bhw, bhh, feed=False)
check("scores: three players in one column",
      len({x for t, x, y, z in spots if t.startswith("PLAYER")}) == 1)
fake[:] = [("PLAYER%d  0" % k_, (1, 1, 1), 11) for k_ in range(8)]
spots[:] = []
d.draw_shot(pygame.Surface((960, 540)), desk.Shot("4:3 + SCORES"))
check("4:3 + SCORES: eight players in one column",
      len({x for t, x, y, z in spots if t.startswith("PLAYER")}) == 1)
qs = pygame.Surface((480, 270))
qctx, qhw, qhh = d._ctx(qs)
spots[:] = []
sv.spectate_panes.draw_score(qctx, s, qhw, qhh)
check("a QUAD cell: eight players' scores in two columns",
      len({x for t, x, y, z in spots if t.startswith("PLAYER")}) == 2)
sv.spectate_panes.score_lines = keep_sl
sv.cockpit.text = real_t

# SCORES in a small tile: the board shrinks to fit, not spilling (Brian, 2026-12-08)
calls = []
real_text = sv.cockpit.text


def spy(ctx, s_, x, y, size, rgb, align=1):
    calls.append((y, size * getattr(ctx, "text_k", 1.0)))
    return real_text(ctx, s_, x, y, size, rgb, align)


sv.cockpit.text = spy
small = pygame.Surface((160, 90))
try:
    d.draw_source(small, ("score", None), False)
finally:
    sv.cockpit.text = real_text
ctx, hw, hh = d._ctx(small)
lines = sv.spectate_panes.score_lines(s)
board = [c for c in calls[:len(lines)]]
gaps = [b[0] - a[0] for a, b in zip(board, board[1:])]
check("scores tile: every line inside the tile", all(-hh <= y <= hh for y, _ in board), board)
check("scores tile: lines don't overlap (spacing follows the text size)",
      all(g >= sz * 0.9 for g, (_, sz) in zip(gaps, board)), (gaps, board))

# speed: a desk frame with a GRID on air (worst case)
d.program = desk.Shot("GRID")
d.preview = desk.Shot("GRID")
frame(d, M, 3)
t0 = time.perf_counter()
N = 12
frame(d, M, 1)
for _ in range(N - 1):
    frame(d, M, 1)
ms = (time.perf_counter() - t0) * 1000.0 / N
print("info: a desk frame, GRID on air and in PREVIEW, output 960 x 540: %.1f ms" % ms)
check("speed: under 150 ms a frame even so (headless)", ms < 150, ms)

# ---- the server on two screens ------------------------------------------------------------
duel.COUNTDOWN = 3.0
t = [0.0]
air = Air()
slink = Link(air, b"\x07" * 6)
out = desk.Output(window=False, size=(960, 540))
app = server_view.ServerApp(slink, SHIPS, surf, clock=lambda: t[0], out=out)
badges = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, i + 1])), NAMES[i], i + 1) for i in range(2)]
bg = [None, None]


def tick(n=1):
    for _ in range(n):
        t[0] += DT
        app.step(DT)
        for i, d_ in enumerate(badges):
            if d_.flying:
                bg[i].step(DT, 0.0, 0.0, -1.0, False, False)
                d_.flight_step(bg[i], DT)
            else:
                d_.lobby_step(DT)
                if d_.go:
                    bg[i] = game.Game(SHIPS)
                    bg[i].rules = rules.GameRules(False)
                    d_.start(bg[i])
    app.draw()
    app.present()


check("server: the desk is the view", isinstance(app.view, desk.Desk) and app.two)
app.srv.duel.set_mode(duel.FFA)
for d_ in badges:
    tick(4)
    d_.join(d_.hosts()[0])
    tick(8)
check("server: two joined; the output shows the lobby", len(app.srv.duel.guests) == 2
      and lit(out.surf, out.surf.get_rect()) > 60)
shot(out.surf, "desk_output_lobby")
# the menu with the mouse (Brian, 2026-12-08)
app.draw()
rows = app.rows()[0]
check("menu: LOBBY PAGES is the last line on two screens", rows[-1] == "lobby")
i_mode = rows.index("mode")
rc = dict(app.hits)[i_mode]
mode0 = app.srv.duel.mode
app.mouse(Ev(pygame.MOUSEBUTTONDOWN, rc.center))
check("menu: a click picks a line", app.sel == i_mode and app.srv.duel.mode == mode0)
app.mouse(Ev(pygame.MOUSEBUTTONDOWN, (rc.right - 5, rc.centery)))
check("menu: a click on its right half changes it", app.srv.duel.mode != mode0)
app.mouse(Ev(pygame.MOUSEBUTTONDOWN, (rc.left + 5, rc.centery)))
check("menu: on its left half back", app.srv.duel.mode == mode0)
pygame.mouse.get_pos = lambda: rc.center
app.mouse(Ev(pygame.MOUSEWHEEL, y=1))
check("menu: the wheel over a line changes it", app.srv.duel.mode != mode0)
app.mouse(Ev(pygame.MOUSEWHEEL, y=-1))
app.draw()
rc = dict(app.hits)[len(rows) - 1]
every = app.lobby_every
app.mouse(Ev(pygame.MOUSEBUTTONDOWN, rc.center))
app.mouse(Ev(pygame.MOUSEBUTTONDOWN, (rc.right - 5, rc.centery)))
check("menu: LOBBY PAGES' delay changed by mouse", app.lobby_every != every
      and app.lobby_every in server_view.LOBBY_EVERY)
app.lobby_every = 5
pages = app.lobby_pages()
check("lobby: pages: the setup, then the badges' keys (two badges joined)",
      pages[0] is None and [p[0] for p in pages[1:]] == ["BADGE"], pages)
t[0] = 0.0
tick(1)
shot(out.surf, "desk_output_lobby_setup")
left = lit(out.surf, pygame.Rect(0, 60, out.surf.get_width() // 2, 300))
check("output: the lobby between games: the setup on the left", app.lobby_page()[1] is None
      and left > 60, left)
said = []
real_text = server_view.cockpit.text
server_view.cockpit.text = lambda ctx, s_, *a, **k: said.append(s_)
app._draw_setup_list(None, 160, 120)
server_view.cockpit.text = real_text
check("lobby: the output's setup has no PARTY line", said and not any("PARTY" in x for x in said),
      said)
t[0] = 5.5
tick(1)
shot(out.surf, "desk_output_lobby_keys")
W_o, H_o2 = out.surf.get_size()
check("lobby: the page count in the left column's bottom right corner",
      lit(out.surf, pygame.Rect(W_o // 2 - 70, H_o2 - 30, 64, 26)) > 3)
check("output: after the delay the left column shows the badge's keys",
      app.lobby_page()[1] is not None and app.lobby_page()[1][0] == "BADGE"
      and lit(out.surf, pygame.Rect(0, 60, out.surf.get_width() // 2, 300)) > 60)
app.srv.duel.devices = lambda: [0, 1, 4]
check("lobby: a badge, a Tufty and a Pi 5: a page each (the Pi's with its pad)",
      [p[0] for p in app.lobby_pages()[1:]] == ["BADGE", "TUFTY + PAD", "PI / COMPUTER"]
      and len(app.lobby_pages()[3][1]) == 2)
del app.srv.duel.devices
app.sel = 0
app.draw()
check("menu: the START line is clickable", app.start_hit is not None)
app.mouse(Ev(pygame.MOUSEBUTTONDOWN, app.start_hit.center))
tick(3)
check("server: a click on START starts; the desk up", app.watching() and app.srv.flying)
ax = out.surf.get_width() // 2
cnt = lit(out.surf, pygame.Rect(ax - 40, 200, 80, 60))
check("server: the countdown on the output", app.srv.duel.count_t > 0 and cnt > 5, cnt)
shot(out.surf, "desk_output_countdown")
shot(surf, "desk_server")
tick(int(3.5 / DT))
app.key(pygame.K_3)
check("server: number keys go to the desk (3: player 3 into PREVIEW)",
      app.view.preview.srcs[0] == ("follow", 3))
app.key(pygame.K_1)
app.key(pygame.K_SPACE)
check("server: Space swaps", app.view.program.layout == "QUAD"
      and app.view.program.srcs[0] == ("follow", 1))
app.key(pygame.K_e)
app.key(pygame.K_e)
tick(4)
check("server: E twice ends the game: the lobby again", not app.watching()
      and app.srv.notice == "GAME ENDED BY THE SERVER")

# ---- the real second window (if SDL can make one here) -------------------------------------
if desk.video is not None:
    pygame.display.set_mode((320, 200))
    o = desk.Output(size=(320, 180))
    if o.is_open():
        o.surface().fill((200, 0, 0))
        o.present()
        check("window: a second window opened, drawn, and closed", o.win is not None)
        o.close()
        check("window: closed", not o.is_open())
    else:
        print("info: no second window here (%s)" % o.error)
check("output_display: auto on one screen is a window; numbers are displays",
      server_view.output_display("window") is None and server_view.output_display("2") == 2)

print()
print("FAILED: %d (%s)" % (len(fails), ", ".join(fails)) if fails else "ALL PI DESK TESTS PASSED")
sys.exit(1 if fails else 0)
