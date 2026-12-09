"""Two screens: the director's desk and the output (build 246; Brian, 2026-12-08: "add a 2
screen/window mode, also need keys guide and mouse control to drag and drop players on the
output screen, line up views to transfer to the output screen, the director's screen
previews").

`run.py --spectate --two-screens [DISPLAY]`: the server's (or spectator's) window becomes
the DESK, and a second window, the OUTPUT, shows only the match: no hints, no menus, for a
projector, a second monitor or a capture card. DISPLAY: the screen the output fills (0 the
first); none: the other screen when there are two, else a window. F10 moves it on.

The desk works as a TV studio's vision mixer:
- PROGRAM (red edge, ON AIR): what the output shows now, a small copy of it.
- PREVIEW (green edge): the next shot, lined up. SWAP (Space / Enter, or the SWAP button; it was TAKE)
  puts it on the output, and what was on the output comes back to PREVIEW, so two shots
  can be cut between.
- A shot is a layout (FULL, 2-UP, QUAD, STRIP, GRID) with a source in each pane: AUTO (the
  director's choice, as the one-screen main view), a player (FOLLOW), OVERALL, MAP or
  SCORES. An empty pane shows a default: the players in order, then the map and scores
  (STRIP: AUTO in the big pane).
- SOURCES: a live preview of every source. Drag one onto a pane of PREVIEW to line it up,
  or onto PROGRAM to put it on the output at once. Drag a pane onto another of the same
  monitor to swap them; right click empties a pane. Click a pane to select it; click a
  source to put it in the selected pane. The wheel over PREVIEW changes its layout.
- A click on a PROGRAM pane picks it (Brian, 2026-12-08): sources and keys then go
  straight onto that output pane until a PREVIEW pane is picked (Tab, a click, SWAP). The
  output window itself takes no mouse.
- Keys: the same, below (KEYS), and H or F1 shows them on the desk.

The views are spectate_view.View's (the desk is one), drawn into each pane with
View.draw_source. The output is a second SDL window (pygame._sdl2.video): the shot is drawn
into a Surface each frame and given to it as a texture. Pi and PC only.
"""
import pygame

import spectate_view as sv

try:
    from pygame._sdl2 import video
except Exception:           # (an SDL without it: the desk still runs, the output only on it)
    video = None

cockpit = sv.cockpit

                            # the one-screen server's own views, whole (Brian, 2026-12-08: "the
                            # director view ... should be an option for the output screen")
LAYOUTS = ("FULL", "PIP", "2-UP", "QUAD", "STRIP", "2 + CELLS", "4:3 + SCORES", "GRID")    # (the DIR layouts went:
                            # Brian, 2026-12-09)
PANES = {"FULL": 1, "PIP": 2, "2-UP": 2, "QUAD": 4, "GRID": 9, "4:3 + SCORES": 2}    # (fixed; STRIP and 2 + CELLS
                            # layouts have a small cell per player: layout_n)
SIDES = ("RIGHT", "LEFT", "BOTH SIDES")     # where STRIP's small cells go (Brian, 2026-12-09:
                            # "option to choose where the small cells are located, 4 cells main
                            # middle 4 cells"): Shot.side, the CELLS button, B
ROW_H = 0.2                 # 2 + CELLS: each row of small cells, this share of the height
players_n = 4               # players in the game (Desk.step): STRIP's and 2 + CELLS' cells follow it
PIP_W = 0.3                 # PIP: the inset's width, a share of the shot's (4:3)
PIP_AT = (0.67, 0.6)        # its top left at first, shares of the shot (it floats: drag it)
BLANK = ("blank", None)     # a cell with nothing in it (drop a source on it)
MAX_PANES = 10              # (2 + CELLS with eight players)
SOURCE_KEYS = {"auto": "A", "overall": "O", "map": "M", "score": "S"}
THUMB_COLS, THUMB_ROWS = 6, 2   # the sources' previews: AUTO, OVERALL, MAP, SCORES, 8 players
THUMBS_A_FRAME = 2          # source previews redrawn a frame, in turn (12 views is a lot: on a
                            # Pi 5 each is ~1.3 ms; so 12 at ~5 a second at 30 frames a second)
PREVIEW_EVERY = 2           # PREVIEW and PROGRAM's small copy each every other frame, in turn
                            # (the output itself is drawn every frame)
OUT_SIZE = (1280, 720)      # the output as a window, at first
DRAG_MIN = 6                # pixels the mouse moves before a press is a drag, not a click
POS_DISPLAY = 0x2FFF0000    # SDL_WINDOWPOS_CENTERED_DISPLAY(n) is this | n

BG = (8, 8, 12)
AIR = (225, 45, 40)         # PROGRAM
CUE = (40, 200, 80)         # PREVIEW
SEL = (255, 215, 50)        # the selected PREVIEW pane, a drop target
DIM = (70, 70, 82)
BUTTON = (32, 34, 42)
BUTTON_ON = (60, 64, 80)

BUTTONS = LAYOUTS + ("CELLS", "SWAP", "DIRECTOR", "1ST / 3RD", "NAMES", "REC", "KEYS")
WIDE_BUTTONS = ("SWAP",)

HINT = ("DRAG A SOURCE ONTO PREVIEW (OR ONTO PROGRAM: STRAIGHT ON AIR)   "
        "SPACE: SWAP   H: KEYS GUIDE   ESC TWICE: LEAVE")

