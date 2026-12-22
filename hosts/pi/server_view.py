"""The server's window (build 184; Brian, 2026-12-01: "The spectator should host the game,
server setup on first screen, on one, lobby on the other. When game started switches to
spectator mode. Server has option to end match and return to lobby. Players have a count
down for the start of the game across their screens").

- Before a game: SETUP on the left (HOSTING, the mode and every host setting the badges'
  HOSTING page has), LOBBY on the right (who has joined, with their teams; who else is
  about; other games being played).
- Up / down picks a line, left / right changes it, Enter starts (once enough have joined).
  W watches another game instead (hosting goes off).
- In a game: the spectator's views (spectate_view.View: the director, layouts, map,
  scores), the countdown over them, E twice ends the game and takes everyone back to the
  lobby.
- Esc twice leaves (in full screen, Esc goes back to a window), F11 full screen.
- Two screens (build 246, run.py --two-screens): in a game the window is the director's desk
  (desk.py) and a second window shows the output; between games the output shows the
  lobby (who has joined) and the game's results.
"""
import importlib

import pygame

import bots
import desk
import key_help
import results_pane
import server
import spectate
import spectate_view
from ctx_pygame import Ctx


def fit(ctx, t, x, y, size, rgb, align, room):
    """cockpit.text, smaller if t is wider than room (game pixels): nothing runs off its
    column or into the next thing, whatever the screen's shape (build 259: Brian, full
    screen on a squarer screen clipped the lobby)."""
    wd = results_pane._width(ctx, t, size)
    if wd > room > 0:
        size = size * room / wd
    cockpit.text(ctx, t, x, y, size, rgb, align)
    return size

duel = spectate.duel
cockpit = spectate_view.cockpit
ace_mod = importlib.import_module(spectate.PKG + ".ace")

VIEW = spectate_view.VIEW
END_AGAIN = server.END_AGAIN
LOBBY_EVERY = (5, 8, 10, 15, 20, 30, 60)    # the output lobby's pages: seconds each
LOBBY_EVERY_DEFAULT = 10
ENTRY_H = 27                # a lobby entry: the name, the ship under it (build 259)
ENTRY_NAME = 13             # the ship's line under the name's
HINT = ("UP / DOWN: PICK   LEFT / RIGHT: CHANGE", "ENTER: START   W: WATCH ANOTHER GAME")
GAME_HINT = "E TWICE: END GAME   " + spectate_view.HINT


def _width(ctx, s, size):
    """s's width in game pixels (results_pane's measure)."""
    return results_pane._width(ctx, s, size)


def cpu_rows(d):
    """COMPUTER PILOTS and (with any) their SKILL (build 254: a server's duel has cpu_n)."""
    if not hasattr(d, "cpu_n"):
        return []
    return ["cpu"] + (["cskill"] if d.cpu_n else [])


def setup_rows(d, on=True):
    """The SETUP lines: HOSTING, the computer pilots, then the badges' HOSTING page's
    (ace._host_rows) but their own team (a server has none)."""
    rows = ["hosting"]
    if on:
        rows += cpu_rows(d)
        rows += [r for r in ace_mod.AceCommander._host_rows(d) if r != "team"]
    return rows


def setup_breaks(d, on=True):
    """The SETUP lines that start a group (build 243: grouped by what they do, as the
    badges' HOSTING page, ace._host_groups): a small gap is left before each."""
    out = set()
    if on:
        cpu = cpu_rows(d)
        if cpu:
            out.add(1)              # (the computer pilots: a group of their own)
        i = 1 + len(cpu)            # (after HOSTING and them)
        for g in ace_mod.AceCommander._host_groups(d):
            g = [r for r in g if r != "team"]
            if g:
                out.add(i)
                i += len(g)
    return out


