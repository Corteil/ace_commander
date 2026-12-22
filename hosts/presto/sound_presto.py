"""The game's sounds (sfx.py) on the Presto's own piezo buzzer (GPIO 43, PWM): the
Tufty's stepping (buzzer_tufty.Buzzer), with the tone made here. A quieter tone is a
narrower pulse, so VOLUME's 11 steps all differ."""
import buzzer_tufty
from buzzer_tufty import sfx

BUZZER_PIN = 43
LOUDEST = 0.5           # the pulse's share of the wave at full volume


class PrestoBuzzer(buzzer_tufty.Buzzer):
    def __init__(self, buzzer, timer=None):
        """buzzer: a presto.Buzzer (set_tone(freq, duty); under 50 Hz is silence)."""
        self.buzzer = buzzer
        buzzer_tufty.Buzzer.__init__(self, None, sfx.VOLUME_MAX, timer)

    def set_volume(self, v):
        self.volume = max(1, min(sfx.VOLUME_MAX, v))

    def _tone(self, f, ms):
        k = self.vol / sfx.VOLUME_MAX
        try:
            self.buzzer.set_tone(max(50, f), LOUDEST * k * k)   # (squared: evener steps)
        except Exception:
            self.ok = False

    def _write(self, reg, v):
        if not v:
            try:
                self.buzzer.set_tone(0)
            except Exception:
                self.ok = False


def open_buzzer():
    """The Presto's buzzer, or None if it can't be opened."""
    try:
        from presto import Buzzer
        return PrestoBuzzer(Buzzer(BUZZER_PIN), buzzer_tufty._timer())
    except Exception:
        return None
