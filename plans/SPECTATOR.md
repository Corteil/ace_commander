# The server: spectating, every player's view, follow and the overall window (plan, 2026-11-28)

Brian: "plan for a server, as in the plans with spectar, all players 1st person and follow
mode, plus over all window".

A Pi (or any computer with the Pi host) joins a multiplayer game without a ship and shows
it on a big screen: each player's view from their cockpit, a camera following a player,
and a window over the whole arena with the scores. Later it can also be the game's host,
so the badges only fly.

## Why it is cheap: everything is already broadcast

Every device already sends everything to everyone (ESP-NOW and UDP are both broadcast):

| What the spectator needs | Where it already is |
|---|---|
| Who is in, names, colours, teams, the mode, the options | HELLO (once a second in flight: `FLY_HELLO_EVERY`), START |
| Where each player is, which way they point, speed, firing, dead | POSE, 15 a second each (`netplay.py`) |
| The pirates and the convoy's escort | NPCS, 10 a second, from the host |
| Scores, match time, result, flags, convoy and station energy, docked | STATE, 4 a second, from the host |
| Missiles, hits, kills | MISSILE / GONE, HIT, KILLED |
| Rings, the convoy's place, the station | worked out from the mode and the match time (as every player does) |

So **phase 1 sends nothing in flight**: no load on the radio and no change for the
players. It hears the game through any link we have: UDP, `--bridge` (the ESP-NOW Link
badge), or the relay (`--bridge --duel`). The relaying Pi already sees every packet, so it
is the natural server.

Late arrival works: the once-a-second HELLO in flight carries the roster, so a spectator
started mid-match has names and colours within a second and the poses straight away.

## The views

1. **FIRST PERSON (one player's cockpit):** the camera is that player's pose, so you see
   what they see: the other players, the pirates, the rings, the station, the lasers. The
   HUD shows what the packets carry (speed, firing, the target in their sights). Energy,
   shields and missiles aren't sent yet (see STATUS, phase 2).
2. **FOLLOW (chase):** a camera behind and above a chosen player, smoothed (the game's
   chase view, `cockpit.chase_back`, with a lag so it doesn't jitter at 15 poses a second).
   You see their ship turn, fire and get hit.
3. **OVERALL:** the whole arena.
   - **3D:** a camera orbiting slowly, which keeps every player in frame (it zooms out to
     the ships' spread). Names over the ships in team colours.
   - **Map:** a top-down plan of the arena: every ship a coloured arrow with a short trail,
     pirates in grey, rings, the convoy's route, the station. Kills flash.
4. **The scoreboard:** mode, match time, scores per player (and team), lives left, flag
   carriers, convoy and station energy, DOCKED n/3. Kill feed: "ALICE > BOB (LASER)".

### The window

One window, any size or `--full` for a projector. Layouts (key L cycles):

```
GRID (up to 4 players)              MAIN + STRIP
+-----------+-----------+-------+   +-----------------------+-------+
| P1 cockpit| P2 cockpit|       |   |                       | P1    |
+-----------+-----------+ map + |   |  OVERALL or FOLLOW    | P2    |
| P3 cockpit| P4 cockpit| score |   |  (the main view)      | P3    |
+-----------+-----------+-------+   |                       | P4    |
                                    +-----------------------+ score |
                                                            +-------+
```

Keys (keyboard or pad):

- **1-4:** a player in the main view.
- **V:** that player FIRST PERSON / FOLLOW.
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

## How it is built (Pi host only; the badges can't draw five views)

- **`spectate.py`:** a Duel-like listener (it reuses `duel.py`'s packet reading). It has
  no ship and no slot. It keeps every player's last pose, the NPCs, the STATE and a kill
  feed. Its main tool is `world()`: the objects to draw, in world coordinates.
- **The camera:** `Game.set_anchor` with the camera's pose in place of our ship, then
  `place()` each object. This is what each player's game already does; the camera is just
  another anchor. One `Game` world, drawn once per pane with that pane's anchor.
- **Drawing several panes:** `ctx_pygame` draws round `ox, oy` on a surface, so each pane
  is a subsurface with its own ctx and scale. The Elite-layout dash (`dash_pi`) gives the
  cockpit panes their HUD.
  - The cost: up to 5 x the 3D. A Pi 5 should manage 30 frames a second with 4 players and
    8 pirates. Measure first (the `SPEED TEST` in DEBUG > DISPLAY). If it's short, the
    cockpit panes run at 15 (one pose each).
- **Turning it on:** `run.py --spectate` with `--duel` and/or `--bridge`, flags not
  defaults, and its own desktop icon. In the lobby the spectator sees the games; C watches
  one (it doesn't join). There's also SPECTATE on the MULTIPLAYER page when the host
  allows it.
- **Smoothing:** poses come 15 a second. Between them, carry each ship on by its speed and
  heading (as the players' games do), and ease the follow camera.

## Phases

1. **Watch (no protocol change; works with 0.8.x players).** `spectate.py`, FIRST PERSON,
   FOLLOW, OVERALL 3D + map, the scoreboard, the GRID and MAIN + STRIP layouts, the
   keys. Tests: `tests/test_spectate.py` plays a recorded four-player game from
   `test_multiplayer.py`'s pretend radio into the spectator. It checks the roster, the poses,
   the scores and the kill feed, and that it never sends.
2. **Seen by the players, and the full HUD.**
   - SPECTATOR HELLO: a new packet kind, once a second. The lobby says "WATCHED: 1", and
     the host can say NO SPECTATORS.
   - STATUS: each player, 2 a second: energy, the fore and aft shields, missiles left,
     the target (a few bytes). The cockpit panes then show the real gauges.
   - Players on 0.8 ignore unknown kinds (`duel.py` drops them), so they still play. They
     just don't send STATUS. The version byte is unchanged.
3. **The server hosts (a dedicated host).** The server runs the game's shared side: the
   pirates, the convoy, the station, STATE, START. It takes no slot of its own, so all four
   slots are players.
   - This answers the open worry in `MULTIPLAYER.md`: the host badge's frame time with 8
     pirates, the convoy and three players, and its radio load (NPCS + STATE on top of its
     poses).
   - It needs the host to be other than slot 0's player. HELLO says "HOST: SERVER", START
     gives the slots from 0, and STATE / NPCS come from the server's id.
   - That is a protocol change. The envelope goes to version 0xA2, everyone needs the new
     release, and UPDATE REQUIRED says so.
4. **Extras (later):**
   - **RECORD:** every packet to a file, with the time.
   - **REPLAY:** the spectator plays a file back, so a match can be watched again. It's
     cheap, because the spectator only ever reads packets.
   - **Several screens:** one window per view (`--panes`) for a two-monitor setup.

## Open questions for Brian

- Should phase 1 be the server's first step? Phase 3 is the one that helps the badges,
  but it changes the protocol.
- Can the spectator be a player too: play on the Pi and have the other panes on a second
  screen? This plan keeps the spectator shipless; a player with extra panes is possible
  later.
- Should the director stay automatic, or be keys only?
