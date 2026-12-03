"""OPTIONS, one menu with pages (build 202, plans/MENUS.md): the same lines from the
title screen, docked and the pause menu; lines that can't change here faded, with
why; HARDCORE and the commander's LEVEL fixed; practice's level at once; FRAME TIME
an option, saved; TILT SETUP and NAME in flight; DEBUG inside OPTIONS. Uses the
game's own content, so it runs without Elite's files."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs
from badge_stubs import tick, CountCtx

bs.install()
leds, bus = bs.install_leds()
import ace_commander
from ace_commander import commander, optmenu
mod = ace_commander.ace
SAVE = os.path.join(HERE, "shots", "test_options_cmdr.json")
os.makedirs(os.path.dirname(SAVE), exist_ok=True)
if os.path.exists(SAVE):
    os.remove(SAVE)
mod.SAVE_PATH = SAVE
mod.DEBUG_MENU = True


def labels(a, page):
    return [l for l, w in a._opt_lines(page)]


def fits(a):
    """The frame's text stays inside the round screen."""
    c = CountCtx()
    a.draw(c)
    for s, (x, y), size in c.texts:
        assert (x * x + y * y) ** 0.5 + size / 2 <= 120.5, (s, x, y)
    return [t[0] for t in c.texts]


def to_page(a, page):
    """From OPTIONS' top page, C on a page's name."""
    a.om.page = None
    a.om.sel = labels(a, None).index(page)
    tick(a, fresh=["C"])
    assert a.om.page == page, (a.om.page, page)


def every_page_fits(a):
    for page in [None] + [p for p in labels(a, None) if p in optmenu.PAGES[:-1]]:
        a.om.page = page
        for i in range(len(a._opt_lines(page))):
            a.om.sel = i
            fits(a)
    a.om.reset()


# ---- the menu's own moves (optmenu.Menu) --------------------------------------------
m = optmenu.Menu()
top = [("GAME", None), ("CONTROLS", None), ("DEBUG", None)]
assert m.step(top, False, True, False, False, False, False) is None and m.sel == 1
assert m.step(top, False, False, False, False, True, False) == ("open", "CONTROLS")
assert m.page == "CONTROLS" and m.sel == 0 and m.top_sel == 1
page = [("STEER: JOYSTICK", None), ("HARDCORE: ON", "FIXED")]
assert m.step(page, False, False, True, False, False, False) == ("change", "STEER: JOYSTICK", True)
m.sel = 1
assert m.step(page, False, False, False, True, False, False) == ("refused", "FIXED")
assert m.step(page, False, False, False, False, False, True) == ("back",) and m.page is None and m.sel == 1
m.sel = 2
assert m.step(top, False, False, False, False, True, False) == ("change", "DEBUG", False)
assert m.step(top, False, False, False, False, False, True) == ("close",)
print("optmenu: pick, open, change, refused, back, close: ok")

# ---- the title screen, no commander -----------------------------------------------------
a = ace_commander.AceCommander()
assert a.cmdr is None
bs.choose(a, "OPTIONS")
assert a.mode == "options" and a.om.page is None
tops = labels(a, None)
assert tops == ["GAME", "CONTROLS", "SOUND & LIGHTS", "DISPLAY", "MULTIPLAYER", "DEBUG"], tops  # no COMMANDER yet
tx = fits(a)
assert "OPTIONS" in tx and "more with a commander" in tx
DATA = ["DATA: " + ("OWN" if a.own_ships else "ELITE")] if mod.HAVE_ELITE_SHIPS else []  # only with Elite's files
assert labels(a, "GAME") == ["PRACTICE LEVEL: NORMAL", "PRACTICE HARDCORE: OFF"] + DATA, labels(a, "GAME")
assert labels(a, "CONTROLS")[:3] == ["STEER: JOYSTICK", "CONTROLS: NORMAL", "TILT SETUP"]
assert labels(a, "SOUND & LIGHTS") == ["LEDS: ON"]
assert labels(a, "DISPLAY") == ["FRAME TIME: ON"], "FRAME TIME: an option now"
every_page_fits(a)
# practice's level and HARDCORE here, the same values as its page; saved
to_page(a, "GAME")
tick(a, fresh=["JOYRIGHT"]); assert a.p_level == 2
tick(a, fresh=["JOYDOWN"]); tick(a, fresh=["C"]); assert a.p_hardcore
opts = json.load(open(mod.options_path()))
assert opts["practice_level"] == 2 and opts["practice_hardcore"] is True
tick(a, fresh=["C"]); tick(a, fresh=["JOYUP"]); tick(a, fresh=["JOYLEFT"])
assert a.p_level == 1 and not a.p_hardcore
# FRAME TIME (was DEBUG's): saved, and read at the next start
tick(a, fresh=["F"]); to_page(a, "DISPLAY")
tick(a, fresh=["C"]); assert not a.show_ms
assert json.load(open(mod.options_path()))["frame_time"] is False
assert not ace_commander.AceCommander().show_ms, "loaded from options.json"
tick(a, fresh=["C"]); assert a.show_ms
assert not any(k == "FRAME TIME" for k in dict(mod.DEBUG_GROUPS)["DISPLAY"]), "not DEBUG's now"
# F: a page back, then the title screen
tick(a, fresh=["F"]); assert a.mode == "options" and a.om.page is None
tick(a, fresh=["F"]); assert a.mode == "menu"
print("title screen OPTIONS: pages, practice's level, FRAME TIME saved, F back: ok")

