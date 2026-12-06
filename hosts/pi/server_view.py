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
"""
import importlib

import pygame

import server
import spectate
import spectate_view
from ctx_pygame import Ctx

duel = spectate.duel
cockpit = spectate_view.cockpit
ace_mod = importlib.import_module(spectate.PKG + ".ace")

VIEW = spectate_view.VIEW
END_AGAIN = server.END_AGAIN
HINT = ("UP / DOWN: PICK   LEFT / RIGHT: CHANGE", "ENTER: START   W: WATCH ANOTHER GAME")
GAME_HINT = "E TWICE: END GAME   " + spectate_view.HINT


def setup_rows(d, on=True):
    """The SETUP lines: HOSTING, then the badges' HOSTING page's (ace._host_rows) but
    their own team (a server has none)."""
    rows = ["hosting"]
    if on:
        rows += [r for r in ace_mod.AceCommander._host_rows(d) if r != "team"]
    return rows


def setup_breaks(d, on=True):
    """The SETUP lines that start a group (build 243: grouped by what they do, as the
    badges' HOSTING page, ace._host_groups): a small gap is left before each."""
    out = set()
    if on:
        i = 1                       # (after HOSTING)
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
    elif row == "convoy":
        d.step_convoy(step)
    elif row == "pmax":
        d.step_pmax(step)


class ServerApp:
    """The server and its spectator in one window (see the module's notes)."""

    def __init__(self, link, ships, window, clock=None):
        self.srv = server.Server(link, ships)
        kw = {} if clock is None else {"clock": clock}
        self.view = spectate_view.View(self.srv.spec, ships, window, **kw)
        self.srv.spec.want = link.id        # the spectator watches our game (W: another)
        self.sel = 0
        self.end_at = None                  # when E was pressed (E twice ends the game)
        self.seen_final = None              # the game results put away (any key, build 208)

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
        rows = setup_rows(srv.duel, srv.on)
        self.sel %= len(rows)
        if k == pygame.K_UP:
            self.sel = (self.sel - 1) % len(rows)
        elif k == pygame.K_DOWN:
            self.sel = (self.sel + 1) % len(rows)
        elif k in (pygame.K_LEFT, pygame.K_RIGHT):
            change(srv, rows[self.sel], -1 if k == pygame.K_LEFT else 1)
            if rows[self.sel] == "hosting":
                srv.spec.want = srv.tee.link.id if srv.on else None
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if rows[self.sel] == "hosting" and not srv.on:
                change(srv, "hosting", 1)
                srv.spec.want = srv.tee.link.id
            else:
                srv.start()
        elif k == pygame.K_w:               # watch another game: hosting off
            others = [g for g in srv.spec.games() if g[0] != srv.tee.link.id and g[4]]
            if others:
                srv.set_on(False)
                srv.spec.watch(others[0][0])
        return True

    def finish(self):
        self.view.finish()                  # a recording under way is saved

    def step(self, dt):
        self.srv.step(dt)
        self.view.step(dt)
        if not self.watching():
            self.end_at = None

    # ---- drawing ------------------------------------------------------------------------

    def draw(self):
        if self.watching():
            self.view.draw()
            self._draw_over()
            return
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

    def _draw_setup(self, ctx, hw, hh):
        srv = self.srv
        d = srv.duel
        text = cockpit.text
        text(ctx, "SERVER SETUP", 0, -hh + 16, 16, cockpit.CYAN)
        rows = setup_rows(d, srv.on)
        breaks = setup_breaks(d, srv.on)
        self.sel %= len(rows)
        y = -hh + 42
        step = min(16, (2 * hh - 90) / max(1, len(rows) + 0.4 * len(breaks)))
        for i, row in enumerate(rows):
            if i in breaks:
                y += step * 0.4         # a gap between groups
            on = i == self.sel
            t = row_text(d, row, srv.on)
            rgb = cockpit.GREEN if on else cockpit.GREY
            if row == "colour":
                rgb = duel.TEAM_RGB[d.defend_colour]
            big = min(12, int(step + 0.5))      # (build 243: smaller when there are many lines)
            x0 = -hw + 16           # left-aligned (build 245, Brian), "< " before the chosen
            text(ctx, ("< %s >" if on else "%s") % t, x0 if on else x0 + big, y,
                 big if on else big - 1, rgb, -1)
            y += step
        if srv.on:
            ok, why = srv.can_start()
            text(ctx, "ENTER: START" if ok else "WAITING: " + why.upper(), 0, hh - 44, 12,
                 cockpit.GREEN if ok else cockpit.YELLOW)
        text(ctx, HINT[0], 0, hh - 24, 8, cockpit.GREY)
        text(ctx, HINT[1], 0, hh - 12, 8, cockpit.GREY)

    def _draw_lobby(self, ctx, hw, hh):
        srv = self.srv
        d = srv.duel
        text = cockpit.text
        text(ctx, "LOBBY", 0, -hh + 16, 16, cockpit.CYAN)
        y = -hh + 40
        if srv.notice:
            text(ctx, srv.notice, 0, y, 11, cockpit.YELLOW)
            y += 18
        if srv.on:
            text(ctx, "JOINED (%d / %d)" % (len(d.guests), d.most_players()), -hw + 10, y, 11,
                 cockpit.WHITE, -1)
            y += 16
            mode = d.mode
            party = d.party()               # players 1 on (the server is 0)
            devs = d.devices()
            ships_i = d.ships_i()
            x0 = -hw + 12                   # one column, as wide as the pane (build 243, Brian:
            step = 18                       # "a single column is ok, increase size")

            def entry(i, y, rgb):
                pname, colour, slot, team = party[i]
                dev = devs[i] if i < len(devs) else None
                tag = duel.DEV_TAGS[dev] if dev is not None and dev < len(duel.DEV_TAGS) else "?"
                w = cockpit.dev_tag(ctx, tag, x0, y, 12)
                text(ctx, "%d %s" % (slot, pname[:12]), x0 + w + 6, y, 14, rgb, -1)
                si = d.ship_of(ships_i[i] if i < len(ships_i) and ships_i[i] is not None else 0,
                               (team or 0) & 1 if duel.TEAMED[mode] else 0)  # (their side's: 245)
                text(ctx, self._ship_title(si), hw - 10, y, 11, cockpit.GREY, 1)

            if duel.TEAMED[mode]:           # by side (Brian: "sides in the server lobby")
                sz = d.sides()
                for t in (0, 1):
                    rgb = d.team_rgb(t)
                    name = duel.team_label(mode, t)
                    if duel.RAIDED[mode]:
                        name = "%s: %s" % (duel.TEAM_NAMES[(t ^ d.defend_colour) & 1], name)
                    side = [i for i, e in enumerate(party) if e[3] == t]
                    room = ("%d / %d" % (len(side), sz[t])) if sz else str(len(side))
                    text(ctx, "%s  %s" % (name, room), x0, y, 12, rgb, -1)
                    y += step - 2
                    for i in side:
                        entry(i, y, rgb)
                        y += step
                drawn = [i for i, e in enumerate(party) if e[3] == duel.UNKNOWN]
                if drawn:
                    text(ctx, "SIDES DRAWN AT THE START", x0, y, 12, cockpit.YELLOW, -1)
                    y += step - 2
                    for i in drawn:
                        entry(i, y, cockpit.GREY)
                        y += step
            else:
                for k in range(len(party)):
                    entry(k, y, cockpit.ship_rgb(party[k][1]))
                    y += step
            if not d.guests:
                text(ctx, "nobody yet: JOIN SERVER on a badge", -hw + 18, y, 10, cockpit.GREY, -1)
                y += 15
        y += 8
        about = [p for p in d.lobby() if p not in d.guests]
        if about:
            text(ctx, "ABOUT", -hw + 10, y, 11, cockpit.WHITE, -1)
            y += 16
            for p in about[:6]:
                text(ctx, p.name, -hw + 18, y, 10, cockpit.ship_rgb(p.colour), -1)
                y += 13
        games = [g for g in srv.spec.games() if g[0] != srv.tee.link.id]
        if games:
            y += 8
            text(ctx, "OTHER GAMES (W: WATCH)", -hw + 10, y, 11, cockpit.WHITE, -1)
            y += 16
            for _, name, mode, n, flying in games[:4]:
                text(ctx, "%s: %s, %d%s" % (name, duel.MODE_NAMES[mode], n,
                                            " FLYING" if flying else ""), -hw + 18, y, 10,
                     cockpit.GREY, -1)
                y += 13

    def _draw_over(self):
        """Over the views: the countdown, the E prompt, the hint."""
        surf = self.view.window
        w, h = surf.get_size()
        ctx = spectate_view.hd_ctx(surf, h / float(VIEW))
        d = self.srv.duel
        if self.srv.flying and d.count_t > 0:
            cockpit.text(ctx, str(int(d.count_t + 0.999)), 0, -10, 48, cockpit.YELLOW)
        if self.end_at is not None and self.view.clock() - self.end_at <= END_AGAIN:
            cockpit.text(ctx, "PRESS E AGAIN TO END THE GAME", 0, 40, 14, cockpit.YELLOW)


def run(link, ace, full=False, frames=None, size=(960, 540)):
    """The server's window (run.py --spectate): setup and lobby, then the game's views."""
    window = spectate_view.open_window(full, size)
    pygame.display.set_caption("Ace Commander: server")
    app = ServerApp(link, ace.SHIPS, window)
    app.full = full
    spectate_view.loop(app, link, full, frames, size)
