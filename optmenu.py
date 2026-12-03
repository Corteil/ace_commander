"""The OPTIONS menu's pages and how they are moved round (build 202,
plans/MENUS.md): one menu, the same from the title screen, docked (C on
Status, =) and the pause menu. Its top page lists the pages; each page lists
its lines. Which lines there are, and why a line can't change here, the game
works out (ace.AceCommander._opt_lines); this keeps the place in the menu and
turns the buttons into what to do. Imports nothing.

A line is (label, why): why is None if it can change here, else a few words
saying why not ("FIXED", "ON THE TITLE SCREEN"); such a line is drawn faded.
"""

# the pages, in order (DEBUG only with the DEBUG menu)
PAGES = ("GAME", "COMMANDER", "CONTROLS", "SOUND & LIGHTS", "DISPLAY", "MULTIPLAYER", "DEBUG")
# lines that open a page of their own elsewhere in the game, not a value to change
OPENERS = ("TILT SETUP", "PLAYER", "DEBUG")


class Menu:
    """Where we are in OPTIONS: page None is the top page (the list of pages);
    flat: a device with too few buttons for pages (the Tufty without its Pad) has
    every line on the top page."""

    def __init__(self):
        self.page = None
        self.sel = 0            # the chosen line on this page
        self.top_sel = 0        # and on the top page, kept while a page is open

    def reset(self):
        self.page = None
        self.sel = 0
        self.top_sel = 0

    def step(self, lines, up, down, left, right, confirm, cancel):
        """One frame's buttons on a page whose lines are given. Returns what to do:
        None, ("close",), ("open", page), ("change", label, left) or
        ("refused", why) (C or left / right on a faded line)."""
        n = len(lines)
        if cancel:
            if self.page is None:
                return ("close",)
            self.sel = self.top_sel     # back on the page's own line
            self.page = None
            return ("back",)
        if not n:
            return None
        self.sel %= n
        if up:
            self.sel = (self.sel - 1) % n
            return None
        if down:
            self.sel = (self.sel + 1) % n
            return None
        if not (confirm or left or right):
            return None
        label, why = lines[self.sel]
        if why is not None:
            return ("refused", why)
        if self.page is None and label in PAGES and label != "DEBUG":
            if left:
                return None     # left on a page's name: nothing (C or right opens it)
            self.top_sel = self.sel
            self.page = label
            self.sel = 0
            return ("open", label)
        if label in OPENERS and left:
            return None         # left on TILT SETUP, PLAYER or DEBUG: nothing
        return ("change", label, left)

    def title(self):
        return "OPTIONS" if self.page is None else self.page