# ---- a commander: GAME's LEVEL and HARDCORE fixed; DATA only on the title screen ------
bs.choose(a, "NEW COMMANDER")
tick(a, fresh=["JOYDOWN"]); tick(a, fresh=["JOYRIGHT"])     # HARDCORE: ON
tick(a, fresh=["C"])
assert a.mode == "docked" and a.cmdr.hardcore and a.cmdr.level == 1
tick(a, fresh=["C"]); d = a.dock
assert d.name() == "OPTIONS" and a.om.page is None, "C on Status: OPTIONS' top page"
assert labels(a, None) == ["GAME", "COMMANDER", "CONTROLS", "SOUND & LIGHTS", "DISPLAY", "MULTIPLAYER",
                           "DEBUG"]
fits(a)
every_page_fits(a)
assert a._opt_lines("GAME")[:2] == [("LEVEL: NORMAL", "SET BY NEW COMMANDER"), ("HARDCORE: ON", "FIXED")]
to_page(a, "GAME")
tick(a, fresh=["JOYDOWN"])          # HARDCORE
tx = fits(a)
assert "FIXED" in tx, "a faded line says why"
tick(a, fresh=["C"]); tick(a, fresh=["JOYRIGHT"])
assert a.cmdr.hardcore and a.om_msg == "FIXED", "C on it: nothing, and why"
tick(a, fresh=["JOYUP"]); tick(a, fresh=["C"])
assert a.cmdr.level == 1, "the commander's level: only NEW COMMANDER sets it"
assert a._opt_why("PRACTICE HARDCORE: OFF") is None, "docked: practice's HARDCORE can change"
if mod.HAVE_ELITE_SHIPS:
    assert a._opt_why("DATA: " + ("OWN" if a.own_ships else "ELITE")) == "ON THE TITLE SCREEN"
# COMMANDER: Hardcore's SAVE COMMANDER docked; DOCKING fixed at MANUAL
cl = a._opt_lines("COMMANDER")
assert cl[0] == ("SAVE COMMANDER", None) and cl[2] == ("DOCKING: MANUAL", "HARDCORE"), cl
tick(a, fresh=["F"]); to_page(a, "COMMANDER")
tick(a, fresh=["C"]); assert labels(a, "COMMANDER")[0] == "COMMANDER SAVED"
# E and B change tab from OPTIONS, A launches (as from any tab)
tick(a, fresh=["F"]); tick(a, fresh=["F"]); assert d.name() == "STATUS"
tick(a, fresh=["C"]); tick(a, fresh=["B"]); assert d.name() == "INVENTORY", "B: the next tab"
d.go(0); tick(a, fresh=["C"]); tick(a, fresh=["KEY_9"]); assert d.name() == "STATUS", "9: Status"
print("docked OPTIONS: LEVEL and HARDCORE fixed, faded with why, SAVE COMMANDER, tabs: ok")

# ---- in flight: the pause menu has the game's lines and OPTIONS; DEBUG is inside ----
d.go(0); tick(a, fresh=["A"])
for _ in range(200):
    tick(a)
    if a.mode == "flight":
        break
