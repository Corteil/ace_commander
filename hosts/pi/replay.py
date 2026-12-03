"""Recording matches and playing them back (build 207; Brian, 2026-12-03: "build replays, record
on a key press, with video export"). Pi and PC only, as the spectator.

The spectator (spectate.py) rebuilds the whole game from the packets it hears and never sends,
so a recording is those packets, with when each came:
- R in the spectator's or the server's views starts recording, R again stops and saves it as
  `~/Videos/Ace Commander/match_YYYYMMDD_HHMMSS.acr` (REPLAY_DIR); leaving the window while
  recording saves it too. A recording started mid-game begins with the last HELLO / START of
  everyone heard and the host's last STATE, so the replay knows who is in the game at once.
- `run.py --replay [FILE]` plays one back (the newest without FILE) in the spectator's window,
  every view as live (follow, cockpit, overall, map, layouts, the director). Space pauses,
  - / = slower / faster (SPEEDS), , / . back / on SEEK seconds, Home from the start, E
  exports it as a video.
- `run.py --replay FILE --export [OUT.mp4]` makes the video with no window. Video goes through
  ffmpeg (`sudo apt install ffmpeg`): the views as the window would draw them, EXPORT_SIZE at
  EXPORT_FPS, with the layout and view chosen (the director cuts as it did live).

The file: MAGIC, a line of JSON (the header: VERSION, the envelope version and players a game
takes, which the packets' layout depends on, when it was made), then a record per packet:
REC (time in ms since the start, the sender's 6-byte id, the length) and the packet. A replay
of another envelope version or player count is refused (the packets would be misread).

Missiles and explosions are worked out again as it plays (the spectator flies its own copies),
so small details can differ from what was seen live.
"""
import datetime
import json
import os
import shutil
import struct
import subprocess
import time

import envelope
import spectate

duel = spectate.duel
netplay = spectate.netplay

MAGIC = b"ACEREPLAY\n"
VERSION = 1
REC = "<I6sH"               # ms since the start, the sender's id, the packet's length
REC_SIZE = struct.calcsize(REC)
SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
SEEK = 10.0                 # seconds , and . go back and on
STEP = 1.0 / 60             # the replay's steps (seeking runs through them, undrawn)
END_HOLD = 2.0              # seconds past the last packet: the end
EXPORT_SIZE = (1280, 720)
EXPORT_FPS = 30
SAVED_FOR = 5.0             # "SAVED ..." shown this long


def replay_dir():
    """~/Videos/Ace Commander, made if need be."""
    d = os.path.join(os.path.expanduser("~"), "Videos", "Ace Commander")
    os.makedirs(d, exist_ok=True)
    return d


REPLAY_DIR = None           # tests set a folder; None: replay_dir()


def _dir():
    if REPLAY_DIR is not None:
        os.makedirs(REPLAY_DIR, exist_ok=True)
        return REPLAY_DIR
    return replay_dir()


def header():
    return {"version": VERSION, "envelope": envelope.VERSION, "max_players": duel.MAX_PLAYERS,
            "made": datetime.datetime.now().isoformat(timespec="seconds")}


def save(path, head, records):
    """records: [(seconds, sender id, packet)]."""
    with open(path, "wb") as f:
        f.write(MAGIC)
        f.write(json.dumps(head).encode() + b"\n")
        for t, who, msg in records:
            f.write(struct.pack(REC, int(t * 1000), bytes(who)[:6].ljust(6, b"\0"), len(msg)))
            f.write(bytes(msg))


def load(path):
    """(header, [(seconds, sender id, packet)]); ValueError if it isn't one we can play."""
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(MAGIC):
        raise ValueError("not an Ace Commander replay")
    end = data.index(b"\n", len(MAGIC))
    head = json.loads(data[len(MAGIC):end])
    if head.get("version") != VERSION:
        raise ValueError("replay format %s (this plays %d)" % (head.get("version"), VERSION))
    if head.get("envelope") != envelope.VERSION or head.get("max_players") != duel.MAX_PLAYERS:
        raise ValueError("recorded by another version (packets 0x%X, %s players; this is 0x%X, %d)"
                         % (head.get("envelope", 0), head.get("max_players"), envelope.VERSION,
                            duel.MAX_PLAYERS))
    out = []
    i = end + 1
    while i + REC_SIZE <= len(data):
        ms, who, n = struct.unpack_from(REC, data, i)
        i += REC_SIZE
        out.append((ms / 1000.0, who, data[i:i + n]))
        i += n
    return head, out


