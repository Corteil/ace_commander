"""Photo mode (builds 275-278, Pi and PC only): set up a shot, then play it. `run.py --photo`.

Put ships, stations, rocks, a planet and a sun where you like, fly any of them, fire lasers
and launch missiles at any moment, then play it at full speed or slowed down, forwards or
backwards, or a frame at a time, from outside or from any ship's own views. A game recorded in
the server or the spectator (replay.py) opens the same way (`--photo FILE.acr`, or GAMES).
F12 saves the picture with none of the writing on it. H shows the keys; the buttons down the
side do the same with the mouse.

What is in a shot, and what happens in it, is photo_shot.py. Moving or turning something at a
later frame changes the set-up so that it is there, then: what you see is what you moved.

It draws with the spectator's Scene (spectate_view.py), so with the game's own 3D.
"""
import json
import math
import os
import time

import pygame

import photo_shot
import replay
import spectate_view as sv
from ctx_pygame import Ctx
from photo_shot import (BOOM_LIFE, COAST, DT, END, FIXED, FPS, GLOBES, TOP_SPEED, Film, Item, Shot, Types,
                        lerp, spin, times)

game = sv.game
cockpit = sv.cockpit
netplay = sv.netplay
photo_shot.NPC_RGB = cockpit.COLOUR["npc"]

RATES = (8.0, 4.0, 2.0, 1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125)
RATE_NAMES = ("8X", "4X", "2X", "FULL SPEED", "1/2 SPEED", "1/4 SPEED", "1/8 SPEED", "1/16 SPEED", "1/32 SPEED")
FULL = RATES.index(1.0)
TURN = 1.0                  # radians a second while a turning key is held
MOVE = 0.35                 # a MOVE button held: this much of its distance from the camera a second
TAP = 0.1                   # and a tap: as this many seconds held
SPEEDS = (0, 2, 5, 10, 20, 30, 40)      # Elite speed units
SUB = 4                     # the 3D is worked out this much finer than the game's 240 lines
                            # (its corners are whole pixels, which would jump about in slow motion)
PHOTO_H = 2160              # a saved picture's height, at least
REPEAT_WAIT, REPEAT = 0.35, 0.07    # left / right held: frames keep stepping
ESC_AGAIN = 2.0
CHASE_LAG = 10              # the chase view turns this many frames behind the ship
FILL_DARK, FILL_LIGHT = 0.16, 0.62  # colour fill: a face turned from the light, and towards it
SHADE_MIN = 8               # smaller than this (the game's pixels): filled in one shade
LIGHT = game._unit(-0.5, 0.75, -0.6)    # with no sun in the shot: where the light comes from
READ_FOR = 0.012            # seconds a frame spent reading a recorded game
DEAD_ZONE = 0.15            # a pad's sticks
VIEWS = ("free", "chase", 0, 1, 2, 3)       # V goes round them
VIEW_NAMES = {"free": "FREE", "chase": "CHASE", 0: "FRONT", 1: "REAR", 2: "LEFT", 3: "RIGHT"}

HELP = (
    ("OBJECTS", (("N", "add one"), ("CLICK / TAB", "select"), ("DRAG", "move it"),
                 ("SHIFT + DRAG", "nearer / farther"), ("CTRL + DRAG, IKJLUO", "turn it"),
                 ("PAGE UP / DOWN", "what type it is"), ("[ ]", "its speed"),
                 ("P", "its colour"), ("F2 / F3", "colour fill: it / all"),
                 ("B / DELETE", "copy / remove it"), ("CTRL + Z / Y", "undo / redo"))),
    ("FLY", (("ENTER", "take the controls / let go"), ("W S A D, ARROWS", "pitch and roll"),
             ("Q E", "yaw"), ("+ -", "its speed"), ("SPACE / M", "laser / missile"),
             ("CLICK A SHIP", "fly that one instead"))),
    ("ACTION", (("T, THEN CLICK", "its target (Y: face it)"),
                ("F / M", "laser / missile"), ("SHIFT + F / M", "destroys / only hits"),
                ("X", "destroy it"), ("BACKSPACE", "take back the last shot"), ("CLICK A LASER", "then DELETE: remove it"))),
    ("VIEW", (("V", "the next: free, chase, ship's"), ("1 2 3 4", "its front, rear, left, right"),
              ("C / 0", "chase / free"), ("RIGHT DRAG, WHEEL", "round it, nearer"),
              ("W S A D  R Z  Q E", "fly the camera"), ("F4", "the buttons on / off"),
              ("F12", "save the picture"))),
    ("PLAY", (("SPACE", "play / pause"), ("SHIFT + SPACE", "play backwards"),
              ("LEFT / RIGHT", "a frame back / on"), ("+ SHIFT / CTRL", "10 frames / 10 s"),
              ("- / =  OR  , .", "slower / faster"), ("HOME / END", "start / last shot"))),
    ("SHOTS", (("F5", "history: all that was fired"), ("CTRL + O", "recorded games"), ("CTRL + N", "new shot"),
               ("ESC TWICE", "leave (it is kept)"))),
)


def faces(bp, kept={}):
    """The corners of each of a shape's faces (without its aerials), worked out once."""
    f = kept.get(id(bp))
    if f is None or f[0] is not bp:
        core = set(bp.core)
        at = [set() for _ in bp.normals]
        for a, b, f1, f2 in bp.edges:
            if a in core and b in core:
                at[f1].update((a, b))
                at[f2].update((a, b))
        f = kept[id(bp)] = (bp, [tuple(sorted(v)) if len(v) > 2 and any(n) else None
                                 for v, n in zip(at, bp.normals)])
    return f[1]