assert a.mode == "flight" and a.career
tick(a, fresh=["A"]); assert a.paused
top = a._fitems_top()
assert "OPTIONS" in top and "SETTINGS" not in top and "DEBUG" not in top, top
assert top[:2] == ["RESUME", "VIEW: FRONT"] and top[-1] == "QUIT TO TITLE", top
a.fmenu = top.index("OPTIONS"); tick(a, fresh=["C"])
assert a.fsub == "options" and a.om.page is None
assert labels(a, None)[-1] == "DEBUG"
every_page_fits(a)
assert a._opt_why("PRACTICE HARDCORE: OFF") == "NOT IN FLIGHT"
assert a._opt_why("NAME: " + mod.cmdr_name(a.cmdr).upper()) is None, "NAME in flight too"
assert a._opt_why("TILT SETUP") is None, "TILT SETUP in flight too"
# NAME: the keyboard's page draws over the pause menu
to_page(a, "COMMANDER")
a.om.sel = [i for i, l in enumerate(labels(a, "COMMANDER")) if l.startswith("NAME")][0]
tick(a, fresh=["C"]); assert a.namer is not None, "the name's page opened"
assert "COMMANDER NAME" in fits(a), "drawn in flight"
tick(a, fresh=["KEY_ESCAPE"]); assert a.namer is None and a.paused
# TILT SETUP and back
tick(a, fresh=["F"]); to_page(a, "CONTROLS")
a.om.sel = labels(a, "CONTROLS").index("TILT SETUP"); tick(a, fresh=["C"])
assert a.mode == "tiltset" and a.ts_from == "flight"
fits(a)
tick(a, fresh=["F"]); assert a.mode == "flight" and a.paused and a.fsub == "options" and a.om.page == "CONTROLS"
# DEBUG from OPTIONS, and F back to it
tick(a, fresh=["F"])
a.om.sel = labels(a, None).index("DEBUG"); tick(a, fresh=["C"])
assert a.fsub == "debug" and a.debug_from == "options"
tick(a, fresh=["F"]); assert a.fsub == "options" and labels(a, None)[a.om.sel] == "DEBUG"
tick(a, fresh=["F"]); assert a.fsub is None and a._fitems()[a.fmenu] == "OPTIONS"
tick(a, fresh=["A"]); assert not a.paused
print("pause menu: game lines + OPTIONS, NAME and TILT SETUP in flight, DEBUG inside: ok")

# ---- combat practice: its level changes at once; its HARDCORE waits -----------------
a.mode = "menu"; a.paused = False; a.fsub = None
p = ace_commander.AceCommander()
p.p_level = 1
bs.choose(p, "COMBAT PRACTICE")
assert p.mode == "flight" and not p.career and p.game.level == 1
tick(p, fresh=["A"]); p.fmenu = p._fitems_top().index("OPTIONS"); tick(p, fresh=["C"])
assert "COMMANDER" not in labels(p, None) or p.cmdr is not None
to_page(p, "GAME")
p.om.sel = [i for i, l in enumerate(labels(p, "GAME")) if l.startswith("PRACTICE LEVEL")][0]
tick(p, fresh=["JOYRIGHT"])
assert p.p_level == 2 and p.game.level == 2, "at once (Brian)"
assert p.game.damage_k == mod.game.LEVELS[2][2], "the level's numbers too"
tick(p, fresh=["JOYDOWN"]); tick(p, fresh=["C"])
assert not p.p_hardcore and p.om_msg == "NOT IN FLIGHT"
tick(p, fresh=["JOYUP"]); tick(p, fresh=["JOYLEFT"]); assert p.game.level == 1
print("practice flight: PRACTICE LEVEL at once, PRACTICE HARDCORE not in flight: ok")

# ---- MULTIPLAYER page: only with a radio; PLAYER opens the lobby's page and comes back --
r = ace_commander.AceCommander()
keep = r.platform.radio
r.platform.radio = None
assert "MULTIPLAYER" not in labels(r, None), "no radio: no page"
r.platform.radio = keep
assert "MULTIPLAYER" in labels(r, None)
assert labels(r, "MULTIPLAYER") == ["PLAYER", "NAMES: SHOWN"]
bs.choose(r, "OPTIONS"); to_page(r, "MULTIPLAYER")
tick(r, fresh=["C"]); assert r.mode == "player" and r.pl_from == "options"
fits(r)
tick(r, fresh=["F"]); assert r.mode == "options" and r.om.page == "MULTIPLAYER", "back to OPTIONS"
print("MULTIPLAYER page: PLAYER from OPTIONS and back: ok")

# ---- a host's own lines (platform.settings: the Pi's LAYOUT, FULL SCREEN, HD) ----------
h = ace_commander.AceCommander()
seen = []
h.platform.settings = lambda: (("HD: " + ("ON" if seen else "OFF"), lambda: seen.append(1)),)
assert labels(h, "DISPLAY") == ["HD: OFF", "FRAME TIME: ON"]
h._change("HD: OFF", False)
assert seen == [1] and labels(h, "DISPLAY")[0] == "HD: ON"
print("host lines on DISPLAY: ok")

# ---- the fitted screens (hosts' --wide): each OPTIONS page its own placement ----------
sys.path.insert(0, os.path.join(REPO, "hosts"))
import fit_core
h.mode = "options"; h.om.page = None
k1 = fit_core.screen_key(h)
h.om.page = "DISPLAY"
assert fit_core.screen_key(h) != k1, (k1, fit_core.screen_key(h))
os.remove(SAVE)
print("ALL OPTIONS TESTS PASSED")