def row_text(d, row, on=True):
    """A SETUP line as shown."""
    if row == "hosting":
        return "HOSTING: " + ("ON" if on else "OFF (WATCH ONLY)")
    if row == "cpu":
        return "COMPUTER PILOTS: " + (str(d.cpu_n) if d.cpu_n else "OFF")
    if row == "cskill":
        return "SKILL: " + bots.SKILL_NAMES[d.cpu_skill]
    if row == "mode":
        return "MODE: " + duel.MODE_NAMES[d.mode]
    if row == "sides":
        sz = d.sides()
        return "SIDES: " + ("ANY" if sz is None else "%d v %d" % sz)
    if row == "pick":
        return "TEAMS: " + ("RANDOM" if d.random_teams else "CHOSEN BY PLAYERS")
    if row == "pirates":
        v = d.pirates_setting()
        return "PIRATES: " + (duel.LEVEL_NAMES[v] if v >= 0 else "OFF")
    if row == "colour":
        return "DEFENDERS: " + duel.TEAM_NAMES[d.defend_colour]
    if row == "station":
        return "STATION: " + duel.station_name(d.station_i)
    if row == "time":
        return "TIME: " + duel.time_name(d.time_limit())
    if row == "waves":
        return "WAVES: " + ("GROWING" if d.growing else "STEADY")
    if row == "lives":
        return "LIVES: " + (str(d.lives) if d.lives else "UNLIMITED")
    if row == "kills":              # free for all's (build 279)
        return "KILLS TO WIN: %d" % d.kills_to_win
    if row == "rounds":
        return "ROUNDS: " + duel.rounds_name(d.rounds)
    if row == "party":
        return "PARTY: " + ("ON" if d.party_on else "OFF")
    if row == "ff":
        return "FRIENDLY FIRE: " + ("ON" if d.ff_on else "OFF")
    if row == "starts":
        return "STARTS: " + ("3D" if d.starts3d else "RING")
    if row == "lasers":
        return "LASER: " + duel.LASER_KIND_NAMES[d.laser_i]
    if row == "fit":
        return "FITTED: " + duel.ships.FIT_NAMES[d.fit_i]
    if row == "hship":
        return d.host_ship_label() + ": " + d.host_ship_name()
    if row == "hship2":             # the second side's (build 245)
        return d.host_ship_label(1) + ": " + d.host_ship_name(1)
    if row == "field":
        return d.field_text()
    if row == "rings":
        return d.rings_text()
    if row == "convoy":
        return "CONVOY: " + duel.LEVEL_NAMES[d.convoy_level]
    if row == "pmax":
        return "PIRATES MAX: %d" % d.pirates_max()
    return row.upper()


def change(srv, row, step):
    """Left / right on a SETUP line (as the badges' HOSTING page)."""
    d = srv.duel
    if row == "hosting":
        srv.set_on(not srv.on)
    elif row == "cpu":
        d.cpu_n = (d.cpu_n + step) % (bots.MAX + 1)
    elif row == "cskill":
        d.cpu_skill = (d.cpu_skill + step) % len(bots.SKILL_NAMES)
    elif row == "mode":
        d.set_mode(d.mode + step)
    elif row == "sides":
        d.step_sides(step)
    elif row == "pick":
        d.set_random_teams(not d.random_teams)
    elif row == "pirates":
        d.step_pirates(step)
    elif row == "colour":
        d.step_defend_colour(step)
    elif row == "station":
        d.step_station(step)
    elif row == "time":
        d.step_time(step)
    elif row == "waves":
        d.set_growing(not d.growing)
    elif row == "lives":
        d.step_lives(step)
    elif row == "kills":
        d.step_kills(step)
    elif row == "rounds":
        d.step_rounds(step)
    elif row == "party":
        d.set_party(not d.party_on)
    elif row == "ff":
        d.set_ff(not d.ff_on)
    elif row == "starts":
        d.set_starts3d(not d.starts3d)
    elif row == "lasers":
        d.step_laser_kind(step)
    elif row == "fit":
        d.step_fit(step)
    elif row == "hship":
        d.step_host_ship(step)
    elif row == "hship2":
        d.step_host_ship(step, 1)
    elif row == "field":
        d.step_field(step)
    elif row == "rings":
        d.step_rings(step)
    elif row == "convoy":
        d.step_convoy(step)
    elif row == "pmax":
        d.step_pmax(step)