class PhotoScene(sv.Scene):
    """The spectator's scene, filled from a Shot at frame t instead of from a match."""

    def __init__(self, ships):
        sv.Scene.__init__(self, None, ships)
        self.types = Types(self.g)
        self.shot = Shot(self.types)
        self.t = 0.0
        self.cache = {}         # item id -> (type, Obj)
        self.flying = []        # Objs for the missiles in flight
        self.segs = []          # the beams last drawn: (event, from, to), None, None from inside
        self.inside = None      # (the Item the view is from, which view): not drawn

    def colour(self, it):
        """What it is drawn in (None: its kind's own)."""
        if it.paint is not None:
            return cockpit.ship_rgb(it.paint)
        return it.film.rgb(self.t) if it.film is not None else None

    def laser_colour(self, it):
        rgb = cockpit.laser_rgb(it.laser)
        if rgb is None and it.film is not None:
            rgb = cockpit.laser_rgb(it.film.laser(self.t))
        return rgb or self.colour(it) or cockpit.ORANGE

    def objs(self):
        shot, t = self.shot, self.t
        shot.bake(t)
        out = []
        self.globes = [(i.at(t), self.types.radius(i)) for i in shot.items if self.types.kind(i) == "globe"]
        for it in shot.items:
            kind = self.types.kind(it)
            if kind == "globe" or not shot.alive(it, t) or (self.inside and it is self.inside[0]):
                continue
            c = self.cache.get(it.id)
            if c is None or c[0] != it.type:
                bp = self.types.bp(it)
                o = game.Obj(bp, kind, 0.0, 0.0, 0.0)
                if kind == "rock":
                    o.rock_r = bp.isize     # close to, cut at the near plane, not dropped
                c = self.cache[it.id] = (it.type, o)
            o = c[1]
            o.item = it
            o.rgb = self.colour(it)
            o.hit = 1.0 if shot.hit(it, t) else 0.0
            o.world = it.pose(t)
            out.append(o)
        if self.g.missile_bp is not None:
            for n, (pos, m, who) in enumerate(shot.flights(t)):
                if n == len(self.flying):
                    self.flying.append(game.Obj(self.g.missile_bp, "pmissile", 0.0, 0.0, 0.0))
                o = self.flying[n]
                o.item = it = shot.get(who)
                o.rgb = cockpit.laser_rgb(it.missile) if it is not None else None
                if o.rgb is None and it is not None and it.film is not None:
                    o.rgb = self.colour(it)
                o.world = (pos, m)
                out.append(o)
        return [o for o in out if not self._behind(o.world[0])]

    def _dust(self, cam):
        """The stardust, all of it round the camera at once however far that has jumped."""
        for p in self.dust:
            for i in (0, 1, 2):
                p[i] = cam.pos[i] + (p[i] - cam.pos[i] + sv.DUST_R) % (2 * sv.DUST_R) - sv.DUST_R
        return sv.Scene._dust(self, cam)

    def _stars(self, cam, hw, hh):
        """The distant stars, but not in front of the planet or the sun."""
        discs = []
        for g, r in self.globes:
            x, y, z = to_cam(cam, g)
            d = math.hypot(x, y, z)
            if d > r:
                discs.append((x / d, y / d, z / d, math.sqrt(1.0 - (r / d) ** 2)))
        out = sv.Scene._stars(self, cam, hw, hh)
        for a, b, c, k in discs:
            out = [p for p in out if p[0] * a + p[1] * b + p[2] * c < k * math.hypot(*p)]
        return out

    def _behind(self, p):
        """The planet or sun is between the camera and p (they are drawn before everything)."""
        c = self.cam.pos
        d = math.dist(c, p)
        for g, r in self.globes:
            if d < 1 or math.dist(c, g) <= r:
                continue
            k = sum((g[i] - c[i]) * (p[i] - c[i]) for i in (0, 1, 2)) / d
            if 0 < k < d and math.dist(c, g) ** 2 - k * k < r * r:
                return True
        return False

    def _globes(self, cam):
        """The planet and sun as the game's Space, in the camera's frame (None: neither)."""
        found = self.balls = {i.type: i for i in self.shot.items if i.type in GLOBES}
        if not found:
            return None
        sp = game.Space(None, 1.0, None)
        sp.pz = sp.sz = -1e9        # one that isn't there: far behind
        sp.sr = 1.0
        for name, it in found.items():
            x, y, z = to_cam(cam, it.at(self.t))
            if name == "PLANET":
                sp.px, sp.py, sp.pz, sp.pr = x, y, z, self.types.radius(it)
                sp.planet = it.paint or 0
            else:
                sp.sx, sp.sy, sp.sz, sp.sr = x, y, z, self.types.radius(it)
                sp.sun = 2 if it.paint is None else it.paint
        return sp

    def render(self, surf, cam, t):
        """The shot at frame t from cam, filling surf."""
        self.t, self.cam = t, cam
        sun = next((i for i in self.shot.items if i.type == "SUN"), None)
        self.light = LIGHT if sun is None else game._unit(*(a - b for a, b in zip(sun.at(t), cam.pos)))
        w, h = surf.get_size()
        s = h / 240.0
        ctx = Ctx(surf, s / SUB)
        ctx.hd = True
        ctx.line_k = max(1.0 / 1.5, s * sv.HD_LINE_K)
        old = (cockpit.FOCAL, cockpit.IFOCAL, cockpit.VIEW_HW, cockpit.VIEW_HH, cockpit._draw_obj, cockpit._globe)
        cockpit.FOCAL, cockpit.IFOCAL = old[0] * SUB, old[1] * SUB
        self.g.space = self._globes(cam)
        self._plain, self._ball = old[4], old[5]
        cockpit._draw_obj, cockpit._globe = self._draw_obj, self._draw_globe
        try:
            self.draw(ctx, cam, int(math.ceil(w / s / 2 * SUB)), 120 * SUB)
        finally:
            cockpit.FOCAL, cockpit.IFOCAL, cockpit.VIEW_HW, cockpit.VIEW_HH, \
                cockpit._draw_obj, cockpit._globe = old

    # ---- colour fill ----------------------------------------------------------------------
    def _draw_obj(self, ctx, g, o):
        """cockpit._draw_obj, with the colour fill for the things that have it."""
        if o.item is None or not self.shot.filled(o.item):
            self._plain(ctx, g, o)
            return
        ck = cockpit
        old = (ck.SOLID_SHIPS, ck.FILL_RINGS, ck.FILL_TINT)
        ck.SOLID_SHIPS = ck.FILL_RINGS = True
        ck.FILL_TINT = (FILL_DARK + FILL_LIGHT) / 2
        ck._OK[0] = None                # (still None after: off the screen, or only a dot)
        try:
            self._plain(ctx, g, o)      # (its outline filled, and its corners on the screen)
            near = getattr(o, "rock_r", 0) and int(o.z) < o.bp.isize
            if ck._OK[0] is not None and not near and o.bp.name != "RING" \
                    and o.bp.isize * ck.IFOCAL // int(o.z) >= SHADE_MIN * SUB:
                self._draw_faces(ctx, o)
        finally:
            ck.SOLID_SHIPS, ck.FILL_RINGS, ck.FILL_TINT = old

    def _draw_faces(self, ctx, o):
        """Each face towards us in its own shade, then the lines again. The corners on the screen
        and which faces show are the cockpit's, left from drawing it just now."""
        ck, bp, m = cockpit, o.bp, o.m
        col = ck.RED if o.hit > 0 else o.rgb or ck.COLOUR[o.kind]
        c = self.cam.m
        light = [sum(self.light[i] * c[r + i] for i in (0, 1, 2)) for r in (0, 3, 6)]
        z, vis = ck._PZ, ck._VIS
        shown = []
        for vs, n, v in zip(faces(bp), bp.normals, range(len(bp.normals))):
            if vs is None or not vis[v]:
                continue
            w = game._unit(*(n[0] * m[i] + n[1] * m[3 + i] + n[2] * m[6 + i] for i in (0, 1, 2)))
            k = FILL_DARK + FILL_LIGHT * max(0.0, sum(a * b for a, b in zip(w, light)))
            shown.append((sum(z[i] for i in vs) / len(vs), vs, tuple(k * a for a in col)))
        shown.sort(key=lambda f: -f[0])     # (far ones first: not every shape is convex)
        if not bp.parts:
            ck.FILL_TINT = 1.0
            for _, vs, rgb in shown:
                ck._fill_hull(ctx, vs, rgb)
            ck.draw_ship(ctx, o, o.rgb, ck.WIRE_MIN, False)
            return
        for vs, es, _ in sorted(bp.parts, key=lambda p: -sum(z[v] for v in p[0]) / len(p[0])):
            ck.FILL_TINT = FILL_DARK
            ck._fill_hull(ctx, vs, col)
            ck.FILL_TINT = 1.0
            has = set(vs)
            for _, f, rgb in shown:
                if has.issuperset(f):
                    ck._fill_hull(ctx, f, rgb)
            ctx.rgb(*col)
            ctx.begin_path()
            for e in es:
                a, b, f1, f2 = bp.edges[e]
                if (vis[f1] or vis[f2]) and ck._OK[a] and ck._OK[b]:
                    ck._line(ctx, ck._PX[a], ck._PY[a], ck._PX[b], ck._PY[b])
            ctx.stroke()

    def _draw_globe(self, ctx, x, y, z, r, fill, edge=None):
        """cockpit._globe: only the outline of a planet or sun with its fill off."""
        it = self.balls.get("SUN" if edge is None else "PLANET")
        if it is not None and not self.shot.filled(it):
            fill, edge = (0, 0, 0), edge or fill
        self._ball(ctx, x, y, z, r, fill, edge)

    # ---- what Scene.draw asks for ---------------------------------------------------------
    def _draw_beams(self, ctx, cam_p, skip=None):
        shot, t = self.shot, self.t
        lines, firing = [], []
        self.segs = []
        for it, _, view, far, e in shot.beaming(t):
            p, m = it.pose(t)
            ctx.line_width = 2.5
            ctx.rgb(*self.laser_colour(it))
            if self.inside == (it, view):       # your own, as the game draws it: from both sides
                ctx.begin_path()                # to the crosshair
                for side in (-60, 60):
                    ctx.move_to(side * SUB, 125 * SUB)
                    ctx.line_to(0.0, 0.0)
                ctx.stroke()
                self.segs.append((e, None, None))
                continue
            way = netplay.view_dir(m, view)     # from outside: down the line of its sight
            side, _, nose = photo_shot.box(self.types.bp(it))
            out = (nose[1], -nose[0], -side[0], side[1])[view]
            edge, end = (tuple(p[i] + way[i] * d for i in (0, 1, 2)) for d in (out, max(far, out)))
            ctx.begin_path()
            self._line(ctx, p, end)
            ctx.stroke()
            self.segs.append((e, edge, end))        # (selected, it is marked from the hull on)
            firing.append(it)
            lines.append((self._cam_point(*p), self._cam_point(*end)))
        ctx.line_width = 1.5
        if lines:
            self._cover(ctx, lines, firing)

    def _cover(self, ctx, lines, firing):
        """A beam is from the middle of its ship and under it: the ships firing are drawn again,
        over the beams, and whatever is nearer than a beam that crosses it; then everything
        nearer than those, to keep the order."""
        again = False
        for o in self.g.objs:       # (far to near)
            again = again or (o.kind != "pmissile" and any(o.item is i for i in firing)) \
                or any(self._crossed(o, a, b) for a, b in lines)
            if again:
                self._draw_obj(ctx, self.g, o)

    @staticmethod
    def _crossed(o, a, b):
        """The beam a-b (the camera's frame) passes behind o on the screen."""
        near = cockpit.NEAR
        if o.z < near or (a[2] < near and b[2] < near):
            return False
        if a[2] < near or b[2] < near:
            cut = lerp(a, b, (near - a[2]) / (b[2] - a[2]))
            a, b = (cut, b) if a[2] < near else (a, cut)
        ax, ay, bx, by = a[0] / a[2], a[1] / a[2], b[0] / b[2], b[1] / b[2]
        ox, oy = o.x / o.z, o.y / o.z
        dx, dy = bx - ax, by - ay
        n = dx * dx + dy * dy
        k = min(1.0, max(0.0, ((ox - ax) * dx + (oy - ay) * dy) / n)) if n > 1e-12 else 0.0
        if math.hypot(ax + dx * k - ox, ay + dy * k - oy) > o.bp.size / o.z:
            return False
        z = 1.0 / (1.0 / a[2] + (1.0 / b[2] - 1.0 / a[2]) * k)      # how far off it is there
        return z > o.z + 1.0

    def _sync_booms(self):
        pass

    def _draw_booms(self, ctx):
        focal = cockpit.FOCAL
        for age, pos, parts in self.shot.explosions(self.t):
            if self._behind(pos):
                continue
            fade = 1.0 - age / BOOM_LIFE
            ctx.rgb(1, 0.5 + 0.5 * fade, 0.2 * fade)
            for v in parts:
                x, y, z = self._cam_point(*(pos[i] + v[i] * age for i in (0, 1, 2)))
                if z > cockpit.NEAR:
                    r = min(2.0 * SUB, max(0.8 * SUB, 6.0 * focal / z))
                    ctx.rectangle(x * focal / z - r / 2, -y * focal / z - r / 2, r, r).fill()


def to_cam(cam, p):
    """A point of the world in the camera's frame (across, up, ahead)."""
    d = [p[i] - cam.pos[i] for i in (0, 1, 2)]
    return tuple(sum(d[i] * cam.m[r + i] for i in (0, 1, 2)) for r in (0, 3, 6))


def shots_dir(data):
    """~/Pictures/Ace Commander, as the game's screenshots, or the data folder's shots."""
    pics = os.path.join(os.path.expanduser("~"), "Pictures")
    d = os.path.join(pics, "Ace Commander") if os.path.isdir(pics) else os.path.join(data, "shots")
    os.makedirs(d, exist_ok=True)
    return d


class Button:
    """One thing to click: where it is (the 240-line canvas), what it says and does."""

    def __init__(self, x, y, w, h, label, do=None, rgb=None, on=False, align=0, size=6.2):
        self.x, self.y, self.w, self.h = x, y, w, h     # (its top left)
        self.label, self.do, self.rgb, self.on = label, do, rgb, on     # (do None: only words)
        self.align, self.size = align, size
        self.hold = None            # done with the seconds gone by, for as long as it is held down

    def has(self, x, y):
        return self.do is not None and self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    def draw(self, ctx):
        if self.rgb is not None:            # a colour to pick
            if self.on:
                ctx.rgb(1, 1, 1).rectangle(self.x - 1, self.y - 1, self.w + 2, self.h + 2).fill()
            ctx.rgb(*self.rgb).rectangle(self.x, self.y, self.w, self.h).fill()
            return
        if self.do is not None:
            ctx.rgb(*((0.12, 0.42, 0.6) if self.on else (0.12, 0.14, 0.24)))
            ctx.rectangle(self.x, self.y, self.w, self.h).fill()
        size = min(self.size, self.w * 1.35 / max(1, len(self.label)))
        x = self.x + (self.w / 2.0 if self.align == 0 else 2 if self.align < 0 else self.w - 2)
        cockpit.text(ctx, self.label, x, self.y + self.h / 2.0, size,
                     cockpit.WHITE if self.do is not None else (0.7, 0.7, 0.75), self.align)


