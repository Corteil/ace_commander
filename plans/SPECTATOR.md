# The server: spectating, following every player and the overall window (plan, 2026-11-28)

Brian: "plan for a server, as in the plans with spectar, all players 1st person and follow
mode, plus over all window". Then: "Cockpit views not required" (so: FOLLOW for every
player, and OVERALL).

A Pi (or any computer with the Pi host) joins a multiplayer game without a ship and shows
it on a big screen: a camera following each player, and a window over the whole arena
with the scores. Later it can also be the game's host,
so the badges only fly.

## Why it is cheap: everything is already broadcast

Every device already sends everything to everyone (ESP-NOW and UDP are both broadcast):

| What the spectator needs | Where it already is |
|---|---|
| Who is in, names, colours, teams, the mode, the options | HELLO (once a second in flight: `FLY_HELLO_EVERY`), START |
| Where each player is, which way they point, speed, firing, dead | POSE, 15 a second each (`netplay.py`) |
| The pirates and the convoy's escort | NPCS, 10 a second, from the host |
| Scores, match time, result, flags, convoy and station energy, docked | STATE, 4 a second, from the host |
| Missiles (launch, target, end), hits, kills | MISSILE / GONE, HIT, KILLED (see Missiles) |
| Rings, the convoy's place, the station | worked out from the mode and the match time (as every player does) |

So **phase 1 sends nothing in flight**: no load on the radio and no change for the
players. It hears the game through any link we have: UDP, `--bridge` (the ESP-NOW Link
badge), or the relay (`--bridge --duel`). The relaying Pi already sees every packet, so it
is the natural server.

Late arrival works: the once-a-second HELLO in flight carries the roster, so a spectator
started mid-match has names and colours within a second and the poses straight away.

## The views

No cockpit views (Brian): no HUDs to draw, and nothing more for the players to send.

1. **FOLLOW (chase), one per player:** a camera behind and above the player, smoothed
   (the game's chase view, `cockpit.chase_back`, with a lag so it doesn't jitter at 15 poses
   a second). You see their ship turn, fire and get hit, and what is ahead of them. The
   pane's caption: name, team colour, kills, and DEAD / back in n s.
2. **OVERALL:** the whole arena.
   - **3D:** a camera orbiting slowly, which keeps every player in frame (it zooms out to
     the ships' spread). Names over the ships in team colours.
   - **Map:** a top-down plan of the arena: every ship a coloured arrow with a short trail,
     pirates in grey, rings, the convoy's route, the station. Kills flash.
3. **The scoreboard:** mode, match time, scores per player (and team), lives left, flag
   carriers, convoy and station energy, DOCKED n/3. Kill feed: "ALICE > BOB (LASER)".

### The window

One window, any size or `--full` for a projector. Layouts (key L cycles):

```
GRID (up to 4 players)              MAIN + STRIP
+-----------+-----------+-------+   +-----------------------+-------+
| P1 follow | P2 follow |       |   |                       | P1    |
+-----------+-----------+ map + |   |  OVERALL or FOLLOW    | P2    |
| P3 follow | P4 follow | score |   |  (the main view)      | P3    |
+-----------+-----------+-------+   |                       | P4    |
                                    +-----------------------+ score |
                                                            +-------+
```

Keys (keyboard or pad):

- **1-4:** FOLLOW that player in the main view.
- **O:** OVERALL.
- **M:** the 3D overview or the map.
- **L:** the layout.
- **A:** the director. It switches the main view by itself:
  - to whoever is firing at or locking on someone close;
  - to a kill (FOLLOW the victim for 3 s);
  - to a flag carrier;
  - to the convoy or station when it is under attack;
  - otherwise OVERALL. It never stays on one player more than ~10 s.
- **F:** leave.

## Missiles (Brian: "also need to track misules")

**How missiles work today:** the shooter sends MISSILE once, repeated against loss. It says
where the missile starts, which way it points, and its target: a player, or one of the
host's ships. From then on **the target's game flies it**, with the game's own homing
(`duel._hear_missile`): a player flies the ones at them, and the host flies the ones at its
pirates and the convoy. Nobody sends its position after the launch. GONE ends it, with why
(hit, ECM, ran out).

**The spectator (phase 1, no badge change)** flies its own copy of every missile:
- from MISSILE's start and direction, with the same homing (`Game`'s missile steering, the
  same `t` life), at the target's ship as the poses show it;
- the target's dodging is in its poses, so the copy follows close to the real one;
- GONE ends the copy wherever it is. A hit explodes at the target, and ECM explodes it
  where it is.

**What it shows:**
- FOLLOW panes: missiles in 3D, as players see them.
- The map: each missile a dot with a line to its target, in the shooter's colour.
- The kill feed: "ALICE > BOB: MISSILE", then "HIT", "ECM" or "MISSED".
- The director cuts to a missile's target while one is in flight at them.

**If the copy drifts visibly** (a target that turns hard, a lost packet): in phase 2,
which changes the badges anyway, the game flying a missile also sends MISSILE_AT, its
position about 5 times a second (16 bytes, one packet for all its missiles). The spectator
then pulls its copy to the real place. Measure the drift in phase 1 before adding it.

## Pi and PC only (except phase 2's small change)

Brian, 2026-11-28: "Don't want to increase the badges payload, pi and pc only build". For
watching (phase 1) the badge app's files (the repo's top level) don't change; phase 2's
server host needs a small change to `duel.py`, agreed to keep four players. Everything is in `hosts/pi/`. That
folder is left out of the badge's tarball (`.gitattributes`) and goes in the Pi zip, so it
reaches the Pi, Windows, macOS and the CardputerZero.

