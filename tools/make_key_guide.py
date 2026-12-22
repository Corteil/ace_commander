"""The Ace Commander key guides, an A4 page each (the Pi's two): the badge (its buttons and the
Keyboard Hexpansion), the Raspberry Pi (keyboard and game pad), the Tufty 2350
(its five buttons and the Qw/ST Pad) and the M5 CardputerZero (its keyboard).

Usage: python tools/make_key_guide.py [--platform badge|pi|server|tufty|picosystem|all] [out.pdf]
With no file given: key_guide.pdf (the badge), key_guide_pi.pdf, key_guide_tufty.pdf
in the repo folder (gitignored). tools/make_release.py puts the Pi's and the
Tufty's guide in their zips as KEY_GUIDE.pdf, and the server's (the spectator and the
director's desk, build 246) in the Pi's as SERVER_GUIDE.pdf.

Needs ReportLab and the DejaVu fonts (Debian: python3-reportlab, fonts-dejavu-core).
DejaVu is used because ReportLab's built-in Helvetica has no arrow or minus
glyphs. The build number comes from metadata.json. When a key changes in
ace.py, hosts/pi/keys_pi.py / pad_pi.py or hosts/tufty/controls_tufty.py,
change it here too.
"""
import argparse
import json
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Table,
                                TableStyle, KeepTogether, FrameBreak)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(REPO, "metadata.json")) as f:
    BUILD = json.load(f).get("version", "?")

D = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Sans", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Bold", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Mono", D + "DejaVuSansMono-Bold.ttf"))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold")

INK = colors.HexColor("#1b1f24")
ACCENT = colors.HexColor("#1f6f43")
RULE = colors.HexColor("#c9d1d9")
SHADE = colors.HexColor("#f2f5f7")
KEYBG = "#e6eaee"

title = ParagraphStyle("t", fontName="Sans-Bold", fontSize=20, leading=24, textColor=INK)
sub = ParagraphStyle("s", fontName="Sans", fontSize=9, leading=11, textColor=colors.HexColor("#57606a"))
head = ParagraphStyle("h", fontName="Sans-Bold", fontSize=11, leading=14, textColor=ACCENT,
                      spaceBefore=7, spaceAfter=3)
cell = ParagraphStyle("c", fontName="Sans", fontSize=8.7, leading=11, textColor=INK)
note = ParagraphStyle("n", fontName="Sans", fontSize=8.2, leading=10.4, textColor=colors.HexColor("#424a53"),
                      spaceBefore=2)


def k(*names):
    """Keys drawn as caps."""
    return " ".join('<font name="Mono" size="8.2" backColor="%s">&nbsp;%s&nbsp;</font>' % (KEYBG, n)
                    for n in names)