def newest():
    """The newest recording in the replay folder, or None."""
    d = _dir()
    names = sorted((n for n in os.listdir(d) if n.endswith(".acr")),
                   key=lambda n: os.path.getmtime(os.path.join(d, n)))
    return os.path.join(d, names[-1]) if names else None


class Recorder:
    """The spectator's link with a recorder on it: every packet it hears goes through, and
    while recording is kept with its time (the views' clock: tick())."""

    def __init__(self, link):
        self.link = link
        self.t = 0.0
        self.recording = False
        self.t0 = 0.0
        self.records = []
        self.setup = {}             # sender id -> its last HELLO / START (the preamble)
        self.starts = {}            # sender id -> its last START
        self.state = None           # (id, the host's last STATE)
        self.saved = None           # (path, when) of the last save, for the views to show
        self.error = None

    def __getattr__(self, name):    # id, send, close, rows... : the link's own
        return getattr(self.link, name)

    def tick(self, dt):
        self.t += dt

    def recv(self):
        who, msg = self.link.recv()
        if msg is None:
            return who, msg
        if len(msg) >= 3 and bytes(msg[0:2]) == netplay.MAGIC:
            kind = msg[2]
            key = bytes(who)
            if kind == duel.START_PKT:
                self.starts[key] = bytes(msg)
                self.setup[key] = bytes(msg)
            elif kind == duel.HELLO:
                self.setup[key] = bytes(msg)
            elif kind == duel.END_PKT:
                self.setup.pop(key, None)
                self.starts.pop(key, None)
            elif kind == duel.STATE_PKT:
                self.state = (key, bytes(msg))
        if self.recording:
            self.records.append((self.t - self.t0, bytes(who), bytes(msg)))
        return who, msg

    def elapsed(self):
        return self.t - self.t0 if self.recording else 0.0

    def start(self):
        """Start recording, with the preamble: everyone's last START and HELLO and the last
        STATE, at 0."""
        self.recording = True
        self.t0 = self.t
        pre = [(0.0, k, m) for k, m in self.starts.items()]
        pre += [(0.0, k, m) for k, m in self.setup.items() if m[2] != duel.START_PKT]
        if self.state is not None:
            pre.append((0.0, self.state[0], self.state[1]))
        self.records = pre

    def stop(self):
        """Stop and save; the file's path (None if nothing was recorded or it failed)."""
        if not self.recording:
            return None
        self.recording = False
        records, self.records = self.records, []
        if len(records) < 2:
            return None
        stem = "match_%s" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(_dir(), stem + ".acr")
        n = 2
        while os.path.exists(path):         # two in one second: never over another
            path = os.path.join(_dir(), "%s_%d.acr" % (stem, n))
            n += 1
        try:
            save(path, header(), records)
        except OSError as e:
            self.error = str(e)
            print("replay: can't save %s: %s" % (path, e), flush=True)
            return None
        self.saved = (path, self.t)
        print("replay: saved %s (%d packets, %.0f s)" % (path, len(records), records[-1][0]),
              flush=True)
        return path

    def toggle(self):
        if self.recording:
            return self.stop()
        self.start()
        return None


class ReplayLink:
    """Plays records back as a link: recv() gives each packet once its time has come (tick())."""

    id = b"REPLAY"

    def __init__(self, records):
        self.records = records
        self.i = 0
        self.t = 0.0

    def tick(self, dt):
        self.t += dt

    def recv(self):
        if self.i < len(self.records) and self.records[self.i][0] <= self.t:
            _, who, msg = self.records[self.i]
            self.i += 1
            return who, bytearray(msg)
        return None, None

    def send(self, msg):
        pass                        # a replay never sends

    def close(self):
        pass


