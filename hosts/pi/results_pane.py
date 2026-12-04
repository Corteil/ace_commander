"""The results on the server's screen (build 208, plans/MULTIPLAYER_EXTRAS.md): the table
of players (kills, deaths, K/D, the match score, the Elite rating, awards), the kill table
(who destroyed whom) and each award with who won it. Drawn over the views when a round
ends, and on its own after the game. Pi and PC only."""
import importlib

import spectate
import tally

cockpit = importlib.import_module(spectate.PKG + ".cockpit")

PANEL = (0, 0, 0, 0.88)     # the panel behind the results (over the views)
ROW = 12                    # a player's line
AWARD_ROW = 10              # and their awards under it
AWARD_RGB = (1.0, 0.8, 0.3)
WIN_RGB = cockpit.YELLOW
CHAR_W8 = 4.6               # a size-8 letter's width (game pixels), near enough to wrap by


def _wrap(words, room):
    """Award names joined into lines of at most room characters."""
    out, line = [], ""
    for wd in words:
        t = (line + "   " + wd) if line else wd
        if line and len(t) > room:
            out.append(line)
            t = wd
        line = t
    if line:
        out.append(line)
    return out


def _short(s, n):
    return s if len(s) <= n else s[:n - 1] + "."


def draw_results(ctx, lines, title, hw, hh, rgb_of=None, number=None, foot=None):
    """lines: [tally.Line], the best first. rgb_of(slot): a player's colour; number(slot):
    their number as shown (the kill table's columns). In hw x hh game pixels round the
    middle."""
    text = cockpit.text
    ctx.rgba(*PANEL).rectangle(-hw, -hh, 2 * hw, 2 * hh).fill()
    rgb_of = rgb_of or (lambda s: cockpit.WHITE)
    number = number or (lambda s: s + 1)
    w = 2 * hw
    left = -hw + 10
    y = -hh + 14
    text(ctx, title, 0, y, 15, WIN_RGB)
    y += 18
    if not lines:
        text(ctx, "NOBODY PLAYED", 0, y, 11, cockpit.GREY)
        return
    cols = [("PLAYER", left, -1), ("K", left + w * 0.30, 0), ("D", left + w * 0.36, 0),
            ("K/D", left + w * 0.43, 0), ("SCORE", left + w * 0.52, 0),
            ("RATING", left + w * 0.58, -1), ("NEMESIS", left + w * 0.80, -1)]
    if not any(getattr(l, "nemesis", None) for l in lines):
        cols = cols[:-1]                # no nemesis anywhere (co-op): no column (build 218)
    for name, x, align in cols:
        text(ctx, name, x, y, 9, cockpit.GREY, align)
    y += ROW
    for i, l in enumerate(lines):
        rgb = rgb_of(l.slot)
        nem = getattr(l, "nemesis", None)
        vals = ["%d %s" % (number(l.slot), _short(l.name, 12)), str(l.kills), str(l.deaths),
                l.kd, str(l.points), l.rank,
                ("%s (%d)" % (_short(nem[0], 10), nem[1])) if nem else "-"]
        for (name, x, align), v in zip(cols, vals):
            c = rgb if name == "PLAYER" else (WIN_RGB if name == "RATING" and i == 0
                                               else cockpit.WHITE)
            text(ctx, v, x, y, 10, c, align)
        y += AWARD_ROW
        for part in _wrap(l.award_names(), (w - 30) / CHAR_W8):   # their awards, under it
            text(ctx, part, left + 12, y, 8, AWARD_RGB, -1)
            y += AWARD_ROW
        y += ROW - AWARD_ROW
    y += 4
    # the kill table: who destroyed whom; the diagonal is crashes (destroyed by nobody)
    order = sorted(l.slot for l in lines)
    by_slot = {l.slot: l for l in lines}
    kt = "KILL TABLE: ROW DESTROYED COLUMN  (DIAGONAL: CRASHES)"
    if len(kt) * CHAR_W8 > w - 20:
        kt = "KILLS: ROW DESTROYED COLUMN"
    text(ctx, kt, left, y, 8, cockpit.GREY, -1)
    y += ROW - 2
    cw = min(24, (w - 90) / max(1, len(order)))
    x0 = left + 80
    for j, s in enumerate(order):
        text(ctx, str(number(s)), x0 + j * cw, y, 9, rgb_of(s))
    y += ROW - 2
    for s in order:
        if y > hh - 16:
            break
        l = by_slot[s]
        text(ctx, "%d %s" % (number(s), _short(l.name, 10)), left, y, 9, rgb_of(s), -1)
        for j, v in enumerate(order):
            n = l.crashes if v == s else l.victims[j]
            c = cockpit.GREY if n == 0 else (cockpit.RED if v == s else cockpit.WHITE)
            text(ctx, str(n), x0 + j * cw, y, 9, c)
        y += ROW - 2
    if foot:
        text(ctx, foot, 0, hh - 8, 9, cockpit.GREY)