# the keys guide (H or F1): (keys, what), "" a gap, a line alone a heading
GUIDE = (
    ("MOUSE", None),
    ("DRAG A SOURCE ONTO PREVIEW", "line it up for the next SWAP"),
    ("DRAG A SOURCE ONTO PROGRAM", "straight onto the output"),
    ("DRAG A PANE ONTO ANOTHER", "swap them (on the same monitor)"),
    ("CLICK A PANE / A SOURCE", "select the pane / put the source in it"),
    ("RIGHT CLICK A PANE", "empty it (it shows the players in order)"),
    ("WHEEL OVER A MONITOR", "its layout"),
    ("LAYOUT BUTTONS, L", "the focused monitor's (thick frame; PROGRAM once a pane is picked)"),
    ("CLICK A PROGRAM PANE", "pick it: sources and keys go straight on air"),
    ("DOUBLE CLICK A PANE", "full screen (again: back to the layout)"),
    ("BUTTONS", "layout, SWAP, director, 1st / 3rd, names, record, this guide"),
    ("", ""),
    ("KEYS", None),
    ("1-8", "that player into the selected PREVIEW pane"),
    ("A  O  M  S", "AUTO (director), OVERALL, MAP, SCORES likewise"),
    ("SHIFT + ANY OF THOSE", "straight onto the output instead"),
    ("TAB  LEFT  RIGHT", "select a PREVIEW pane"),
    ("L  UP  DOWN", "PREVIEW's layout: FULL 2-UP QUAD STRIP 2 + CELLS ..."),
    ("SPACE  ENTER", "SWAP: PREVIEW to the output (and back)"),
    ("C", "copy the output's shot to PREVIEW"),
    ("BACKSPACE", "empty the selected pane"),
    ("D", "the director on / off (it drives AUTO)"),
    ("V", "every player view: 1st person / 3rd person"),
    ("N", "players' names on / off (views and map)"),
    ("T", "ship fill: black / dim (the ship's own colour)"),
    ("B", "STRIP's small cells: right / left / both sides"),
    ("R", "record the match (again: stop and save)"),
    ("F10", "the output: full screen on the next display / a window"),
    ("F11", "the desk full screen / a window"),
    ("H  F1", "this guide (any key or click closes it)"),
    ("ESC TWICE", "leave"),
)


DOUBLE_CLICK = 0.4          # seconds between two clicks on a pane: it goes full screen (or back)


BUTTON_CHAR_W = 0.64        # a capital's width in DejaVu Sans, times its size (and a margin)


def fit_size(label, width, size):
    """The text size at most size at which label fits width pixels."""
    return max(7, min(size, int(width / max(1, len(label) * BUTTON_CHAR_W))))


def even(n):
    """Small cells for n players: an odd number gets a blank cell (Brian, 2026-12-09)."""
    n = max(1, n)
    return n + n % 2


def layout_n(layout, n=None):
    """Panes in a layout for n players (players_n)."""
    n = min(8, players_n if n is None else n)
    if layout == "STRIP":
        return 1 + even(n)
    if layout == "2 + CELLS":
        return 2 + (max(1, n) + 3) // 4 * 4     # (whole rows of four: Brian, 2026-12-09)
    return PANES[layout]