def _settings(view):
    return {k: getattr(view, k) for k in ("layout", "first", "slot", "main", "use_map")} | {
        "director": view.director.on}


def _apply(view, s):
    for k in ("layout", "first", "slot", "main", "use_map"):
        setattr(view, k, s[k])
    view.director.on = s["director"]


class Player:
    """A recording played back in the spectator's views (spectate_view.View): the loop's view
    interface (window, full, key, step, draw, finish)."""

    def __init__(self, path, ships, window, clock=time.monotonic):
        import spectate_view as sv
        self.sv = sv
        self.path = path
        self.head, self.records = load(path)
        self.length = (self.records[-1][0] if self.records else 0.0) + END_HOLD
        self.ships = ships
        self.clock = clock
        self.speed_i = SPEEDS.index(1.0)
        self.paused = False
        self.note = None            # (text, when): EXPORTED ..., NO FFMPEG
        self._fresh(window)

    def _fresh(self, window, settings=None):
        """From the start: a new link, spectator and views (the view's choices kept)."""
        self.link = ReplayLink(self.records)
        self.view = self.sv.View(spectate.Spectator(self.link), self.ships, window, clock=self.clock,
                                 record=False)
        if settings is not None:
            _apply(self.view, settings)
        self.t = 0.0

    # the loop's view interface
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

    def _advance(self, dt):
        self.link.tick(dt)
        self.view.step(dt)
        self.t += dt

    def seek(self, to):
        """To `to` seconds: on from here, or from the start (going back), undrawn."""
        to = max(0.0, min(self.length, to))
        if to < self.t:
            keep = _settings(self.view)
            full = self.view.full
            self._fresh(self.view.window, keep)
            self.view.full = full
        while self.t + STEP <= to:
            self._advance(STEP)

    def key(self, k):
        pg = self.sv.pygame
        if k == pg.K_SPACE:
            self.paused = not self.paused
        elif k in (pg.K_MINUS, pg.K_KP_MINUS):
            self.speed_i = max(0, self.speed_i - 1)
        elif k in (pg.K_EQUALS, pg.K_PLUS, pg.K_KP_PLUS):
            self.speed_i = min(len(SPEEDS) - 1, self.speed_i + 1)
        elif k == pg.K_COMMA:
            self.seek(self.t - SEEK)
        elif k == pg.K_PERIOD:
            self.seek(self.t + SEEK)
        elif k == pg.K_HOME:
            self.seek(0.0)
            self.paused = False
        elif k == pg.K_e:
            self.export_here()
        elif k == pg.K_r:
            pass                    # (no recording a replay)
        else:
            return self.view.key(k)
        self.view.esc_at = None
        return True

    def step(self, dt):
        if self.paused or self.t >= self.length:
            self.view.scene.sync()
            return
        d = min(dt * SPEEDS[self.speed_i], self.length - self.t)
        while d > 1e-9:             # in the replay's own steps, so fast is the same game
            s = min(STEP, d)
            self._advance(s)
            d -= s

    def draw(self):
        self.view.draw()
        surf = self.view.window
        w, h = surf.get_size()
        ctx = self.sv.hd_ctx(surf, h / float(self.sv.VIEW))
        hw = w / 2.0 / (h / float(self.sv.VIEW))
        hh = self.sv.VIEW / 2.0
        draw_bar(ctx, self, hw, hh)

    def finish(self):
        pass

    # ---- video -----------------------------------------------------------------------

    def export_here(self):
        """E: the whole replay to a video, from the start with the views as chosen now;
        the window shows how far it has got (Esc stops it)."""
        pg = self.sv.pygame
        out = os.path.splitext(self.path)[0] + ".mp4"
        window = self.view.window

        def progress(done, total):
            for e in pg.event.get():
                if e.type == pg.QUIT or (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE):
                    return False
            window.fill(self.sv.BG)
            w, h = window.get_size()
            ctx = self.sv.hd_ctx(window, h / float(self.sv.VIEW))
            self.sv.cockpit.text(ctx, "EXPORTING VIDEO %d%%" % (100 * done // max(1, total)), 0, -10,
                                 16, self.sv.cockpit.YELLOW)
            self.sv.cockpit.text(ctx, "ESC: STOP", 0, 14, 10, self.sv.cockpit.GREY)
            pg.display.flip()
            return True

        try:
            ok = export(self.path, out, self.ships, settings=_settings(self.view), progress=progress)
            self.note = ("VIDEO SAVED: " + os.path.basename(out) if ok else "EXPORT STOPPED",
                         self.clock())
        except (OSError, RuntimeError) as e:
            self.note = (str(e).upper()[:60], self.clock())


def draw_bar(ctx, p, hw, hh):
    """Along the bottom of a replay: how far through, the time, the speed, the keys."""
    cockpit = p.sv.cockpit
    y = hh - 30
    frac = p.t / p.length if p.length else 0.0
    ctx.rgb(*cockpit.GREY).rectangle(-hw + 10, y, 2 * hw - 20, 3).fill()
    ctx.rgb(*cockpit.YELLOW).rectangle(-hw + 10, y, (2 * hw - 20) * frac, 3).fill()
    t, n = int(p.t), int(p.length)
    state = "PAUSED" if p.paused else ("END" if p.t >= p.length else "%gx" % SPEEDS[p.speed_i])
    cockpit.text(ctx, "REPLAY %d:%02d / %d:%02d  %s" % (t // 60, t % 60, n // 60, n % 60, state),
                 -hw + 10, y - 9, 10, cockpit.YELLOW, -1)
    cockpit.text(ctx, "SPACE PAUSE  - = SPEED  , . -10/+10 S  HOME START  E VIDEO", hw - 10, y - 9, 9,
                 cockpit.GREY, 1)
    if p.note is not None and p.clock() - p.note[1] < SAVED_FOR:
        cockpit.text(ctx, p.note[0], 0, -hh + 40, 12, cockpit.GREEN)


def ffmpeg():
    """ffmpeg's path, or None."""
    return shutil.which("ffmpeg")


def export(path, out, ships, settings=None, size=EXPORT_SIZE, fps=EXPORT_FPS, progress=None):
    """The replay at path as a video (out, .mp4), the views drawn off screen at size and fps.
    progress(done, total) is told every second of video; False from it stops (returns False).
    RuntimeError if there is no ffmpeg or it fails."""
    import pygame
    import spectate_view as sv
    exe = ffmpeg()
    if exe is None:
        raise RuntimeError("no ffmpeg: sudo apt install ffmpeg")
    pygame.font.init()
    surf = pygame.Surface(size)
    p = Player(path, ships, surf)
    if settings is not None:
        _apply(p.view, settings)
    total = int(p.length * fps)
    cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % size, "-r", str(fps), "-i", "-", "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-crf", "20", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    ok = True
    try:
        for i in range(total):
            p.step(1.0 / fps)
            p.view.draw()
            proc.stdin.write(pygame.image.tobytes(surf, "RGB"))
            if progress is not None and i % fps == 0 and progress(i, total) is False:
                ok = False
                break
    except BrokenPipeError:
        pass
    proc.stdin.close()
    err = proc.stderr.read().decode(errors="replace")
    if proc.wait() != 0 and ok:
        raise RuntimeError("ffmpeg failed: " + err.strip()[-200:])
    if not ok:
        try:
            os.remove(out)
        except OSError:
            pass
        return False
    print("replay: video %s (%d frames)" % (out, total), flush=True)
    return True


def run(path, ace, full=False, frames=None, size=(960, 540)):
    """run.py --replay: the replay in the spectator's window."""
    import spectate_view as sv
    window = sv.open_window(full, size)
    sv.pygame.display.set_caption("Ace Commander: replay")
    p = Player(path, ace.SHIPS, window)
    p.full = full
    sv.loop(p, ReplayLink([]), full, frames, size)
