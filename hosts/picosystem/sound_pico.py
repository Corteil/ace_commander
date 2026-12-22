"""The game's sounds on the PicoSystem's piezo speaker: one Voice each (its firmware makes
the sound in the background), in the spirit of sfx.py's. One plays at a time, so a more
important one is not cut off by a lesser one."""
import time

# name: (importance, Hz, ms, Voice's attack, decay, sustain %, release, bend Hz, every ms,
# reverb, noise, distortion). bend must never take the note below 50 Hz in its whole length
SOUNDS = {
    "laser": (1, 1500, 60, 0, 0, 100, 40, -12, 1, 0, 0, 0),
    "hit": (2, 420, 90, 0, 0, 100, 90, -2, 3, 0, 60, 4),
    "scoop": (2, 700, 120, 0, 0, 100, 40, 10, 2, 0, 0, 0),
    "tick": (2, 1200, 30, 0, 0, 100, 20, 0, 0, 0, 0, 0),
    "beep": (2, 1900, 60, 0, 0, 100, 20, 0, 0, 0, 0, 0),
    "lock": (2, 1900, 60, 0, 0, 100, 20, 0, 0, 0, 0, 0),
    "hurt": (3, 300, 180, 0, 0, 100, 60, -1, 4, 0, 50, 6),
    "explode": (3, 500, 260, 0, 120, 70, 300, -3, 6, 0, 90, 8),
    "overheat": (3, 220, 300, 0, 0, 100, 60, 0, 0, 0, 0, 10),
    "missile": (3, 300, 350, 60, 0, 100, 150, 4, 3, 0, 70, 3),
    "ecm": (3, 2200, 350, 0, 0, 100, 60, 0, 0, 0, 60, 12),
    "incoming": (4, 900, 400, 0, 0, 100, 60, -5, 4, 0, 0, 25),
    "wave": (4, 520, 350, 0, 100, 80, 120, 30, 60, 0, 0, 0),
    "upgrade": (4, 660, 350, 0, 100, 80, 120, 60, 60, 0, 0, 0),
    "crash": (4, 260, 350, 0, 0, 100, 250, -1, 6, 0, 90, 8),
    "bomb": (5, 900, 500, 0, 0, 100, 500, -4, 6, 0, 95, 6),
    "die": (5, 700, 700, 0, 200, 80, 700, -3, 8, 0, 90, 8),
}
VOLUMES = (0, 12, 25, 45, 70, 100)      # OPTIONS' VOLUME 0-5: Voice.play's volume


class Sound:
    def __init__(self):
        self.volume = 3
        self.level = -1         # the importance of the sound playing,
        self.until = 0          # and when it ends (ticks_ms)

    def play(self, name):
        s = SOUNDS.get(name)
        if s is None or not self.volume:
            return
        now = time.ticks_ms()
        if s[0] < self.level and time.ticks_diff(self.until, now) > 0:
            return
        self.level = s[0]
        self.until = time.ticks_add(now, s[2] + s[6])
        Voice(*s[3:]).play(s[1], s[2], VOLUMES[self.volume])