def draw_round(ctx, lines, title, hw, hh, rgb_of=None, number=None, game=None):
    """A round's end: each player's kills and deaths this round (Brian: "only kill / deaths
    shown at the end of rounds"), the most kills first; with game (slot -> tally.Line, the game
    so far) the game's kills and deaths beside them too, and each one's nemesis (build 217)."""
    text = cockpit.text
    rgb_of = rgb_of or (lambda s: cockpit.WHITE)
    number = number or (lambda s: s + 1)
    rows = sorted(lines, key=lambda l: (-l.kills, l.deaths, l.slot))
    h = 58 + ROW * 1.5 * len(rows)
    top = -h / 2.0
    ctx.rgba(*PANEL).rectangle(-hw, top, 2 * hw, h).fill()
    y = top + 14
    text(ctx, title, 0, y, 15, WIN_RGB)
    y += 20
    xn = -hw + 12
    nems = any((game[l.slot].nemesis if game and l.slot in game else
                (None if game else l.nemesis)) for l in rows)   # none (co-op): no column
    if game:                            # ROUND K D | GAME K D | NEMESIS
        xs = [xn + 2 * hw * f for f in (0.30, 0.37, 0.48, 0.55, 0.64)]
        text(ctx, "ROUND", (xs[0] + xs[1]) / 2, y, 9, cockpit.GREY)
        text(ctx, "GAME", (xs[2] + xs[3]) / 2, y, 9, cockpit.GREY)
        y += ROW
        heads = (("K", xs[0], 0), ("D", xs[1], 0), ("K", xs[2], 0), ("D", xs[3], 0),
                 ("NEMESIS", xs[4], -1))
    else:
        xs = [xn + 2 * hw * f for f in (0.48, 0.62, 0.72)]
        heads = (("KILLS", xs[0], 0), ("DEATHS", xs[1], 0), ("NEMESIS", xs[2], -1))
    if not nems:
        heads = heads[:-1]
    for name, x, align in heads:
        text(ctx, name, x, y, 9, cockpit.GREY, align)
    y += ROW * 1.3
    for l in rows:
        text(ctx, "%d %s" % (number(l.slot), _short(l.name, 12)), xn, y, 12, rgb_of(l.slot), -1)
        g = game.get(l.slot) if game else None
        nem = (g.nemesis if g is not None else None) if game else l.nemesis
        vals = [str(l.kills), str(l.deaths)]
        if game:
            vals += [str(g.kills) if g else "-", str(g.deaths) if g else "-"]
        vals.append("%s (%d)" % (_short(nem[0], 10), nem[1]) if nem else "-")
        for (name, x, align), v in zip(heads, vals):
            text(ctx, v, x, y, 12 if name != "NEMESIS" else 10,
                 cockpit.GREY if v == "-" else cockpit.WHITE, align)
        y += ROW * 1.5


def title_for(spec, final):
    """The panel's title: the round's, or the game's at the end."""
    if final:
        return "GAME OVER: FINAL RESULTS"
    if spec.rounds == 1:                # a one-round game: no "round 1 of 1" (build 215)
        return "RESULTS"
    of = (" OF %d" % spec.rounds) if spec.rounds else ""
    return "ROUND %d%s RESULTS" % (spec.match + 1, of)
