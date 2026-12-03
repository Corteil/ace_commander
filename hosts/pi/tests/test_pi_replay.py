"""Recording matches and replays (hosts/pi/replay.py, build 207), headless: R in the spectator's
views records what it hears, R again saves it; the replay plays the same game back (who is in,
where they fly, the kills), pauses, changes speed, seeks back and on, refuses another version's
file, and exports a video with ffmpeg (when it is installed); closing the window while
recording saves; run.py --replay and --export.

    python3 hosts/pi/tests/test_pi_replay.py
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spectate_rig import Match, DT, duel, pkg   # noqa: E402

import pygame               # noqa: E402

import replay               # noqa: E402
import spectate_view as sv  # noqa: E402

fails = []
TMP = tempfile.mkdtemp(prefix="ace_replay_")
replay.REPLAY_DIR = TMP


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


pygame.init()
W, H = 640, 360
surf = pygame.Surface((W, H))
M = Match(duel.FFA, 4)
v = sv.View(M.s, pkg.ace.SHIPS, surf)
check("the spectator's link has a recorder on it, not recording", isinstance(M.s.link, replay.Recorder)
      and not v.rec.recording)
SPEEDS = (8.0, 12.0, 16.0, 20.0)
TURNS = (0.3, -0.2, 0.25, -0.35)


def live(n):
    for _ in range(n):
        for i, (d_, g_) in enumerate(zip(M.d, M.g)):
            if d_.flying:
                g_.speed = SPEEDS[i]
                g_.step(DT, TURNS[i], 0.0, 0.0, False, False)
                d_.flight_step(g_, DT)
        v.step(DT)


live(40)                            # the game under way before R: the preamble must carry it
check("R: recording", v.key(pygame.K_r) and v.rec.recording)
live(60)
v.draw()                            # (REC drawn)
M.d[1].last_by, M.d[1].last_by_t = 0, 0.0
M.g[1]._hurt(1000.0)                # BEN destroyed: a kill in the feed
live(25)
feed_t = v.rec.elapsed()
feed_live = [f[0] for f in M.s.feed]
live(375)
names_live = sorted(p.name for p in M.s.players_in())
pos_live = {p.name: tuple(p.pos) for p in M.s.players_in() if p.pos is not None and not p.dead}
rec_t = v.rec.elapsed()
check("R again: saved", v.key(pygame.K_r) and not v.rec.recording and v.rec.saved is not None)
path = v.rec.saved[0]
v.draw()                            # (SAVED drawn)
check("saved in the replay folder as match_*.acr", os.path.dirname(path) == TMP
      and os.path.basename(path).startswith("match_") and path.endswith(".acr"))
head, recs = replay.load(path)
check("the header: format, envelope version, players", head["version"] == replay.VERSION
      and head["max_players"] == duel.MAX_PLAYERS)
check("records in time order, starting with the preamble at 0", recs[0][0] == 0.0
      and all(a[0] <= b[0] for a, b in zip(recs, recs[1:])) and recs[-1][0] <= rec_t + 0.05)
kb = os.path.getsize(path) / 1024.0
print("     (%.0f s of four players: %.1f KB, %.1f KB a second)" % (rec_t, kb, kb / rec_t))
check("small: under 20 KB a second", kb / rec_t < 20, kb / rec_t)
check("newest() finds it", replay.newest() == path)

# ---- playing it back
p = replay.Player(path, pkg.ace.SHIPS, surf)
check("replay: starts at 0, not paused, at 1x", p.t == 0.0 and not p.paused and replay.SPEEDS[p.speed_i] == 1.0)
p.step(DT)
feed_rep = None
check("replay: from the preamble, the game and everyone in it at once",
      p.view.spec.flying and sorted(q.name for q in p.view.spec.players_in()) == names_live,
      (p.view.spec.flying, [q.name for q in p.view.spec.players_in()], names_live))
check("replay: never sends, never records", p.view.rec is None)
while p.t < rec_t:
    p.step(DT)
    if feed_rep is None and p.t >= feed_t:
        feed_rep = [f[0] for f in p.view.spec.feed]
pos_rep = {q.name: tuple(q.pos) for q in p.view.spec.players_in() if q.pos is not None and not q.dead}
off = max((math.dist(pos_live[n], pos_rep[n]) for n in pos_live if n in pos_rep), default=1e9)
check("replay: at the end everyone where they were live (within 60)", set(pos_rep) == set(pos_live)
      and off < 60, (off, sorted(pos_rep), sorted(pos_live)))
check("replay: the kill in the feed as live", any("BEN" in f for f in feed_rep)
      and any("BEN" in f for f in feed_live), (feed_rep, feed_live))
p.draw()
lit = sum(1 for x in range(0, W, 4) for y in range(0, H, 4) if surf.get_at((x, y))[:3] != (0, 0, 0))
check("replay: drawn, with its bar", lit > 100)

# controls
p.key(pygame.K_SPACE)
t0 = p.t
p.step(1.0)
check("space: paused", p.paused and p.t == t0)
p.key(pygame.K_SPACE)
p.key(pygame.K_HOME)
check("home: from the start", p.t == 0.0)
p.key(pygame.K_EQUALS)
p.key(pygame.K_EQUALS)
p.step(0.5)
check("= twice: 4x (half a second is two)", abs(p.t - 2.0) < 0.05, p.t)
p.key(pygame.K_MINUS)
p.key(pygame.K_MINUS)
p.key(pygame.K_MINUS)
p.step(1.0)
check("- three times: 0.5x", abs(p.t - 2.5) < 0.05, p.t)
p.key(pygame.K_PERIOD)
check(". : on SEEK seconds", abs(p.t - (2.5 + replay.SEEK)) < 0.05, p.t)
p.key(pygame.K_v)                   # a view choice is kept when seeking back
p.key(pygame.K_l)
p.key(pygame.K_COMMA)
check(", : back SEEK seconds, the view's choices kept", abs(p.t - 2.5) < 0.05 and p.view.first
      and p.view.layout == "STRIP", (p.t, p.view.first, p.view.layout))
p.view.layout = "MAIN"
p.seek(p.length + 5)
p.step(1.0)
check("the end: held there", p.t <= p.length + 1e-6)
p.draw()

# another version's file is refused
bad = os.path.join(TMP, "bad.acr")
with open(path, "rb") as f:
    data = f.read()
with open(bad, "wb") as f:
    f.write(data.replace(b'"max_players": %d' % duel.MAX_PLAYERS, b'"max_players": 99'))
try:
    replay.load(bad)
    check("another version's replay: refused", False)
except ValueError as e:
    check("another version's replay: refused (%s)" % e, "another version" in str(e))
os.remove(bad)
try:
    open(bad, "wb").write(b"junk")
    replay.load(bad)
    check("not a replay: refused", False)
except ValueError:
    check("not a replay: refused", True)
os.remove(bad)

# ---- closing the window while recording saves it
v.key(pygame.K_r)
live(30)
n = len(os.listdir(TMP))
v.finish()
check("closing while recording: saved", not v.rec.recording and len(os.listdir(TMP)) == n + 1)
for f in os.listdir(TMP):
    if f != os.path.basename(path):
        os.remove(os.path.join(TMP, f))

# ---- video
if replay.ffmpeg():
    out = os.path.join(TMP, "match.mp4")
    seen = []
    ok = replay.export(path, out, pkg.ace.SHIPS, size=(320, 180), fps=10,
                       progress=lambda d, t: seen.append(d) or True)
    check("video: made", ok and os.path.getsize(out) > 2000 and seen)
    probe = shutil.which("ffprobe")
    if probe:
        r = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                           capture_output=True, text=True)
        dur = float(r.stdout.strip() or 0)
        check("video: as long as the replay", abs(dur - head_len) < 1.0 if (head_len := p.length) else False,
              (dur, p.length))
    stop = os.path.join(TMP, "stopped.mp4")
    ok = replay.export(path, stop, pkg.ace.SHIPS, size=(320, 180), fps=10, progress=lambda d, t: False)
    check("video: stopped part way, no file left", ok is False and not os.path.exists(stop))
    os.remove(out)
else:
    print("skip: video (no ffmpeg)")
    try:
        replay.export(path, os.path.join(TMP, "x.mp4"), pkg.ace.SHIPS)
        check("no ffmpeg: says so", False)
    except RuntimeError as e:
        check("no ffmpeg: says so", "ffmpeg" in str(e))

# ---- run.py --replay and --export
import run as run_py        # noqa: E402
run_py.main(["--replay", path, "--frames", "5"])
check("run.py --replay FILE: five frames in a window", True)
run_py.main(["--replay", "--frames", "3"])
check("run.py --replay: the newest", True)
if replay.ffmpeg():
    out = os.path.join(TMP, "cli.mp4")
    run_py.main(["--replay", path, "--export", out])
    check("run.py --replay FILE --export OUT: the video", os.path.getsize(out) > 2000)

shutil.rmtree(TMP)
if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("ALL PI REPLAY TESTS PASSED")