class ServerApp:
    """The server and its spectator in one window (see the module's notes)."""

    def __init__(self, link, ships, window, clock=None, out=None):
        self.srv = server.Server(link, ships)
        kw = {} if clock is None else {"clock": clock}
        if out is None:
            self.view = spectate_view.View(self.srv.spec, ships, window, **kw)
        else:                               # two screens (build 246): the desk and out
            self.view = desk.Desk(self.srv.spec, ships, window, out=out, **kw)
            self.view.hint = "E TWICE: END GAME   " + desk.HINT
            self.view.on_idle = self._draw_output_idle
            self.view.on_output = lambda surf: self._draw_over(surf, prompt=False)
        self.two = out is not None
        self.srv.spec.want = link.id        # the spectator watches our game (W: another)
        self.sel = 0
        self.end_at = None                  # when E was pressed (E twice ends the game)
        self.seen_final = None              # the game results put away (any key, build 208)
        self.lobby_every = LOBBY_EVERY_DEFAULT  # two screens: the output's lobby, its left
                                            # column's pages (the setup, each device's keys)
                                            # this many seconds each (Brian, 2026-12-08)
        self.hits = []                      # the menu as last drawn: [(row index, Rect)]
        self.start_hit = None               # the START line's Rect

    # the loop's view interface: .window, .full, key, step, draw
    @property
    def window(self):
        return self.view.window

    @window.setter
    def window(self, w):
        self.view.window = w

    @property
    def full(self):
        return self.view.full

    @full.setter
    def full(self, v):
        self.view.full = v

    def rows(self):
        """The SETUP lines (with OUTPUT on two screens) and the indexes that start a group."""
        srv = self.srv
        rows = setup_rows(srv.duel, srv.on)
        breaks = setup_breaks(srv.duel, srv.on)
        if self.two:
            breaks = set(breaks) | {len(rows)}
            rows = rows + ["lobby"]
        return rows, breaks

    def change(self, row, step):
        """Left / right (or the mouse) on a SETUP line."""
        srv = self.srv
        if row == "lobby":
            i = LOBBY_EVERY.index(self.lobby_every) if self.lobby_every in LOBBY_EVERY else 0
            self.lobby_every = LOBBY_EVERY[(i + step) % len(LOBBY_EVERY)]
            return
        change(srv, row, step)
        if row == "hosting":
            srv.spec.want = srv.tee.link.id if srv.on else None

    def enter(self):
        """Enter: START (or hosting on, from HOSTING: OFF)."""
        srv = self.srv
        rows = self.rows()[0]
        if rows[self.sel % len(rows)] == "hosting" and not srv.on:
            change(srv, "hosting", 1)
            srv.spec.want = srv.tee.link.id
        else:
            srv.start()

    def watching(self):
        """The views are up: our game, or another we chose to watch."""
        return self.srv.spec.flying

    def final_up(self):
        """The last game's results on show in the lobby (till a key: build 208)."""
        spec = self.srv.spec
        r = spec.game_results
        return (not self.watching() and spec.final_shown() and r is not self.seen_final)

    def key(self, k):
        if self.final_up():
            self.seen_final = self.srv.spec.game_results    # any key puts them away
            return True
        if k == pygame.K_ESCAPE:
            return self.view.key(k)         # (Esc twice leaves, as the spectator)
        if self.watching():
            if k == pygame.K_e and self.srv.flying:
                now = self.view.clock()
                if self.end_at is not None and now - self.end_at <= END_AGAIN:
                    self.end_at = None
                    self.srv.end_game()
                else:
                    self.end_at = now
                return True
            self.end_at = None
            return self.view.key(k)
        self.view.esc_at = None
        srv = self.srv
        rows = self.rows()[0]
        self.sel %= len(rows)
        if k == pygame.K_UP:
            self.sel = (self.sel - 1) % len(rows)
        elif k == pygame.K_DOWN:
            self.sel = (self.sel + 1) % len(rows)
        elif k in (pygame.K_LEFT, pygame.K_RIGHT):
            self.change(rows[self.sel], -1 if k == pygame.K_LEFT else 1)
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.enter()
        elif k == pygame.K_w:               # watch another game: hosting off
            others = [g for g in srv.spec.games() if g[0] != srv.tee.link.id and g[4]]
            if others:
                srv.set_on(False)
                srv.spec.watch(others[0][0])
        return True

    def finish(self):
        self.view.finish()                  # a recording under way is saved

    # two screens (build 246): the loop finds these; they do nothing on one screen
    def mouse(self, e):
        if self.watching():
            if self.two:
                self.view.mouse(e)
            return
        if self.two and self.view.out.mine(e):
            return                          # (the output takes no mouse)
        self.menu_mouse(e)

    def menu_mouse(self, e):
        """The mouse on the SETUP menu (Brian, 2026-12-08: "mouse should work on the
        menu"): a click picks a line; on the picked line a click on its left half steps it
        back, on its right half on (as left / right); the wheel over a line changes it; a
        click on the START line starts. Any click puts the final results away."""
        if e.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
            return
        if self.final_up():
            if e.type == pygame.MOUSEBUTTONDOWN:
                self.seen_final = self.srv.spec.game_results
            return
        self.view.esc_at = None
        pos = getattr(e, "pos", None)
        if pos is None:
            pos = pygame.mouse.get_pos()
        rows = self.rows()[0]
        hit = None
        for i, rc in self.hits:
            if rc.collidepoint(pos) and i < len(rows):
                hit = (i, rc)
        if e.type == pygame.MOUSEWHEEL:
            if hit is not None and e.y:
                self.sel = hit[0]
                self.change(rows[hit[0]], 1 if e.y > 0 else -1)
            return
        if e.button != 1:
            return
        if hit is not None:
            i, rc = hit
            if i != self.sel:
                self.sel = i
            else:
                self.change(rows[i], -1 if pos[0] < rc.centerx else 1)
        elif self.start_hit is not None and self.start_hit.collidepoint(pos):
            self.enter()

    def window_closed(self, e):
        return self.two and self.view.window_closed(e)

    def present(self):
        if self.two:
            self.view.present()

    def step(self, dt):
        self.srv.step(dt)
        self.view.step(dt)
        if not self.watching():
            self.end_at = None

    # ---- drawing ------------------------------------------------------------------------

    def draw(self):
        if self.watching():
            self.view.draw()
            self._draw_over(count=not self.two)
            return
        if self.two:
            self.view.render_output()       # (the lobby or the results, on_idle)
        surf = self.view.window
        surf.fill(spectate_view.BG)
        w, h = surf.get_size()
        if self.final_up():                 # the game's results first (build 208)
            scale = h / float(VIEW)
            ctx = spectate_view.hd_ctx(surf, scale)
            spectate_view.draw_results_for(ctx, self.srv.spec, self.srv.spec.game_results,
                                           "GAME OVER: FINAL RESULTS", w / 2.0 / scale,
                                           VIEW / 2.0, "ANY KEY: CONTINUE")
            return
        half = w // 2
        for x0, fn in ((0, self._draw_setup), (half, self._draw_lobby)):
            sub = surf.subsurface(pygame.Rect(x0, 0, w - half if x0 else half, h))
            scale = h / float(VIEW)
            ctx = spectate_view.hd_ctx(sub, scale)
            ctx.text_k = max(1.0, spectate_view.TEXT_MIN / scale)
            self._geo = (x0, scale, sub.get_width() / 2.0 / scale, h / 2.0 / scale)
            fn(ctx, sub.get_width() / 2.0 / scale, h / 2.0 / scale)
        pygame.draw.line(surf, spectate_view.EDGE, (half, 8), (half, h - 8))
        if self.view.esc_waiting():
            cockpit.text(spectate_view.hd_ctx(surf, h / float(VIEW)), "PRESS ESC AGAIN TO LEAVE", 0, 20, 14,
                         cockpit.YELLOW)

    def _ship_title(self, i):
        """A NET_SHIPS ship's name as shown (the game's own name with DATA: OWN)."""
        name = duel.NET_SHIPS[i] if 0 <= i < len(duel.NET_SHIPS) else duel.NET_SHIPS[0]
        bp = self.view.g.types.get(name) if getattr(self.view, "g", None) is not None else None
        return bp.title if bp is not None else name

    def _px(self, x, y):
        """Game units in the pane being drawn to window pixels."""
        x0, scale, hw, hh = self._geo
        return int(x0 + (x + hw) * scale), int((y + hh) * scale)

    def _draw_setup(self, ctx, hw, hh):
        srv = self.srv
        d = srv.duel
        text = cockpit.text
        text(ctx, "SERVER SETUP", 0, -hh + 16, 16, cockpit.CYAN)
        rows, breaks = self.rows()
        self.sel %= len(rows)
        self.hits = []
        y = -hh + 42
        step = min(16, (2 * hh - 90) / max(1, len(rows) + 0.4 * len(breaks)))
        for i, row in enumerate(rows):
            if i in breaks:
                y += step * 0.4         # a gap between groups
            on = i == self.sel
            t = self.row_text(row)
            rgb = cockpit.GREEN if on else cockpit.GREY
            if hasattr(self, "_geo"):
                (ax, ay), (bx, by) = self._px(-hw, y - step / 2.0), self._px(hw, y + step / 2.0)
                self.hits.append((i, pygame.Rect(ax, ay, bx - ax, max(1, by - ay))))
            if row == "colour":
                rgb = duel.TEAM_RGB[d.defend_colour]
            big = min(12, int(step + 0.5))      # (build 243: smaller when there are many lines)
            x0 = -hw + 16           # left-aligned (build 245, Brian), "< " before the chosen
            fit(ctx, ("< %s >" if on else "%s") % t, x0 if on else x0 + big, y,
                big if on else big - 1, rgb, -1, hw - 4 - (x0 if on else x0 + big))
            y += step
        self.start_hit = None
        if srv.on:
            ok, why = srv.can_start()
            fit(ctx, "ENTER: START" if ok else "WAITING: " + why.upper(), 0, hh - 44, 12,
                cockpit.GREEN if ok else cockpit.YELLOW, 0, 2 * hw - 8)
            if hasattr(self, "_geo"):
                (ax, ay), (bx, by) = self._px(-hw * 0.6, hh - 52), self._px(hw * 0.6, hh - 36)
                self.start_hit = pygame.Rect(ax, ay, bx - ax, by - ay)
        fit(ctx, HINT[0], 0, hh - 24, 8, cockpit.GREY, 0, 2 * hw - 8)
        fit(ctx, HINT[1], 0, hh - 12, 8, cockpit.GREY, 0, 2 * hw - 8)

    def row_text(self, row):
        if row == "lobby":
            return "LOBBY PAGES (OUTPUT): EVERY %d S" % self.lobby_every
        return row_text(self.srv.duel, row, self.srv.on)

    def lobby_pages(self):
        """The output lobby's left column, in turn: the match setup, then each kind of
        device's keys (those joined; every kind while nobody has)."""
        try:
            devs = self.srv.duel.devices()
        except Exception:
            devs = None
        return [None] + key_help.pages(devs)

    def lobby_page(self):
        """(index, page) on show now (None: the setup)."""
        pages = self.lobby_pages()
        i = int(self.view.clock() / max(1, self.lobby_every)) % len(pages)
        return i, pages[i]

    def _draw_keys_page(self, ctx, hw, hh, page, n, of):
        """A device's keys: an action a row, a column for each way to play (keyboard, pad),
        the text scaled to fit the column."""
        title, cols = page
        text = cockpit.text
        text(ctx, "KEYS: " + title, 0, -hh + 16, 16, cockpit.CYAN)
        table = [[""] + list(key_help.ACTIONS)]
        table += [[head] + list(lines) for head, lines in cols]
        size, gap = 12, 12
        widths = [max(len(t) for t in col) * size * 0.62 for col in table]
        wide = sum(widths) + gap * (len(table) - 1) + 24
        tall = (len(key_help.ACTIONS) + 1.5) * (size + 8)
        keep = ctx.text_k
        k = max(0.3, min(keep, 2.0 * hw / wide, (2.0 * hh - 60) / tall))
        ctx.text_k = k
        try:
            x = -hw + 12
            for j, col in enumerate(table):
                y = -hh + 46
                for r, t in enumerate(col):
                    if r == 0:
                        rgb = cockpit.WHITE
                    else:
                        rgb = cockpit.GREY if j == 0 else cockpit.YELLOW
                    text(ctx, t, x, y, size, rgb, -1)
                    y += (size + 8) * k * (1.5 if r == 0 else 1)
                x += (widths[j] + gap) * k
        finally:
            ctx.text_k = keep

    def _draw_setup_list(self, ctx, hw, hh):
        """The match setup, to read (the output between games, two screens)."""
        d = self.srv.duel
        text = cockpit.text
        text(ctx, "MATCH SETUP", 0, -hh + 16, 16, cockpit.CYAN)
        rows = [r for r in setup_rows(d, True) if r not in ("hosting", "party")]  # (PARTY: not
                                                                # for the audience: Brian)
        step = min(16, (2 * hh - 72) / max(1, len(rows)))   # (room for the page count)
        size = min(12, int(step + 0.5))
        y = -hh + 42
        for row in rows:
            rgb = duel.TEAM_RGB[d.defend_colour] if row == "colour" else cockpit.WHITE
            fit(ctx, row_text(d, row), -hw + 12, y, size, rgb, -1, 2 * hw - 16)
            y += step

    def _draw_lobby(self, ctx, hw, hh):
        srv = self.srv
        d = srv.duel
        text = cockpit.text
        text(ctx, "LOBBY", 0, -hh + 16, 16, cockpit.CYAN)
        y = -hh + 40
        if srv.notice:
            fit(ctx, srv.notice, 0, y, 11, cockpit.YELLOW, 0, 2 * hw - 8)
            y += 18
        if srv.on:
            head_y = y
            y += 16
            mode = d.mode
            party = d.party()               # players 1 on (the server is 0)
            devs = d.devices()
            ships_i = d.ships_i()
            x0 = -hw + 12                   # one column, as wide as the pane (build 243, Brian:
            room = hw - 10 - x0             # "a single column is ok, increase size")
            # build 259 (Brian: "the player name with their ship name under them, in smaller
            # font"): each entry two lines, all of it scaled to the room left
            heads = (2 + (1 if any(e[3] == duel.UNKNOWN for e in party) else 0)
                     if duel.TEAMED[mode] else 0)
            about_n = min(6, len([p for p in d.lobby() if p not in d.guests]))
            below = (8 + 16 + 13 * about_n) if about_n else 8
            need = len(party) * ENTRY_H + heads * (ENTRY_H * 0.55)
            k = max(0.5, min(1.0, (hh - 6 - below - y) / max(1.0, need)))
            step = ENTRY_H * k
            # build 279 (Brian: "tiles centred in their column"): the tiles in the middle of the
            # pane, their left edges still in line (as wide as the longest line in them)
            if party:
                tag_w = int(2 * 12 * k * 0.62) + 4 + 6      # (cockpit.dev_tag's width, the gap)
                wide = max([tag_w + _width(ctx, "%d %s" % (e[2], e[0][:12]), 14 * k) for e in party]
                           + [tag_w + _width(ctx, self._ship_title(
                               d.ship_of(ships_i[i] if i < len(ships_i) and ships_i[i] is not None else 0,
                                         (e[3] or 0) & 1 if duel.TEAMED[mode] else 0)), 9 * k)
                              for i, e in enumerate(party)])
                x0 = max(x0, -min(room, wide) / 2.0)
                room = hw - 10 - x0
            fit(ctx, "JOINED (%d / %d)" % (len(d.guests), d.most_players()), x0, head_y, 11,
                cockpit.WHITE, -1, room)

            def entry(i, y, rgb):
                pname, colour, slot, team = party[i]
                dev = devs[i] if i < len(devs) else None
                tag = duel.DEV_TAGS[dev] if dev is not None and dev < len(duel.DEV_TAGS) else "?"
                w = cockpit.dev_tag(ctx, tag, x0, y + ENTRY_NAME / 2.0 * k, 12 * k)
                si = d.ship_of(ships_i[i] if i < len(ships_i) and ships_i[i] is not None else 0,
                               (team or 0) & 1 if duel.TEAMED[mode] else 0)  # (their side's: 245)
                fit(ctx, "%d %s" % (slot, pname[:12]), x0 + w + 6, y, 14 * k, rgb, -1,
                    room - w - 6)
                fit(ctx, self._ship_title(si), x0 + w + 6, y + ENTRY_NAME * k, 9 * k,
                    cockpit.GREY, -1, room - w - 6)

            if duel.TEAMED[mode]:           # by side (Brian: "sides in the server lobby")
                sz = d.sides()
                for t in (0, 1):
                    rgb = d.team_rgb(t)
                    name = duel.team_label(mode, t)
                    if duel.RAIDED[mode]:
                        name = "%s: %s" % (duel.TEAM_NAMES[(t ^ d.defend_colour) & 1], name)
                    side = [i for i, e in enumerate(party) if e[3] == t]
                    places = ("%d / %d" % (len(side), sz[t])) if sz else str(len(side))
                    fit(ctx, "%s  %s" % (name, places), x0, y, 12 * k, rgb, -1, room)
                    y += step * 0.55
                    for i in side:
                        entry(i, y, rgb)
                        y += step
                drawn = [i for i, e in enumerate(party) if e[3] == duel.UNKNOWN]
                if drawn:
                    fit(ctx, "SIDES DRAWN AT THE START", x0, y, 12 * k, cockpit.YELLOW, -1, room)
                    y += step * 0.55
                    for i in drawn:
                        entry(i, y, cockpit.GREY)
                        y += step
            else:
                for j in range(len(party)):
                    entry(j, y, cockpit.ship_rgb(party[j][1]))
                    y += step
            if not d.guests:
                fit(ctx, "nobody yet: JOIN SERVER on a badge", -hw + 18, y, 10, cockpit.GREY, -1,
                    2 * hw - 22)
                y += 15
        y += 8
        about = [p for p in d.lobby() if p not in d.guests]
        if about:
            text(ctx, "ABOUT", -hw + 10, y, 11, cockpit.WHITE, -1)
            y += 16
            for p in about[:6]:
                fit(ctx, p.name, -hw + 18, y, 10, cockpit.ship_rgb(p.colour), -1, 2 * hw - 22)
                y += 13
        games = [g for g in srv.spec.games() if g[0] != srv.tee.link.id]
        if games:
            y += 8
            text(ctx, "OTHER GAMES (W: WATCH)", -hw + 10, y, 11, cockpit.WHITE, -1)
            y += 16
            for _, name, mode, n, flying in games[:4]:
                fit(ctx, "%s: %s, %d%s" % (name, duel.MODE_NAMES[mode], n,
                                           " FLYING" if flying else ""), -hw + 18, y, 10,
                    cockpit.GREY, -1, 2 * hw - 22)
                y += 13

    def _draw_over(self, surf=None, count=True, prompt=True):
        """Over the views (surf: the window if None; on two screens the countdown goes on
        the output): the countdown, the E prompt."""
        surf = self.view.window if surf is None else surf
        w, h = surf.get_size()
        ctx = spectate_view.hd_ctx(surf, h / float(VIEW))
        d = self.srv.duel
        if count and self.srv.flying and d.count_t > 0:
            n = str(int(d.count_t + 0.999))     # (as large as on the players' screens)
            cockpit.text(ctx, n, 2, 2, cockpit.COUNT_SIZE, (0, 0, 0))
            cockpit.text(ctx, n, 0, 0, cockpit.COUNT_SIZE, cockpit.YELLOW)
        if prompt and self.end_at is not None and self.view.clock() - self.end_at <= END_AGAIN:
            cockpit.text(ctx, "PRESS E AGAIN TO END THE GAME", 0, 40, 14, cockpit.YELLOW)


    def _draw_output_idle(self, surf):
        """The output between games (two screens, build 246): the game's results while the
        desk shows them, else the lobby: who has joined."""
        w, h = surf.get_size()
        scale = h / float(VIEW)
        ctx = spectate_view.hd_ctx(surf, scale)
        hw, hh = w / 2.0 / scale, VIEW / 2.0
        if self.final_up():
            spectate_view.draw_results_for(ctx, self.srv.spec, self.srv.spec.game_results,
                                           "GAME OVER: FINAL RESULTS", hw, hh)
            return
        if not self.srv.on:
            cockpit.text(ctx, "ACE COMMANDER", 0, -20, 24, cockpit.CYAN)
            return
        cockpit.text(ctx, "ACE COMMANDER", 0, -hh + 14, 14, cockpit.CYAN)
        # the lobby: the setup and each device's keys in turn on the left, who is in right
        top = int(18 * scale)
        i, page = self.lobby_page()
        n = len(self.lobby_pages())
        for x0 in (0, w // 2):
            sub = surf.subsurface(pygame.Rect(x0, top, w // 2, h - top))
            sctx = spectate_view.hd_ctx(sub, scale)
            shw, shh = sub.get_width() / 2.0 / scale, sub.get_height() / 2.0 / scale
            if x0:
                self._draw_lobby(sctx, shw, shh)
            else:
                if page is None:
                    self._draw_setup_list(sctx, shw, shh)
                else:
                    self._draw_keys_page(sctx, shw, shh, page, i + 1, n)
                cockpit.text(sctx, "%d / %d" % (i + 1, n), shw - 10, shh - 10, 10,
                             cockpit.GREY, 1)       # (bottom right of the column: Brian)
        pygame.draw.line(surf, spectate_view.EDGE, (w // 2, top + 8), (w // 2, h - 8))


def run(link, ace, full=False, frames=None, size=(960, 540), two=None):
    """The server's window (run.py --spectate): setup and lobby, then the game's views.
    two (build 246, --two-screens): the output's display, or "window" / "auto"; None: one
    screen."""
    out = None
    if two is not None:
        size = (max(size[0], 1280), max(size[1], 720))  # (the desk wants room)
    window = spectate_view.open_window(full, size)
    pygame.display.set_caption("Ace Commander: server")
    if two is not None:
        pygame.display.set_caption("Ace Commander: server (director's desk)")
        out = desk.Output(output_display(two))
    app = ServerApp(link, ace.SHIPS, window, out=out)
    app.full = full
    spectate_view.loop(app, link, full, frames, size)


def output_display(two):
    """--two-screens' value as Output's display: "auto" the second display if there is one
    (else a window), "window" a window, a number that display (0 the first)."""
    if two == "window":
        return None
    if two == "auto":
        try:
            return 1 if pygame.display.get_num_displays() > 1 else None
        except Exception:
            return None
    return int(two)