class Photo:
    """The window: spectate_view.loop's view (key, mouse, step, draw, finish)."""

    name = "photo mode"

    def __init__(self, ships, window, path, data, film=None):
        self.window = window
        self.home = path            # where your own shot is kept
        self.data = data
        self.ships = ships
        self.full = False
        self.mods = 0
        self.pads = {}              # game pads (spectate_view.loop)
        self.held = pygame.key.get_pressed      # (the tests give their own)
        self.panel = True
        self.note, self.note_t = "", 0.0
        self.esc_t = 0.0
        self.rep_t = REPEAT_WAIT
        self.last_photo = None
        self._ctx = None
        if not (film and self.open(film)):
            self.open(None)

    # ---- opening and keeping it -----------------------------------------------------------
    def open(self, film):
        """Your own shot (None) or a recorded game. False if it can't be played."""
        scene = PhotoScene(self.ships)
        path = self.home
        if film is not None:
            try:
                scene.shot.film = Film(film, scene.shot)
                scene.shot.film.read(upto=0)
            except (OSError, ValueError, KeyError) as e:
                print("photo mode: can't play %s: %s" % (film, e), flush=True)
                self.say("CAN'T PLAY IT: %s" % str(e).upper()[:70], 6.0)
                return False
            stem = os.path.splitext(os.path.basename(film))[0]
            path = os.path.join(self.data, "photo-%s.json" % stem)
        self.path = path
        self.scene, self.shot, self.types = scene, scene.shot, scene.types
        self.cam = sv.Camera()
        self.view = "free"          # whose eyes: "free", "chase", or 0-3, the selected one's own
        self.t = 0.0
        self.play = 0               # 1 forwards, -1 backwards, 0 paused
        self.rate = FULL
        self.sel = None             # the selected Item
        self.focus = (0.0, 0.0, 0.0)
        self.mode = None            # "add", "type", "games", "target", "help"
        self.pick = 0               # the list's line
        self.undos = []
        self.redos, self.undone = [], None      # what was undone, and the shot as it was left then
        self.shot_sel = None        # the laser, missile or explosion selected: its event
        self.history, self.page = False, 0
        self.drag = None            # "move", "orbit", "bar"
        self.holding = None         # the button held down: what it does
        self.placing = False        # the MOVE / TURN buttons are up
        self.drag_turns = False     # a drag turns it, instead of moving it
        self.fly = False            # flying the selected one
        self.fly_wait = False       # until a control is touched
        self.fly_speed = 0.0
        if not self._read():
            if film is None:
                self.starter()
                self.mode = "help"
            else:
                self.shot.film.read(upto=min(FPS, self.shot.end))
                self._frame_film()
        return True

    def _read(self):
        try:
            with open(self.path) as f:
                d = json.load(f)
        except OSError:
            return False
        except ValueError:
            d = None
        try:
            self.shot.load(d)
            c = sv.Camera()
            it = Item(0, "", d["cam"][0], d["cam"][1])
            c.pos, c.m = tuple(it.pos), it.m
            game._ortho(c.m)
            self.cam = c
            self.focus = self._ahead(1500.0)
            return True
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            try:                    # not one of ours, or damaged: kept, out of the way
                os.replace(self.path, self.path + ".bad")
            except OSError:
                pass
            self.shot.load({"items": [], "events": []})
            return False

    def save(self):
        d = self.shot.data()
        d["cam"] = [list(self.cam.pos), list(self.cam.m)]
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(d, f)
            os.replace(tmp, self.path)
        except OSError as e:
            self.say("NOT SAVED: %s" % e)

    finish = save                   # (spectate_view.loop, on leaving)

    def _frame_film(self):
        """A recorded game just opened: behind the first ship seen, or looking at the middle."""
        self.cam.pos = (1500.0, 900.0, -4000.0)
        self.look_at((0.0, 0.0, 0.0))
        it = next((i for i in self.shot.items if i.name and self.types.kind(i) == "ship"), None)
        if it is not None:
            self.sel, self.view = it, "chase"

    def starter(self):
        """A shot to begin with: one ship behind another, over a planet (a recorded game: as it
        was, with nothing added)."""
        self.shot.load({"items": [], "events": []})
        self.t, self.play = 0.0, 0
        if self.shot.film is not None:
            self._frame_film()
            return
        have = [n for n in self.types.names if self.types.all[n][1] == "ship"]

        def ship(*names):
            return next((n for n in names if n in have), have[0])
        ahead = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
        me = self.shot.add(ship("COBRA MK III"), (0, 0, 0), ahead, speed=10, paint=0)
        it = self.shot.add(ship("SIDEWINDER", "MAMBA"), (250, 120, 1500), ahead, speed=10)
        spin(it.m, 0, 1, 0.5)
        me.target = it.id
        self.shot.add("PLANET", (-14000, -9000, 60000), ahead)
        self.sel, self.view = me, "free"
        self.cam.pos, self.cam.m = (420.0, 260.0, -700.0), list(ahead)
        self.look_at((60, 20, 400))
        self.focus = tuple(me.pos)

    def remember(self):
        """Before a change: what Ctrl + Z goes back to."""
        d = json.dumps(self.shot.data())
        if not self.undos or self.undos[-1] != d:
            self.undos.append(d)
            del self.undos[:-100]

    def undo(self):
        now = json.dumps(self.shot.data())
        while self.undos and self.undos[-1] == now:
            self.undos.pop()
        if not self.undos:
            self.say("NOTHING TO UNDO")
            return
        if now != self.undone:
            self.redos = []
        self.redos.append(now)
        self.undone = self.undos.pop()
        self._back_to(self.undone)
        self.say("UNDONE")

    def redo(self):
        """Put back what was undone last, if nothing has been changed since."""
        now = json.dumps(self.shot.data())
        if not self.redos or now != self.undone:
            self.redos = []
            self.say("NOTHING TO REDO")
            return
        self.undos.append(now)
        self.undone = self.redos.pop()
        self._back_to(self.undone)
        self.say("REDONE")

    def _back_to(self, d):
        self.shot.load(json.loads(d))
        self.shot_sel = None
        self.sel = self.shot.get(self.sel.id) if self.sel is not None else None
        if self.sel is None or self.sel.gone:
            self.sel, self.view = None, "free"

    def say(self, s, seconds=2.5):
        self.note, self.note_t = s, seconds

    def called(self, it):
        """What to call it: its type, with its player's name in a recorded game."""
        title = self.types.title(it)
        return "%s (%s)" % (it.name, title) if it.name else title

    # ---- the camera -----------------------------------------------------------------------
    def _ahead(self, d):
        return tuple(self.cam.pos[i] + self.cam.m[6 + i] * d for i in (0, 1, 2))

    def look_at(self, p):
        n = game._unit(*(p[i] - self.cam.pos[i] for i in (0, 1, 2)))
        m = self.cam.m
        m[6], m[7], m[8] = n
        game._ortho(m)              # (the roof kept as near as it can be)
        self.focus = tuple(p)

    def set_view(self, v):
        """See from the selected one: "chase" or 0-3 (front, rear, left, right); "free": from
        where the camera is."""
        if v != "free":
            if self.sel is None:
                self.say("CLICK A SHIP FIRST")
                return
            if self.types.kind(self.sel) == "globe":
                self.say("NOT FROM A " + self.types.title(self.sel))
                return
        self.view = v
        self.place_camera()

    def place_camera(self):
        """Put the camera where the view is from, as things are at frame t: only from that, so
        it is the same played either way."""
        it = self.sel
        if self.view != "free" and it is None:
            self.view = "free"
        self.scene.inside = None
        if self.view == "free":
            return
        self.shot.bake(self.t)
        t = self.shot.died(it, self.t) or self.t       # (destroyed: from where it was)
        p, m = it.pose(t)
        if self.view == "chase":
            r = max(100.0, self.types.radius(it))
            back = it.axes(max(0.0, t - CHASE_LAG))
            self.cam.pos = tuple(p[i] - back[6 + i] * r * 3.5 + back[3 + i] * r * 1.1 for i in (0, 1, 2))
            self.cam.m = list(back)
            self.look_at(tuple(p[i] + m[6 + i] * r * 4 for i in (0, 1, 2)))
        else:
            side, nose = m[0:3], m[6:9]
            across = {0: side, 1: [-v for v in side], 2: nose, 3: [-v for v in nose]}[self.view]
            self.cam.pos = p
            self.cam.m = list(across) + list(m[3:6]) + list(netplay.view_dir(m, self.view))
            game._ortho(self.cam.m)
            self.scene.inside = (it, self.view)
        self.focus = p

    def _pivot(self):
        """What the camera goes round: the selected one, as long as it is there to see."""
        self.shot.bake(self.t)
        if self.sel is not None and self.shot.alive(self.sel, self.t):
            self.focus = self.sel.at(self.t)
        return self.focus

    def orbit(self, dx, dy):
        self.view = "free"
        f = self._pivot()
        a, b, c = to_cam(self.cam, f)
        m = self.cam.m
        spin(m, 2, 0, dx)
        spin(m, 2, 1, dy)
        game._ortho(m)
        self.cam.pos = tuple(f[i] - m[i] * a - m[3 + i] * b - m[6 + i] * c for i in (0, 1, 2))

    def zoom(self, k):
        self.view = "free"
        f = self._pivot()
        d = math.dist(f, self.cam.pos)
        near = self.types.radius(self.sel) * 1.2 if self.sel is not None else 50.0
        if k > 0:
            go = min(d * 0.12 * k, max(0.0, d - near))
        else:
            go = max(20.0, d * 0.12) * k
        self.cam.pos = self._ahead(go)

    # ---- where things are on the window ----------------------------------------------------
    def _s(self):
        return self.window.get_height() / 240.0

    def _hw(self):
        return self.window.get_width() / self._s() / 2.0

    def _canvas(self, pos):
        """A point of the window on the 240-line canvas."""
        s = self._s()
        w, h = self.window.get_size()
        return (pos[0] - w / 2.0) / s, (pos[1] - h / 2.0) / s

    def _screen(self, p):
        """A point of the world on the window, with how far ahead it is; None behind."""
        x, y, z = to_cam(self.cam, p)
        if z < cockpit.NEAR:
            return None
        k = cockpit.FOCAL * self._s() / z
        w, h = self.window.get_size()
        return w / 2.0 + x * k, h / 2.0 - y * k, z

    def find(self, pos):
        """The Item at a point of the window: the smallest-looking there, so a ship in front
        of a station or a planet is the one."""
        best = None
        self.shot.bake(self.t)
        for it in self.shot.items:
            if (it is self.sel and self.scene.inside) or not self.shot.alive(it, self.t):
                continue
            q = self._screen(it.at(self.t))
            if q is None:
                continue
            r = max(10.0, self.types.radius(it) * cockpit.FOCAL * self._s() / q[2])
            if math.hypot(q[0] - pos[0], q[1] - pos[1]) <= r and (best is None or r < best[0]):
                best = (r, it)
        return best[1] if best else None

    def _bar(self):
        w, h = self.window.get_size()
        s = self._s()
        return pygame.Rect(round(12 * s), round(h - 14 * s), round(w - 24 * s), max(4, round(5 * s)))

    def _go(self, t):
        """To frame t, as far as a recorded game has been read."""
        last = self.shot.ready()
        if t > last and last < self.shot.end:
            self.say("STILL READING THE GAME")
        self.t = float(min(last, max(0, t)))

    def _to_bar(self, x):
        b = self._bar()
        self.play = 0
        self._go(round(min(1.0, max(0.0, (x - b.x) / b.w)) * self.shot.end))

    # ---- changing things ------------------------------------------------------------------
    def _mine(self, it):
        """It can be moved and flown: not one of a recorded game's."""
        if it.film is None:
            return True
        self.say("RECORDED: IT FLIES AS IT DID   B: A COPY YOU CAN FLY")
        return False

    def add(self, type):
        have = next((i for i in self.shot.items if i.type == type and type in GLOBES), None)
        if have is not None:
            self.sel = have
            self.say("ONE %s AT A TIME: SELECTED IT" % type)
            return
        self.remember()
        m = self.cam.m
        side_on = [-m[6], -m[7], -m[8], m[3], m[4], m[5], m[0], m[1], m[2]]     # nose to the right
        it = self.shot.add(type, (0, 0, 0), side_on)
        r = self.types.radius(it)
        it.put(self.t, self._ahead(r * 4.0 if type in GLOBES else 300.0 + r * 5))
        self.sel, self.view = it, "free"
        self.placing, self.drag_turns = True, False
        self.say("ADDED %s   DRAG IT, OR USE THE BUTTONS" % self.types.title(it))

    def set_type(self, name):
        """Make the selected one another type, where it is."""
        it = self.sel
        if it.type in GLOBES or name in GLOBES:
            self.say("ONLY SHIPS AND OBJECTS CHANGE TYPE")
            return
        if it.film is not None:
            self.say("RECORDED: ITS TYPE IS THE PLAYER'S")
            return
        self.remember()
        it.type = name
        self.shot.changed()         # (its size, so what hits it, is another)

    def next_type(self, way):
        names = [n for n in self.types.names if n not in GLOBES]
        i = names.index(self.sel.type) + way if self.sel.type in names else 0
        self.set_type(names[i % len(names)] if self.sel.type not in GLOBES else self.sel.type)

    def stand_back(self):
        """Out of the chase view, the camera staying where it is: it goes and turns with the ship,
        so moving or turning the ship wouldn't show."""
        if self.view == "chase":
            self.place_camera()
            self.view = "free"
            self.say("CAMERA LEFT HERE   C: BEHIND IT AGAIN")

    def nudge(self, x, y, z):
        """Move the selected one across, up and away, as seen; 1 is as far as it is from here."""
        it = self.sel
        self.stand_back()
        p, m = it.at(self.t), self.cam.m
        d = max(self.types.radius(it) * 3, math.dist(p, self.cam.pos))
        if z < 0 and self.view == "free":       # (not into the camera)
            z = -min(-z, max(0.0, (to_cam(self.cam, p)[2] - self.types.radius(it) - 60.0) / d))
        it.put(self.t, tuple(p[i] + d * (x * m[i] + y * m[3 + i] + z * m[6 + i]) for i in (0, 1, 2)))
        self.shot.changed()

    def level(self):
        """Point the selected one as things in the world do: level, its nose ahead."""
        self.remember()
        self.stand_back()
        self.sel.aim(self.t, [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0])
        self.shot.changed()

    def _place_it(self):
        self.placing = not self.placing

    def _turns(self, on):
        self.drag_turns = on

    def turn(self, i, j, a):
        """Turn the selected one where it is now."""
        it = self.sel
        self.stand_back()
        m = list(it.axes(self.t))
        spin(m, i, j, a)
        it.aim(self.t, m)
        self.shot.changed()

    def face(self):
        it, to = self.sel, self.shot.get(self.sel.target)
        if to is None:
            self.say("NO TARGET: PRESS T, THEN CLICK ONE")
            return
        if not self._mine(it):
            return
        self.remember()
        p, q = it.at(self.t), to.at(self.t)
        m = list(it.axes(self.t))
        m[6], m[7], m[8] = game._unit(*(q[i] - p[i] for i in (0, 1, 2)))
        it.aim(self.t, m)
        self.shot.changed()

    def set_speed(self, d):
        it = self.sel
        if not self._mine(it):
            return
        if it.runs:
            self.say("ITS SPEED IS AS YOU FLEW IT")
            return
        i = min(range(len(SPEEDS)), key=lambda k: abs(SPEEDS[k] - it.speed))
        p = it.at(self.t)
        self.remember()
        it.speed = float(SPEEDS[min(len(SPEEDS) - 1, max(0, i + d))])
        it.put(self.t, p)
        self.shot.changed()
        self.say("SPEED %d" % it.speed)

    def _paints(self, it):
        return {"PLANET": [c[1] for c in cockpit.PLANET_COLOURS], "SUN": cockpit.SUN_COLOURS}.get(
            it.type) or [c[1] for c in cockpit.SHIP_COLOURS]

    def paint(self, what="paint", k="next"):
        """Colour the selected one ("paint"), its laser or its missiles: number k (None: its
        own), or the next."""
        it = self.sel
        self.remember()
        if k == "next":
            n = getattr(it, what)
            k = 0 if n is None else n + 1
            k = k if k < len(self._paints(it)) else None
        setattr(it, what, k)

    def toggle_fill(self):
        self.remember()
        self.sel.fill = not self.shot.filled(self.sel)

    def toggle_fills(self):
        """The colour fill of every ship and object, all together (not the planet and sun)."""
        self.remember()
        its = [i for i in self.shot.items if self.types.kind(i) != "globe"]
        on = not all(self.shot.filled(i) for i in its) if its else not self.shot.fill
        self.shot.fill = on
        for i in its:
            i.fill = None
        self.say("COLOUR FILL " + ("ON" if on else "OFF"))

    def fire(self, what, deadly):
        it = self.sel
        self.shot.bake(self.t)
        f = int(round(self.t))
        if not self.shot.alive(it, f):
            self.say("IT IS DESTROYED BY NOW")
            return
        if what == "boom" and self.types.kind(it) in FIXED:
            self.say("THAT CAN'T BE DESTROYED")
            return
        if self.types.kind(it) == "globe":
            self.say("NOT FROM A " + self.types.title(it))
            return
        self.remember()
        view = self.view if what == "laser" and self.view in (1, 2, 3) else 0
        self.shot.fire(f, what, it, deadly, it.target if what == "missile" else None, view)
        how = {"laser": "LASER", "missile": "MISSILE AWAY", "boom": "DESTROYED"}[what]
        if what == "laser":
            self.shot.bake(f)
            to = next((to for i, to, _, _, _ in self.shot.beaming(f) if i is it), None)
            how += ": HITS " + self.called(to) if to is not None else ": MISSES"
        tip = "SPACE: PLAY"
        if "MISSES" in how and it.target is not None and not view and it.film is None:
            tip = "Y: FACE ITS TARGET"
        self.say(how + " AT FRAME %d" % f + ("" if self.play else "   " + tip))

    def take_back(self):
        """Undo the last thing fired, by when it was fired."""
        if self.shot.events:
            self.remember()
            _, what = self.shot.events[-1][:2]
            f = self.shot.events.pop()[0]
            self.shot.changed()
            self.say("TOOK BACK THE %s AT FRAME %d" % ({"boom": "EXPLOSION"}.get(what, what.upper()), f))

    # ---- the history: what was fired -------------------------------------------------------
    def picked(self):
        """The selected laser, missile or explosion (its event), if it is still in the shot."""
        if not any(e is self.shot_sel for e in self.shot.events):
            self.shot_sel = None
        return self.shot_sel

    def pick_shot(self, e, go=False):
        """Select an event, with the ship that fired it; go: to its frame."""
        self.shot_sel = e
        it = self.shot.get(e[2])
        if it is not self.sel:
            self.sel = it
            if self.types.kind(it) == "globe":
                self.view = "free"
        if go:
            self.play = 0
            self._go(e[0])

    def remove_shot(self, e):
        self.remember()
        self.shot.events = [o for o in self.shot.events if o is not e]
        self.shot.changed()
        self.shot_sel = None
        self.say("REMOVED THE %s AT FRAME %d" % ({"boom": "EXPLOSION"}.get(e[1], e[1].upper()), e[0]))

    def remove(self):
        """REMOVE and Delete: the laser or missile selected, else the thing."""
        if self.picked() is not None:
            self.remove_shot(self.shot_sel)
        elif self.sel is not None:
            self.delete()

    def about(self, e):
        """An event in words, for the history."""
        fired, to = self.shot.result(e)
        who = self.called(self.shot.get(e[2]))
        if e[1] == "boom":
            return who + " DESTROYED"
        s = "%s %s" % (who, e[1].upper())
        if not fired:
            return s + ": NOT FIRED"
        if to is None:
            return s + (": MISS" if e[1] == "laser" else "")
        return s + (": HITS " if e[1] == "laser" else " AT ") + self.called(to)

    def _shot_at(self, pos):
        """The event of the beam or missile drawn at a point of the window, or None."""
        s, best = self._s(), None
        w, h = self.window.get_size()
        near = 4 * s

        def gap(a, b):
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = dx * dx + dy * dy
            k = min(1.0, max(0.0, ((pos[0] - a[0]) * dx + (pos[1] - a[1]) * dy) / n)) if n else 0.0
            return math.hypot(a[0] + dx * k - pos[0], a[1] + dy * k - pos[1])
        for e, a, b in self._lines():
            d = gap(a, b)
            if d <= near:
                near, best = d, e
        for (f0, path, _), e in zip(self.shot.missiles, self.shot.fired):
            i = int(self.t) - f0
            q = self._screen(path[i][0]) if 0 <= i < len(path) else None
            if q is not None and math.hypot(q[0] - pos[0], q[1] - pos[1]) <= 6 * s:
                return e
        return best

    def _lines(self):
        """The beams last drawn that can be selected, on the window: (event, from, to)."""
        s = self._s()
        w, h = self.window.get_size()
        for e, p, end in self.scene.segs:
            if e is None:
                continue
            if p is None:                   # (from inside: the two to the crosshair)
                for x in (-60, 60):
                    yield e, (w / 2.0 + x * s, h / 2.0 + 125 * s), (w / 2.0, h / 2.0)
                continue
            a, b = to_cam(self.cam, p), to_cam(self.cam, end)
            near = cockpit.NEAR
            if a[2] < near and b[2] < near:
                continue
            if a[2] < near or b[2] < near:
                cut = lerp(a, b, (near - a[2]) / (b[2] - a[2]))
                a, b = (cut, b) if a[2] < near else (a, cut)
            k = cockpit.FOCAL * s
            yield (e,) + tuple((w / 2.0 + c[0] * k / c[2], h / 2.0 - c[1] * k / c[2]) for c in (a, b))

    ROWS = 11

    def _history(self):
        """The history's buttons, down the left side."""
        es = self.shot.events
        x, y = 4 - self._hw(), -71
        w = min(136.0, 2 * self._hw() - self.WIDE - 14)
        pages = max(1, -(-len(es) // self.ROWS))
        self.page = min(pages - 1, max(0, self.page))
        out = [Button(x, y, w, 10, "HISTORY: %s" % ("%d FIRED" % len(es) if es else "NOTHING FIRED YET"))]
        for e in es[self.page * self.ROWS:(self.page + 1) * self.ROWS]:
            y += 11
            on = e is self.shot_sel
            out.append(Button(x, y, 20, 10, str(e[0]), lambda e=e: self.pick_shot(e, True), on=on, size=5.6))
            out.append(Button(x + 20, y, w - 32, 10, self.about(e), lambda e=e: self.pick_shot(e, True), on=on,
                              align=-1, size=4.9))
            out.append(Button(x + w - 11, y, 11, 10, "X", lambda e=e: self.remove_shot(e)))
        if pages > 1:
            y += 11
            out.append(Button(x, y, 38, 10, "EARLIER", lambda: self._turn_page(-1)))
            out.append(Button(x + 40, y, w - 80, 10, "PAGE %d OF %d" % (self.page + 1, pages)))
            out.append(Button(x + w - 38, y, 38, 10, "LATER", lambda: self._turn_page(1)))
        return out

    def _turn_page(self, d):
        self.page += d

    def show_history(self):
        self.history = not self.history
        self.page = max(0, len(self.shot.events) - 1) // self.ROWS     # (the latest)

    def copy(self):
        it = self.sel
        if it.type in GLOBES:
            self.say("ONE %s AT A TIME" % it.type)
            return
        self.remember()
        p, m = it.pose(self.t)
        new = self.shot.add(it.type, (0, 0, 0), it.m if it.film is None else m, speed=it.speed_at(self.t)
                            if it.film is not None else it.speed, paint=it.paint, target=it.target,
                            laser=it.laser, missile=it.missile, fill=it.fill, runs=it.runs)
        r = self.types.radius(it) * 2.5
        new.put(self.t, tuple(p[i] + self.cam.m[i] * r for i in (0, 1, 2)))
        self.sel = new
        self.say("COPIED")

    def delete(self):
        self.land()
        self.remember()
        self.shot.remove(self.sel)
        self.sel, self.view = None, "free"

    def unfly(self):
        """Forget how the selected one was flown: straight on, from as it is now."""
        it = self.sel
        self.remember()
        (p, m), it.speed = it.pose(self.t), it.speed_at(self.t)
        it.cut(0)
        it.runs = []
        it.aim(self.t, list(m))
        it.put(self.t, p)
        self.shot.changed()
        self.say("FLIGHT CLEARED: STRAIGHT ON")

    # ---- flying ---------------------------------------------------------------------------
    def take(self):
        """Take the selected one's controls, from this frame on."""
        it = self.sel
        if it is None:
            self.say("CLICK A SHIP FIRST")
            return
        if self.types.kind(it) == "globe":
            self.say("YOU CAN'T FLY A " + self.types.title(it))
            return
        if not self._mine(it):
            return
        f = int(math.ceil(self.t))
        self.shot.bake(f)
        if not self.shot.alive(it, f):
            self.say("IT IS DESTROYED BY NOW")
            return
        if f >= self.shot.ready():
            self.say("THE END OF THE SHOT: GO BACK TO FLY")
            return
        self.remember()
        if it.flown() > f:          # flown past here before: that flight and its shots go
            n = len(self.shot.events)
            self.shot.events = [e for e in self.shot.events if e[2] != it.id or e[0] < f or e[1] == "boom"]
            if len(self.shot.events) != n or (self.shot.n or 0) > f + 1:
                self.shot.changed()
        elif (self.shot.n or 0) > f + 1:
            self.shot.changed()
        self.fly_speed = it.speed_at(f)
        it.cut(f)
        self.t, self.play = float(f), 0
        self.fly = self.fly_wait = True
        self.placing = False
        if self.view == "free":
            self.set_view("chase")

    def land(self):
        """Let go of the controls: the flight is kept."""
        if not self.fly:
            return
        self.fly = False
        it = self.sel
        for _ in range(min(COAST, END - it.flown())):
            it.push(0, 0, 0, self.fly_speed)
        self.play = 0
        self.say("FLIGHT KEPT   HOME, THEN SPACE: WATCH IT")

    def _stick(self):
        """The controls now: (pitch up, roll right, yaw right, throttle, fire), -1..1."""
        d = self.held()
        pitch = (d[pygame.K_w] or d[pygame.K_UP]) - (d[pygame.K_s] or d[pygame.K_DOWN])
        roll = (d[pygame.K_d] or d[pygame.K_RIGHT]) - (d[pygame.K_a] or d[pygame.K_LEFT])
        yaw = d[pygame.K_e] - d[pygame.K_q]
        gas = (d[pygame.K_EQUALS] or d[pygame.K_KP_PLUS]) - (d[pygame.K_MINUS] or d[pygame.K_KP_MINUS])
        fire = d[pygame.K_SPACE] or d[pygame.K_f]
        for c in list(self.pads.values()):
            try:
                ax = [c.get_axis(a) / 32768.0 for a in (
                    pygame.CONTROLLER_AXIS_LEFTY, pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_RIGHTX,
                    pygame.CONTROLLER_AXIS_TRIGGERRIGHT, pygame.CONTROLLER_AXIS_TRIGGERLEFT)]
                fire = fire or c.get_button(pygame.CONTROLLER_BUTTON_A)
            except Exception:               # (unplugged)
                continue
            ax = [v if abs(v) > DEAD_ZONE else 0.0 for v in ax]
            pitch, roll, yaw, gas = pitch - ax[0], roll + ax[1], yaw + ax[2], gas + ax[3] - ax[4]
        return tuple(max(-1.0, min(1.0, float(v))) for v in (pitch, roll, yaw, gas)) + (bool(fire),)

    def _fly(self, dt):
        """The selected one flown on by dt, at the speed the shot is playing."""
        it, shot = self.sel, self.shot
        pitch, roll, yaw, gas, fire = self._stick()
        if self.fly_wait:
            if not (pitch or roll or yaw or gas or fire):
                return
            self.fly_wait = False
        self.t = min(float(shot.ready()), self.t + RATES[self.rate] * dt * FPS)
        need = int(math.ceil(self.t))
        while it.flown() < need:
            self.fly_speed = min(TOP_SPEED, max(0.0, self.fly_speed + gas * game.THROTTLE_RATE * DT))
            it.push(pitch, roll, yaw, self.fly_speed)
        shot.bake(need)
        view = self.view if self.view in (1, 2, 3) else 0
        if fire and not any(e[1] == "laser" and e[2] == it.id and need < e[0] + photo_shot.BEAM_F
                            for e in shot.events):
            shot.fire(need + 1, "laser", it, bool(self.mods_now() & pygame.KMOD_SHIFT), None, view)
        if not shot.alive(it, need):
            self.land()
            self.say("DESTROYED")
        elif self.t >= shot.ready():
            self.land()
            self.say("THE END OF THE SHOT")

    # ---- playing --------------------------------------------------------------------------
    def step_frame(self, n):
        self.play = 0
        self._go(math.floor(self.t + 1e-6) + n if n > 0 else math.ceil(self.t - 1e-6) + n)

    def run_it(self, way):
        self.play = 0 if self.play else way
        if self.play > 0 and self.t >= self.shot.end:
            self.t = 0.0

    def set_rate(self, d):
        self.rate = min(len(RATES) - 1, max(0, self.rate + d))

    def photo(self):
        """Save the picture alone, PHOTO_H high or the window's height if that is more."""
        w, h = self.window.get_size()
        k = max(1.0, PHOTO_H / float(h))
        surf = pygame.Surface((round(w * k), round(h * k)))
        self.place_camera()
        self.scene.render(surf, self.cam, self.t)
        name = os.path.join(shots_dir(self.data), time.strftime("ace-photo-%Y%m%d-%H%M%S"))
        path, n = name + ".png", 1
        while os.path.exists(path):
            path = "%s-%d.png" % (name, n)
            n += 1
        try:
            pygame.image.save(surf, path)
        except (OSError, pygame.error) as e:
            self.say("PICTURE NOT SAVED: %s" % e)
            return None
        self.last_photo = path
        self.say("PICTURE SAVED: " + os.path.basename(path))
        return path

    # ---- the lists: what to add, what type to be, the recorded games ----------------------
    LINE, TOP, COLS = 11, -82, 3

    def show(self, mode):
        """Open a list ("add", "type", "games")."""
        self.mode, self.pick = mode, 0
        if mode == "games":
            try:
                d = replay._dir()
                paths = sorted((os.path.join(d, n) for n in os.listdir(d) if n.endswith(".acr")),
                               key=os.path.getmtime, reverse=True)[:44]
            except OSError:
                paths = []
            self.lines = [("YOUR OWN SHOT", None)] + [
                (os.path.splitext(os.path.basename(p))[0].upper().replace("_", " "), p) for p in paths]
        else:
            self.lines = [(self.types.all[n][2], n) for n in self.types.names
                          if mode == "add" or n not in GLOBES]
            if mode == "type":
                self.pick = next((i for i, l in enumerate(self.lines) if l[1] == self.sel.type), 0)

    def choose(self, i):
        mode, self.mode = self.mode, None
        what = self.lines[i][1]
        if mode == "add":
            self.add(what)
        elif mode == "type":
            self.set_type(what)
        else:
            self.save()
            self.open(what)

    @property
    def COL(self):
        return min(104.0, (2 * self._hw() - 16) / self.COLS)

    def _rows(self):
        return max(1, -(-len(self.lines) // self.COLS))

    def _place(self, i):
        rows = self._rows()
        return (i // rows - self.COLS / 2.0) * self.COL + 4, self.TOP + (i % rows) * self.LINE

    def _line_at(self, pos):
        x, y = self._canvas(pos)
        for i in range(len(self.lines)):
            a, b = self._place(i)
            if a - 3 <= x < a + self.COL - 5 and b - self.LINE / 2.0 <= y < b + self.LINE / 2.0:
                return i
        return None

    # ---- the buttons ----------------------------------------------------------------------
    WIDE = 100                      # the panel down the right side

    def buttons(self):
        """What can be clicked now, besides the shot itself: worked out for each frame."""
        out = []
        for x, w, label, do, on in (
                (-85, 36, "BACKWARDS", lambda: self.run_it(-1), self.play < 0),
                (-47, 16, "-1", lambda: self.step_frame(-1), False),
                (-29, 30, "PAUSE" if self.play else "PLAY", lambda: self.run_it(1), self.play > 0),
                (3, 16, "+1", lambda: self.step_frame(1), False),
                (21, 31, "SLOWER", lambda: self.set_rate(1), False),
                (54, 31, "FASTER", lambda: self.set_rate(-1), False)):
            if not self.fly or label in ("SLOWER", "FASTER"):
                out.append(Button(x, 81, w, 9, label, do, on=on))
        if self.history and not self.fly:
            out += self._history()
        if not self.panel:
            return out
        it, e = self.sel, self.picked()
        x0, y, w = self._hw() - self.WIDE - 3, -117, self.WIDE

        def row(*cells):            # (label, do[, on]) sharing a line
            nonlocal y
            cw = (w - 2.0 * (len(cells) - 1)) / len(cells)
            for k, c in enumerate(cells):
                out.append(Button(x0 + k * (cw + 2), y, cw, 10, c[0], c[1], on=len(c) > 2 and c[2]))
            y += 12

        def held(*cells):           # (label, what it does for some seconds) sharing a line
            row(*[(c[0], None) for c in cells])
            for b, c in zip(out[-len(cells):], cells):
                b.hold, b.do = c[1], lambda f=c[1]: f(TAP)
        if it is not None:
            globe = it.type in GLOBES
            if it.film is None and not globe:
                out.append(Button(x0, y, 12, 10, "<", lambda: self.next_type(-1)))
                out.append(Button(x0 + 14, y, w - 28, 10, self.types.title(it), lambda: self.show("type")))
                out.append(Button(x0 + w - 12, y, 12, 10, ">", lambda: self.next_type(1)))
            else:
                out.append(Button(x0, y, w, 10, self.called(it)))
            y += 12
            if it.film is None and not self.fly:
                row(("DONE" if self.placing else "MOVE / TURN", self._place_it, self.placing))
            placing = self.placing and it.film is None and not self.fly
            if placing:
                self._place_rows(row, held, it, globe)
            for label, what in () if placing else ((it.type if globe else "COLOUR", "paint"),) + (
                    () if globe else (("LASER", "laser"), ("MISSILE", "missile"))):
                out.append(Button(x0, y, 26, 9, label, align=-1, size=5.6))
                cols = self._paints(it)
                step = (w - 27.0) / (len(cols) + 1)
                now = getattr(it, what)
                out.append(Button(x0 + 27, y, step - 1, 8, "-", lambda a=what: self.paint(a, None), on=now is None))
                for k, rgb in enumerate(cols):
                    out.append(Button(x0 + 27 + (k + 1) * step, y, step - 1.5, 8, "",
                                      lambda a=what, n=k: self.paint(a, n), rgb=rgb, on=now == k))
                y += 11
            if not globe and not placing:
                if it.film is None:
                    out.append(Button(x0 + 14, y, w - 28, 10, "SPEED %d" % it.speed_at(self.t)))
                    if not it.runs:             # (else it is as it was flown)
                        out.append(Button(x0, y, 12, 10, "-", lambda: self.set_speed(-1)))
                        out.append(Button(x0 + w - 12, y, 12, 10, "+", lambda: self.set_speed(1)))
                    y += 12
                row(*[(VIEW_NAMES[v], lambda v=v: self.set_view(v), self.view == v) for v in VIEWS[:3]])
                row(*[(VIEW_NAMES[v], lambda v=v: self.set_view(v), self.view == v) for v in VIEWS[3:]])
                if it.film is None:
                    cells = [("LET GO" if self.fly else "FLY IT", self.land if self.fly else self.take, self.fly)]
                    if it.runs and not self.fly:
                        cells.append(("CLEAR FLIGHT", self.unfly))
                    row(*cells)
                if not self.fly:
                    row(("SET TARGET", lambda: self._target(), self.mode == "target"),
                        *([] if it.film is not None else [("FACE TARGET", self.face)]))
                    row(("FIRE LASER", lambda: self.fire("laser", False)),
                        ("MISSILE", lambda: self.fire("missile", True)))
                    row(("DESTROY", lambda: self.fire("boom", True)))
            if not placing:
                row(("FILL ON" if self.shot.filled(it) else "FILL OFF", self.toggle_fill, self.shot.filled(it)),
                    ("FILL ALL", self.toggle_fills, self.shot.fill))
            row(*([] if self.fly else [("COPY", self.copy)]) + [
                ("REMOVE" + (" " + {"boom": "BLAST"}.get(e[1], e[1].upper()) if e else ""), self.remove, bool(e))])
        else:
            row(("COLOUR FILL " + ("ON" if self.shot.fill else "OFF"), self.toggle_fills, self.shot.fill))
        if not self.fly:
            row(("HISTORY", self.show_history, self.history), ("UNDO", self.undo), ("REDO", self.redo))
            row(("ADD", lambda: self.show("add")), ("GAMES", lambda: self.show("games")), ("KEYS", self._help))
        return out

    def _place_rows(self, row, held, it, globe):
        """The MOVE / TURN buttons: each goes on for as long as it is held down."""
        def move(x, y, z):
            return lambda s: self.nudge(x * MOVE * s, y * MOVE * s, z * MOVE * s)

        def turn(i, j, a):
            return lambda s: self.turn(i, j, a * TURN * s)
        if not globe:
            row(("DRAG MOVES", lambda: self._turns(False), not self.drag_turns),
                ("DRAG TURNS", lambda: self._turns(True), self.drag_turns))
        held(("MOVE LEFT", move(-1, 0, 0)), ("MOVE RIGHT", move(1, 0, 0)))
        held(("MOVE UP", move(0, 1, 0)), ("MOVE DOWN", move(0, -1, 0)))
        held(("NEARER", move(0, 0, -1)), ("FARTHER", move(0, 0, 1)))
        if not globe:
            held(("NOSE UP", turn(2, 1, 1)), ("NOSE DOWN", turn(2, 1, -1)))
            held(("TURN LEFT", turn(2, 0, -1)), ("TURN RIGHT", turn(2, 0, 1)))
            held(("ROLL LEFT", turn(0, 1, 1)), ("ROLL RIGHT", turn(0, 1, -1)))
            row(("LEVEL", self.level), ("FACE TARGET", self.face))

    def _help(self):
        self.mode = "help"

    def _target(self):
        self.mode = None if self.mode == "target" else "target"

    # ---- keys, pads and the mouse ---------------------------------------------------------
    def pad_key(self, button):
        """The key a pad's button stands for (spectate_view.loop); flying, A is held to fire."""
        b = sv._PAD_BUTTONS.get(button)
        keys = {"start": pygame.K_RETURN, "y": pygame.K_v, "back": pygame.K_ESCAPE, "guide": pygame.K_ESCAPE,
                "leftshoulder": pygame.K_COMMA, "rightshoulder": pygame.K_PERIOD, "b": pygame.K_m}
        if not self.fly:
            keys.update({"a": pygame.K_SPACE, "x": pygame.K_TAB, "dpleft": pygame.K_LEFT,
                         "dpright": pygame.K_RIGHT})
        self.mods = 0
        return keys.get(b)

    def key(self, k):
        """A key went down. False: leave."""
        shift, ctrl = self.mods & pygame.KMOD_SHIFT, self.mods & pygame.KMOD_CTRL
        enter = k in (pygame.K_RETURN, pygame.K_KP_ENTER)
        if k == pygame.K_ESCAPE:
            if self.mode is not None:
                self.mode = None
            elif self.fly:
                self.land()
            elif self.full:
                self.full = False
            elif self.esc_t > 0:
                return False
            else:
                self.esc_t = ESC_AGAIN
                self.say("PRESS ESC AGAIN TO LEAVE")
            return True
        if k == pygame.K_F12:
            self.photo()
            return True
        if k == pygame.K_h:
            self.mode = None if self.mode == "help" else "help"
            return True
        if self.mode == "help":
            self.mode = None            # any key puts it away, and does what it does
        if self.mode in ("add", "type", "games"):
            n = len(self.lines)
            if k in (pygame.K_UP, pygame.K_DOWN):
                self.pick = (self.pick + (1 if k == pygame.K_DOWN else -1)) % n
            elif k in (pygame.K_LEFT, pygame.K_RIGHT):
                rows = self._rows()
                self.pick = min(n - 1, max(0, self.pick + (rows if k == pygame.K_RIGHT else -rows)))
            elif enter:
                self.choose(self.pick)
            elif k == pygame.K_n:
                self.mode = None
            return True
        views = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3, pygame.K_c: "chase", pygame.K_0: "free"}
        if ctrl:
            if self.fly:
                pass
            elif k == pygame.K_z:
                self.undo()
            elif k == pygame.K_y:
                self.redo()
            elif k == pygame.K_n:
                self.remember()
                self.starter()
                self.say("NEW SHOT   CTRL + Z: THE OLD ONE BACK")
            elif k == pygame.K_s:
                self.save()
                self.say("SHOT KEPT")
            elif k == pygame.K_o:
                self.show("games")
            elif k in (pygame.K_LEFT, pygame.K_RIGHT):
                self.step_frame(10 * FPS if k == pygame.K_RIGHT else -10 * FPS)
        elif enter:
            self.land() if self.fly else self.take()
        elif k in views and (k != pygame.K_0 or not self.fly):
            self.set_view(views[k])
        elif k == pygame.K_v:
            vs = [v for v in VIEWS if v != "free" or not self.fly]
            self.set_view(vs[(vs.index(self.view) + (-1 if shift else 1)) % len(vs)] if self.view in vs else vs[0])
        elif k == pygame.K_COMMA:
            self.set_rate(1)
        elif k == pygame.K_PERIOD:
            self.set_rate(-1)
        elif k == pygame.K_F4:
            self.panel = not self.panel
        elif k == pygame.K_F5:
            self.show_history()
        elif k == pygame.K_F3:
            self.toggle_fills()
        elif self.fly and k not in (pygame.K_m, pygame.K_F2, pygame.K_PAGEUP, pygame.K_PAGEDOWN, pygame.K_p):
            pass                        # (the rest fly the ship: _stick)
        elif k == pygame.K_SPACE:
            self.run_it(-1 if shift else 1)
        elif k in (pygame.K_RIGHT, pygame.K_LEFT):
            self.step_frame((10 if shift else 1) * (1 if k == pygame.K_RIGHT else -1))
            self.rep_t = REPEAT_WAIT
        elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.set_rate(1)
        elif k in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            self.set_rate(-1)
        elif k == pygame.K_HOME:
            self.t, self.play = 0.0, 0
        elif k == pygame.K_END:
            self.t, self.play = float(self.shot.last()), 0
        elif k == pygame.K_n:
            self.show("add")
        elif k == pygame.K_TAB:
            self.shot.bake(self.t)
            its = [i for i in self.shot.items if self.shot.alive(i, self.t)
                   and not (i.film is not None and self.types.kind(i) == "rock")]
            if its:
                self.shot_sel = None
                i = its.index(self.sel) + (-1 if shift else 1) if self.sel in its else 0
                self.sel = its[i % len(its)]
                if self.types.kind(self.sel) == "globe":
                    self.view = "free"          # (there is no looking from one)
        elif k == pygame.K_BACKSPACE:
            self.take_back()
        elif k in SEL_KEYS:
            if self.sel is None:
                self.say("CLICK SOMETHING FIRST   N: ADD ONE")
            else:
                self._key_sel(k, shift)
        return True

    def _key_sel(self, k, shift):
        """The keys that work on the selected one."""
        it = self.sel
        if k == pygame.K_t:
            self._target()
        elif k == pygame.K_y:
            self.face()
        elif k == pygame.K_f:
            self.fire("laser", shift)
        elif k == pygame.K_m:
            self.fire("missile", not shift)
        elif k == pygame.K_x:
            self.fire("boom", True)
        elif k == pygame.K_p:
            self.paint()
        elif k == pygame.K_F2:
            self.toggle_fill()
        elif k in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self.next_type(1 if k == pygame.K_PAGEDOWN else -1)
        elif k == pygame.K_g:
            self.view = "free"
            self.look_at(it.at(self.t))
        elif k == pygame.K_LEFTBRACKET:
            self.set_speed(-1)
        elif k == pygame.K_RIGHTBRACKET:
            self.set_speed(1)
        elif k == pygame.K_DELETE:
            self.remove()
        elif k == pygame.K_b:
            self.copy()
        elif self._mine(it):
            self.remember()         # a turning key: step() turns it while it is held

    def mouse(self, e):
        if e.type == pygame.MOUSEWHEEL:
            if self.mode in ("add", "type", "games"):
                self.pick = min(len(self.lines) - 1, max(0, self.pick - e.y))
            elif not self.fly:
                self.zoom(e.y)
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                self._click(e.pos)
            elif e.button == 3 and not self.fly:
                self.drag = "orbit"
        elif e.type == pygame.MOUSEBUTTONUP:
            self.drag = self.holding = None
        elif e.type == pygame.MOUSEMOTION and self.drag:
            dx, dy = e.rel
            if self.drag == "bar":
                self._to_bar(e.pos[0])
            elif self.drag == "orbit":
                k = 2.5 / self.window.get_height()
                self.orbit(-dx * k, dy * k)
            elif self.sel is not None:
                self._drag_sel(dx, dy)

    def _click(self, pos):
        if self.mode == "help":
            self.mode = None
            return
        if self.mode in ("add", "type", "games"):
            i = self._line_at(pos)
            if i is None:
                self.mode = None
            else:
                self.choose(i)
            return
        x, y = self._canvas(pos)
        for b in self.buttons():
            if b.has(x, y):
                if b.hold is not None:
                    self.remember()
                    self.holding = b.hold
                b.do()
                return
        if self.panel and x > self._hw() - self.WIDE - 3 and y < 72:
            return                      # (between two buttons)
        if not self.fly and self._bar().inflate(0, 6 * self._s()).collidepoint(pos):
            self.drag = "bar"
            self._to_bar(pos[0])
            return
        it = self.find(pos)
        e = self._shot_at(pos) if self.mode is None and not self.fly else None
        if e is not None and it is not None and self.types.kind(it) != "globe":
            q = self._screen(it.at(self.t))     # (a ship under the mouse, unless it is by its edge)
            r = self.types.radius(it) * cockpit.FOCAL * self._s() / q[2]
            if math.hypot(q[0] - pos[0], q[1] - pos[1]) < max(6 * self._s(), 0.6 * r):
                e = None
        if e is not None:
            self.pick_shot(e)
            self.say(self.about(e) + "   DELETE: REMOVE IT")
            return
        self.shot_sel = None
        if self.mode == "target":
            self.mode = None
            if it is self.sel:
                return
            self.remember()
            self.sel.target = it.id if it is not None else None
            self.say("TARGET: " + (self.called(it) if it is not None else "NONE"))
            return
        if self.fly or self.view != "free":     # on to that ship, looking from it the same way
            if it is None:
                return
            if it is self.sel or self.types.kind(it) == "globe":
                if self.fly:
                    return
                if it is not self.sel:          # the planet or the sun: from where the camera is
                    self.sel, self.view = it, "free"
                if it.film is None:
                    self.remember()
                    self.drag = "move"
                return
            if self.fly and not self._mine(it):
                return
            flying = self.fly
            self.land()
            self.sel = it
            self.say(self.called(it))
            if flying:
                self.take()
            return
        self.sel = it
        if it is not None and it.film is None:
            self.remember()
            self.drag = "move"

    def _drag_sel(self, dx, dy):
        it = self.sel
        self.stand_back()
        p = it.at(self.t)
        z = to_cam(self.cam, p)[2]
        if z < cockpit.NEAR:
            return
        m = self.cam.m
        if bool(self.mods_now() & pygame.KMOD_CTRL) != self.drag_turns:
            k = 5.0 / self.window.get_height()          # the side towards us goes with the mouse
            own = times(it.axes(self.t), [m[c] for c in (0, 3, 6, 1, 4, 7, 2, 5, 8)])
            for r in (0, 3, 6):
                x, y, z = own[r:r + 3]
                a, b = dx * k, -dy * k
                x, z = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
                y, z = y * math.cos(b) - z * math.sin(b), y * math.sin(b) + z * math.cos(b)
                own[r:r + 3] = x, y, z
            it.aim(self.t, times(own, m))
            self.shot.changed()
            return
        if self.mods_now() & pygame.KMOD_SHIFT:     # nearer / farther, along the line to it
            k = math.exp(-dy * 4.0 / self.window.get_height())
            k = max(k, (self.types.radius(it) + 60.0) / z)
            q = tuple(self.cam.pos[i] + (p[i] - self.cam.pos[i]) * k for i in (0, 1, 2))
        else:
            u = z / (cockpit.FOCAL * self._s())
            q = tuple(p[i] + (m[i] * dx - m[3 + i] * dy) * u for i in (0, 1, 2))
        it.put(self.t, q)
        self.shot.changed()

    @staticmethod
    def mods_now():
        return pygame.key.get_mods()

    # ---- every frame ----------------------------------------------------------------------
    def step(self, dt):
        self.note_t -= dt
        self.esc_t -= dt
        if self.shot.film is not None and self.shot.film.n <= self.shot.end:
            self.shot.film.read(READ_FOR)
        if self.fly:
            if self.mode is None:
                self._fly(dt)
            return
        if self.play:
            self.t += self.play * RATES[self.rate] * dt * FPS
            last = self.shot.ready()
            if self.t <= 0 or self.t >= last:
                self.t = float(min(last, max(0, self.t)))
                if self.t <= 0 or last >= self.shot.end:
                    self.play = 0
        if self.mode not in (None, "target"):
            return
        if self.holding is not None:
            if self.sel is None:
                self.holding = None
            else:
                self.holding(dt)
        down, mods = self.held(), self.mods_now()
        if mods & pygame.KMOD_CTRL:
            return
        way = down[pygame.K_RIGHT] - down[pygame.K_LEFT]
        if way:
            self.rep_t -= dt
            if self.rep_t <= 0:
                self.rep_t += REPEAT
                self.step_frame(way * (10 if mods & pygame.KMOD_SHIFT else 1))
        a = TURN * dt * (0.25 if mods & pygame.KMOD_SHIFT else 1.0)
        if self.sel is not None and self.sel.film is None:
            for k, i, j, d in ((pygame.K_i, 2, 1, -a), (pygame.K_k, 2, 1, a), (pygame.K_j, 2, 0, -a),
                               (pygame.K_l, 2, 0, a), (pygame.K_u, 0, 1, a), (pygame.K_o, 0, 1, -a)):
                if down[k]:
                    self.turn(i, j, d)
        roll = down[pygame.K_e] - down[pygame.K_q]
        if roll:
            self.view = "free"
            spin(self.cam.m, 0, 1, -roll * a)
            game._ortho(self.cam.m)
        go = (down[pygame.K_d] - down[pygame.K_a], down[pygame.K_r] - down[pygame.K_z],
              down[pygame.K_w] - down[pygame.K_s])
        if any(go):
            self.view = "free"
            v = dt * min(6000.0, max(400.0, 0.8 * math.dist(self.focus, self.cam.pos)))
            v *= 4.0 if mods & pygame.KMOD_SHIFT else 1.0
            m = self.cam.m
            self.cam.pos = tuple(self.cam.pos[i] + v * (go[0] * m[i] + go[1] * m[3 + i] + go[2] * m[6 + i])
                                 for i in (0, 1, 2))

    # ---- drawing --------------------------------------------------------------------------
    def draw(self):
        self.place_camera()
        self.scene.render(self.window, self.cam, self.t)
        s = self._s()
        if self._ctx is None or self._ctx.surf is not self.window or self._ctx.s != s \
                or self._ctx.ox != self.window.get_width() / 2.0:
            self._ctx = Ctx(self.window, s)
            self._ctx.line_k = max(1.0, s * 0.3)
        ctx = self._ctx
        hw = self._hw()
        if self.mode in ("add", "type", "games"):
            self._draw_list(ctx, hw)
        elif self.mode == "help":
            self._draw_help(ctx, hw)
        else:
            self._draw_marks(ctx, hw)
            for b in self.buttons():
                b.draw(ctx)
        self._draw_bar(ctx, hw)
        if self.note_t > 0:
            cockpit.text(ctx, self.note, 0, 73, 8, cockpit.YELLOW)

    def _corners(self, ctx, it, rgb):
        """Four corners round it, at least a little box; False if it isn't in view."""
        q = self._screen(it.at(self.t))
        if q is None:
            return False
        s = self._s()
        x, y = self._canvas(q[:2])
        r = min(110.0, max(6.0, self.types.radius(it) * cockpit.FOCAL / q[2] + 3))
        ctx.rgb(*rgb)
        ctx.line_width = 1.5
        ctx.begin_path()
        for a in (-1, 1):
            for b in (-1, 1):
                ctx.move_to(x + a * r * 0.6, y + b * r)
                ctx.line_to(x + a * r, y + b * r)
                ctx.line_to(x + a * r, y + b * r * 0.6)
        ctx.stroke()
        return True

    def _draw_marks(self, ctx, hw):
        self.shot.bake(self.t)
        it, e = self.sel, self.picked()
        if e is not None:               # the laser or missile selected: picked out in white
            s, (w, h) = self._s(), self.window.get_size()
            ctx.rgb(1, 1, 1)
            ctx.line_width = 2.5
            ctx.begin_path()
            for o, a, b in self._lines():
                if o is e:
                    ctx.move_to((a[0] - w / 2.0) / s, (a[1] - h / 2.0) / s)
                    ctx.line_to((b[0] - w / 2.0) / s, (b[1] - h / 2.0) / s)
            ctx.stroke()
            for (f0, path, _), o in zip(self.shot.missiles, self.shot.fired):
                i = int(self.t) - f0
                q = self._screen(path[i][0]) if o is e and 0 <= i < len(path) else None
                if q is not None:
                    x, y = self._canvas(q[:2])
                    ctx.rectangle(x - 5, y - 5, 10, 10).stroke()
        if it is None:
            cockpit.text(ctx, "CLICK A SHIP   N: ADD ONE   H: KEYS", 4 - hw, -113, 7, cockpit.GREY, -1)
            return
        there = self.shot.alive(it, self.t)
        to = self.shot.get(it.target)
        if to is not None and self.shot.alive(to, self.t):
            self._corners(ctx, to, cockpit.RED)
        if there and self.view == "free":
            self._corners(ctx, it, cockpit.GREEN)
        cockpit.text(ctx, self.called(it) + ("" if there else "  (DESTROYED)" if self.shot.died(it, self.t)
                                             is not None or it.film is None else "  (NOT HERE NOW)"),
                     4 - hw, -113, 8, cockpit.GREEN, -1)
        cockpit.text(ctx, "SPEED %d   TARGET %s" % (it.speed_at(self.t), self.called(to) if to else "NONE"),
                     4 - hw, -103, 6.5, cockpit.GREY, -1)
        if self.view != "free":
            cockpit.text(ctx, VIEW_NAMES[self.view] + (" VIEW" if self.view != "chase" else ""),
                         4 - hw, -94, 6.5, cockpit.CYAN, -1)
        if self.scene.inside:
            ctx.rgb(*cockpit.GREEN)         # the crosshair, as the game's
            for x, y, w, h in ((6, -0.75, 8, 1.5), (-14, -0.75, 8, 1.5), (-0.75, 6, 1.5, 8), (-0.75, -14, 1.5, 8)):
                ctx.rectangle(x, y, w, h).fill()
        if self.placing and not self.fly and it.film is None:
            cockpit.text(ctx, "DRAG: %s   CTRL + DRAG: %s   SHIFT + DRAG: NEARER" % (
                ("TURN", "MOVE") if self.drag_turns else ("MOVE", "TURN")), 4 - hw, -84, 6.5, cockpit.YELLOW, -1)
        if self.mode == "target":
            cockpit.text(ctx, "CLICK ITS TARGET   (EMPTY SPACE: NONE)", 0, -80, 8, cockpit.YELLOW)
        elif self.fly:
            cockpit.text(ctx, "ANY CONTROL STARTS THE CLOCK" if self.fly_wait else "RECORDING YOUR FLIGHT",
                         4 - hw, -84, 6.5, cockpit.YELLOW, -1)
            cockpit.text(ctx, "ENTER: LET GO", 4 - hw, -75, 6.5, cockpit.GREY, -1)

    def _draw_bar(self, ctx, hw):
        b, s = self._bar(), self._s()
        w, end = self.window, self.shot.end
        w.fill((45, 45, 55), b)
        ready = self.shot.ready()
        if ready < end:
            w.fill((75, 75, 90), (b.x, b.y, round(b.w * ready / end), b.h))
        x = b.x + round(b.w * self.t / end)
        w.fill((70, 110, 150), (b.x, b.y, x - b.x, b.h))
        for e in self.shot.events:
            rgb = {"laser": (255, 140, 25), "missile": (200, 160, 255), "boom": (255, 70, 60)}[e[1]]
            w.fill(rgb, (b.x + round(b.w * e[0] / end) - 1, b.y - round(2 * s), 3, b.h + round(2 * s)))
        w.fill((255, 255, 255), (x - 1, b.y - round(3 * s), 3, b.h + round(6 * s)))
        how = "FLYING" if self.fly else "PAUSED" if not self.play else "PLAY" if self.play > 0 else "BACKWARDS"
        if ready < end:
            how = "READING %d%%   %s" % (100 * ready // end, how)
        f = int(self.t + 1e-6)
        secs = "%.2f S" % (self.t * DT) if end <= END else "%d:%05.2f" % (f // (60 * FPS), self.t * DT % 60)
        cockpit.text(ctx, "FRAME %d   %s" % (f, secs), 12 - hw, 98, 8, cockpit.WHITE, -1)
        cockpit.text(ctx, "%s   %s" % (how, RATE_NAMES[self.rate]), hw - 12, 98, 8, cockpit.WHITE, 1)

    def _back(self, ctx, hw):
        ctx.rgba(0, 0, 0.05, 0.85).rectangle(4 - hw, -108, 2 * hw - 8, 200).fill()

    def _draw_list(self, ctx, hw):
        self._back(ctx, hw)
        cockpit.text(ctx, {"add": "ADD", "type": "CHANGE IT TO", "games": "OPEN A RECORDED GAME"}[self.mode]
                     + ": CLICK ONE, OR ARROWS AND ENTER", 0, -98, 9, cockpit.CYAN)
        if self.mode == "games" and len(self.lines) == 1:
            cockpit.text(ctx, "NONE YET: R RECORDS ONE IN THE SERVER OR WHILE WATCHING", 0, -50, 7, cockpit.GREY)
        for i, (label, _) in enumerate(self.lines):
            x, y = self._place(i)
            if i == self.pick:
                ctx.rgb(0.1, 0.3, 0.45).rectangle(x - 3, y - self.LINE / 2.0, self.COL - 4, self.LINE).fill()
            size = min(7.5, self.COL / 13.0, self.COL * 1.45 / max(1, len(label)))
            cockpit.text(ctx, label, x, y, size, cockpit.WHITE if i == self.pick else (0.75, 0.75, 0.8), -1)

    def _draw_help(self, ctx, hw):
        self._back(ctx, hw)
        cockpit.text(ctx, "PHOTO MODE", 0, -101, 9, cockpit.CYAN)
        size = min(6.6, hw / 31.0)
        for side in (0, 1):
            y = -90
            x = (0 if side else -hw) + 10
            for title, lines in HELP[3 * side:3 * side + 3]:
                cockpit.text(ctx, title, x, y, size + 0.5, cockpit.YELLOW, -1)
                for k, what in lines:
                    y += 7
                    cockpit.text(ctx, k, x, y, size, cockpit.WHITE, -1)
                    cockpit.text(ctx, what, x + hw * 0.42, y, size, (0.7, 0.7, 0.75), -1)
                y += 9


SEL_KEYS = (pygame.K_t, pygame.K_y, pygame.K_f, pygame.K_m, pygame.K_x, pygame.K_p, pygame.K_b, pygame.K_g,
            pygame.K_DELETE, pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET, pygame.K_F2, pygame.K_PAGEUP,
            pygame.K_PAGEDOWN, pygame.K_i, pygame.K_k, pygame.K_j, pygame.K_l, pygame.K_u, pygame.K_o)


def run(ace, data, path=None, full=False, frames=None, size=(1280, 720)):
    """The photo window until Esc twice (or frames frames, for tests). path: where the shot is
    kept, or a recorded game (.acr) to open."""
    window = sv.open_window(full, size)
    pygame.display.set_caption("Ace Commander: photo mode")
    film = path if path and path.lower().endswith(".acr") else None
    home = path if path and film is None else os.path.join(data, "photo.json")
    view = Photo(ace.SHIPS, window, home, data, film)
    view.full = full
    sv.loop(view, None, full, frames, size)
    return view