- **`hosts/pi/spectate.py`: `Spectator`, its own reader (build 178).** It uses
  `duel.py`'s packet formats and constants, but not its methods: `Duel` assumes it has a
  slot, a ship and a `Game`. It keeps what is going on in world coordinates, with no
  drawing.
- **It never sends anything**, so the players' games can't change.
- **The cost:** a change to a packet in `duel.py` must be followed here.
  `hosts/pi/tests/test_pi_spectate.py` runs real `Duel`s on a pretend radio, so it breaks
  when they part.

## How it is built (the badges can't draw five views)

- **`spectate.py`:** a Duel-like listener (it reuses `duel.py`'s packet reading). It has
  no ship and no slot. It keeps every player's last pose, the NPCs, the STATE and a kill
  feed. Its main tool is `world()`: the objects to draw, in world coordinates.
- **The camera:** `Game.set_anchor` with the camera's pose in place of our ship, then
  `place()` each object. This is what each player's game already does; the camera is just
  another anchor. One `Game` world, drawn once per pane with that pane's anchor.
- **Drawing several panes:** `ctx_pygame` draws round `ox, oy` on a surface, so each pane
  is a subsurface with its own ctx and scale. No HUDs.
  - The cost: up to 5 x the 3D. A Pi 5 should manage 30 frames a second with 4 players and
    8 pirates. Measure first (the `SPEED TEST` in DEBUG > DISPLAY). If it's short, the
    small panes run at 15 (one pose each).
- **Turning it on:** `run.py --spectate` with `--duel` and/or `--bridge`, flags not
  defaults, and its own desktop icon. In the lobby the spectator sees the games; C watches
  one (it doesn't join). There's also SPECTATE on the MULTIPLAYER page when the host
  allows it.
- **Smoothing:** poses come 15 a second. Between them, carry each ship on by its speed and
  heading (as the players' games do), and ease the follow camera.

## Phases

1. **Watch (no protocol change; works with 0.8.x players). DONE (builds 178-180, 2026-12-01):
   listener, FOLLOW, OVERALL 3D + map, scoreboard, MAIN / STRIP / GRID, director, keys and
   pad. Esc twice leaves (not F).** `spectate.py`, FOLLOW, OVERALL 3D + map, the scoreboard, the GRID and MAIN + STRIP layouts, the
   keys. Tests: `tests/test_spectate.py` plays a recorded four-player game from
   `test_multiplayer.py`'s pretend radio into the spectator. It checks the roster, the poses,
   the scores and the kill feed, and that it never sends.
2. **The server hosts, with four players (a small badge change; Brian: "ok, with a
   change to the badges code, to keep 4 players"). BUILT (build 184, 2026-12-01): the
   spectator is the server (Brian: "server setup on first screen ... lobby on the other ...
   switches to spectator mode ... option to end match ... count down"): hosts/pi/server.py,
   server_view.py; envelope 0xA3; SERVED bit 64 in the team set-up byte. Build 185: the server
   is slot 0 with no ship, players 1-4; per-slot fields MAX_SLOTS long.** The server runs the game's shared
   side: the pirates, the convoy, the station, STATE, START. It takes no slot and has no
   ship, so slots 0-3 are all players.
   - **Today the host is slot 0's player.** `duel.py` asks "am I slot 0?" for the host's
     work (13 places), and "is it from slot 0?" for whose STATE and NPCS to believe.
     HELLO and START have room for the host plus 3 guests (`FMT`'s `18s`).
   - **The badge change:**
     - A new role in HELLO, **SERVER**: a host with no ship.
     - The guests field grows to 4 ids (`24s`), so a server's game lists four players;
       START gives them slots 0-3.
     - "From the host" becomes "from the host's id" (`host_p`) in place of "from slot 0".
       "Am I hosting?" is a flag in place of "am I slot 0?". A badge never hosts as a
       server, so its own host code is unchanged.
     - The lobby shows a server's game as "SERVER: <name>"; joining it is the same.
   - **The size:** a few hundred bytes in `duel.py` (conditions changed rather than new
     features); measure the .mpy before and after. The server's own code (the host with
     no ship) is in `hosts/pi/`, not on the badges.
   - **The version:** HELLO and START change shape, so the envelope goes up one version (0xA3: 0xA2 was taken by build 182). Every
     player needs the new release; UPDATE REQUIRED shows anyone on 0.8.
   - **A badge or computer can still host as now** (slot 0, with a ship), so a game
     without a server is unchanged.
   - **Why bother:** it answers the open worry in `MULTIPLAYER.md`, the host badge's frame
     time with 8 pirates, the convoy and three other players, and its radio load (NPCS +
     STATE on top of its poses). With a server, every badge only flies.
   - **Tests:** `test_multiplayer.py` again with a server host and four players in every
     mode; then on the badges (with Brian's OK): a whole match in each mode.
3. **Extras (later):**
   - **RECORD:** every packet to a file, with the time.
   - **REPLAY:** the spectator plays a file back, so a match can be watched again. It's
     cheap, because the spectator only ever reads packets.
   - **Several screens:** one window per view (`--panes`) for a two-monitor setup.

## Open questions for Brian

- Director: automatic, with a key to turn it off (Brian, 2026-11-28).
