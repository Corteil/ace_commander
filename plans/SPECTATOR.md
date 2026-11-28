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
| Missiles, hits, kills | MISSILE / GONE, HIT, KILLED |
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

## Pi and PC only: nothing added to the badges

Brian, 2026-11-28: "Don't want to increase the badges payload, pi and pc only build". The
badge app's files (the repo's top level) don't change. Everything is in `hosts/pi/`. That
folder is left out of the badge's tarball (`.gitattributes`) and goes in the Pi zip, so it
reaches the Pi, Windows, macOS and the CardputerZero.

- **`hosts/pi/spectate.py`: `Spectator(duel.Duel)`, a subclass.** It inherits the packet
  reading, the pirates (`_hear_npcs`, `_show_npcs`), the rings, convoy and station
  (`_place_marks`, `_place_convoy`) and the scores. It overrides the parts that send or
  fly: no POSE, KILLED, HIT, CLAIM or MISSILE, and no ship of its own.
- **The cost:** it leans on `Duel`'s internals. `tests/test_spectate.py` breaks when a
  change to `duel.py` would break the spectator.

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

1. **Watch (no protocol change; works with 0.8.x players).** `spectate.py`, FOLLOW, OVERALL 3D + map, the scoreboard, the GRID and MAIN + STRIP layouts, the
   keys. Tests: `tests/test_spectate.py` plays a recorded four-player game from
   `test_multiplayer.py`'s pretend radio into the spectator. It checks the roster, the poses,
   the scores and the kill feed, and that it never sends.
2. **The server hosts (a dedicated host), with no change to the badges.** The server is
   the host in slot 0 and runs the game's shared side: the pirates, the convoy, the
   station, STATE, START. It never sends a POSE.
   - Badges then show no ship for it. `_show_player` draws only on a pose, and says LINK
     LOST only once one has come.
   - It isn't dropped, because any packet from it (HELLO, STATE, NPCS) keeps it current.
   - The catch: it takes one of the four slots, so three players. In team modes it counts
     on a side, so the server puts its slot on the side the players' numbers need. It
     shows as a 0-kill line on the scoreboards, under its name SERVER.
   - Check on badges: a host with no pose through a whole match in every mode (LIVES,
     team sizes, the end screen).
   - This helps with the open worry in `MULTIPLAYER.md`: the host badge's frame time with 8
     pirates, the convoy and three players, and its radio load (NPCS + STATE on top of its
     poses).
   - A true fourth player slot would mean a protocol change, the envelope's version 0xA2,
     and new badge code. That's left out by Brian's rule.
3. **Extras (later):**
   - **RECORD:** every packet to a file, with the time.
   - **REPLAY:** the spectator plays a file back, so a match can be watched again. It's
     cheap, because the spectator only ever reads packets.
   - **Several screens:** one window per view (`--panes`) for a two-monitor setup.

## Open questions for Brian

- Is three players with a hosting server acceptable (phase 2), given no badge changes?
- Should the director stay automatic, or be keys only?
