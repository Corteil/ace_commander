"""The game's sounds (builds 140-142): each a short run of tones, so the
badge (an I2S amp on a hexpansion port: i2s_sound.py, build 145) and the Pi
(hosts/pi/sound_pi.py) play the same tunes.

SOUNDS[name] = (priority, part, part...): parts play together. A part is a
list of steps (Hz, ms) or (Hz, ms, level 0-126): Hz 0 is a rest, a negative Hz
noise changing that many times a second. The priority picks which voices go
when too many play at once (i2s_sound.MAX_VOICES). CHANNELS[name]: sounds
sharing a channel cut each other off (Elite's flush); a name not there has a
channel of its own.

With Elite's data (content.OWN False) and elite_sfx.py made from your own
copy of the source (tools/import_sfx.py, gitignored), Elite's sounds are used,
on the events where Elite makes them; otherwise the game's own, below.

The game asks for them by name: game.Game.sfx() in flight, ace.py for
launching and docking; the device plays them (Platform.sound) or not.
"""

NOISE = -3000           # noise changing 3000 times a second

# Options > VOLUME 1-11 (build 145; it goes to 11): a square wave's height (of
# 32767) at level 126, about 4 dB a step. ace.py keeps its own VOLUME_MAX and
# VOLUME_DEFAULT (not importing this table when there is no sound): the same.
VOLUMES = (0, 190, 300, 480, 760, 1200, 1900, 3000, 4800, 7600, 12000, 19000)
VOLUME_MAX = 11
VOLUME_DEFAULT = 8


def _zap(n):
    """A laser zap, n times over: a low note, then a jump up falling away."""
    one = [(150, 40, 60)] + [(f, 10, 110) for f in (700, 600, 500, 420, 350, 290, 240, 200)]
    return one * n


def _fade(f, ms, n, top=126):
    """n steps of f Hz, each ms long, fading from top."""
    return [(f, ms, top - top * i // n) for i in range(n)]


# The game's own sounds (builds 140-142): for the same events as Elite's and in
# its style, written by ear, not taken from it; silent where Elite is silent.
OWN = {
    "laser": (1, _zap(4)),
    "hit": (2, _fade(-4000, 250, 5)),
    "explode": (3, _fade(-4000, 250, 5)),
    "hurt": (2, [(300, 30, 50), (380, 30, 80), (300, 30, 110), (380, 30, 80)] * 3),
    "crash": (4, [(-8000, 200, 126), (-6000, 200, 126), (-4000, 300, 110),
                  (-2500, 300, 80), (-1500, 300, 40)]),
    "die": (5, [(-8000, 200, 126), (-6000, 200, 126), (-4000, 300, 110),
                (-2500, 300, 80), (-1500, 300, 40)]),
    "lock": (2, [(1900, 50)]),
    "unarm": (2, [(150, 400, 100)]),
    "beep": (2, [(1900, 50)]),
    "boop": (2, [(150, 400, 100)]),
    "missile": (3, [(-2000, 600, 120)]),
    "incoming": (4, [(-2000, 600, 120)]),
    "launch": (3, [(-2000, 600, 120)]),
    "jump": (5, [(-2000, 200, 40), (-6000, 200, 80), (-3000, 300, 110),
                 (-1500, 400, 80), (-1000, 300, 40)]),
    "ecm": (3, [(2100, 10, 60), (2400, 10, 90)] * 25),
}
# the BBC Micro's layout: tones on 2 and 3, noise on 0 (a sound restarts its channel)
OWN_CHANNELS = {"laser": 2, "hurt": 2, "lock": 3, "unarm": 3, "beep": 3, "boop": 3, "ecm": 3,
                "hit": 0, "explode": 0, "crash": 0, "die": 0, "missile": 0, "incoming": 0,
                "launch": 0, "jump": 0}
SOUNDS = OWN
CHANNELS = OWN_CHANNELS
ELITE = False           # Elite's sounds in use

try:
    from . import content as _content
    if not _content.OWN:
        from . import elite_sfx as _elite
        SOUNDS = _elite.SOUNDS
        CHANNELS = getattr(_elite, "CHANNELS", {})
        ELITE = True
except ImportError:     # no elite_sfx.py (or imported on its own): the game's own
    pass


# The multiplayer tunes (build 222, plans/MULTIPLAYER_EXTRAS.md): our own melodies, played on
# the game over screen, the winners "win", the rest "lose", a drawn game "draw" (the defeat
# tune's softer cousin). The melody first: a device with one voice (the Tufty's buzzer) plays
# only that. With Elite's sounds too (Elite has no tunes).
_E = 150                # an eighth, ms
TUNES = {
    # C major: up the chord to a held top, a turn, then higher to finish
    "win": (6, [(392, _E, 110), (523, _E, 110), (659, _E, 110), (784, 2 * _E, 120), (0, 40),
                (659, _E, 100), (784, 4 * _E, 126), (0, 100), (880, _E, 110), (988, _E, 110),
                (1047, 6 * _E, 126)],
            [(131, 4 * _E, 60), (98, 4 * _E, 60), (175, 2 * _E, 60), (196, 2 * _E, 60),
             (131, 7 * _E, 60)]),
    # A minor: a slow walk down, a pause, then a low falling end
    "lose": (6, [(659, 2 * _E, 100), (587, 2 * _E, 100), (523, 2 * _E, 100), (494, 2 * _E, 100),
                 (440, 3 * _E, 110), (0, 100), (330, 2 * _E, 90)] + _fade(220, 120, 8, 100),
             [(110, 8 * _E, 50), (82, 8 * _E, 50), (110, 6 * _E, 40)]),
    # the same walk, quieter, turning back up to where it began: nobody won
    "draw": (6, [(659, 2 * _E, 70), (587, 2 * _E, 70), (523, 2 * _E, 70), (587, 2 * _E, 70),
                 (659, 3 * _E, 80), (0, 100)] + _fade(523, 120, 6, 70),
             [(131, 8 * _E, 35), (196, 8 * _E, 35)]),
}
if ELITE:
    SOUNDS = dict(SOUNDS)   # (elite_sfx's own dict left as it is)
for _k in TUNES:
    if _k not in SOUNDS:
        SOUNDS[_k] = TUNES[_k]


def length(name):
    """How long a sound lasts, in milliseconds (its longest part)."""
    return max(sum(s[1] for s in part) for part in SOUNDS[name][1:])