def _strip(x, y, w, h, cells, side):
    """A main cell and cells small ones (4:3) down the right, the left, or both sides."""
    R = pygame.Rect
    if side == "BOTH SIDES" and cells > 1:
        left = (cells + 1) // 2
        ph = h // max(4, left)
        pw = min(w // 4, int(ph * sv.STRIP_ASPECT))
        out = [R(x + pw, y, w - 2 * pw, h)]
        out += [R(x, y + i * ph, pw, ph) for i in range(left)]
        out += [R(x + w - pw, y + i * ph, pw, ph) for i in range(cells - left)]
        return out
    ph = h // max(4, cells)
    pw = min(w // 3, int(ph * sv.STRIP_ASPECT))
    if side == "LEFT":
        return [R(x + pw, y, w - pw, h)] + [R(x, y + i * ph, pw, ph) for i in range(cells)]
    return [R(x, y, w - pw, h)] + [R(x + w - pw, y + i * ph, pw, ph) for i in range(cells)]


def layout_rects(layout, rect, side="RIGHT", pip=PIP_AT):
    """A layout's panes in rect, in order (STRIP: the big one first, a small one per player
    on the side chosen; 2 + CELLS: two big ones over rows of four small ones, a player each;
    4:3 + SCORES: a full-height 4:3 cell and the scores)."""
    R = pygame.Rect
    x, y, w, h = rect
    if layout == "PIP":             # (Brian, 2026-12-09: "add picture in picture", "it should
        iw = int(w * PIP_W)         # be floating"): the whole shot and an inset over it,
        ih = int(iw * 3 / 4)        # wherever it was dragged
        ix = x + min(max(0, int(pip[0] * w)), w - iw)
        iy = y + min(max(0, int(pip[1] * h)), h - ih)
        return [R(x, y, w, h), R(ix, iy, iw, ih)]
    if layout == "STRIP":
        return _strip(x, y, w, h, layout_n(layout) - 1, side)
    if layout == "2 + CELLS":       # (Brian, 2026-12-09: "two main cells, two rows of four
        cells = layout_n(layout) - 2    # below"; the cells follow the players)
        rows = (cells + 3) // 4
        rh = int(h * ROW_H)
        top = h - rows * rh
        out = [R(x, y, w // 2, top), R(x + w // 2, y, w - w // 2, top)]
        for i in range(cells):
            r, c = i // 4, i % 4
            across = 4
            out.append(R(x + w * c // across, y + top + r * rh,
                         w * (c + 1) // across - w * c // across, rh))
        return out
    if layout == "2-UP":
        return [R(x, y, w // 2, h), R(x + w // 2, y, w - w // 2, h)]
    if layout == "4:3 + SCORES":    # (Brian, 2026-12-09: "left side full 4:3 and right players
        lw = min(w, int(h * sv.PLAYER_ASPECT))      # kills and flag captures")
        return [R(x, y, lw, h), R(x + lw, y, w - lw, h)]
    if layout == "QUAD":
        a, b = w // 2, h // 2
        return [R(x, y, a, b), R(x + a, y, w - a, b), R(x, y + b, a, h - b),
                R(x + a, y + b, w - a, h - b)]
    if layout == "GRID":
        out = []
        for i in range(9):
            c, r = i % 3, i // 3
            x0, x1 = x + w * c // 3, x + w * (c + 1) // 3
            y0, y1 = y + h * r // 3, y + h * (r + 1) // 3
            out.append(R(x0, y0, x1 - x0, y1 - y0))
        return out
    return [R(x, y, w, h)]


class Shot:
    """A layout and the source in each pane (None: the pane's default, Shot.source). The
    panes past the layout's keep theirs, so going to a bigger layout and back loses none."""

    def __init__(self, layout="FULL", srcs=()):
        self.layout = layout
        self.srcs = (list(srcs) + [None] * MAX_PANES)[:MAX_PANES]
        self.back = None            # (layout, srcs) before a double click made it FULL
        self.side = "RIGHT"         # STRIP's small cells: SIDES
        self.pip = PIP_AT           # PIP: where the inset is (shares of the shot)

    def n(self):
        return layout_n(self.layout)

    def rects(self, rect):
        return layout_rects(self.layout, rect, self.side, self.pip)

    def copy(self):
        c = Shot(self.layout, self.srcs)
        c.side = self.side
        c.pip = self.pip
        return c

    def step_layout(self, step):
        self.layout = LAYOUTS[(LAYOUTS.index(self.layout) + step) % len(LAYOUTS)]
        self.back = None

    def source(self, i, spec):
        """Pane i's source: its own, or the default for the layout."""
        src = self.srcs[i]
        if src is not None:
            return src
        if self.layout == "FULL" or (self.layout == "PIP" and i == 0):
            return ("auto", None)
        if self.layout == "PIP":            # (the inset: the first player)
            i -= 1
        slots = sorted(spec.roster)
        if self.layout == "STRIP":     # (a blank cell after an odd number)
            if i == 0:
                return ("auto", None)
            return ("follow", slots[i - 1]) if i - 1 < len(slots) else BLANK
        if self.layout == "4:3 + SCORES":
            return (("auto", None), ("score", None))[min(i, 1)]
        if self.layout == "2 + CELLS":
            if i < 2:
                return (("auto", None), ("overall", None))[i]
            return ("follow", slots[i - 2]) if i - 2 < len(slots) else BLANK
        if i < len(slots):
            return ("follow", slots[i])
        extra = (("map", None), ("score", None), ("overall", None))
        i -= len(slots)
        return extra[i] if i < len(extra) else ("auto", None)

    def sources(self, spec):
        return [self.source(i, spec) for i in range(self.n())]


def source_name(spec, src):
    kind, arg = src
    if kind == "follow":
        p = spec.roster.get(arg)
        return ("%d %s" % (spec.number(p), p.name)) if p is not None else "PLAYER %d" % arg
    return {"auto": "AUTO", "overall": "OVERALL", "map": "MAP", "score": "SCORES",
            "blank": "BLANK"}.get(kind, kind)


def desk_rects(w, h, aspect):
    """Where everything goes on the desk (w x h): the two monitors, the buttons, the sources'
    previews (THUMB_COLS x THUMB_ROWS) and the hint's line."""
    R = pygame.Rect
    pad = max(6, h // 100)
    lh = max(16, h // 34)           # a label's line
    bh = max(26, h // 20)           # a button's height
    mw = (w - 3 * pad) // 2
    mh = int(mw / aspect)
    if mh > h * 0.44:
        mh = int(h * 0.44)
        mw = int(mh * aspect)
    x0 = (w - 2 * mw - pad) // 2
    y = pad + lh
    pv, pg = R(x0, y, mw, mh), R(x0 + mw + pad, y, mw, mh)
    y = pv.bottom + pad
    buttons = []
    bh = max(22, int(bh * 0.85))
    row = LAYOUTS + ("CELLS",)      # (two rows: the layouts, then the rest)
    unit = (w - pad * (len(row) + 1)) / float(len(row))
    for i, b in enumerate(row):
        buttons.append((b, R(int(pad + i * (unit + pad)), y, int(unit), bh)))
    y += bh + pad // 2
    rest = [b for b in BUTTONS[len(LAYOUTS) + 1:] if b != "SWAP"]
    sw = int(unit * 2 + pad)        # SWAP in the middle of its row (Brian, 2026-12-09)
    sx = (w - sw) // 2
    buttons.append(("SWAP", R(sx, y, sw, bh)))
    left, right = rest[:(len(rest) + 1) // 2], rest[(len(rest) + 1) // 2:]
    for group, x0, x1 in ((left, pad, sx - pad), (right, sx + sw + pad, w - pad)):
        bw = (x1 - x0 - pad * (len(group) - 1)) / float(len(group))
        for i, b in enumerate(group):
            buttons.append((b, R(int(x0 + i * (bw + pad)), y, int(bw), bh)))
    y += bh + pad // 2
    y += pad // 2 + lh              # (the SOURCES label)
    room = h - y - pad - lh         # (the hint's line under them)
    tw = (w - (THUMB_COLS + 1) * pad) // THUMB_COLS
    th = int(tw / aspect)
    if THUMB_ROWS * (th + lh) + (THUMB_ROWS - 1) * pad > room:
        th = max(8, (room - (THUMB_ROWS - 1) * pad) // THUMB_ROWS - lh)
        tw = int(th * aspect)
    tx0 = (w - THUMB_COLS * tw - (THUMB_COLS - 1) * pad) // 2
    thumbs = []
    for r in range(THUMB_ROWS):
        for c in range(THUMB_COLS):
            thumbs.append(R(tx0 + c * (tw + pad), y + r * (th + lh + pad), tw, th))
    return {"pv": pv, "pg": pg, "buttons": buttons, "thumbs": thumbs, "pad": pad, "lh": lh,
            "src_y": y - lh // 2 - 2, "hint_y": h - pad - lh // 2}


class Output:
    """The output screen: a second window (pygame._sdl2.video), given a Surface each frame.
    display: the screen it fills (None: a window). window=False: no window at all, only
    the Surface (tests, or an SDL without pygame._sdl2)."""

    def __init__(self, display=None, size=OUT_SIZE, window=True):
        self.display = display
        self.size = size
        self.surf = pygame.Surface(size)
        self.win = self.ren = None
        self.want = window and video is not None
        self.error = None
        if self.want:
            self.open()

    def open(self):
        try:
            kw = {}
            if self.display is not None:
                c = POS_DISPLAY | self.display
                kw["position"] = (c, c)
            self.win = video.Window("Ace Commander: output", size=self.size, resizable=True, **kw)
            if self.display is not None:
                self.win.set_fullscreen(True)   # (desktop: the display's own size)
            self.ren = video.Renderer(self.win)
            self.error = None
        except Exception as e:      # (no second window: the desk runs on, PROGRAM shows it)
            print("output: no window (%s)" % e, flush=True)
            self.error = str(e)
            self.win = self.ren = None

    def is_open(self):
        return self.win is not None

    def surface(self):
        """The Surface to draw the output into this frame: the window's size."""
        if self.win is not None:
            size = tuple(self.win.size)
            if size != self.surf.get_size() and size[0] > 0 and size[1] > 0:
                self.surf = pygame.Surface(size)
        return self.surf

    def aspect(self):
        w, h = self.surf.get_size()
        return w / float(h) if h else 16 / 9.0

    def present(self):
        if self.ren is None:
            return
        try:
            tex = video.Texture.from_surface(self.ren, self.surf)
            self.ren.clear()
            self.ren.blit(tex, pygame.Rect((0, 0), tuple(self.win.size)))
            self.ren.present()
        except Exception as e:
            print("output: %s" % e, flush=True)

    def mine(self, e):
        """The event came from the output window."""
        w = getattr(e, "window", None)
        return (self.win is not None and w is not None
                and getattr(w, "id", None) == self.win.id)

    def next_display(self):
        """F10: full screen on the next display; after the last, a window again. Opens the
        window if it was closed."""
        if not self.want:
            return
        n = 1
        try:
            n = pygame.display.get_num_displays()
        except Exception:
            pass
        if self.display is None:
            self.display = 0 if n < 2 else 1
        elif self.display + 1 < n:
            self.display += 1
        else:
            self.display = None
        self.close()
        self.open()

    def close(self):
        if self.win is not None:
            try:
                self.win.destroy()
            except Exception:
                pass
        self.win = self.ren = None


class Desk(sv.View):
    """The director's desk (see the module's notes): a View whose window is the desk, with
    an Output, a PROGRAM and a PREVIEW shot."""

    def __init__(self, spec, ships, window, out=None, clock=None, record=True):
        kw = {} if clock is None else {"clock": clock}
        super().__init__(spec, ships, window, record=record, **kw)
        self.out_style = True       # the output's captions: no game type, timer top right
        self.out = out if out is not None else Output()
        self.program = Shot("FULL", [("auto", None)])
        self.preview = Shot("QUAD")
        self.sel = 0                # the selected PREVIEW pane
        self.live_sel = None        # an output pane picked (a click on PROGRAM): sources
                                    # and keys go straight there until a PREVIEW pane is picked
        self.last_click = None      # (where, when): a second click on it soon is a double click
        self.guide = False          # the keys guide up (H, F1)
        self.drag = None            # {"src", "from": (where, i), "at", "pos", "moved"}
        self.rects = None           # the desk as last drawn (desk_rects)
        self.thumbs = {}            # source -> its preview Surface
        self.thumb_i = 0
        self.pv_surf = None
        self.pg_surf = None         # PROGRAM: the output, smaller
        self.n = 0                  # frames drawn
        self.hint = HINT            # (the server puts E TWICE: END GAME first)
        self.on_idle = None         # fn(surf): the output between games (the server: its lobby)
        self.on_output = None       # fn(surf): over the output each frame (the server: 3, 2, 1)

    # ---- choosing ---------------------------------------------------------------------

    def sources(self):
        """Every source, in the SOURCES previews' order: AUTO, OVERALL, MAP, SCORES, then
        the players."""
        out = [("auto", None), ("overall", None), ("map", None), ("score", None)]
        out += [("follow", s) for s in sorted(self.spec.roster)]
        return out[:THUMB_COLS * THUMB_ROWS]

    def put(self, src, live=False):
        """src into the selected PREVIEW pane, or (live) the output's (the same pane, or
        its first if it has fewer)."""
        if self.live_sel is not None:
            self.program.srcs[self.live_sel % self.program.n()] = src
        elif live:
            self.program.srcs[min(self.sel, self.program.n() - 1)] = src
        else:
            self.preview.srcs[self.sel % self.preview.n()] = src

    def swap(self):
        """PREVIEW onto the output; the output's shot back to PREVIEW."""
        self.program, self.preview = self.preview, self.program
        self.sel %= self.preview.n()
        self.live_sel = None

    def focus(self):
        """The monitor the layout buttons and keys work on (Brian, 2026-12-08: "the button
        should follow the screen with focus"): PROGRAM while one of its panes is picked,
        else PREVIEW."""
        return "pg" if self.live_sel is not None else "pv"

    def focused(self):
        return self.program if self.focus() == "pg" else self.preview

    def _layout_changed(self):
        self.sel %= self.preview.n()
        if self.live_sel is not None:
            self.live_sel %= self.program.n()

    def step_side(self):
        """CELLS / B: the focused shot's small cells right, left, or both sides."""
        shot = self.focused()
        shot.side = SIDES[(SIDES.index(shot.side) + 1) % len(SIDES)]

    def set_layout(self, layout):
        shot = self.focused()
        shot.layout = layout
        shot.back = None
        self._layout_changed()

    def step_layout(self, step):
        self.focused().step_layout(step)
        self._layout_changed()

    def key(self, k):
        if k == pygame.K_ESCAPE:
            if self.guide:
                self.guide = False
                return True
            return super().key(k)
        self.esc_at = None
        if self.guide:              # any key closes the guide (and does its job too)
            self.guide = False
            if k in (pygame.K_h, pygame.K_F1):
                return True
        mods = pygame.key.get_mods()
        live = bool(mods & pygame.KMOD_SHIFT)
        n = self.preview.n()
        if k in (pygame.K_h, pygame.K_F1):
            self.guide = True
        elif pygame.K_1 <= k <= pygame.K_8:
            self.put(("follow", k - pygame.K_1 + (1 if self.spec.served else 0)), live)
        elif k == pygame.K_a:
            self.put(("auto", None), live)
        elif k == pygame.K_o:
            self.put(("overall", None), live)
        elif k == pygame.K_m:
            self.put(("map", None), live)
        elif k == pygame.K_s:
            self.put(("score", None), live)
        elif k == pygame.K_b:
            self.step_side()
        elif k in (pygame.K_TAB, pygame.K_RIGHT, pygame.K_LEFT):    # (back to PREVIEW)
            step = -1 if k == pygame.K_LEFT or (k == pygame.K_TAB and live) else 1
            if self.live_sel is None:
                self.sel = (self.sel + step) % n
            self.live_sel = None
        elif k in (pygame.K_l, pygame.K_DOWN):
            self.step_layout(-1 if live else 1)
        elif k == pygame.K_UP:
            self.step_layout(-1)
        elif k in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.swap()
        elif k == pygame.K_c:
            self.preview = self.program.copy()
            self.sel %= self.preview.n()
        elif k in (pygame.K_BACKSPACE, pygame.K_DELETE):
            self.preview.srcs[self.sel] = None
        elif k == pygame.K_d:
            super().key(pygame.K_a)         # (the one-screen view's A: the director)
        elif k == pygame.K_F10:
            self.out.next_display()
        elif k in (pygame.K_v, pygame.K_r, pygame.K_n, pygame.K_t):
            super().key(k)
        return True

    # ---- the mouse --------------------------------------------------------------------

    def _panes(self, which):
        """[(i, rect)] for which ("pv" or "pg") as drawn on the desk."""
        if self.rects is None:
            return []
        shot = self.preview if which == "pv" else self.program
        return list(enumerate(shot.rects(self.rects[which])))

    def hit(self, pos):
        """What is at pos on the desk: ("button", name), ("src", i), ("pv", i), ("pg", i)
        or None."""
        r = self.rects
        if r is None:
            return None
        for name, rect in r["buttons"]:
            if rect.collidepoint(pos):
                return ("button", name)
        for i, rect in enumerate(r["thumbs"]):
            if rect.collidepoint(pos) and i < len(self.sources()):
                return ("src", i)
        for which in ("pv", "pg"):
            if r[which].collidepoint(pos):
                for i, rect in reversed(self._panes(which)):   # (the top one: PIP's inset)
                    if rect.collidepoint(pos):
                        return (which, i)
        return None

    def _src_at(self, where):
        kind, i = where
        if kind == "src":
            return self.sources()[i]
        shot = self.preview if kind == "pv" else self.program
        return shot.source(i, self.spec)

    def mouse(self, e):
        if self.out.mine(e):        # (the output takes no mouse: picking is on the desk)
            return
        if e.type == pygame.MOUSEWHEEL:
            pos = pygame.mouse.get_pos()
            for which in ("pv", "pg"):      # the wheel over a monitor: that one's layout
                if self.rects is not None and self.rects[which].collidepoint(pos) and e.y:
                    shot = self.preview if which == "pv" else self.program
                    shot.step_layout(-1 if e.y > 0 else 1)
                    self._layout_changed()
            return
        pos = getattr(e, "pos", None)
        if pos is None:
            return
        if e.type == pygame.MOUSEBUTTONDOWN:
            self.esc_at = None
            if self.guide:
                self.guide = False
                return
            h = self.hit(pos)
            if h is None:
                return
            if e.button == 3 and h[0] in ("pv", "pg"):
                (self.preview if h[0] == "pv" else self.program).srcs[h[1]] = None
            elif e.button == 1:
                if h[0] == "button":
                    self.button(h[1])
                else:
                    self.drag = {"src": self._src_at(h), "from": h, "at": pos, "pos": pos,
                                 "moved": False}
                    shot = self._shot_at(h)
                    if shot is not None and shot.layout == "PIP" and h[1] == 1:
                        self.drag["float"] = shot.pip     # PIP's inset: moved by dragging
        elif e.type == pygame.MOUSEMOTION and self.drag is not None:
            d = self.drag
            d["pos"] = pos
            if abs(pos[0] - d["at"][0]) + abs(pos[1] - d["at"][1]) >= DRAG_MIN:
                d["moved"] = True
            if d["moved"] and d.get("float") is not None:
                self._float(d, pos)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.drag is not None:
            d, self.drag = self.drag, None
            if d["moved"] and d.get("float") is not None and self.rects[d["from"][0]].collidepoint(pos):
                self._float(d, pos)         # (the inset let go on its own monitor: it stays)
            elif d["moved"]:
                if d.get("float") is not None:
                    self._shot_at(d["from"]).pip = d["float"]   # (back where it was)
                self.drop(d, self.hit(pos))
            else:
                self.click(d["from"])

    def _shot_at(self, where):
        return {"pv": self.preview, "pg": self.program}.get(where[0])

    def _float(self, d, pos):
        """PIP's inset follows the mouse (from where it was when the drag began)."""
        mon = self.rects[d["from"][0]]
        fx, fy = d["float"]
        nx = fx + (pos[0] - d["at"][0]) / float(mon.w)
        ny = fy + (pos[1] - d["at"][1]) / float(mon.h)
        ny = min(max(0.0, ny), 1.0 - PIP_W * 3 / 4 * mon.w / float(mon.h))
        self._shot_at(d["from"]).pip = (min(max(0.0, nx), 1.0 - PIP_W), ny)

    def click(self, where):
        now = self.clock()
        lc, self.last_click = self.last_click, (where, now)
        if (where[0] in ("pv", "pg") and lc is not None and lc[0] == where
                and now - lc[1] <= DOUBLE_CLICK):
            self.last_click = None
            self.full_toggle(where)
            return
        kind, i = where
        if kind == "pv":
            self.sel = i
            self.live_sel = None
        elif kind == "pg":
            self.live_sel = i
        elif kind == "src":
            self.put(self.sources()[i])

    def full_toggle(self, where):
        """A double click on a pane (Brian, 2026-12-08): its shot goes FULL on that pane's
        source; a double click on a FULL shot made so goes back to its layout."""
        kind, i = where
        shot = self.preview if kind == "pv" else self.program
        back = getattr(shot, "back", None)
        if shot.layout == "FULL" and back is not None:
            shot.layout, shot.srcs = back[0], list(back[1])
            shot.back = None
        elif shot.layout != "FULL":
            src = shot.source(i, self.spec)
            shot.back = (shot.layout, list(shot.srcs))
            shot.layout = "FULL"
            shot.srcs = [src] + [None] * (MAX_PANES - 1)
        if kind == "pv":
            self.sel = 0
            self.live_sel = None
        else:
            self.live_sel = 0 if shot.n() > 1 else None

    def drop(self, d, target):
        """A drag let go over target: onto a pane of PREVIEW or PROGRAM (from the same
        monitor: the two swap)."""
        if target is None or target[0] not in ("pv", "pg"):
            return
        which, j = target
        shot = self.preview if which == "pv" else self.program
        frm = d["from"]
        if frm[0] == which:
            i = frm[1]
            a, b = shot.source(i, self.spec), shot.source(j, self.spec)
            shot.srcs[i], shot.srcs[j] = b, a
        else:
            shot.srcs[j] = d["src"]
        if which == "pv":
            self.sel = j
            self.live_sel = None
        else:
            self.live_sel = j

    def button(self, name):
        if name in LAYOUTS:
            self.set_layout(name)
        elif name == "SWAP":
            self.swap()
        elif name == "DIRECTOR":
            super().key(pygame.K_a)
        elif name == "1ST / 3RD":
            super().key(pygame.K_v)
        elif name == "CELLS":
            self.step_side()
        elif name == "NAMES":
            self.set_names(not cockpit.SHOW_NAMES)
        elif name == "REC":
            super().key(pygame.K_r)
        elif name == "KEYS":
            self.guide = not self.guide

    def window_closed(self, e):
        """The output's window closed: the desk carries on (F10 opens it again)."""
        if self.out.mine(e):
            self.out.close()
            return True
        return False

    # ---- drawing ------------------------------------------------------------------------

    def draw_shot(self, surf, shot):
        """shot into surf; its panes' rects."""
        rects = shot.rects(surf.get_rect())
        whole = len(rects) == 1
        for i, rc in enumerate(rects):
            if rc.w >= 8 and rc.h >= 8:
                self.score_cols = 1 if shot.layout == "4:3 + SCORES" else None
                sub = surf.subsurface(rc)
                if i:
                    sub.fill(sv.BG)         # (solid: PIP's inset hides what is under it)
                self.draw_source(sub, shot.source(i, self.spec), whole)
        self.score_cols = None
        if not whole and self.spec.flying:
            for rc in rects:
                pygame.draw.rect(surf, sv.EDGE, rc, 1)
        return rects

    def _draw_icon(self, surf, layout, rect, side, rgb):
        """A layout's cells, small, on its button: the big ones filled faintly, every
        cell outlined."""
        rects = layout_rects(layout, rect, side)
        big = max(r.w * r.h for r in rects)
        for r in rects:
            if r.w * r.h == big:
                pygame.draw.rect(surf, tuple(c // 4 for c in rgb), r)
        for r in rects:
            pygame.draw.rect(surf, rgb, r, 1)

    def draw_source(self, surf, src, whole=False):
        if src[0] == "blank":
            return                          # (a blank cell: nothing but its edge)
        if src[0] == "score" and getattr(self, "score_cols", None) and self.spec.flying:
            ctx, hw, hh = self._ctx(surf)   # (4:3 + SCORES: one column, Brian 2026-12-09)
            sv.spectate_panes.draw_score(ctx, self.spec, hw, hh,
                                         cols=self.score_cols)
            return
        super().draw_source(surf, src, whole)

    def step(self, dt):
        global players_n
        super().step(dt)
        players_n = max(1, len(self.spec.roster))
        self._layout_changed()

    def render_output(self):
        """The output's frame: the PROGRAM shot and the round's results; between games
        on_idle's (the server's lobby) or the spectator's waiting screen."""
        o = self.out.surface()
        o.fill(sv.BG)
        if self.spec.flying:
            self.draw_shot(o, self.program)
            ctx, hw, hh = self._ctx(o)      # the round's clock, top right, whatever the layout
            cockpit.text(ctx, self.clock_text(), hw - 7, -hh + 13, 13, (0, 0, 0), 1)
            cockpit.text(ctx, self.clock_text(), hw - 8, -hh + 12, 13, cockpit.WHITE, 1)
            self._draw_results(o)
        elif self.on_idle is not None:
            self.on_idle(o)
        else:
            ctx, hw, hh = self._ctx(o)
            cockpit.text(ctx, "ACE COMMANDER", 0, -20, 24, cockpit.CYAN)
            cockpit.text(ctx, self.spec.ended or "WAITING FOR A GAME", 0, 14, 12, cockpit.GREY)
        if self.on_output is not None:
            self.on_output(o)
        return o

    def present(self):
        self.out.present()

    def finish(self):
        super().finish()
        self.out.close()

    def draw(self):
        self.n += 1
        out = self.render_output()
        surf = self.window
        surf.fill(BG)
        w, h = surf.get_size()
        r = self.rects = desk_rects(w, h, self.out.aspect())
        ctx = sv.hd_ctx(surf, 1.0)
        ox, oy = w / 2.0, h / 2.0

        def text(s, x, y, size, rgb, align=-1):
            cockpit.text(ctx, s, x - ox, y - oy, size, tuple(c / 255.0 for c in rgb), align)

        lh = r["lh"]
        fs = max(10, int(lh * 0.62))
        # PROGRAM: the output, smaller
        pg = r["pg"]
        if pg.w > 8 and pg.h > 8:
            if (self.pg_surf is None or self.pg_surf.get_size() != pg.size
                    or self.n % PREVIEW_EVERY == 1):
                self.pg_surf = pygame.transform.smoothscale(out, pg.size)
            surf.blit(self.pg_surf, pg.topleft)
        live = "ON AIR" if self.out.is_open() else "OUTPUT CLOSED (F10 OPENS IT)"
        text("PROGRAM: %s   %s" % (self.program.layout, live), pg.x, pg.y - lh // 2, fs, AIR)
        # PREVIEW: the next shot
        pv = r["pv"]
        if pv.w > 8 and pv.h > 8:
            if self.pv_surf is None or self.pv_surf.get_size() != pv.size:
                self.pv_surf = pygame.Surface(pv.size)
                self.n = 0
            if self.n % PREVIEW_EVERY == 0:
                self.pv_surf.fill(sv.BG)
                if self.spec.flying:
                    self.draw_shot(self.pv_surf, self.preview)
            surf.blit(self.pv_surf, pv.topleft)
        text("PREVIEW: %s   (SPACE: SWAP)" % self.preview.layout, pv.x, pv.y - lh // 2, fs, CUE)
        for which, edge, shot in (("pv", CUE, self.preview), ("pg", AIR, self.program)):
            mon = r[which]
            panes = self._panes(which)
            for i, rc in panes:
                name = source_name(self.spec, shot.source(i, self.spec))
                dflt = shot.srcs[i] is None and shot.layout != "FULL"
                text(name + (" (DEFAULT)" if dflt else ""), rc.right - 4,
                     rc.bottom - fs // 2 - 3, max(9, fs - 2), DIM if dflt else edge, 1)
            if which == "pv" and len(panes) > 1 and self.live_sel is None:
                pygame.draw.rect(surf, SEL, panes[self.sel % len(panes)][1], 2)
            elif which == "pg" and self.live_sel is not None:
                pygame.draw.rect(surf, SEL, panes[self.live_sel % len(panes)][1], 2)
            foc = which == self.focus()     # (the focused monitor: a thicker frame)
            pygame.draw.rect(surf, edge, mon.inflate(6, 6) if foc else mon.inflate(4, 4),
                             4 if foc else 2)
            if not self.spec.flying:
                text("NO GAME YET", mon.centerx, mon.centery, fs, DIM, 0)
        # the buttons: the layouts lit for the focused monitor, in its colour
        foc = self.focused()
        tint = AIR if self.focus() == "pg" else CUE
        for name, rc in r["buttons"]:
            lay_on = name == foc.layout
            on = (lay_on or (name == "DIRECTOR" and self.director.on)
                  or (name == "1ST / 3RD" and self.first) or (name == "KEYS" and self.guide)
                  or (name == "NAMES" and cockpit.SHOW_NAMES)
                  or (name == "REC" and self.rec is not None and self.rec.recording))
            fill = BUTTON_ON if on else BUTTON
            if lay_on:
                fill = tuple(c // 3 for c in tint)
            if name == "SWAP":
                fill = (120, 30, 28)
            elif name == "REC" and on:
                fill = (140, 30, 30)
            pygame.draw.rect(surf, fill, rc, border_radius=4)
            if name in LAYOUTS:             # (an edge in the focused monitor's colour)
                pygame.draw.rect(surf, tint if lay_on else (44, 46, 56), rc, 1, border_radius=4)
            label = name
            if name == "DIRECTOR":
                label = "DIRECTOR " + ("ON" if self.director.on else "OFF")
            elif name == "1ST / 3RD":
                label = "1ST PERSON" if self.first else "3RD PERSON"
            elif name == "NAMES":
                label = "NAMES " + ("ON" if cockpit.SHOW_NAMES else "OFF")
            elif name == "CELLS":
                label = "CELLS " + {"BOTH SIDES": "BOTH"}.get(foc.side, foc.side)
            elif name == "REC" and on:
                t = int(self.rec.elapsed())
                label = "REC %d:%02d" % (t // 60, t % 60)
            rgb = (255, 255, 255) if on or name == "SWAP" else (180, 180, 190)
            if name in LAYOUTS:             # its cells drawn on it (Brian, 2026-12-09)
                ih = rc.h - 8
                icon = pygame.Rect(rc.x + 5, rc.y + 4, int(ih * 16 / 9), ih)
                self._draw_icon(surf, name, icon, foc.side if name == "STRIP"
                                else "RIGHT", tint if lay_on else (120, 122, 135))
                room = rc.right - icon.right - 8
                bfs = fit_size(label, room, fs)
                if bfs >= 9:                # (the name beside it while it fits)
                    text(label, icon.right + 4 + room / 2.0, rc.centery, bfs, rgb, 0)
                continue
            bfs = fit_size(label, rc.w - 8, fs)     # (the name fits its button: Brian)
            text(label, rc.centerx, rc.centery, bfs, rgb, 0)
        # the sources
        text("SOURCES  (DRAG ONTO PREVIEW OR PROGRAM)", r["thumbs"][0].x, r["src_y"], fs,
             (180, 180, 190))
        self._draw_thumbs(surf, r, text, fs)
        # the drag
        d = self.drag
        if d is not None and d["moved"] and (d.get("float") is None
                                             or not self.rects[d["from"][0]].collidepoint(d["pos"])):
            t = self.hit(d["pos"])
            if t is not None and t[0] in ("pv", "pg"):
                pygame.draw.rect(surf, SEL, dict(self._panes(t[0]))[t[1]], 3)
            name = source_name(self.spec, d["src"])
            x, y = d["pos"]
            box = pygame.Rect(x + 10, y + 6, max(60, int(len(name) * fs * 0.62) + 14), fs + 10)
            pygame.draw.rect(surf, (40, 40, 52), box, border_radius=4)
            pygame.draw.rect(surf, SEL, box, 1, border_radius=4)
            text(name, box.x + 7, box.centery, fs, SEL)
        text(self.hint, w / 2.0, r["hint_y"], max(9, fs - 1), (150, 150, 160), 0)
        if self.guide:
            self._draw_guide(surf, text, fs)
        if self.esc_waiting():
            text("PRESS ESC AGAIN TO LEAVE", w / 2.0, h / 2.0, fs + 6, (255, 215, 50), 0)

    def _draw_thumbs(self, surf, r, text, fs):
        srcs = self.sources()
        rects = r["thumbs"]
        if not srcs or not rects:
            return
        size = rects[0].size
        if any(s.get_size() != size for s in self.thumbs.values()):
            self.thumbs = {}
        k = min(THUMBS_A_FRAME, len(srcs))
        for j in range(k):          # a few each frame, in turn
            src = srcs[(self.thumb_i + j) % len(srcs)]
            t = self.thumbs.get(src)
            if t is None or t.get_size() != size:
                t = self.thumbs[src] = pygame.Surface(size)
            t.fill(sv.BG)
            if self.spec.flying:
                self.draw_source(t, src, False)
        self.thumb_i = (self.thumb_i + k) % len(srcs)
        on_air = set(self.program.sources(self.spec))
        cued = set(self.preview.sources(self.spec))
        for i, rc in enumerate(rects):
            if i >= len(srcs):
                pygame.draw.rect(surf, (24, 24, 30), rc, 1)
                continue
            src = srcs[i]
            t = self.thumbs.get(src)
            if t is not None:
                surf.blit(t, rc.topleft)
            edge = AIR if src in on_air else (CUE if src in cued else DIM)
            pygame.draw.rect(surf, edge, rc.inflate(2, 2), 2 if edge != DIM else 1)
            kind, arg = src
            if kind == "follow":            # (its number is its key)
                p = self.spec.roster.get(arg)
                rgb = tuple(int(c * 255) for c in self.spec.rgb_of(p)) if p is not None else DIM
                label = source_name(self.spec, src)
            else:
                rgb = (210, 210, 220)
                label = "%s  %s" % (SOURCE_KEYS.get(kind, ""), source_name(self.spec, src))
            text(label, rc.x + 2, rc.bottom + r["lh"] // 2 + 1, max(9, fs - 1), rgb)

    def _draw_guide(self, surf, text, fs):
        w, h = surf.get_size()
        box = pygame.Rect(w // 10, h // 14, w - w // 5, h - h // 7)
        shade = pygame.Surface(box.size, pygame.SRCALPHA)
        shade.fill((10, 10, 16, 235))
        surf.blit(shade, box.topleft)
        pygame.draw.rect(surf, (120, 120, 140), box, 1)
        size = max(9, min(fs, int(box.h / (len(GUIDE) + 4) * 0.75)))
        step = size * 1.35
        y = box.y + step
        text("THE DIRECTOR'S DESK: KEYS AND MOUSE", box.centerx, y, size + 3, (80, 230, 255), 0)
        y += step * 1.5
        kx, wx = box.x + 24, box.x + int(box.w * 0.4)
        for keys, what in GUIDE:
            if what is None:
                text(keys, kx, y, size + 1, (80, 230, 255))
            elif keys:
                text(keys, kx, y, size, (120, 255, 140))
                text(what.upper(), wx, y, size, (220, 220, 230))
            y += step
        text("ANY KEY OR CLICK CLOSES THIS", box.centerx, box.bottom - step, size,
             (150, 150, 160), 0)


def run(link, ace, full=False, frames=None, size=(1280, 720), display=None):
    """The spectator alone on two screens (no server): the desk and the output."""
    import spectate
    window = sv.open_window(full, size)
    pygame.display.set_caption("Ace Commander: director's desk")
    view = Desk(spectate.Spectator(link), ace.SHIPS, window, out=Output(display))
    view.full = full
    sv.loop(view, link, full, frames, size)