def table(rows, widths, header=None):
    data = []
    if header:
        data.append([Paragraph("<b>%s</b>" % h, cell) for h in header])
    for r in rows:
        data.append([Paragraph(c, cell) for c in r])
    t = Table(data, colWidths=widths)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
             ("TOPPADDING", (0, 0), (-1, -1), 1.9), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.9),
             ("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), SHADE))
    t.setStyle(TableStyle(style))
    return t


def section(name, *flow):
    return KeepTogether([Paragraph(name, head)] + list(flow))


W = (A4[0] - 24 * mm - 8 * mm) / 2      # column width
A, B, C = W * 0.36, W * 0.30, W * 0.34   # action / first device column / second


# ---- the badge --------------------------------------------------------------------------

def badge():
    H = ["Action", "Badge", "Keyboard"]
    left = [
        section("FLYING", table([
            ["Pitch (nose up / down)", "Joystick " + k("↑", "↓"), k("W", "S") + " or " + k("↑", "↓")],
            ["Roll left / right", "Joystick " + k("←", "→"), k("A", "D") + " or " + k("←", "→")],
            ["Fire lasers (hold)", k("C") + " or press joystick", k("Space") + " " + k("F") + " " + k("Enter")],
            ["Speed up / slow down", k("F") + " / " + k("E"), k("+") + " / " + k("−") + " or " + k("E") + " / " + k("Q")],
            ["Fire missile", k("D"), k("M")],
            ["Energy bomb", k("B"), k("Backspace") + " (or " + k("Tab") + "*)"],
            ["Escape pod (if fitted)", "—", k("Esc")],
            ["Jump drive (in-system)", "Hold " + k("F") + " at full speed", "Hold " + k("J")],
            ["Views: front / rear / left / right", "Menu line VIEW", k("1", "2", "3", "4")],
            ["Docking computer on / off", "Menu line", k("C") + " / " + k("P")],
            ["Pause menu", k("A"), k("P") + " (when the docking computer is off)"],
        ], [A, B, C], H)),
        Paragraph("Speed keys also work as " + k("=") + " / " + k("_") + " (no Shift). The jump drive needs full speed, no ships on the radar and no planet or sun "
                  "close by (“MASS LOCKED”). With tilt steering: tilt to steer, tap "
                  + k("D") + " to re-zero, hold " + k("D") + " to fire a missile.", note),

        section("HYPERSPACE", table([
            ["Hyperspace to the target", "Menu HYPERSPACE", k("H")],
            ["Galactic hyperdrive (if fitted)", "Menu GALACTIC JUMP", k("Shift") + " + " + k("H") + " (or " + k("Ctrl") + " + " + k("H") + "*)"],
            ["Pick a target", "Chart: " + k("C"), "Chart: " + k("Enter")],
        ], [A, B, C], H)),
        Paragraph(k("H") + " with no target opens the local chart. On a chart, "
                  + k("C") + " only selects the system (the line under its name says TARGET); "
                  "then " + k("H") + " jumps.", note),

        section("HARDCORE MODE", table([
            ["Fire the E.C.M.", k("E") + " + " + k("F") + " together", k("R")],
            ["Arm / disarm a missile", k("D") + " arms, " + k("D") + " again fires", k("T") + " / " + k("U")],
        ], [A, B, C], H)),
        Paragraph("Select HARDCORE: ON when you make a new commander (it stays for that commander), "
                  "or on the Combat practice page. "
                  "In Hardcore " + k("R") + " is the E.C.M.; "
                  "missiles lock only while armed; docking is by hand only, unless you have "
                  "bought a docking computer.", note),
        Paragraph("<b>MULTIPLAYER</b> (2-4 badges): the E.C.M. is by hand: " + k("B") + " on the badge, "
                  + k("R") + " on a keyboard; Hardcore's rules don't apply (missiles lock by themselves). Duel destroyed: " + k("C") + " next round; other modes "
                  "come back by themselves. " + k("F") + " leaves the game.", note),
    ]

    right = [
        section("SCREENS IN FLIGHT  (Elite's f4–f9)", table([
            [k("5"), "Galactic chart"], [k("6"), "Local chart"],
            [k("7"), "System data (target, or here)"], [k("8"), "Market prices (view only)"],
            [k("9"), "Commander status"], [k("0"), "Inventory (hold)"],
        ], [W * 0.18, W * 0.82])),
        Paragraph("The game keeps running, as in Elite. Press the same key, " + k("C") + ", "
                  + k("F") + " or " + k("Esc") + " to go back to space; " + k("1") + "–" + k("4")
                  + " go back in that view. On a screen only steering, speed and lasers work, and "
                  "the lasers can't hit anything. Missiles, E.C.M., " + k("J") + " and the bomb wait "
                  "until you are looking at space.", note),

        section("ON A SCREEN OR CHART", table([
            ["Move the cursor / scroll", "Joystick", k("↑", "↓", "←", "→")],
            ["Select target (chart)", k("C"), k("Enter")],
            ["System data (chart)", k("D"), k("D")],
            ["Back to space", k("F"), k("Esc")],
        ], [A, B, C], H)),

        section("PAUSE MENU", table([
            ["Pick a line", "Joystick " + k("↑", "↓"), k("↑", "↓")],
            ["Choose", k("C"), k("Enter")],
            ["Change a setting / the VIEW", "Joystick " + k("←", "→"), k("←", "→")],
            ["Back / resume", k("F") + " / " + k("A"), k("Esc") + " / " + k("P")],
        ], [A, B, C], H)),

        section("DOCKED", table([
            [k("1"), "Launch (badge: " + k("A") + ")"],
            [k("2") + " " + k("8"), "Market: " + k("C") + " buys, " + k("D") + " sells"],
            [k("3"), "Market, on the first good in your hold (to sell)"],
            [k("4"), "Equip ship: " + k("C") + " buys"],
            [k("5") + " " + k("6") + " " + k("7"), "Galactic chart (" + k("B") + ": find) · local chart · system data"],
            [k("9") + " / " + k("0"), "Status (" + k("C") + ": Options) / Inventory (" + k("C") + ": sell all)"],
            [k("−") + " / " + k("="), "Shipyard (Repair Shop inside) / Options"],
            ["Joystick " + k("←", "→"), "Next / previous screen (or " + k("E") + " / " + k("B") + ")"],
            [k("F") + " or " + k("Esc"), "Back to Status, then the title"],
        ], [W * 0.33, W * 0.67])),

        section("SHIP VIEWER", table([
            [k("C") + " or " + k("N"), "Next ship"], [k("P"), "Previous ship"],
            ["Joystick", "Turn it"], [k("F") + " or " + k("Esc"), "Back to the title"],
        ], [W * 0.33, W * 0.67])),
    ]
    return dict(
        heading="ACE COMMANDER · KEY GUIDE",
        sub="Badge buttons and keyboard keys, in flight and docked. Keys follow BBC "
            "Elite’s layout where the game has the same feature.",
        pages=[(left, right)],
        footer=["* Tab and Ctrl need the updated Keyboard Hexpansion driver "
                "(sodoku/tildagon-keebdexpansion PR #5); every other key works with either driver.",
                "Badge: buttons A–F round the screen, joystick in the "
                "middle.  Keyboard: the Tildagon Keyboard Hexpansion or a USB keyboard.",
                "Off the flight (docked, the title) the keyboard's A–F are "
                "the badge's buttons A–F, except while typing a name or a search."],
        device="the EMF Tildagon badge")


# ---- the Raspberry Pi -------------------------------------------------------------------

def pi():
    H = ["Action", "Keyboard", "Game pad"]
    A2, B2, C2 = W * 0.36, W * 0.34, W * 0.30
    left = [
        section("FLYING", table([
            ["Pitch (nose up / down)", k("W", "S") + " or " + k("↑", "↓"), "Right stick " + k("↑", "↓")],
            ["Roll left / right", k("A", "D") + " or " + k("←", "→"), "Right stick " + k("←", "→")],
            ["Yaw left / right", "—", "Left stick " + k("←", "→")],
            ["Fire lasers (hold)", k("Space") + " " + k("F") + " " + k("Enter"), k("RT")],
            ["Speed up / slow down", k("+") + " / " + k("−") + " or " + k("E") + " / " + k("Q"),
             "Left stick " + k("↑", "↓") + " (where it sits is the speed)"],
            ["Fire missile", k("M"), k("LT")],
            ["Energy bomb", k("Backspace") + " or " + k("Tab"), k("RB")],
            ["Escape pod (if fitted)", k("Esc"), "Hold " + k("Guide") + " 1 s"],
            ["Jump drive (in-system)", "Hold " + k("J"), "Hold " + k("A")],
            ["Views: front / rear / left / right", k("1", "2", "3", "4"),
             "D-pad " + k("↑", "↓", "←", "→") + " · next " + k("R3")],
            ["Docking computer on / off", k("C") + " / " + k("P"), k("B")],
            ["Pause menu", k("P") + " (docking computer off) or " + k("F1"), k("Start")],
        ], [A2, B2, C2], H)),
        Paragraph("Speed keys also work as " + k("=") + " / " + k("_") + " (no Shift). The jump "
                  "drive needs full speed, no ships on the radar and no planet or sun close by "
                  "(“MASS LOCKED”). The pad's left stick sets the speed: top full, middle half, "
                  "bottom stopped.", note),

        section("HYPERSPACE", table([
            ["Hyperspace to the target", k("H"), k("X")],
            ["Galactic hyperdrive (if fitted)", k("Shift") + " + " + k("H") + " or " + k("Ctrl") + " + " + k("H"),
             "Hold " + k("X") + " 1 s"],
            ["Pick a target", "Chart: " + k("Enter"), "Chart: " + k("A")],
        ], [A2, B2, C2], H)),
        Paragraph(k("H") + " with no target opens the local chart. On a chart, "
                  + k("Enter") + " only selects the system (the line under its name says TARGET); "
                  "then " + k("H") + " jumps.", note),

    ]

    right = [
        section("HARDCORE MODE", table([
            ["Fire the E.C.M.", k("R"), k("LB")],
            ["Arm / disarm a missile", k("T") + " / " + k("U"), k("L3") + " arms · " + k("LT") + " arms, then fires"],
        ], [A2, B2, C2], H)),
        Paragraph("Select HARDCORE: ON when you make a new commander (it stays for that commander), "
                  "or on the Combat practice page. In Hardcore " + k("R") + " is the E.C.M.; "
                  "missiles lock only while armed; docking is by hand "
                  "only, unless you have bought a docking computer.", note),
        Paragraph("<b>MULTIPLAYER</b> (start with " + k("--duel") + "): the E.C.M. is by hand: " + k("R")
                  + ", " + k("F2") + " or the pad's " + k("LB") + "; Hardcore's rules don't apply. Duel destroyed: " + k("Enter")
                  + " next round; other modes come back by themselves. " + k("Esc") + " twice goes back to the lobby.", note),

        section("SCREENS IN FLIGHT  (Elite's f4–f9)", table([
            [k("5"), "Galactic chart"], [k("6"), "Local chart"],
            [k("7"), "System data (target, or here)"], [k("8"), "Market prices (view only)"],
            [k("9"), "Commander status"], [k("0"), "Inventory (hold)"],
        ], [W * 0.18, W * 0.82])),
        Paragraph("Pad: " + k("Y") + " steps through local chart, galactic chart, status, "
                  "inventory and market, then back to space. The game keeps running, as in "
                  "Elite: steering, speed and lasers work, but the lasers can't hit anything. "
                  "Press the same key, " + k("Esc") + " or " + k("1") + "–" + k("4") + " to go back.", note),

        section("THE WINDOW", table([
            [k("F10"), "Badge layout (round) / Elite layout (3D view over a dashboard)"],
            [k("F11"), "Full screen / window"],
            [k("F12"), "Screenshot (in ~/Pictures/Ace Commander)"],
            ["Quit", "QUIT on the title screen, or close the window"],
        ], [W * 0.2, W * 0.8])),
    ]

    left2 = [
        section("ON A SCREEN OR CHART", table([
            ["Move the cursor / scroll", k("↑", "↓", "←", "→"), "D-pad"],
            ["Select target (chart)", k("Enter"), k("A")],
            ["System data (chart)", k("D"), k("X")],
            ["Find a system (galactic chart)", k("F2"), k("Back")],
            ["Back to space", k("Esc"), k("B")],
        ], [A2, B2, C2], H)),

        section("PAUSE MENU", table([
            ["Pick a line", k("↑", "↓"), "D-pad " + k("↑", "↓")],
            ["Choose", k("Enter"), k("A")],
            ["Change a setting / the VIEW", k("←", "→"), "D-pad " + k("←", "→")],
            ["Back / resume", k("Esc") + " / " + k("P"), k("B") + " / " + k("Start")],
        ], [A2, B2, C2], H)),

        section("SHIP VIEWER", table([
            ["Next ship", k("C") + " or " + k("N"), k("A")],
            ["Previous ship", k("P"), "—"],
            ["Turn it", k("↑", "↓", "←", "→"), "D-pad or left stick"],
            ["Back to the title", k("Esc"), k("B")],
        ], [A2, B2, C2], H)),
    ]

    right2 = [
        section("DOCKED", table([
            ["Launch", k("1"), k("Start")],
            ["Buy / choose", k("C") + " or " + k("Enter"), k("A")],
            ["Sell", k("D"), k("X")],
            ["Next / previous screen", k("→") + " / " + k("←"), k("RB") + " / " + k("LB")],
            ["Options", k("="), k("Back")],
            ["Find a system (galactic chart)", k("B"), k("Y")],
            ["Back to Status, then the title", k("Esc"), k("B")],
        ], [A2, B2, C2], H)),
        Paragraph("Screens by number: " + k("2") + " / " + k("8") + " market, " + k("3")
                  + " market on the first good in your hold, " + k("4") + " equip, " + k("5")
                  + " " + k("6") + " " + k("7") + " charts and system data, " + k("9")
                  + " status, " + k("0") + " inventory (" + k("C") + ": sell all), " + k("−")
                  + " shipyard (Repair Shop inside), " + k("=") + " options.", note),

    ]
    return dict(
        heading="ACE COMMANDER · KEY GUIDE · RASPBERRY PI",
        sub="Keyboard and game pad, in flight and docked. Keys follow BBC Elite’s layout "
            "where the game has the same feature; hints on screen name whatever you used last.",
        pages=[(left, right), (left2, right2)],
        heading2="RASPBERRY PI · SCREENS AND DOCKED",
        footer=["Game pad: any pad SDL knows (Xbox, PlayStation, 8BitDo...), its buttons named "
                "by position as on an Xbox pad: A bottom, B right, X left, Y top.",
                "The badge's buttons on the keyboard: " "F1–F6 are A–F, F7 the joystick pressed "
                "in. Docked and on the title the letters A–F are too (not while typing).",
                "Start options: --layout elite, --full, --sound, --debug. Saves go in "
                "~/.local/share/ace_commander/."],
        device="the Raspberry Pi")


def cardputerzero():
    H = ["Action", "Keys"]
    A2, B2 = W * 0.46, W * 0.54
    arrows = k("Fn") + " + " + k(";", ".", ",", "/")
    left = [
        section("FLYING", table([
            ["Pitch (nose up / down)", k("W", "S") + " or " + k("Fn") + " + " + k(";", ".")],
            ["Roll left / right", k("A", "D") + " or " + k("Fn") + " + " + k(",", "/")],
            ["Fire lasers (hold)", k("Space") + " " + k("F") + " " + k("Enter")],
            ["Speed up / slow down", k("+") + " / " + k("−") + " or " + k("E") + " / " + k("Q")],
            ["Fire missile", k("M")],
            ["Energy bomb", k("Backspace") + " or " + k("Tab")],
            ["Escape pod (if fitted)", k("Esc") + " (a tap)"],
            ["Jump drive (in-system)", "Hold " + k("J")],
            ["Views: front / rear / left / right", k("1", "2", "3", "4")],
            ["Docking computer on / off", k("C") + " / " + k("P")],
            ["Pause menu", k("P") + " (docking computer off)"],
        ], [A2, B2], H)),
        Paragraph(k("H") + " hyperspace to the target, " + k("Shift") + " + " + k("H")
                  + " the galactic hyperdrive. The jump drive needs full speed, no ships on the "
                  "radar and no planet or sun close by. Hardcore: " + k("R") + " is the E.C.M., "
                  + k("T") + " / " + k("U") + " arm / disarm a missile.", note),
        Paragraph("<b>MULTIPLAYER</b>: the E.C.M. is by hand, " + k("R") + " (missiles lock by "
                  "themselves; Hardcore's other rules don't apply).", note),
    ]
    right = [
        section("MENUS, DOCKED, TITLE", table([
            ["Move, pick a line, change it", k("W", "A", "S", "D") + " or " + arrows],
            ["Choose / buy", k("Enter") + ", " + k("C") + " or " + k("Z")],
            ["Sell / D's things", k("X")],
            ["Launch / the badge's A", k("Q") + " or " + k("1")],
            ["Next / previous screen (docked)", k("D") + " / " + k("A")],
            ["Options (docked)", k("=")],
            ["Back", k("Esc")],
        ], [A2, B2], H)),
        Paragraph("On menus and screens " + k("W") + k("A") + k("S") + k("D")
                  + " are the arrows, so the badge's A, C and D buttons move to " + k("Q") + ", "
                  + k("Z") + " and " + k("X") + "; the hints on screen name them. Typing a "
                  "name, every key types.", note),
        Paragraph("Docked by number: " + k("2") + " market, " + k("4") + " equip, "
                  + k("−") + " shipyard, " + k("9") + " status, " + k("0") + " inventory.", note),
        section("SCREENS IN FLIGHT", table([
            [k("5") + " " + k("6"), "Galactic / local chart"], [k("7"), "System data"],
            [k("8"), "Market prices (view only)"], [k("9"), "Commander status"],
            [k("0"), "Inventory"],
        ], [W * 0.22, W * 0.78])),
        Paragraph("On a screen " + k("W") + k("A") + k("S") + k("D") + " (or " + arrows
                  + ") move the cursor, " + k("Enter") + " / " + k("Z") + " targets, "
                  + k("X") + " system data, " + k("Esc") + " back to space.", note),
        Paragraph("A game pad works too: PAD_GUIDE.pdf draws the 8BitDo Micro's and other pads' "
                  "buttons. Options go on the launcher entry: "
                  "<font name=\"Mono\" size=\"7.6\">sudo sh install.sh --debug --duel --pad micro</font>. "
                  "Quit: hold " + k("Esc") + " (the launcher) or QUIT on the title screen.",
                  note),
    ]
    return dict(
        heading="ACE COMMANDER · KEYS · CARDPUTERZERO",
        sub="The M5 CardputerZero's own keyboard, in flight and docked. Keys follow BBC Elite’s "
            "layout where the game has the same feature.",
        pages=[(left, right)],
        heading2="",
        footer=["Fn + ; . , / are the arrow keys. Holding Esc quits through the launcher, so tap it "
                "for the escape pod.",
                "Saves go in ~/.local/share/ace_commander/, logs in ~/.cache/ace_commander/."],
        device="the M5 CardputerZero")


# ---- the Tufty 2350 ---------------------------------------------------------------------

def tufty():
    H = ["Action", "Tufty buttons", "Qw/ST Pad"]
    A3, B3, C3 = W * 0.34, W * 0.36, W * 0.30
    left = [
        section("FLYING", table([
            ["Pitch (nose up / down)", k("UP") + " / " + k("DOWN"), "D-pad " + k("↑", "↓")],
            ["Roll left / right", k("A") + " / " + k("C"), "D-pad " + k("←", "→")],
            ["Fire lasers (hold)", k("B"), k("A")],
            ["Speed up / slow down", k("A") + " + " + k("C") + ", then " + k("UP") + " / " + k("DOWN"),
             k("X") + " / " + k("Y")],
            ["Fire missile", "By itself", k("B")],
            ["Energy bomb", "—", k("−")],
            ["Jump drive (in-system)", "Hold " + k("UP") + " at full speed (speed mode)",
             "Hold " + k("X") + " at full speed"],
            ["Views, docking computer", "Pause menu", "Pause menu"],
            ["Pause menu", k("UP") + " + " + k("DOWN") + " together", k("+")],
        ], [A3, B3, C3], H)),
        Paragraph(k("A") + " + " + k("C") + " together switches " + k("UP") + " / " + k("DOWN")
                  + " between pitch and speed (the game says which); it stays so until you "
                  "switch again. The jump drive needs full speed, no ships on the radar and no "
                  "planet or sun close by (“MASS LOCKED”).", note),

        section("HYPERSPACE", table([
            ["Hyperspace / galactic jump", "Pause menu", "Pause menu"],
            ["Pick a target", "Chart: " + k("B"), "Chart: " + k("A")],
        ], [A3, B3, C3], H)),
        Paragraph("On a chart, select only picks the system (the line under its name says "
                  "TARGET); then choose HYPERSPACE on the pause menu.", note),

        section("HARDCORE MODE  (with the Pad)", table([
            ["Fire the E.C.M.", "—", k("X") + " + " + k("Y") + " together"],
            ["Arm / fire a missile", "—", k("B") + " arms, " + k("B") + " again fires"],
        ], [A3, B3, C3], H)),
        Paragraph("Select HARDCORE: ON when you make a new commander, or on the Combat practice "
                  "page. Missiles lock only while armed; docking is by hand only, unless you "
                  "have bought a docking computer.", note),
    ]

    right = [
        section("MENUS, SCREENS AND DOCKED", table([
            ["Move the cursor / scroll", k("UP") + " " + k("DOWN") + ", " + k("A") + " / " + k("C")
             + " as " + k("←", "→"), "D-pad"],
            ["Next / previous screen (docked)", k("C") + " / " + k("A"), "D-pad " + k("→") + " / " + k("←")],
            ["Select / buy / choose", k("B"), k("A")],
            ["Sell / system data", "—", k("B")],
            ["Back", k("A") + " + " + k("C") + " together", k("X")],
            ["Launch / pause menu", "—", k("+")],
            ["Find a system (galactic chart)", "—", k("Y")],
            ["The badge's B (bomb, next tab)", "—", k("−")],
        ], [A3, B3, C3], H)),

        section("TYPING A NAME OR A SEARCH", table([
            ["Change the letter", k("UP") + " / " + k("DOWN"), "D-pad " + k("↑", "↓")],
            ["Keep it, next letter", k("B"), k("A") + " or " + k("→")],
            ["Back a letter", k("C"), k("B") + " or " + k("←")],
            ["Done", k("A"), k("+")],
        ], [A3, B3, C3], H)),

        section("WITHOUT THE PAD",
            Paragraph("The Tufty's five buttons alone play Combat practice only: missiles fire by "
                      "themselves and every canister holds one. Plug a Pimoroni Qw/ST Pad into "
                      "the Qw/ST socket for the whole game: trading, docking, hyperspace and the "
                      "rest. The Tufty's buttons still work with the Pad in. Hints on screen "
                      "name whichever you pressed last.", note)),
    ]
    return dict(
        heading="ACE COMMANDER · KEY GUIDE · TUFTY 2350",
        sub="The Tufty’s buttons (A, B, C, UP, DOWN) and the Qw/ST Pad, in flight and docked.",
        pages=[(left, right)],
        footer=["Sound: a Qwiic buzzer (SparkFun, or Arduino Modulino) on the Qw/ST socket, "
                "if you have one.",
                "Install: unzip into the TUFTY drive's apps/ folder (the Mass Storage app, or "
                "double-tap RESET)."],
        device="the Pimoroni Tufty 2350")


# ---- the PicoSystem (build 274; keys: hosts/picosystem/pico_ace.py) ------------------------

def picosystem():
    H = ["Action", "Keys"]
    A2, B2 = W * 0.52, W * 0.48
    left = [
        section("FLYING", table([
            ["Steer: climb, dive, roll", "D-pad"],
            ["Fire the laser", k("A")],
            ["Fire a missile (the diamond is green)", k("B")],
            ["Faster / slower", k("X") + " / " + k("Y")],
            ["Menu (the game stops)", k("X") + " + " + k("Y") + " together"],
        ], [A2, B2], H)),
        Paragraph("Keep a ship in the crosshair to lock a missile: the diamond round it is red, then "
                  "green. The E.C.M. works by itself. If up and down feel the wrong way round, change "
                  "PITCH on the title screen.", note),
        section("TITLE SCREEN", table([
            ["Pick a line", "D-pad " + k("↑", "↓")],
            ["Change it", "D-pad " + k("←", "→")],
            ["Fly", k("A")],
        ], [A2, B2], H)),
        Paragraph("The lines are the game, how many pilots, your ship, the level, the volume and "
                  "the pitch.", note),
        section("MENU  (X + Y IN FLIGHT)", table([
            ["Pick a line", "D-pad " + k("↑", "↓")],
            ["Choose it", k("A")],
            ["Change the volume", "D-pad " + k("←", "→")],
            ["Fly on", k("B") + ", " + k("X") + " or " + k("Y")],
        ], [A2, B2], H)),
        section("AFTER A GAME", table([
            ["Fly again", k("A")],
            ["Title screen", k("B")],
        ], [A2, B2], H)),
    ]
    right = [
        section("THE GAMES", table([
            ["PRACTICE", "Waves of ships, more each time. Collect what they drop."],
            ["DUEL", "You against one pilot: first to 3."],
            ["FREE FOR ALL", "Everyone for themselves: first to 6."],
            ["TEAMS", "Two or three a side: first to 10."],
            ["CAPTURE FLAG", "Fly through their ring for the flag, then home through yours: "
             "first to 3."],
        ], [W * 0.32, W * 0.68], ["Game", "How to win"])),
        Paragraph("Matches last up to 3 minutes. Shot down, you are back in 3 seconds. To score a "
                  "flag, your own must be at home.", note),
        section("THE DASHBOARD", table([
            ["SP · LA · MI", "Speed, laser heat, missiles"],
            ["SH · EN", "Shields, then energy: none left and you are shot down"],
            ["Scanner", "Red: enemies. Blue: your side. Hollow squares: the rings"],
            ["Yellow square", "An energy bomb: use it from the menu (practice)"],
            ["Battery", "On the title screen and under the menu. Red: charge it"],
            ["The light", "Red when you are hit"],
        ], [W * 0.32, W * 0.68], ["On screen", "Means"])),
        section("DEBUG  (ON THE MENU)",
            Paragraph("Cheats for trying things out: " + k("A") + " does or changes a line, " + k("B")
                      + " goes back, " + k("X") + " or " + k("Y") + " flies on. A flight with a cheat "
                      "in it sets no best score. FRAME RATE shows frames a second.", note)),
    ]
    return dict(
        heading="ACE COMMANDER · KEY GUIDE · PICOSYSTEM",
        sub="Combat practice, and matches against computer pilots.",
        pages=[(left, right)],
        footer=["Install: hold X while switching on, plug it in, and copy the .uf2 file to the RPI-RP2 "
                "drive (a computer or an Android phone).",
                "This erases what is on the PicoSystem, best scores included. The game then starts at "
                "switch-on."],
        device="the Pimoroni PicoSystem")


# ---- the server, the spectator and the director's desk (Pi and computers) ---------------

def server():
    H = ["Action", "Keys"]
    A2, B2 = W * 0.50, W * 0.50
    left = [
        section("SERVER SETUP AND LOBBY", table([
            ["Pick a setup line", k("↑", "↓")],
            ["Change it", k("←", "→")],
            ["Start (once enough have joined)", k("Enter") + " or " + k("Space")],
            ["Watch someone else's game (hosting off)", k("W")],
            ["Put the game's results away", "any key"],
        ], [A2, B2], H)),
        section("WATCHING  (ONE SCREEN)", table([
            ["Follow a player", k("1") + "–" + k("8") + " · " + k("←", "→")],
            ["The whole arena / as a map", k("O") + " / " + k("M")],
            ["Layout: one view, strip, grid", k("L")],
            ["Director on / off", k("A")],
            ["Player views 1st / 3rd person", k("V")],
            ["Players' names on / off (views and map)", k("N")],
            ["Record (again: stop and save)", k("R")],
            ["End the game (server)", k("E") + " twice"],
            ["Full screen / window", k("F11")],
            ["Leave", k("Esc") + " twice (in full screen: back to a window)"],
        ], [A2, B2], H)),
        Paragraph("Game pad: " + k("A") + " director, " + k("B") + " overall, " + k("X")
                  + " map, " + k("Y") + " layout, d-pad " + k("←", "→") + " players, "
                  + k("↑", "↓") + " 1st / 3rd person.", note),
    ]
    right = [
        section("REPLAYS  (--replay)", table([
            ["Pause", k("Space")],
            ["Slower / faster", k("−") + " / " + k("=")],
            ["Back / on 10 s", k(",") + " / " + k(".")],
            ["From the start", k("Home")],
            ["Save as a video (MP4)", k("E")],
        ], [A2, B2], H)),
    ]
    left2 = [
        section("THE DIRECTOR'S DESK  (--two-screens)", table([
            ["Line a source up in the selected PREVIEW pane",
             k("1") + "–" + k("8") + " player, " + k("A") + " auto, " + k("O") + " overall, "
             + k("M") + " map, " + k("S") + " scores"],
            ["STRIP's small cells: right / left / both sides", k("B")],
            ["The same, straight onto the output", k("Shift") + " + any of those"],
            ["Select a PREVIEW pane (back from an output pane)", k("Tab") + " · " + k("←", "→")],
            ["PREVIEW's layout (DIR: the one-screen views)", k("L") + " · " + k("↑", "↓")],
            ["SWAP: PREVIEW onto the output (and back)", k("Space") + " or " + k("Enter")],
            ["Copy the output's shot to PREVIEW", k("C")],
            ["Empty the selected pane", k("Backspace")],
            ["Director on / off (it drives AUTO)", k("D")],
            ["Player views 1st / 3rd person", k("V")],
            ["Players' names on / off (views and map)", k("N")],
            ["Record (again: stop and save)", k("R")],
            ["Output: full screen on the next display / window", k("F10")],
            ["The desk full screen / window", k("F11")],
            ["End the game (server)", k("E") + " twice"],
            ["Keys guide on the desk", k("H") + " or " + k("F1")],
            ["Leave", k("Esc") + " twice"],
        ], [A2, B2], H)),
    ]
    right2 = [
        section("THE DESK WITH THE MOUSE", table([
            ["Drag a source onto PREVIEW", "line it up for the next SWAP"],
            ["Drag a source onto PROGRAM", "straight onto the output"],
            ["Drag a pane onto another", "swap them (same monitor)"],
            ["Click a pane / a source", "select the pane / put the source in it"],
            ["Right click a pane", "empty it (it shows the players in order)"],
            ["Wheel over a monitor", "its layout"],
            ["Layout buttons", "the focused monitor's (thick frame): PROGRAM once a pane of it is picked"],
            ["Click a PROGRAM pane", "pick it: sources and keys go straight on air"],
            ["Double click a pane", "full screen (again: back to its layout)"],
            ["Server menu", "click a line, then its left / right half to change it; "
             "the wheel changes it; click START"],
            ["Buttons", "FULL PIP 2-UP QUAD STRIP 2 + CELLS 4:3 + SCORES GRID, CELLS, SWAP, DIRECTOR, "
             "1ST / 3RD, NAMES, REC, KEYS"],
        ], [A2, B2], ["Mouse", "Does"])),
        Paragraph("PROGRAM (red) is what the output shows; PREVIEW (green) is the next shot. "
                  "A shot is a layout with a source in each pane: AUTO (the director's "
                  "choice), a player, OVERALL, MAP or SCORES. PIP is picture in picture: drag the inset to move it. 2 + CELLS is two big cells over rows of four; "
                  "4:3 + SCORES a full-height 4:3 view and the scoreboard; STRIP and 2 + CELLS "
                  "have a small cell per player (a blank one for an odd number); every cell takes "
                  "any source. An empty pane shows a default: the "
                  "players in order, then the map and the scores. Between games the output "
                  "shows the lobby: the match setup and each device's keys in turn on the left (the menu's "
                  "LOBBY PAGES line sets how long each stays), who has joined on the right; and the results; the countdown goes on it too.", note),
    ]
    return dict(
        heading="ACE COMMANDER · SERVER GUIDE",
        sub="run.py --spectate (the AC: Server shortcuts). With --two-screens this window is "
            "the director's desk and a second one the output.",
        pages=[(left, right), (left2, right2)],
        heading2="THE DIRECTOR'S DESK (TWO SCREENS)",
        footer=["--two-screens: the output on the second screen if there are two, else a window; "
                "--two-screens 1 fills display 1 (0 the first); --two-screens window a window.",
                "Recordings and videos go in ~/Videos/Ace Commander/."],
        device="the Raspberry Pi and computers (server)")


PLATFORMS = {"badge": (badge, "key_guide.pdf"), "pi": (pi, "key_guide_pi.pdf"),
             "server": (server, "key_guide_server.pdf"),
             "tufty": (tufty, "key_guide_tufty.pdf"),
             "picosystem": (picosystem, "key_guide_picosystem.pdf"),
             "cardputerzero": (cardputerzero, "key_guide_cardputerzero.pdf")}


def make(platform, out=None):
    """Write the platform's guide to out (default: its name in the repo folder)."""
    fn, name = PLATFORMS[platform]
    g = fn()
    out = out or os.path.join(REPO, name)
    lines = g["footer"] + ["Ace Commander for %s · build %s" % (g["device"], BUILD)]
    foot_h = (len(lines) * 3.5 + 2) * mm

    def page(c, doc):
        c.saveState()
        c.setFillColor(ACCENT)
        c.rect(0, A4[1] - 6 * mm, A4[0], 6 * mm, stroke=0, fill=1)
        c.setFont("Sans", 7)
        c.setFillColor(colors.HexColor("#6e7781"))
        y = 5.5 * mm + (len(lines) - 1) * 3.5 * mm
        for line in lines:
            c.drawString(12 * mm, y, line)
            y -= 3.5 * mm
        c.restoreState()

    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm,
                          topMargin=10 * mm, bottomMargin=foot_h,
                          title=g["heading"].title(), author="Ace Commander")
    top_h = 21 * mm
    body_top = A4[1] - 10 * mm - top_h
    fh = body_top - foot_h
    frames = [Frame(12 * mm, body_top, A4[0] - 24 * mm, top_h, id="top", leftPadding=0,
                    rightPadding=0, topPadding=6, bottomPadding=0),
              Frame(12 * mm, foot_h, W, fh, id="l", leftPadding=0, rightPadding=0, topPadding=0),
              Frame(12 * mm + W + 8 * mm, foot_h, W, fh, id="r", leftPadding=0, rightPadding=0,
                    topPadding=0)]
    doc.addPageTemplates([PageTemplate(id="p", frames=frames, onPage=page)])
    story = [Paragraph(g["heading"], title), Paragraph(g["sub"], sub)]
    for n, (left, right) in enumerate(g["pages"]):
        if n:
            story += [FrameBreak(), Paragraph(g["heading2"], title)]
        story += [FrameBreak()] + left + [FrameBreak()] + right
    doc.build(story)
    if doc.page != len(g["pages"]):     # a column too long spills into the next frame
        raise SystemExit("%s: %d pages, not %d: a column is too long"
                         % (out, doc.page, len(g["pages"])))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--platform", choices=sorted(PLATFORMS) + ["all"], default="badge")
    ap.add_argument("out", nargs="?", help="the PDF to write (one platform only)")
    args = ap.parse_args()
    names = sorted(PLATFORMS) if args.platform == "all" else [args.platform]
    if args.out and len(names) > 1:
        ap.error("give no file with --platform all")
    for p in names:
        print("written", make(p, args.out))


if __name__ == "__main__":
    main()
