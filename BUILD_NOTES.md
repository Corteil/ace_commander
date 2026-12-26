# Ace Commander: build notes

Moved out of CLAUDE.md on 2026-11-16 so it is not loaded into every session. Read the
relevant part before changing a feature or chasing speed.

## Speed: what was measured on the badge

Speed test (build 10), ms per frame / of which drawing calls:
nothing 73 / 0, clear 80 / 7, 60 short lines 90 / 28, 60 thin lines 90 / 24,
20 long lines 87 / 18, 60 dots 79 / 8.5, 8 bars 79 / 7, 1 text 79 / 12, 6 texts 98 / 33.

So: a filled rectangle is about 0.03 ms, a line about 0.35 ms whatever its length or width,
a piece of text about 4 ms, a full clear about 7 ms.

Flight frame time, with about 11 objects:

| Build | Frame | What changed |
|---|---|---|
| 5-9 | 100-144 ms | first version |
| 11 | 130 ms | HUD rebuilt from rectangles (HUD 50 -> 5 ms), mid-distance ships as markers, 50 ms sleep skipped |
| 12 | 50-70 ms | event-driven input (`Pad`) |

Build 12 `PERF` lines: frame 65, update 15 (rules 14), draw 16.5, objs 11-12, fast 1. With
1-2 objects: frame about 48. So about 33 ms per frame is outside the app (sending the frame
to the screen plus the badge's own tasks) and looks fixed.

**The hitch is garbage collection (build 14, 2026-11-13, firmware v2.2.1-rc1 + PRs).** Build
14 forces no collection and lists the frames that ran 25 ms over the window's average:

| Objects | Average frame | Slow frames per 60 | Each one is over by | Time lost |
|---|---|---|---|---|
| 1-3 | 41 ms | 2 | 60 ms | 5% |
| 5-9 | 49 ms | 4.6 | 60 ms | 9% |
| 10-12 | 55 ms | 6.2 | 60 ms | 11% |

The slow frames are all the same size and their number follows the object count, and
`gc.mem_alloc()` saw-tooths between about 260 KB (live data) and 500 KB. So the badge collects
each time roughly 240 KB of garbage has built up: about 25 KB of garbage a frame with 12
objects. A forced `gc.collect()` took 41 ms in build 13. `gc.threshold()` is -1; the heap is
about 500 KB and `gc.mem_free()` counts memory the heap could still grow into, so "1.5 MB
free" does not mean collections are rare. `gc.mem_alloc()` itself takes 15 ms.

Brian could not feel the hitch in build 14 (he could with build 13's forced collection on
top). So this is a frame-rate cost of up to 11%, not a visible stutter.

**Build 16 in a real flight (2026-11-13, 66 windows):**

| Objects | Average frame | Slow frames per 60 | Each one is over by | Time lost |
|---|---|---|---|---|
| 1-3 | 38 ms | 0.7 | 71 ms | 2% |
| 5-9 | 46 ms | 2.5 | 66 ms | 6% |
| 10+ | 50 ms | 3.3 | 65 ms | 7% |

So collections are about half as frequent as in build 14 and the average frame is 3 to 5 ms
shorter, for the changes below.

**Where the garbage comes from (build 16, measured on the badge).** Every float result on
this port is a new 16-byte heap object; small whole numbers are free. To measure a function,
collect, `gc.disable()`, call it a few times, read `gc.mem_alloc()`, `gc.enable()`. Without
the disable a collection runs part-way and the figure comes out far too small (this fooled
one measurement). With 12 objects close enough to be wireframes, bytes per frame:

| Part | Build 15 | Build 16 | What changed |
|---|---|---|---|
| `cockpit.draw_world` | 28,000 | 700 | vertex, dust and explosion maths in whole numbers; screen positions in whole pixels |
| `cockpit.draw_hud` | 3,600 | 750 | radar blips in whole numbers |
| `Game._rotate` (turning) | 12,500 | 5,300 | positions in quarter units, directions times 16384; dust and explosion dots are whole numbers |
| `Game._think` | 13,400 | 6,400 | a ship re-plans on one frame in three (`THINK_EVERY`), staggered; it moves every frame |
| Whole frame, turning | about 59,000 | about 15,000 | |

Side effects: wireframes land on whole pixels (within a pixel of before); directions drift
by up to 0.35% in the tests, and rocks and canisters are squared up again in turn. Drawing
also got about 25% quicker. A REPL harness on a freshly booted badge has a small heap and
collects every few frames whatever you do, so judge the result from `slow` in the PERF lines
of a real flight, not from a harness.

Measured on the badge in build 15: the title screen takes about 29 ms to draw (clear 7,
133 title rectangles 3.5, the one menu text 9.6, the ship the rest). Filling each rectangle
by itself is faster than one fill for all of them (3.5 against 7.7 ms). Flight averaged
51 ms a frame over five minutes.

## Build history (builds 13 to 59)

This was the "Next steps" list in CLAUDE.md. Older entries say `app.py` / `app._dock` for
what is now `ace.py` (renamed in build 50).

1. Done: builds 13 and 14 were run and read; see above.
2. Done in build 16: float garbage cut by about three quarters (table above). What is left
   is mostly `_turn` / `_ortho` on the frames a ship re-plans, and storing results back as
   floats in `_rotate`. Going further means keeping object state in whole numbers.
3. Rules cost about 1.2 ms per object. Build 13 skips rotation maths when not turning;
   check what that saved.
4. Then gameplay: balance has only been judged by a crude autopilot in `tests/test_game.py`.
5. `DESIGN.md` has the rest of the game in phases, with all 11 decisions made. **Phase 1 is
   built (build 15) and Brian played it on the badge on 2026-11-13: title screen, new
   commander, rank messages, status, save and continue, and tap / hold D all worked.**
   **Phase 2, first part, is build 20 (2026-11-13): a commander is at a star system with
   fuel; LOCAL CHART in the in-flight menu picks a target; `Game.start_jump()` counts down
   5 s, clears the objects and sets `jumped`; `app._arrive` moves the commander, takes the
   fuel and saves.** Run over the REPL on the badge (not yet played by hand): making the
   galaxy 290 ms once, opening the chart 185 ms the first time, drawing it 14 ms, a change
   of selected system 28 ms (`Galaxy.system` twists the seeds from the start), the arrival
   streaks 11 ms.
   **Build 21 adds arriving docked.** After a jump `Game.arriving` is the number of ships
   to destroy (`max_hostile` for the level); when it reaches 0 no more come, and once none
   are left `dock_t` counts `DOCK_TIME` down and `Game.docked` is set. `app._dock` fills the
   tank (free until there is money to make), saves and shows mode `docked`. CONTINUE and
   NEW COMMANDER go to `docked` too, unless a flight was left part-way; every launch is a
   fresh `Game.reset()`. GAME OVER + C docks a commander where they last arrived. Brian
   asked for REFILL FUEL to stay on the DEBUG page; DOCK NOW is there too.
   **Build 22 finishes phase 2:** docked screens as tabs (`docked.Docked`; joystick
   changes tab, on charts E / B do and C sets `app.target`), the galactic chart
   (`chart.GalChart`), system data, a JUMP: name line in the in-flight menu when the target
   is in range, and a hexagon launch tunnel (`cockpit.draw_tunnel`, mode `launch`,
   `LAUNCH_TIME`). `Galaxy` now caches every system's seeds (1.5 KB), so `system()` no
   longer twists from the start. Measured over the REPL on the badge: Status and System
   data take about 90 ms to draw (all text), the local chart 26 ms, the galactic chart 35 ms
   to draw and 2 to 4 ms per cursor move (52 ms before its search used whole numbers), the
   tunnel 3 to 55 ms a frame. Build 23 (Brian's request): each station has its
   government's colour (`cockpit.station_colour`, eight, warm for anarchy to cool for
   corporate state, no red or white), used for the tunnel's mouth, the DOCKED label, the
   government's name and the LEDs, which pulse per ring (`cockpit.tunnel_glow`), flash full at
   the mouth and fade over the first half second of flight (`app.glow`). Left out: the description sentence ("goat soup"), which
   needs the original's text tables in `game_data.py`.
   **Build 26 starts phase 3: the star system** (2026-11-14). `Game.space` is a `Space`
   (planet and sun as centre + radius, the station an `Obj` of kind "station") for career
   flights; combat practice has none and keeps the waves. They are kept out of `Game.objs`
   and turned in floats (`_rot3`), because their distances (up to about 10^6) are beyond the
   cheap whole numbers `_rotate` uses. `app._enter_space` calls `Game.enter(radius_km,
   station, "launch" / "arrive", government)` on every fresh launch and on arriving.
   Arriving replaces build 21's "clear the ships and you are docked": the first group is
   `pending = max_hostile`, then `_encounters` sends a group every `ENCOUNTER` seconds (build 32 replaced both: see below),
   none in the safe zone. Reaching `DOCK_DIST` of the station sets `Game.docked`
   (docking option C); hitting the planet or sun is `_hurt(1e6)`. The jump drive
   (`JUMP_K`) needs speed up held at full speed, no ship or missile within radar range, and
   being outside the safe zone. New DEBUG cheat: TO THE STATION (`Game.to_station`). Build 31
   adds RELEASE CANISTER (`Game.release_canister`: one 700 ahead, drifting in to be
   scooped); build 32 made the DEBUG page a looping list (see below).
   The speed test has three circle tests. **Measured over the REPL on the badge (real ctx,
   not yet played by hand):** filled disc r20 1.3 ms, r100 7.2 ms; circle outline r20
   2.6 ms, r80 6.2 ms, and 4 to 5 ms for a big one whose edge crosses the screen. Cockpit
   draw (world + HUD): open space with nothing in it 10.3 ms; launch view (planet r about
   70) 17.6; arrived (small planet, station a dot) 14.1; station at 2500 19.4, at 900 21.1.
   Rules per step while turning: 1.05 ms / 480 bytes in open space, 1.9 ms / 2.6 KB in a
   system (the float turning of three bodies and the station's directions); with the jump
   drive on 1.1 ms / 1.1 KB. So the planet outline is the main new cost, up to about 7 ms a
   frame when big; a ring of rectangles would be cheaper if that matters. With the jump
   drive on the stardust is drawn as streaks (`STREAK_MIN`, two steps of `Game.fwd` long);
   Brian asked for them and confirmed they look good (2026-11-14). A real flight in a
   system that day: 36-38 ms a frame with no ships (draw 12.5-14), 38-47 ms with 1-4, one
   or two collections per 60 frames as before, no errors.
   **Build 27: docking by hand** (2026-11-14). `Game.docking` ("A" / "B" / "C", from
   `Commander.docking` via `Game.set_docking` in `app._enter_space`; `Game()` defaults to C
   so old tests keep working). The pause page has DOCKING: MANUAL / ASSISTED / AUTOMATIC
   (C or right goes on, left back; saved straight away). `Game._approach` runs within
   `CAPTURE_DIST` for A and B: you touch the station at `bp.front + PLAYER_R` from its
   centre (`Blueprint.front` is the slot face: 160 Coriolis, 196 Dodo). A docks if you are
   in front of the slot (`SLOT_CONE_A`, 22 deg), flying into it (`HEAD_A`, 26 deg), the slot
   level on screen (`LEVEL_A`, |station roof . screen x| >= cos 30 deg, either way up; the
   station spins at `STATION_SPIN` so you roll with it) and at `DOCK_SPEED` (20) or less. B:
   in the cone (`SLOT_CONE_B`), heading in (`HEAD_B`) and slow, the tractor beam takes over
   ("TRACTOR BEAM"): the station turns its slot to you (`PULL_TURN`) and closes at `PULL`;
   speeding up past `DOCK_SPEED` loses it ("TOO FAST"). Anything else is a crash
   ("STATION HIT" / "TOO FAST"): `STATION_HIT` + 1.5 x speed damage, speed 0, bounced
   `BOUNCE` out (`Game._shift` moves the whole system), 1 s before another hit counts.
   TO THE STATION now also turns the slot to face you (`to_station(dist, slot=True)`).
   Tested on the PC only (tests/test_game.py "docking by hand"; shot 4m_slot_level.png
   shows the slot as a level letterbox when A's roll rule is met).
   **Build 28: the docking scene** (Brian's request after trying build 27, which he said
   ran fine). Flying in (any style) sets app mode `docking` for `DOCK_TIME` (3 s, C skips):
   the launch tunnel the other way round (`cockpit.draw_tunnel(..., inward=True)`,
   `_draw_dock`): the mouth in the station's colour starts `DOCK_START` ahead, the rings
   come at you more and more slowly, and you stop with the bay doors (a dim filled hexagon)
   `DOCK_END` ahead. The LEDs (`cockpit.dock_glow`) rise as the mouth nears, flash going
   through it, pulse for each ring; then `_dock()` as before. DOCK NOW and GAME OVER + C
   skip the scene. Measured on the badge (real ctx, REPL): 14-19 ms a frame to draw.
   **Build 29: every station's tunnel is different** (Brian's requests, after trying
   several looks). `cockpit.Tunnel(system, station)`: every ring is the station's slot, a
   level letterbox that doesn't turn (`SLOT_ASPECT`: Coriolis 3:1, Dodo 2:1, from their
   slot vertices), so the tunnel is four corners with straight long edges. The gaps between
   rings follow one of `TUNNEL_SPACINGS` (even, widening, narrowing, pairs, threes, picked
   from the system's number). At the end the tunnel opens into the docking bay: the same
   shape `BAY_SCALE` (3) times bigger and `BAY_DEPTH` deep, its doors on the far wall
   filled dimly in the station's colour; docking stops at the way into the bay (`DOCK_END`).
   **Ships are parked in the bay**, a fresh random set on each launch and docking
   (`app._pick_tunnel`): `game.parked_ships(gov, tech)` draws 1 to 4 names from pools that
   suit the system (pirate craft where the government is weak, traders, police Vipers where
   it is strong, shuttles below tech 5, Asp / Fer de Lance from tech 10), and
   `Tunnel.park` keeps only ships that fit through the slot at `SHIP_SCALE` (150 ship units
   to a tunnel unit; e.g. the Boa is too tall for a Coriolis but fits a Dodo), one to each
   of `PARK_SPOTS`, resting on the floor, facing in or out a little askew. Until you are in
   the bay only ships seen through its opening are drawn. Launch and docking at one
   station use the same tunnel; the LED pulses follow the real spacing (`_pulse`). Tried
   and dropped at Brian's request: morphing between shapes, hexagon doors, a spinning
   tunnel. At the end of docking the bay stays in view for a random `DOCK_HOLD` (1-2 s).
   `tools/tunnel_sheet.py` draws six stations side by side into
   `tests/shots/tunnels.png`. Measured on the badge (REPL, real ctx): making a tunnel and
   parking 4 ships about 4 ms; drawing 16-25 ms a frame with 4 parked.
   **The station hides the planet behind it** (Brian's request): in `_draw_space`, when
   the station is nearer than the planet's centre and its screen size overlaps the
   planet's outline, `draw_ship(..., solid=True)` fills the station's outline black
   (`_fill_hull`, the convex hull of its projected vertices) before its edges. Costs about
   2 ms on the badge, only while they overlap. Ships don't hide the planet (not asked).
   **Build 30: the market** (phase 3). `tools/import_galaxy.py` now also reads the goods
   table (QQ23: name from each line's comment, base price, economic factor, unit, base
   quantity, mask) into `game_data.GOODS`. `market.py` works prices and stock out the way
   the original does (read from TT151 and GVL in the source, written afresh): price in
   tenths = 4 x ((base + (r AND mask) + economy x factor) mod 256); stock = (quantity +
   (r AND mask) - economy x factor) mod 256, none if >= 128, then mod 64; no alien items.
   r is a random byte picked when a commander first docks in a system after arriving
   (`app._arrive` clears `Commander.market`, `app._dock` makes a new one with
   `market.new`), saved with the commander, so the stock you change stays until you jump.
   Prices don't change with trading. The hold takes 20 t of the first 13 goods; gold,
   platinum, gem-stones and alien items don't use it, 200 of each at most. The commander
   now keeps `cash` in tenths of a credit (saved as `credits` for old saves), `cargo` (17)
   and `hold`; save version 3. Market tab (second): joystick up / down picks a good (6
   rows, scrolls), C buys one and D sells one, all repeating when held (`app._repeat`,
   `REPEAT_WAIT`, `REPEAT_EVERY`); the reason a trade fails shows for 1.5 s. Trades are
   saved on launching and on going to the title. `cockpit.text` takes `align` (-1 left,
   1 right). Measured on the badge (REPL, real ctx): making the market 40 ms, drawing the
   tab 115 ms (all text, every frame, so held buttons repeat about 6 times a second), a
   buy 0.7 ms. Fuel is still free on docking (the equipment screen comes in phase 4).
   Illegal goods (slaves, narcotics, firearms) are sold like the rest until legal status
   exists (phase 5).
   **Build 31: scooped cargo into the hold, and green LEDs in the safe zone.** In a career
   flight `Game.scoop` is `app._scoop` (`market.scoop`): a scooped canister holds a random
   one of the first `SCOOP_GOODS` (8) goods, food to computers, as in the original (read
   from the main flight loop, part 8); it goes into the commander's hold and its name is
   shown, or with no room it is lost ("HOLD FULL", a small explosion, no damage). In
   combat practice (Brian's request) a canister is a pick-up instead (`Game._pickup`):
   it recharges the shields to full, and with chance `PICKUP_MISSILE` (0.5) holds a
   missile too, up to `MAX_MISSILES` (4). Scooping is still free and from any side: needing fuel
   scoops and the canister below you come with the equipment (phase 4). Being destroyed
   loses the cargo (cleared before the game-over save). The in-flight status page shows
   the hold. In the station's safe zone (`Space.safe`) the LEDs are steady green
   (`SAFE_GREEN`, 60 of 255); a hit's red flash and the station colour fading after launch
   come first, and paused they are off.
   **Build 32: bounties.** `Game._kill` adds the blueprint's `bounty` (tenths of a credit,
   from the ship data; asteroids and boulders have small ones) to `Game.bounty`, and
   `app._bank` pays it into `Commander.cash` as it banks kills (`banked_cash`), showing
   the new cash for 1.5 s as the original does (a new rank shows instead, and nothing
   overwrites the hyperspace countdown). The original pays only when no other message is
   showing; this pays always. Combat practice pays nothing. The in-flight status page
   shows hold and cash. Tests read bounty values from the ship data rather than writing
   Elite's numbers into the public repo.
   **Also in build 32, encounters and the safe zone as in Elite** (Brian's request; read
   from the main game loop, parts 3 and 4, and the space station spawning in the main
   flight loop). The safe zone is `SAFE_K` (2) planet radii round the station
   (`Space.safe_r`; Elite's is a box of 2 radii, all its planets one size), replacing the
   fixed `SAFE_DIST`. Outside it, once the last ships have gone, every `ENCOUNTER_EVERY`
   (20) s a roll (`Game._encounter`, was `_roll`): certain in an anarchy, else `PIRATE_ROLL` (47%) and a
   number 0-7 at least the government, so a corporate state about 6%. Then a lone bounty
   hunter (`HUNTER_CHANCE`, 39%: `HUNTERS`) or a pack of 1 to `PACK_MOST` (4) `PIRATES`,
   capped by the level's `max_hostile`, small types more likely (two random bytes ANDed);
   the next rolls are skipped, one per extra ship (Elite's EV). Differences: Elite rolls
   whatever is around; this waits for the last group to go, because every ship here is
   hostile (no traders or police until phase 5). Arriving from hyperspace brings an ambush
   of `max_hostile` pirates only in an anarchy or feudal system (`AMBUSH_GOV`). Measured
   in the PC test: 10 minutes outside the safe zone, 23 pirates in an anarchy, 4 in a
   corporate state.
   **Waves are for combat practice only** (Brian's request): in a commander's flight no
   "WAVE" message, no wave and score on the HUD, no free missile per wave, no NEXT WAVE
   cheat.
   **DEBUG page and bay windows** (build 32, Brian's requests): the frame time counter is
   a DEBUG switch, FRAME TIME: ON / OFF (`app.show_ms`, starting from `SHOW_FRAME_TIME`).
   The DEBUG page shows `DEBUG_ROWS` (7) lines in size 14, the chosen one in the middle and
   the list going round above and below it. The docking bay has `BAY_WINDOWS` (3) lit
   windows high on each side wall, white frames only (`cockpit._draw_windows`, `WINDOW_Y`,
   `WINDOW_LEN`, `WINDOW_FRAME`), drawn behind the parked ships and, from the tunnel,
   only when seen through the bay's opening. Bay scene on the badge: 17-30 ms a frame.
   **Build 33 starts phase 4: the Equip ship tab** (third, after Market). `import_galaxy.py`
   also reads the equipment price list (PRXS: name from each line's comment, price in
   tenths) into `game_data.EQUIPMENT`. `equipment.py` (read from EQSHP, written afresh):
   a station sells the first (shown tech level + 2) items, all 14 from tech 10; fuel is
   2 Cr a light year and fills the tank; missiles up to 4; one of everything else ("ALREADY
   FITTED"); a new laser refunds the old one's price. The commander keeps `missiles`
   (a new one starts with 3, as in the original), `laser` and `extras` (names from
   `equipment.EXTRAS`); save version 4. **Docking no longer refuels for free** (unless
   game_data.py has no equipment). Each fresh career flight is fitted from the commander
   (`app._fit`): missiles (fired ones are gone: `_bank` copies them back), laser
   (`Game.set_laser`, `game.LASERS`: beam twice the rate and hotter, military 1.5x the
   damage too, mining = pulse until mining exists), the energy unit (`ENERGY_UNIT`, twice
   the recharge) and fuel scoops: in a career flight a canister is scooped only with
   scoops and passing below you (`o.y < 0`), as in the original, else it is hit; combat
   practice always scoops. Shown but not sold yet ("soon", `equipment.SOON`): ECM, escape
   pod, energy bomb, docking computer, galactic hyperdrive, mining laser. Joystick picks,
   C buys. The tab draws in about 109 ms on the badge.
   **DEBUG additions** (Brian's requests): +1000 CR (career), and SHIP CONFIG, a page that
   changes the ship at once, in the flight and for the commander: laser (C cycles), missiles
   (0-4), energy unit; in a career also cargo bay (20 / 35 t) and fuel scoops. Add each
   new item there as its effect is built.
   **Being destroyed works as in the original** (build 35, Brian's choice on 2026-11-15,
   replacing build 34's "start again at the last station, keeping everything but the
   cargo"). The commander is saved **only when docked** (`app._write`: on docking, on
   leaving the docked screens for the title or a launch, and a new commander), as the
   original could save only at a station; arriving from hyperspace and quitting a flight to
   the title no longer save. `app.saved` keeps a JSON copy of the last save. On game over
   in a career `app._restore` puts the commander back to that copy, so the kills, bounties,
   cargo, missiles used, fuel and system since the last dock are all lost, and sets
   `banked` / `banked_cash` and `Game.missiles` so the dead flight banks nothing more. C
   ("back to last save") docks there. Changing the docking style mid-flight writes only
   that setting into the save (`app._write_setting`). A badge restart mid-flight also goes
   back to the last dock. Starting a NEW COMMANDER no longer banks a flight the last
   commander left part-way (it set `career` False first). Still possible: quit a flight to
   the title, play combat practice, then CONTINUE docks the commander wherever they were,
   with the flight's progress. `Commander.docked_at` is still saved but no longer used.
   The escape pod (build 36) saves you from this: per the disc source's ESCAPE routine
   it loses the cargo, uses up the pod, gives a full tank and docks you, and docking saves
   the rest of the flight (kills, bounties). Legal status doesn't exist yet; what the
   original does to credits and other equipment is not checked yet.
   **Build 34: sun skimming** (Brian's request; main flight loop part 15). `Game._sun`:
   cabin temperature = 285 - `SUN_HEAT` x (distance / sun radius)^2, at least 30; at
   `SCOOP_TEMP` (224) or more with fuel scoops, every `SUN_CHECK` s `Game.refuel`
   (`app._refuel`) takes speed // 8 tenths of a LY ("FUEL SCOOPS ON"). CT and AL gauges
   at the top of the HUD only near the sun (`cockpit._sun_gauges`), with a FU fuel bar
   under them (`Game.fuel`, copied from the commander; red below a quarter); LEDs orange to red
   with heat (16 steps), yellow pulses while scooping. The jump drive is off near the
   sun. DEBUG: TO THE SUN (`Game.to_sun`) and FUEL TO 1/4 (career: 1.7 LY). Hyperspace has no distance limit, as in
   Elite (only not docked or mid-countdown). Then (Brian: the gauges seemed stuck, as
   the sun was twice the planet's size and crossing its heat took a minute): the sun is
   now the planet's size (`SUN_SIZE` 1.0, as in Elite, whose planet and sun share one
   radius); AL is full where the cabin starts to warm and empty at the surface, worked
   out from `SUN_HEAT` so it fits every sun (`cockpit.SUN_GAUGE_ALT`); CT is green when
   cool, through yellow and orange to red at the scooping band (`ct_colour`,
   `CT_COLOURS`); TO THE SUN starts at the edge of the heat heading in (`to_sun(1.15,
   1.6)`: about 18 s at full speed to the band). CT is Elite's cabin temperature, a raw
   0-255 value with no units (30 deep space, 255 fatal in the original).
   Then (Brian): a planet behind the sun was drawn as a black disc over it, because the
   "planet in front of the sun" fill never checked which was nearer; `_draw_space` now
   draws whichever is nearer last (the sun hides a planet behind it). Each system's sun
   has one of `cockpit.SUN_COLOURS` (red, orange, yellow, white, blue-white), from the
   system's number (`Space.sun`, `Game.enter(..., sun)`). Messages and the sun gauges
   have a dark band behind them so they read against the sun.
   Each system's planet is a filled disc with a brighter outline, in one of
   `cockpit.PLANET_COLOURS` (ocean blue, green, desert, red, grey, purple, teal; `Space.planet`,
   `Game.enter(..., planet)`), so a planet in front of the sun hides it in its own colour.
   The stardust is now drawn after the planet and sun (it is close to you). Measured on
   the badge: draw_world 13 ms with a small planet, 19 ms in the launch view, 25 ms with
   a planet of radius about 200 px.
   **Build 36: every item of equipment works** (`equipment.SOON` is empty; 2026-11-15).
   ECM (`Game.ecm`): an enemy missile within `ECM_RANGE` (2500) makes `_ecm` destroy every
   enemy missile, costs `ECM_COST` (10) shield, says "ECM" and flashes the LEDs violet.
   Energy bomb (`Game.bombs`, B in flight): `energy_bomb()` kills every ship, missile and
   rock within `BOMB_RANGE` (canisters are spared), counts the kills, flashes the screen and
   LEDs white, and the app takes "bomb" off the commander. Escape pod (`Game.pod`): dying
   sets `Game.ejected` ("ESCAPE POD" box instead of GAME OVER); the app empties the hold,
   removes the pod, fills the tank (as in the original) and after `EJECT_TIME` (3 s, C skips)
   docks you at the system you were in, and that docking saves the flight's kills and
   bounties (without a pod, `_restore` goes back to the last save as in build 35). An
   energy bomb or galactic hyperdrive used in a flight that ends in death without a pod
   comes back with the last save, as everything else does. Docking computer (`Game.computer`):
   in-flight menu DOCKING COMPUTER while in the safe zone, DOCK COMPUTER OFF while on;
   `Game._autopilot` rolls the station over the crosshair, pitches onto it, flies at full
   speed (8x beyond `AUTO_FAST`) and slows in `AUTO_SLOW`, and docks you within the
   station's front + 340 whatever the docking style; stick, throttle, fire or missile
   switch it off. 12 to 17 s from anywhere in the safe zone; on the badge 1.9 ms a step.
   Galactic hyperdrive: in-flight menu GALACTIC JUMP, the usual countdown with
   `jump_to = ("galaxy", 0)`; `_arrive` adds 1 to `Commander.galaxy` (0-7, saved), uses
   the drive up, remakes `app.galaxy` from `galaxy.seeds_for` (each seed byte rotated left,
   as in the original; 62 ms on the badge) and arrives at the system nearest (96, 96)
   (`GAL_ARRIVE`), no fuel used, `docked_at` cleared. Mining laser: a rock it destroys
   breaks into SPLINTERs (asteroid 2-3, boulder 1-2; `Game._splinters`), "can" objects with
   `Obj.good = MINERALS`, which scoop as minerals; its damage is 15 (pulse 12). SHIP CONFIG
   has a switch for each.
   **Build 37 (Brian's requests, 2026-11-15):** the escape pod's screen times out after
   `EJECT_TIME` into the docking scene (`app._fly_in`, shared with flying in). The docking
   computer lines up before going in, as the original's does (`Game._autopilot`,
   `auto_phase`): 0, from beside or behind the station, out to a point to the side of it; 1,
   out to `AUTO_LINE` (2500) + front straight out from the slot; 2, turn onto the station
   and fly in at 0.7 x `DOCK_SPEED`, rolling to match the slot (`auto_level`) within
   `AUTO_LEVEL` (1000) of it; it docks only in phase 2, within front + 100. 60 random starts in
   the PC sim all arrive inside docking A's cone and level, never within 400 of the back of
   the station; the worst took 29 s. On the badge, from behind with the slot facing away:
   23.5 s game time, 3.1 ms a step. DEBUG has LEVEL (EASY / NORMAL / HARD, C goes round):
   the enemies at once and, in a career, the commander's level and rank thresholds, written
   into the save (`_write_setting`) so a death doesn't undo it.
   **Build 38 (Brian, 2026-11-15):** the docking computer said OFF as soon as it was chosen,
   because the C that chose it was still held on the next frames and counted as firing.
   Now only a fresh press of a flight control (`app._took_controls`: joystick, C, D, E, F,
   keys; never tilt) hands back control. Its state (`autodock`, `auto_phase`,
   `auto_level`) is cleared on docking (`app._dock`, so DOCK NOW too), on a hyperspace jump
   and on entering a system. While it flies, the view is from behind and above your ship
   (`cockpit.draw_world`: everything is shifted by `CHASE_UP` / `CHASE_BACK` for the draw and
   back, and a Cobra Mk III is drawn in cyan, banking with `Game.auto_stick`); no crosshair.
   **Build 39 (Brian):** the lasers fired on leaving a menu and on launching, for the same
   reason (C still held). `app.fire_lock` is set by `_resume` and `_start_flight`; while it
   is set, fire is ignored until C (and F / SPACE on a keyboard) is let go.
   Copying to the badge: twice on 2026-11-15 the badge rebooted part-way through copying
   `app.py`; `mpremote connect PORT resume fs cp ...` (no soft reset first) then worked.
   **Build 40 (Brian):** your ship is shown in the launch and docking tunnels, seen from
   behind: `Tunnel.fly(bp)` (set in `app._pick_tunnel`, a Cobra Mk III if it fits the slot)
   and `cockpit._draw_me`, `ME_AHEAD` (2.0) tunnel units ahead of the view, `ME_LOW` below
   the slot's middle, cyan, filled black inside. Docking ends with it in the bay between the
   parked ships. At 1.4 ahead it looked wider than the tunnel further on.
   **Build 41 (Brian):** take-off and landing in the tunnel scenes: on launch your ship
   rises off the bay floor (where the parked ships stand) over the first `ME_LIFT` of the
   scene while the view closes in, then flies out; on docking it settles onto the floor
   over the last `ME_LAND` (`cockpit._draw_me(ctx, tun, ahead, down)`, `_ease`). A **Repair
   Shop** docked tab (after Equip ship) repaints your ship: `cockpit.SHIP_COLOURS` (8),
   `docked.PAINT_PRICE` 10.0 Cr, saved as `Commander.colour`, used in the tunnels
   (`Tunnel.fly(bp, rgb)`) and the docking computer's view (`Game.ship_rgb`). Brian asked
   for it to be optional for now: shown only when DEBUG's REPAIR SHOP is ON
   (`app.repair_shop`, not saved, applies from the next docking). Ship types are written
   up as a future phase 6 extra in `DESIGN.md`, not built.
   **Build 42 starts phase 5: traders, police and legal status** (2026-11-15; Brian had
   play-tested every build to 41 and was happy). `Game.legal` 0-255 (the original's FIST;
   `legal_name`: CLEAN 0, OFFENDER 1-49, FUGITIVE 50+), saved as `Commander.legal`, copied
   game to commander in `app._bank`, set from it in `_fit`. Launching with illegal goods
   (`ILLEGAL`: slaves and narcotics 2 a tonne, firearms 1) raises it to at least their
   weight (`Game.illegal_cargo`). The first hit on a trader adds `HIT_TRADER` (16), killing
   one `KILL_TRADER` (16) more; firing on the police or the station (`_hit_station`: a shot
   that hits nothing else with the station in the crosshair) makes you a fugitive
   (`_crime`, `_provoke`). Each jump halves it (`app._arrive`); the escape pod clears it;
   dying without one goes back to the saved value. Ships have `Obj.role` ("pirate",
   "trader", "police") and two new states, "trade" and "patrol", that leave you alone;
   only "attack" / "break" count as hostile for encounters. `Game._traffic` (called from
   `_encounters` before the safe-zone check, so in the safe zone too): every
   `TRADER_EVERY` (12 s), with fewer than 2 traders, one of `TRADERS` (Cobra Mk III,
   Python, Boa, Anaconda, Moray) turns up with chance 0.45 (0.8 in the safe zone) facing the
   station; it steers there and docks (vanishes) on reaching it; fired on, it attacks if
   it has a laser, else flees; no bounty. Every `POLICE_EVERY` (6 s) in the safe zone,
   with fewer than 3 police: a Viper hunting you always if a fugitive, with chance
   legal / 64 if an offender, else now and then a patrol (`PATROL_CHANCE`); they launch
   out of the slot when the station is within 8,400, else arrive like other ships; a patrol
   turns on a fugitive. Radar: pirates and attackers red, police blue (`POLICE_BLUE`),
   traders white. Status pages show the legal status. DEBUG: ADD A TRADER, ADD POLICE,
   LEGAL (CLEAN / OFFENDER / FUGITIVE), career only. Tests: `tests/test_traffic.py`. On the
   badge: 6.7 ms a step with three police and a trader.
   **Build 43 (Brian):** bounty hunters (the encounter rolls' lone `HUNTERS`, now
   `Obj.role` "hunter", `group_role`) attack offenders and fugitives and fly by the clean
   (state "patrol", turning on you if you become an offender); firing on one is a crime
   like a trader (`HIT_TRADER`), killing one pays no bounty. Pirates prey on traders:
   `Game._pick_prey` picks the nearest trader that is nearer the pirate than you are and
   within `PREY_RANGE` (6,000); the pirate steers and fires at it (50% hits, the trader
   flees), and a trader it destroys spills its cargo (`_spill`) with no kill, bounty or
   crime for anyone (`_kill(..., credit=False)`). Hitting a pirate turns it back on you.
   DEBUG: ADD A HUNTER. Police numbers (Brian asked): no set number per station; at most
   `POLICE_MOST` (3) about at once, a new one possible every `POLICE_EVERY` (6 s), so
   destroyed ones are replaced without end. On the badge: 6.9 ms a step with two traders,
   a hunter and three pirates. Not built yet from phase 5: Thargoids, and legal status
   changing the market or bounties.
   **Build 44: traffic and legal status as the original** (Brian: "go fully original",
   after reading `~/Code/elite-source-code-bbc-micro-disc`, `elite-source-flight.asm`).
   This replaces the build 42/43 rules above where they differ. Legal status (FIST)
   changes only by ORing in contraband on launch (`game.bad`, `illegal_cargo`; the app
   also keeps `Game.bad` current in `_bank`), ORing in `KILL_COP` (64) for destroying a
   police ship, halving on each jump (SOLAR), and clearing with the escape pod or the
   galactic hyperdrive. Firing on a trader (innocent) or the station makes the station
   hostile (`Game.anger_station`, `Space.hostile`; ANGRY / AN2), not your record worse. A
   hostile station refuses docking, checked before anything else on touching it
   (`_refused`, ISDK check 1): at `DEATH_SPEED` (5) or more you are killed, slower a 5
   damage dent, speed 1 and a bounce; the docking computer flies you in to the same end
   (the original's goes through the same checks); it launches police after you
   (`STATION_COPS` 4 at most, `STATION_COP_CHANCE` a second; TACTICS TN5) and no shuttles,
   until you leave. Otherwise the station launches a Shuttle or Transporter now and then
   (`SHUTTLE_CHANCE` a second, one at a time, making for the planet). Outside the safe zone,
   each `ENCOUNTER_EVERY` tick (`Game._tick`, main game loop parts 2 to 4): 35/256 something
   harmless (half the time a trader, making for the station or the planet: `Obj.dest`);
   else a police Viper with chance (2 x BAD, ORed with legal status if police are about)
   / 256; then, with no police about, the pirate / hunter roll (still only with no hostile
   ships about, as before). Nothing turns up in the safe zone, and a pirate that follows
   you in becomes "patrol" for good (TN3). Police and hunters attack at `HUNT_LEGAL` (40)
   or more (TN1; Vipers are hunters in the original's flags), else patrol; firing on any
   ship makes it attack you. Bounties are every ship's blueprint bounty (the police and
   most traders: 0). Kept although not in the original, as Brian asked: pirates preying
   on traders. DEBUG: ANGER STATION.
   **Build 45 (Brian):** a hostile station's tractor beam (docking B) no longer takes hold,
   and lets go if the station turns; the docking computer won't start at a hostile station
   ("STATION HOSTILE") and switches off if it turns (not as the original, whose computer
   flew you in to a refused docking). Leaving the safe zone ends the lockdown (`_measure`):
   the original drops the station from the local bubble outside it (the sun takes its slot)
   and makes a new, friendly one on the way back in (NWSPS). Police already launched stay.
   **Build 46 (Brian):** in the docking computer's view the station is always a wireframe
   (`draw_ship` with `wire_min` 0 never falls back to a dot or marker), and never smaller
   than `CHASE_STATION_MIN` (12 px radius): a far one is drawn as if nearer along the same
   line of sight, then put back (`_draw_space(ctx, sp, wire)`). The cockpit view is as before.
   **Build 47 (Brian: a ship coming out of the station hit him on the run in):** a friendly
   station launches no shuttle while the docking computer flies or you are within
   `SLOT_CLEAR` (6,000) in front of its slot, inside `SLOT_CLEAR_CONE` of its axis
   (`Game._slot_clear`); a hostile station's police still launch. A ship that isn't
   attacking you ("trade" / "patrol") dodges sideways out of your line of travel when it is
   within `AVOID_AHEAD` (3,000) ahead and `AVOID_SIDE` of your path, or within `AVOID_DIST`
   heading your way (turning straight away put it back down your path). 40 docking-computer
   runs from random directions with a shuttle already coming out: no hits, all docked.
   **Build 48 (Brian):** the station is drawn to scale in the docking computer's view again
   (build 46's 12 px minimum is gone); it stays a wireframe at any distance, never a dot or
   marker. What launches from a station: a friendly one only Shuttles and Transporters, a
   hostile one only police Vipers, as in the disc original (TACTICS for the station).
   **Build 49: witchspace and Thargoids, and a loading screen** (2026-11-15). Loading:
   the first start showed nothing for about 10 s because MicroPython compiles every module
   from source (measured on the badge: ship_data 0.8 s, game 1.1 s, cockpit 0.65 s, app
   about 1.3 s). `loader.py` (a few KB) draws at once (0.2 s) and imports `STEPS` one at a
   time, redrawing a progress bar between them (about 6.9 s in all over the REPL), then makes
   `app.AceCommander(host=self)` and runs it. The real app sends its button handlers
   (`Pad(self.host)`), `app_is_foregrounded` and `minimise` through the host, the only object
   the scheduler knows. If a module fails to import the screen says LOAD FAILED and why.
   Witchspace (MJP, GTHG, TACTICS, read from the disc source): each normal jump has a
   `MISJUMP_ODDS` (3/256) chance (DEBUG: MIS-JUMP NEXT, like the original's CTRL) of
   `app._arrive` using the fuel but calling `Game.witchspace()` instead: `Space.witch`, no
   station, planet and sun put 1e9 away, 3 stardust specks (`WITCH_DUST`), `THARGOIDS` (4)
   Thargoids each with a Thargon (role "thargoid"), no other spawns, no jump drive, no
   compass, no legal-status halving. `app.witch` is your chart position, the target's x
   and its y XOR 31; `c.system` stays the system you left. You leave by hyperspace from
   there (`Galaxy.distance_xy`, `chart.Chart(..., at=)`, `_jump_ok`); arriving clears it. A
   Thargoid launches a Thargon in place of a missile, only below half energy; a Thargon
   with no Thargoid left drifts (state "drift", quarter speed, harmless); any Thargon
   scooped from below with fuel scoops is `ALIEN_ITEMS`. The escape pod is no help there
   (GAME OVER, back to the save). Status page says WITCHSPACE. On the badge: 6.3 ms a step
   with eight Thargoid ships. Also: the galactic chart shows the right galaxy number.
   Tests: `tests/test_witchspace.py`, `tests/test_loader.py`.
   **Build 50 (Brian: no loading screen on the badge):** the launcher imports
   `<folder>.app` directly, not the package's class, so build 49's `loader.py` was never
   used. The loader is now `app.py` and the real app `ace.py`; `__init__.py` imports nothing
   on the badge. Checked the launcher's way on the badge: the loading screen is ready in
   0.28 s, the game in 6.7 s. Old `loader.py` removed from the badge.
   **Build 51 (Brian):** the loading screen matches the title screen: the name in the same
   yellow and white block letters in the same place (`letters.draw_name`, which `title.py`
   uses too; the loader imports `letters` before its first frame), and LOADING in green
   where the menu line will be.
   **Build 52: the system description sentence, and D for system data on the charts**
   (Brian). `tools/import_galaxy.py` also reads the extended tokens (TKN1, the ECHR / ETOK /
   ETWO / ERND / EJMP macros, EOR VE removed), the random-choice table (MTIN) and the
   two-letter tokens (TKN2, followed in memory by QQ16, which tokens from 228 and MT18's
   made-up names read) into `game_data.DESC_TOKENS` (only the 192 tokens reachable from
   token 5 and 153), `DESC_MTIN`, `DESC_PAIRS`; game_data.py is now 6.6 KB. `describe.py`
   follows PDESC / DETOK / DETOK2 / DTS / DASC: RAND seeded with the system's s1 and s2,
   DORND with the carry clear going in (as Ian Bell's reading; it gives the classic Lave
   line word for word), jump codes 1, 2, 3 (name), 13 (lower case), 17 (name + "ian",
   a final vowel dropped), 18 (1 to 4 random pairs from TKN2+2), 19 (single cap); `?` in
   made-up names is skipped; the mission-only RUTOK sentences are left out. `docked.system_page`
   draws System data, tighter, with the sentence wrapped below in cyan (`DESC_Y`,
   `DESC_WIDTHS`), for the tab and for D on the in-flight local chart (`fsub` "data",
   `ace._draw_data`; C, D or F go back). D on the docked charts opens System data for the
   selected system without changing the target (`Docked.show`). Charts say "D: DATA". On
   the badge: a description takes 11-15 ms (cached for the page). Tests: `tests/test_describe.py`.
   **Build 53 (Brian):** D on the System data tab goes back to the chart tab you came from
   (`Docked.chart_tab`, the last chart opened; the local chart if none), with the cursor on
   the system you were looking at (`Docked.go(tab, sel)`, `back_to_chart`).
   **Build 54: the disc version's two missions** (2026-11-15), as DOENTRY, BRIEF,
   DEBRIEF, BRIEF2, BRIEF3, DEBRIEF2, THERE, PDESC and the spawning code read from the disc
   source. `Commander.mission` is the original's TP byte (saved as "mission"); the rules
   are in `missions.py`, checked on every docking (`ace._mission_news`, after `_dock`
   saves; it saves again if a mission moves on). Mission 1: docked in galaxy 1 or 2 with
   256 kills (`KILLS_1`, divided by the level's `RANK_DIVISOR` like the ranks: EASY 51,
   NORMAL 128, HARD 256) starts it; at Orarra (galaxy 2, 144,33) the encounter roll's lone
   bounty hunter (`Game._encounter`, was `_roll`, `Game.hunt`) is the Constrictor (`role` "constrictor",
   `Obj.ecm`) if none is about, and every lone hunter there attacks (`Game.orarra`). Only
   the military laser hurts it, at `CONSTRICTOR_LASER` (1/4); its ECM destroys your
   missiles within `ECM_RANGE`; the energy bomb kills it, as in the original. Killing it
   sets `Game.got_constrictor`, which `_bank` turns into TP bit 1; the next docking
   anywhere pays 5000 Cr and 256 kills (scaled). Mission 2: mission 1 done, galaxy 3,
   1280 kills: go to Ceerdi (215,84), get the plans, take them to Birera (63,72); with the
   plans (`Game.plans`) each encounter tick brings a Thargoid with chance
   `PLANS_THARGOID` (56/256). Reward: 256 kills and the naval energy unit
   (`extras` "navy", replacing "energy"; `NAVY_UNIT` 3x recharge against 2x;
   `equipment.have` counts it as an energy unit). Orarra is a democracy, so the hunter
   turns up rarely (as in the original): about 2% of the 20 s ticks.
   Texts: `import_galaxy.py` also reads tokens 10, 11, 15, 216-223 and what they reach,
   the two standard tokens they print (TOKN 117, 108, from the comments in
   `elite-text-tokens.asm`), RUTOK and RUPLA / RUGAL into `DESC_TOKENS`, `DESC_RUTOK`,
   `DESC_RU` (game_data.py 11.9 KB). `describe.mission_pages` handles the extra jump codes
   (4 name, 5/6 standard token in Sentence Case, 8, 9/22/24/25 screen breaks, 12
   paragraph, 23/29 lower case, 27 captain, 28 the Constrictor's trail) and gives screens
   of paragraphs; `briefing.Briefing` shows INCOMING MESSAGE 2 s, then lays them out for
   the round screen (`briefing.layout`, `_width`), the Constrictor turning above mission
   1's briefing; C next, F skip (mode "brief"). The commander's name is the badge's
   Name setting (`settings.get("name")`), else "Jameson" (`ace.DEFAULT_NAME`). The special
   sentences show on the docked System data tab for the system you are at
   (`system_page(..., cmdr)`): Teorge, Arredi, Anreer always, the rest only while
   mission 1 is under way. Words come out as the source prints them in lower case
   (e.g. "looked bound for arexe"): DTS capitalises only after {single cap}.
   DEBUG: ADD THE CONSTRICTOR, MISSION: stage (the next of `missions.STAGES`, raising
   kills to what the next mission needs; written into the save), TO MISSION SYSTEM
   (to the stage's galaxy and system, arriving as from hyperspace). On the badge (REPL):
   making a briefing 40-190 ms, a special sentence 13 ms. Tests: `tests/test_missions.py`.
   Not yet played by hand.
   Then (Brian: text too small to read; then "use the joystick to scroll the text"): the
   message is one column of size 13 text (`briefing.SIZE`, was 10), `WIDTH` 22 characters
   a line so every line fits anywhere in the view (`VIEW_TOP` / `VIEW_BOTTOM`, +-66),
   with the original's screens run together (`PAGE_GAP`). Joystick up / down (held)
   scrolls at `SCROLL_SPEED` (only the joystick on the new front board, not A / D); C
   pages down and at the end goes on; F skips. Grey bars show more above / below. The
   Constrictor sits at the top of mission 1's column and goes once scrolled near the top.
   Then (Brian): the Constrictor turns up after `missions.QUICK_WAIT` (120 s) outside
   Orarra's safe zone while you hunt it (`Game.con_wait`, `con_t`, reset on entering a
   system; one at a time; the original's roll still applies too). Settings page:
   CONSTRICTOR: 2 MIN / ORIGINAL (`Commander.quick_con`, saved,
   default 2 MIN; ORIGINAL leaves only the roll). SHIP CONFIG (DEBUG) has NAVY ENERGY
   UNIT: ON / OFF, which takes the place of the usual unit (and ENERGY UNIT the reverse).
   Then (Brian): the in-flight PAUSE MENU is now SETTINGS (`fsub` "settings"): STEER,
   and with a commander DOCKING and CONSTRICTOR (always shown). QUIT TO TITLE moved to the
   top in-flight menu, after SETTINGS.
   Then (Brian: "add an option screen"): OPTIONS on the title screen (mode "options",
   `_update_options`, `_draw_options`, `omenu`) shows the same lines as the in-flight
   Settings, from one list (`_settings(cmdr)`, changed by `_change(item, left)`): STEER,
   with a commander DOCKING and CONSTRICTOR (written into the save), and LEDS: ON / OFF
   (`use_leds`, replacing the fixed `USE_LEDS`, which is now only the default). Steering
   and LEDs are kept in `options.json` beside the save (`options_path()`, gitignored);
   the test stubs delete it on each `install()`.
   Then (Brian): an OPTIONS docked tab too, the last (`docked.TABS`; `Docked(...,
   options=(items function, change function))`, given `_settings(True)` and `_change` by
   `_dock`; also with no game_data, after Status). Joystick up / down picks, C changes
   (left / right still change tab, so DOCKING only goes forward there).
   Then (Brian, option 2): DEBUG is a sub-menu of Settings / Options, no longer on the
   top in-flight menu, in groups (`DEBUG_GROUPS`: SHIP, SPAWN, TRAVEL, COMMANDER,
   DISPLAY). In flight: Settings > DEBUG (fsub "debug", the groups, title with the build)
   > a group (fsub "dgroup", `dgroup`) > a cheat (`_debug` as before); SHIP CONFIG (fsub
   "ship") goes back to the SHIP group; F goes back a level each time. Practice drops
   `CAREER_ONLY`; a commander's flight drops NEXT WAVE. Away from a flight (title
   Options, docked Options tab): mode "odebug" (`od_from`, `od_page`, `od_sel`), only
   `OFF_FLIGHT` cheats (SHIP CONFIG, +10 KILLS, +1000 CR, LEVEL, LEGAL, MISSION, FRAME
   TIME, REPAIR SHOP; the last two without a commander), each written into the save at
   once (`_write_setting`); SHIP CONFIG there works on the commander (`_ship_items_c`,
   `_ship_config_c`); REPAIR SHOP from the docked tab adds or removes the tab at once
   (`_make_dock`). Lists of at most `DEBUG_ROWS` are drawn in order (`_draw_list`). The
   in-flight Settings page no longer shows the frame / rules / world / hud timings.
   Tests reach a cheat with `mod.cheat_group(line)`.
   Then (Brian): a rank ACE (4000 kills in the original's count, so EASY 800, NORMAL 2000,
   HARD 4000) between DEADLY and ELITE (`commander.RANKS`; not in the original). The
   loading screen's LOADING flashes, on and off at each redraw (`app.AceCommander.shown`;
   redraws come between imports, about 0.4 s apart). Docked charts: the joystick changes
   tab as on every tab (E / B too); C hands it to the cursor (`Docked.use_cursor`,
   `Docked.cursor`, `Chart.active`), then C picks a target and F hands it back; D shows a
   system's data either way; D back from System data returns with the cursor on. The
   hints: "C: MOVE CURSOR" / "< >   D: DATA", then "D: DATA  F: DONE" (the in-flight
   chart keeps "FUEL ... D: DATA").
   Then (Brian): no hint lines on the in-flight menu pages (PAUSED, SETTINGS, DEBUG);
   DEBUG is on the top in-flight menu again as well as at the end of Settings (F goes
   back to wherever it was opened from, `debug_from`). The SHIP group is SHIP CONFIG
   itself: its cheats (INVINCIBLE, REFILL MISSILES, REFILL FUEL, FUEL TO 1/4) then the
   equipment switches (`_is_cheat`); away from a flight SHIP opens the commander's
   equipment directly. The charts (docked and in flight) have no hints either: the
   distance ("3.6 LY", "... TOO FAR", "YOU ARE HERE") and "RANGE 7.0 LY"; while the
   joystick changes tabs the name is "< LAVE >" and the cursor grey, with the cursor
   yellow and the name plain once C hands it over (`Chart.active`).
   Then (Brian picked MISSION in the docked DEBUG and then had no jump): TO MISSION
   SYSTEM also works from the docked Options tab's DEBUG (a TRAVEL group with just it):
   `_mission_move` puts the commander there and `_dock()` docks again, so that stage's
   message plays (`self.game` is dropped first). Not on the title screen's Options.
   Then (Brian): the in-flight menu always has a HYPERSPACE line in a commander's flight
   (replacing build 22's "JUMP: name", shown only with a target in range): "HYPERSPACE:
   DISO" with a target in range starts the countdown; plain "HYPERSPACE" opens the local
   chart to pick one. Hidden during a countdown.
   Then (Brian): each laser has its own beam colour (`cockpit.LASER_COLOURS`: pulse magenta,
   beam blue, military green, mining yellow; enemy beams stay ORANGE), and the ring LEDs
   flash that colour while `Game.beam` is set after each shot (`_leds_flight`, below the
   bomb, ECM and hit flashes, above the launch glow, scooping, sun and safe zone).
   Then (Brian): the energy bomb flashes the LEDs white as intended (it used `_leds`,
   which is red only, so it looked like a hit); enemy missiles are ORANGE like enemy
   lasers (all enemy fire), your missiles `LIGHT_PURPLE` (was cyan), so magenta is only
   the pulse laser.
   The top in-flight menu closes up (13 px lines, no help line) when
   it has more than six lines. Tests: `tests/test_equip_effects.py`.
   **Build 55: publishing prep begins, the game's own ships** (Brian: a full game with
   our own content, our own names, Claude designs the ships). `original_ships.py` (31
   roles: KESTREL in the Cobra Mk III's role, WARDEN police, GNAT, HORNET, STINGER, MULE,
   SKINK, KITE, GRUB, HARRIER, LANCET, BULWARK, BARGE, LEVIATHAN, MANTA, PHANTOM (mission
   1), VORN MOTHERSHIP and DRONE (aliens), SHUTTLE, HAULER, DRUM STATION (low tech, 3:1
   slot) and HALO STATION (high tech: a six-sided ring on three flat spokes round a hub,
   2:1 docking slot in the hub's front), rocks, canister, plate, missile, pod). Sizes near
   the originals' (the game's balance and the bay slots depend on them); stats our own
   (none within 3 values of Elite's, checked against ship_data.py); hit areas capped at
   9800. `ace.py` imports `ship_data` and falls back to `original_ships`
   (`ORIGINAL_SHIPS`, `HAVE_ELITE_SHIPS`); Options (title and docked, not in flight) has
   SHIPS: ELITE / OWN when ship_data.py is there, read from options.json at the next start
   (`_want_own_ships`). The viewer and title screen show the titles. The draw limits went
   from 48 vertices / 24 faces to 96 / 64 (`cockpit._PX`, `_VIS`). On the badge (real
   ctx): Halo 5.8-6.7 ms against Elite's Dodo 3.1-3.9; Drum 2.3-2.7 (Coriolis 2.4-4.8);
   Kestrel 2.6 (Cobra 2.8). The ring's faces point out from each segment's own middle
   (not the ring's radius, which flipped them). Stations still collide as the old ones
   did (by distance from the centre), so you can fly through the Halo's ring unharmed.
   Then (Brian: the Halo didn't hide all its hidden lines; Elite's rule is only right for
   convex shapes): a blueprint may have convex parts (entry[6], `Blueprint.parts`:
   vertices, edges and when it hides), drawn back to front by mean depth (`_PZ`); a part
   nearer than the centre blacks out its outline first (`_fill_hull(ctx, indices)`), the
   hub always, the ring's six pieces only side-on (|nose . view| < 0.5), the spokes
   never: each fill costs about 2 ms on the badge. Halo now 9-10 ms averaged over all
   angles (Elite's Dodo 3-6), about 8.7 face on, as you fly in to dock.
   Then (Brian: the slot looked wrong close up): Elite's slots are long up the station
   (along its roof), so lined up for docking (roof across the screen, docking A's rule
   and the docking computer's roll) they lie level, as the tunnels draw them; ours were
   long across it and stood upright. Both now stand like Elite's (Halo 34 x 68, Drum
   24 x 72); the test checks against ship_data.py when it is there.
   Then (Brian: the drum's back showed when docking): the hidden-line test is now made
   from a vertex on each face (`Blueprint.face_vert`, view-space positions in
   `cockpit._VX`, `_VY`, `_PZ`), not from the ship's centre as Elite's was; the centre
   test called a big ship's near-edge-on sides visible close up, drawing the back rim.
   Exact for convex shapes at any distance; also fixes Elite's Coriolis; no measurable
   cost on the badge.
   Tests: `tests/test_original_ships.py`; `test_app.py` runs a copy without ship_data.py.
   Next in publishing prep: our own galaxy, goods and equipment (56), our own words and
   mission texts (57), then the README, DEBUG off, level names and the app store (58).
   **Build 56: the game's own galaxy, market and equipment** (`original_data.py`,
   `content.py`). Seeds 0x7CBF 0x1FAB 0xE606 and our own 31 letter pairs (no TH, which
   made "THTHKAVE"; PA, not PE, which made "PEE..."), picked for readable names and
   checked for rude words in all eight galaxies; start at Daenor (128,141), a
   Confederacy, rich agricultural, tech 6, 12 systems within 7 LY. Goods keep each slot's
   job (0-7 in canisters, 3/6/10 illegal, 12 mining, 13-15 kg/g, 16 alien): GRAIN,
   FABRICS, ISOTOPES, CONTRABAND, SPIRITS, LUXURIES, STIMS, ELECTRONICS, MACHINERY,
   ALLOYS, WEAPONS, SILKS, ORE, GOLD, PLATINUM, GEMS, ALIEN RELICS; our own numbers, the
   same shape of economy (compared price and stock for every economy). Equipment: the
   same 14 in order, our own prices; GALACTIC HYPERDRIVE. Mission places: shipyard Tuelve
   and last seen Rotuvaga (galaxy 1), the Phantom at Elnada (galaxy 2, 13 jumps from
   where a galactic jump arrives), briefing Argatu and base Vedao (galaxy 3, 61 LY and
   13 jumps apart, like Ceerdi and Birera). Options' SHIPS became DATA: ELITE / OWN,
   saved as "own". Without our own text tables (build 57) the missions don't start and
   System data has no sentence in OWN. On the badge: content.py and its imports 2.6 s
   over the REPL. Brian's usual badge had SHIPS: OWN set, so it is now in our galaxy.
   Tests: `test_app.py` starts a commander in a copy without ship_data.py.
   Then (Brian): the Options line is DATA: ELITE / OWN, and each data set has its own
   commander: `commander.json` for our own data (what an app store player has),
   `commander_elite.json` for Elite's (`ace.SAVE_PATH`, `DATA_TAG`); a save records
   "data" and `commander.load(path, data)` won't load one from the other set (older saves
   without it load anywhere). Brian's usual badge: his Elite commander (380 kills, both
   missions done) was moved from commander.json to commander_elite.json (backup on the Pi
   in ~/Code/ace_commander_save_backups/).
   **Build 57: the game's own words** (`original_data.py`). System data sentences from
   our own grammar (`DESCRIBE`: `<word>` choices, %N name, %I adjective, %R made-up name;
   `describe._Grammar`, a 16-bit xorshift seeded from the system's s1 and s2, "a" made
   "an" before a vowel); every system in all eight galaxies has one that fits the page,
   over 240 different per galaxy. The agreed mission texts (`MISSION_TEXTS` by
   missions.py's numbers, [NAME] and [TRAIL] filled in by `describe.mission_pages`;
   `TRAIL` by galaxy: Rotuvaga in the first, "jumped to this galaxy" in the second).
   Trail clues (`SPECIAL`: galaxy, system, always, words; read by
   `missions.special_sentence` and `describe.special`): Tuelve, Rotuvaga, Kalimii in
   galaxy 1; Linaqu, Gaorsaka, Pamivaes, Soilliro, Reorrove, Litudade, Tudekai, Elnada
   along the route in galaxy 2; three always-on sentences. `_mission_news` runs with
   MISSION_TEXTS as well as Elite's DESC_TOKENS. With DATA: OWN the whole game now runs
   without Elite's files. Tests: `tests/test_original_data.py` plays both missions in a
   copy of the app without ship_data.py and game_data.py. Not yet on the badge (Brian
   asked to be asked first).
   **Build 58: release prep** (Brian: MIT licence; ask before publishing). `LICENSE`
   (MIT, "Corteil", with a note that it doesn't cover the Elite-derived files);
   `tildagon.toml` and `metadata.json` with license, url and a new description (134 of
   the store's 140 characters), version 58. The badge's app store (firmware
   `app_store.py`) downloads the GitHub release tarball, unpacks all of it in memory and
   installs it as `/apps/<owner>_<repo>` (Corteil_ace_commander): `.gitattributes` marks
   tests, tools, CLAUDE.md, DESIGN.md, deploy.bat and the git files export-ignore (the
   folders and `folder/**`: `check-attr` doesn't apply `folder/` to the files in it),
   so the tarball is 111 KB / 410 KB unpacked (231 / 809 before). Publishing (per the
   docs): the repo topic `tildagon-app` and a release; listed within about 15 minutes at
   apps.badge.emfcamp.org; errors at apps.badge.emfcamp.org/errors/. Not done yet: ask
   Brian first. `DEBUG_MENU = None`: shown only if `debug.txt` is in the app's folder
   (always on a PC), so store installs have no cheats (git-ignored). README rewritten for
   players. Level names EASY / NORMAL / HARD kept (no longer placeholders). Tests:
   `tests/test_install.py` builds the release's file list (git ls-files less
   export-ignore), installs it as Corteil_ace_commander and starts it through app.py.
   Then (Brian): the DEBUG menu stays in the release as an Easter egg. Dock at systems
   whose names start with the letters of `EGG_WORD` ("DRAKE", a male duck: no name in our
   galaxy starts with C or U, so DUCKS can't be spelled) in order, in the first galaxy;
   one docking elsewhere between letters is forgiven (`EGG_STOPS`, to refuel: no route has
   every step within one 7 LY tank), two start again (`AceCommander._egg`, progress
   `egg` / `egg_miss` in options.json). Then "QUACK!" (a `Briefing` with its own
   `pages`) and `DEBUG_MENU` is on for good ("debug": true in options.json, read by
   `_debug_wanted`). A route from the start: Daenor, (a stop such as Idei), Reares,
   Arorzu, Kasaxipa, Elkasoso. Not in the README on purpose.
   Then (Brian): lasers hit with Elite's power (`game.LASERS`: pulse 15, beam 15, military
   23, mining 50; were 12 / 12 / 18 / 15); the beam and military lasers are continuous
   (`CONTINUOUS`: the beam drawn and the LEDs lit while fire is held, a hit every 0.09 s,
   until overheated); the level scales every ship's energy (`LEVELS`' fourth value,
   `energy_k`: EASY 0.75, NORMAL 1, HARD 1.25, applied once as a ship joins `objs`,
   `Obj.max_energy` / `leveled`; the Thargon launch and flee thresholds use max_energy).
   At NORMAL the hits to kill match Elite's (a Gnat 5 pulse / 4 military / 2 mining hits,
   the Phantom 44 military).
   Brian chose to keep mission 2's Vorn as the original: no ambush on arrival, only the
   in-flight encounter ticks (PLANS_THARGOID) while carrying the plans. Not on the badge
   yet (he said no for now).
   Then (Brian: mission 2 good; the jump effect should flash the LEDs white where its
   particles leave the screen): `ace._jump_flashes` lights the ring LED nearest where
   each hyperspace streak (`cockpit._STREAKS`, while `Game.warp`) or, with the jump drive
   on, each stardust speck crosses the screen's edge (`EDGE_IN` to `EDGE_OUT` px from the
   middle), white, fading at `JUMP_FADE`; per-LED writes (`_leds_each`), below the bomb,
   ECM, hit and laser flashes; hyperspace flashes are blue-white (`HYPER_RGB`, Brian: more
   blue), the jump drive's white (`DUST_RGB`). Tried and reverted (Brian: it lost its flashing on
   the badge): flashing LOADING by the clock; redraws only come between imports, so in
   step with the clock they kept seeing the same phase. Then (Brian: no flashing at
   all) LOADING is steady. `_led_at` maps a screen direction to LED 1-12 with
   `LED_ANGLE1` (LED 1's angle, anticlockwise from 3 o'clock) and `LED_CLOCKWISE`: the
   firmware doesn't say where the LEDs are. Checked on the badge (LEDs 1, 2, 3 lit red,
   green, blue; Brian saw them at 0:10, 2:00 and 2:50 on a clock face): clockwise, and a
   30-degree fit puts LED 1 at 20 degrees past 12, so LED_ANGLE1 = 70; each reading is
   within 15 degrees (half a step) of the fit. The spacing may be uneven (pairs).
   **Build 59: released** (2026-11-15, Brian: "release it"). Version 59 merged to main
   (PR #20); release v59 from main (github.com/Corteil/ace_commander/releases/tag/v59);
   repo topic `tildagon-app` added. GitHub's v59 tarball checked: 112 KB, only the 25 app
   files (export-ignore works on GitHub too). All 18 test files pass on a clean clone of
   main. The store lists it within about 15 minutes at apps.badge.emfcamp.org; problems
   at apps.badge.emfcamp.org/errors/. A new version: bump `version` in tildagon.toml
   and metadata.json, merge to main, make a release.
   **Build 72** (2026-11-17, Brian): SPEED TEST kept but moved off the title screen to
   DEBUG > DISPLAY (title Options or docked Options, with DEBUG on); F from the test goes
   back to that page. Combat practice has its own page before the flight: LEVEL (saved as
   options.json "practice_level", default NORMAL) and HARDCORE (the shared setting). The
   practice flight uses that level's `game.LEVELS` row; a part-way practice fight is
   restarted if HARDCORE changed (before, it kept the old rules). Practice has no ECM, so
   Hardcore there means armed and locked missiles.
   **Build 73** (2026-11-17, Brian): practice's HARDCORE is independent of the commander's
   (`p_hardcore`, options.json "practice_hardcore"; Settings in a practice flight changes
   practice's), and the practice ship has an ECM (`g.ecm` set on a fresh practice flight:
   it fires by itself, or on its key in Hardcore). The commander's LEVEL is still only
   chosen at NEW COMMANDER or by DEBUG > COMMANDER > LEVEL (asked Brian whether Options
   should have it).
   **Build 74** (2026-11-17, Brian: "hardcore and level can only be selected when new
   commander is created. only debug can override this"): the NEW COMMANDER page has LEVEL
   and HARDCORE lines (shared `_draw_rows` with the practice page; up / down picks, left /
   right changes). `Commander.hardcore` is saved with the commander; HARDCORE left the
   Options page, docked Options tab and in-flight Settings. DEBUG > COMMANDER > HARDCORE
   toggles it (off flight: written to the save; in flight: this flight's rules and
   docking style at once, and the save). Old saves take options.json's old HARDCORE once.
   **Build 75** (2026-11-17, Brian): the title Options page hints moved down (y 82 / 96) so
   they clear a sixth line (LEDS shows on the badge, not in PC renders).
   **v0.2.0: released** (2026-11-17, Brian: "release it as a version, v0.2.0"): builds 60-75
   (Hardcore Mode, keyboard keys, four views, unpaused screens, practice and new-commander
   pages). Version string "0.2.0" in tildagon.toml and metadata.json. The firmware store
   compares versions as text lists (app_store.py compare_version), so badges with "59" are
   not offered it as an update (Brian chose 0.2.0 anyway; they must reinstall).
   **Build 76** (2026-11-18, Brian: "the effects are wrong on the side views when jumping,
   also check hyper space effect"): the jump drive's stardust streaks trail the way the
   dust came in each view (`cockpit._streak_tail`: front out at you, rear away into the
   middle, left/right across the screen), and the white LED flashes use `view_dust()`.
   Out of hyperspace or into witchspace the view goes to the front (`Game._hyper`), as
   Elite's TT110 / MJP call LOOK1 with X = 0. `tests/render.py` shoots the rear, left and
   right jump views. Docking computer: not missing, only sold from tech level 9 (Lave is 5;
   Leesti and Zaonce sell it), as the original's EQSHP; left as it is.
   **Build 77** (2026-11-18, Brian): C on the docked Inventory sells the whole hold at this
   station's prices (`Docked.sell_all`, green "SOLD: +x Cr"). Tabs: the Repair Shop after
   Equip ship; Options is no longer a tab but Status's sub-screen, opened with C (A already
   launches), F back to Status; Status shows "A: LAUNCH" and "C: options". = still opens
   Options. Elite opens Status (f8) on docking (BAY), as we do. Tests launch with A now.
   Only the current firmware matters (Brian: both badges, 2024 and 2026, run it); an
   older-firmware tweak for A on Status was taken out again.
   **Older-firmware fallback removed** (2026-11-18, Brian: "remove the old fallback"):
   `ace.py` imports `JOYSTICK_BUTTON_TYPES` and `FRONTBOARD_BUTTON_TYPES` directly; the
   `new = FB is not None` checks, the d-pad flight branch (tilt default, up/down speed,
   left missile) and the `joystick=False` test stub are gone.
   **Build 78** (2026-11-18, Brian: "next up is to be able to fly/buy other ships, plus a
   hangar"; "weapons range should be the same as elite"; "add select ship to debug").
   Ranges as Elite: your lasers hit anything in your sights in the bubble (HITCH has no
   distance check; `LASER_RANGE` = `DESPAWN`); enemy lasers only within `ENEMY_REACH` 8192
   on each of x, y, z (TA3: no high byte of x / y / z reaching 32), also ship against
   trader; enemy missiles at any distance; missile lock never had a range.
   Ship types (`ships.py`, rules only): `TYPES` gives price, hold, laser mounts (1 front,
   2 front+rear, 4 all), pylons, shipyard tech level and stolen-only (Viper: police;
   Constrictor: navy). From the blueprint against the Cobra in the same data: top speed
   (speed), toughness (energy: damage divided by it) and turning (energy as mass, square
   root, 0.6-1.4); standard weapons from laser power (2 pulse, 3-5 beam, 6+ military) and
   missiles. The Cobra flies exactly as before. Large cargo bay: hold + 3/4 (Cobra 20 to
   35). `Commander.ship`, `.stolen`, `.hangar` (save version 5; entries checked by
   `_hangar_entry`; hold and missiles clamped to the ship's own). `Game.set_ship(name,
   pylons)`: `max_speed`, `turn_k`, `tough`, `max_missiles` replace PLAYER_MAX / PITCH_RATE /
   ROLL_RATE / MAX_MISSILES in flight (the HUD speed bar is against `max_speed`). Equip
   ship: missiles up to the pylons ("NO PYLONS"), lasers only on mounted views ("NO LEFT
   MOUNT"; D cycles only those). Practice always flies a Cobra. DEBUG > SHIP CONFIG > SHIP:
   the next type, cheapest first (equipment cut to fit, saved). Brian's rules for the rest
   (build 79): Shipyard tab by tech level and government (pirate worlds sell stolen ships,
   buying one makes you an offender), each ship keeps its own equipment, a new one comes
   with its standard weapons, trade-in counts the equipment; the hangar goes with you,
   but in Hardcore a ship stays at the station where you left it. Tests: `tests/test_ships.py`.
   **Build 79** (2026-11-18): the SHIPYARD and HANGAR tabs, after the Repair Shop
   (`Docked(..., bps=ace._bp)`). Shipyard: `ships.for_sale` (up to 6 legal types by tech
   level, chosen per system; anarchy / feudal add 1-2 stolen of any type at 65%), one ship
   at a time turning, speed / hold / mounts / pylons, price and trade-in value; C buys
   (your ship packed into the hangar; at this station in Hardcore), D trades in (value =
   60% of price, half if stolen, plus half the equipment's cost; cargo that doesn't fit is
   sold here). A new ship: standard weapons (`ships.new_ship`), cargo moved as it fits
   (`ships.move_cargo`), the rest stays in the old ship. Stolen: legal |= 32 (offender).
   Hangar: the flown ship first ("flying"), then the kept ones ("here", or in Hardcore
   the system they are kept at); C flies one (the old one goes in, cargo moves across), D
   sells one with its cargo. Messages clear when the pick moves. The starting Cobra
   trades in for ~24,000 Cr, so a new commander can downgrade to a Worm and pocket
   ~21,000 Cr: left as is (Brian, 2026-11-18: "downgrading is a bad buy").
   Tests: `tests/test_shipyard.py`.
   Badge fix: MicroPython's `random` has no `Random` class, so `ships.for_sale` uses its
   own seeded generator (`ships._Rnd`). Found by a smoke test over the REPL after the PC
   tests passed; Shipyard buy / Hangar fly / sell then ran on the badge.
   **Build 80** (2026-11-18, Brian: "the ship yard should host the repairshop as a sub
   screen. and the keyboard short cut take to the ship yard instead of the repairshop, the
   hanger should have the current selected ship as 3d model with it fitout listed"). The
   Repair Shop is no longer a tab: the Shipyard's first page is your own ship (turning in
   its paint, its stats and trade-in value) and C there opens the Repair Shop over the
   Shipyard (`Docked.in_repair`, `name()` "REPAIR SHOP"); F goes back to the Shipyard
   (`Docked.back()`), < > leave it. The ships for sale are pages 2 on (`ysel - 1` in
   `yard`). `-` opens the Shipyard. DEBUG REPAIR SHOP off: no "C: repair shop"
   (`Docked.repair`). The Hangar shows one ship at a time, as the Shipyard does: its model
   in its own paint, "flying" / "here, worth x Cr" / "kept at x", and its fit-out
   (`_fitout`: lasers by view F/B/L/R, missiles / pylons, hold and tonnes used, the other
   equipment on one or two lines). Not a sub-screen: it fits on the tab.
   **Build 81** (2026-11-18, Brian: "the stats of each ship should be shown in the
   shipyard as a sub screen"; and not "YOUR ..."). The Shipyard's first page names your
   ship plainly (Brian chose name only); its hint is "C: repair shop   D: stats". On a
   ship for sale C opens SHIP STATS (`Docked.in_stats`, `open_stats`) and buying happens
   there: C buys, D trades in (Brian chose the two-press way), then back on the Shipyard's
   first page with the new ship; F goes back to the same page. Stats: price and trade-in,
   top speed, turning and shields as % of the Cobra (its shown name), hold with and
   without the bay, laser mounts, pylons, standard fit, and "from tech n" / "stolen only".
   Also build 81 (Brian: "if the cargo over spills, credit its value to the player's
   balance, also remove the repairshop flag"): whenever you change ship (buy, trade in,
   or fly a kept one) the cargo moves across and what doesn't fit is sold at this
   station's prices (`Docked._sell_off`, kept if there is no market), with "CARGO OVER: +x
   Cr" instead of the ship's name; a ship left in the hangar keeps no cargo. The DEBUG
   REPAIR SHOP switch and `AceCommander.repair_shop` are gone; `Docked(..., repair)` too.
   **Build 82** (2026-11-18, Brian: "the HUD should reflect the number of missile slots,
   swap C and D on the shipyard"; "the buttons should be the same across those screens").
   The HUD draws one missile slot per pylon (`Game.max_missiles`: none on the Worm,
   Shuttle and Transporter, five on the Boa and Constrictor). In the Shipyard C is a
   ship's stats on every page, your own included; D on your own ship's page is the Repair
   Shop. In the stats, C buys and D trades in, as before.
   **Build 83** (2026-11-18, Brian: "would some ships not be able to jump to hyperspace,
   like the shuttle, and would different ships have different jump ranges"; then "build
   the jump ranges as suggested"). Each ship has its own fuel tank (`ships.TANKS`, tenths
   of a LY; `Commander.max_fuel()`), which is its jump range: none for the Shuttle,
   Transporter and Worm (in-system craft); 5.0 LY Sidewinder, Gecko, Viper; 6.0 Adder,
   Cobra Mk I, Krait, Mamba, Moray; 7.0 Cobra Mk III (Elite's) and Fer-de-Lance; 8.0 Asp
   Mk II, Python, Boa; 10.0 Constrictor. Fuel is kept per ship (in `pack` / `unpack`; a
   new ship comes full; old entries without it are full). Fuel price, refuelling, sun
   skimming, the pod's refill, DEBUG REFILL / FUEL TO 1/4 and the sun gauge's FU bar
   (`Game.fuel_max`) use the ship's tank. No hyperdrive: no HYPERSPACE or GALACTIC JUMP
   line in flight, H says "NO HYPERDRIVE", Equip ship won't sell fuel or the galactic
   hyperdrive ("NO HYPERDRIVE"). Never stranded: the Shipyard won't sell (or trade you
   into) an in-system ship, and the Hangar won't sell a ship, if that leaves you no ship
   that jumps here (`ships.stranded`; in Hardcore it must be kept at this station):
   "NEED A SHIP THAT JUMPS". Shown: "jump range" on SHIP STATS, the range or "no jumps"
   on the Shipyard page, "fuel x of y LY" / "no hyperdrive" in the Hangar's fit-out.
   **Build 84** (2026-11-18, Brian: "the viper and the constrictor should be available to
   buy at high tech worlds legally"; for a hot ship "1, 2 and 4"; "add stolen status to the
   debug menu"; "it should be new transponder"). The Viper is sold legally from tech 12,
   the Constrictor only at tech 15 (no type is stolen-only now; pirate worlds can still
   sell any type stolen). A stolen ship (`Commander.stolen`): (1) keeps you an offender
   while you fly it: jumps, the galactic hyperdrive and the pod clear the legal status no
   further than `ships.STOLEN_LEGAL` (`ace._hot`); (2) in a law-abiding system
   (`game.LAWFUL_GOV` 5 and up) each police Viper that comes within `SPOT_DIST` 6000 looks
   once (`Obj.checked`) and with `SPOT_CHANCE` 0.5 knows it and attacks, "STOLEN SHIP
   SPOTTED" (`Game.stolen`); (4) the Repair Shop on pirate worlds (anarchy, feudal) sells a
   new transponder on D for a quarter of the ship's price (`Docked.transponder_price` /
   `buy_transponder`), "NEW TRANSPONDER FITTED": the ship is clean. DEBUG > SHIP CONFIG
   > STOLEN switches it, in flight or docked, saved. Not done: the long system names clip
   the docked tabs' titles at the top (e.g. "REPAIR SHOP  CEBETELA").
   **Build 85** (2026-11-18, Brian: "tilt should be able to be flipped in settings/options
   and saved, galactic jump clears a hot ship"; "the name does not need to be
   displayed"). A TILT line under STEER on Options, the docked Options and the in-flight
   Settings (when there is a tilt sensor): NORMAL, UP/DOWN FLIPPED, L/R FLIPPED, BOTH FLIPPED (build 87: "should say flipped")
   (`TILT_FLIPS`, `AceCommander.tilt_flip`, options.json "tilt_flip"); C or right goes on,
   left back. The galactic hyperdrive clears a stolen ship as well as the record. The
   docked tabs' titles no longer carry the system's name (it clipped on long names;
   Status shows where you are). Options pages: lines 17 px apart so seven fit.
   **Build 86** (2026-11-18, Brian: "is it possible to catch an escape pod?"; "add the
   escape pods, and add in the debug menu"). As the original's TACTICS part 4: a ship
   that carries a pod (`POD_SHIPS`, from bit 7 of the NEWB flags in each ship file's E%:
   Adder, Anaconda, Asp Mk II, Boa, Cobra Mk I, Cobra Mk III and its pirate, Fer-de-Lance,
   Krait, Mamba, Python and its pirate, Viper), below an eighth of its energy, bails out
   with `POD_CHANCE` 0.1 each time it thinks (`Game._bail`): the pod (an Obj of kind
   "can", the ESCAPE POD model, `good` = `SLAVES` 3) flies off at its own speed and the
   ship is left adrift ("drift": no shots, no turning). Scooped like a canister (fuel
   scoops, from below): a tonne of slaves, which are illegal cargo as usual. DEBUG >
   SPAWN: RELEASE ESCAPE POD (just ahead, as RELEASE CANISTER) and BAIL OUT (the
   nearest ship with a pod; "NO SHIP WITH A POD" if none).
   **Build 87** (2026-11-18, Brian: "the tilt menu should say flipped when flipped", "the
   flipped option does not seem to be working" (he steers with the joystick), "should
   only affect flight controls"). The setting is now CONTROLS: NORMAL / UP/DOWN FLIPPED /
   L/R FLIPPED / BOTH FLIPPED, always shown, and flips the flight steering after it is read
   (tilt, joystick, cursor keys, W A S D: `_update_flight`, after `_steer`), not inside
   `_steer`, so the charts' cursor, the ship viewer and the menus are untouched. Same
   options.json key ("tilt_flip").
   **Build 88** (2026-11-18, Brian: "a search function on the galactic viewer"; "keyboard
   entry for search with suggestion for auto complete and the badge's own text entry
   system when there is no keyboard attached"; "if the keyboard is fitted don't show the
   badge entry method"). B on the Galactic chart (in flight; docked once C has given the
   joystick to the cursor) finds a system by name, as Elite's "Planet Name?". Keyboard
   fitted (`AceCommander._keyboard`: the firmware's hexpansion manager runs a
   `KeyboardApp` or a header names a keyboard; else a keyboard key has been pressed,
   `Pad.keyboard`): the game's own page (`find.py`): typed letters (`Pad.typed`), the best
   match's rest shown dimmer to complete it, four matches listed (from the start
   alphabetically, then holding it anywhere), up / down picks, Backspace, Enter goes
   there, Esc back. No keyboard: the firmware's `app_components.dialog.TextDialog` (the
   six-button letter picker), drawn over the chart, its message set to the best match
   as you type; Done goes to it, Cancel back. Either way the chart's cursor lands on the
   system (`Chart.goto`, exact even where dots overlap); C then targets it as usual.
   Tests: `tests/test_find.py` (with a stand-in TextDialog). Next asked for: a custom
   commander name.
   **Build 89** (2026-11-18, Brian: a custom commander name, "fill out the badge name
   grayed out as an option, press tab to fill it, if no name, same name as elite").
   `Commander.name` (saved; "" in old saves: the badge's name). The NEW COMMANDER page has
   a NAME line above LEVEL (it opens on LEVEL, so C still starts at once); C or right on
   NAME enters it. Off flight, Options (and the docked Options) have "NAME: x" too. With a
   keyboard: `find.NameEntry`, the suggestion (the badge's name from settings, else
   Elite's JAMESON: `badge_name`) greyed after what is typed, Tab fills it, Backspace,
   Enter takes it (empty: the suggestion), Esc back; up to 12 letters, upper case. With
   no keyboard: the firmware's TextDialog, its message "NAME? (none: X)", Done on nothing
   takes the suggestion. The name is in the mission briefings (`cmdr_name(c)`) and the
   in-flight Status title, "COMMANDER X", as Elite.
   Build 89 fix (Brian: "the search function crashed when using the badge keyboard,
   keebd was ok"; badge log 2026-11-18 23:02: the dialog registered and drew, then
   nothing). The firmware's eventbus gives ButtonDownEvent (requires_focus) only to
   handlers whose app is `_focused`, and the focused app is the loader (`app.py`), not
   the game inside it; the TextDialog was registered to the game, so no button reached
   it, while the game passed all input to it: the badge froze. Both dialogs (find, name)
   are now registered to `self.host`. Checked with the firmware's real dialog.py on the
   PC (stand-ins for display and tokens only); `tests/test_loader.py` asserts the host.
   **Build 90** (2026-11-18, Brian: "the text size is too big in the text selector").
   Badge log of his test after the build 89 fix: search (v -> VEALE, Done put the cursor
   there) and the name ("AA") both worked; the only tracebacks were the keyboard driver's
   (ENODEV) as the hexpansion was pulled. The badge's text entry is now
   `find.small_dialog(TextDialog)`: the firmware's TextDialog working as before, drawn
   with the game's text (message 14 px green, typed text 18 px, the six button labels
   14 px where the firmware puts them) on solid black instead of its 80% hexagon.
   **v0.3.0: released** (2026-11-18, Brian: "all good, push, merge and release; update
   docs first"): builds 76-90. Version "0.3.0" in tildagon.toml and metadata.json (the
   store's text compare puts it after "0.2.0", so 0.2.0 badges are offered the update).
   README (ships, Shipyard, Hangar, jump ranges, stolen ships, escape pods, weapon ranges,
   CONTROLS, the name, search; the install list with ships.py and find.py), CLAUDE.md,
   DESIGN.md and the key guide (B: find on the Galactic chart row; still one page) updated.
   **Hosts, and the Raspberry Pi P0** (2026-11-19, Brian: "yes, start step 1 and the Pi P0",
   choosing one repo for the badge, the Pi and later the Tufty). Branch `pi-host` from main.
   `hosts/` holds other devices' runners, export-ignored so the app store tarball is unchanged
   (checked with git archive: 29 files, none from hosts/). `hosts/pi/`: the real ace.py on
   stand-ins for the firmware modules (`pi_firmware.py`: Button with the firmware's parent
   matching, the 2026 board's composite buttons, KEYBOARD_BUTTONS, a bus, the LED ring, App
   whose minimise ends the program), `ctx_pygame.py` (the ctx calls drawn at scale onto a
   pygame Surface, DejaVu Sans, text cached), `keys_pi.py`, `run.py` (`Host`: 480 x 480
   round screen in the case colour, the 12 LEDs round it where the game's LED_ANGLE1 puts
   them, 60 fps, saves under ~/.local/share/ace_commander). Played headless by the test:
   title, NEW COMMANDER with the keyboard name page, docked, launch, flight, menu, quit.
   **Build 91** (2026-11-19, Brian, seen on the Pi host: "the first line in Options clips
   the edge of the display"). With CONTROLS and NAME the Options pages have eight lines: the
   docked Options now start at y -62 (was -70), 15 px apart, size 13, the highlight 192 wide
   (it ran past the round edge); the title Options start at -50, 16 px apart, size 13, so
   DEBUG clears the hint lines on both.
   **Build 92** (2026-11-19, Brian: "if a ship is low risk the target box should be
   white"). The missile sights' diamond is red only for a dangerous ship, white for a
   low-risk one, and green once locked, as before. `cockpit.hostile(o)` is the one rule for
   the sights and the radar: a pirate, or anything attacking (attack / break); a hull left
   adrift after its crew bailed out (state "drift") is low risk on both now. Test in
   `tests/test_traffic.py`.
   **v0.3.1: released** (2026-11-19, Brian: "it's only a small version bump, but go ahead
   and release it"): builds 91-92 (Options fit eight lines; missile sights white for
   low-risk ships, one hostile rule with the radar). Version "0.3.1".
   **Build 93** (2026-11-19, Brian, on the Pi host: "use B to buy and S to sell"). On a
   keyboard (the Pi's, or the Keyboard Hexpansion on the badge) B buys and S sells, docked:
   the market (both repeat when held, as C / D), Equip ship (B), a ship's stats in the
   Shipyard (B buys, S trades yours in), the Hangar (S sells the picked ship) and Inventory
   (S sells the hold). The badge buttons are unchanged (C buys, D sells). `Pad` now listens
   for the B key (it had a fixed list of letters). Tests in `tests/test_keys.py`; the Pi trip
   test buys and sells with B and S. Key guide: Market C/B buys, D/S sells; Equip ship C/B;
   Inventory C/S. Not yet on the badge.
   Then (same day, Brian: "s not required for selling"): S no longer sells, trades in or
   sells the hold; B still buys on the badge's keyboard. On the Pi host keyboard B is the
   badge's B when docked ("badges b everywhere"), so there C buys and D sells. Key guide:
   Market C/B buys, D sells.
   Then (same day, Brian: "when docked the letter keys on the keyboard act the same as
   the badge keys, apart when entering text", "badges b everywhere", "should be the same
   everywhere"): build 93's B buys is dropped too. Instead the game's `Pad` makes the
   keyboard's A-F the badge's buttons A-F (each the lettered button and its direction: A
   up, B right, C confirm, D down, E left, F cancel) off the flight (docked, the title and
   its pages), not while typing a name or a search (`as_buttons`, set at the end of each
   update; a key goes up as the names it went down as). In flight, pause menu included,
   they stay Elite's keys. Same on the badge's Keyboard Hexpansion and the Pi (its own
   mapping removed). Tests in `tests/test_keys.py`; key guide footer line.
   **Build 94** (2026-11-19, Brian, for the Pi's game pad: "analog controls", left stick
   left / right "pan"). `AceCommander.analog`: a host's analogue controls (roll, pitch, yaw
   -1..1, speed 0..1 where the power stick sits, or None), added to the steering in
   `_update_flight`; speed steers the throttle to that fraction of `max_speed` (at the top
   it holds speed up, so it is the jump drive); CONTROLS' left / right flip turns yaw too; a
   stick pushed past half takes over from the docking computer. Yaw is new (Elite has none):
   `Game.step(..., yaw=0.0)` and `Game._yaw` turn everything about the up axis in floats,
   only when yaw is not 0, so the badge (which never sets analog) pays only an `if`.
   `YAW_RATE` 0.6 rad/s. Tests: `tests/test_analog.py`. The Pi's pad map is in
   `hosts/pi/PLAN.md` (P2).
   **Build 95** (2026-11-19, Brian, playing on the Pi with his Boa: "selected ship is not
   displayed ... when leaving or entering the scene", "when docking the station should be
   bigger before the tunnel scene"; chose "fly on into the slot"). (1) The ship you fly
   always shows in the launch and docking tunnels: one too big for the slot level (Boa,
   Python, Anaconda in a Coriolis, whose slot is 3:1) is drawn shrunk to just fit
   (`Tunnel.fly`, `_MeInTunnel(bp, k)`: the scale in its matrix); it used to be left out.
   (2) The docking computer flies on into the slot: docked at `game.AUTO_IN` (40) inside the
   face (was `front + PLAYER_R + 60` outside), and the chase camera closes in on the final
   run (`cockpit.chase_back`: from `CHASE_BACK` 760 to `CHASE_DOCK` 220 outside the face,
   half a unit per unit, height in proportion), so the station fills the screen before the
   tunnel; once your ship's nose is in the slot it is drawn before the station, which hides
   it. Tests in `tests/test_equip_effects.py`. Docking by hand is unchanged.
   Then (same day, Brian: "did not line up to the face correctly"): measured, the run in
   came at ~3 degrees to the axis (it aimed at the station's middle) and ~3 degrees off the
   slot's roll (lagging the spin), and the camera looked down from above. Now on the run in
   it aims at a point on the axis halfway from the middle out to you (`AUTO_LEAD`); once
   rolled to the slot it pitches and yaws onto it (`auto_yaw`: the new yaw, so sideways
   error can be put right without rolling); the roll matching follows the station's spin
   (`AUTO_SPIN`, feed-forward `STATION_SPIN / (ROLL_RATE * turn_k)`); the chase camera
   drops onto your ship's axis as it closes in. At the face: 0 off the axis, 0 degrees off
   the roll, the face square on. Test in `tests/test_equip_effects.py`.
   **v0.3.2: released** (2026-11-19, Brian: "badge is ok, release should be 0.3.2"): builds
   93-95 (keyboard A-F as the badge's buttons off the flight; analogue controls and yaw for
   a host's pad; your ship always in the tunnels; the docking computer flies into the slot,
   lined up with it, the station filling the screen). Version "0.3.2".
   **Build 96** (2026-11-19, for the Pi's Elite layout, Brian: "start P3 full screen, HUD
   should match the Tufty"). The Tufty port's view-size patches put into the game:
   `cockpit.VIEW_HW` / `VIEW_HH` (half the 3D view's width and height, 120 / 120 on the
   badge) in place of the hard-coded 120s (ship and sphere culling, the enemy beam, the
   whole-view fills), and `game.DUST_X` (stardust's sideways spread, 500). At the defaults
   nothing changes: all 59 `tests/render.py` frames are pixel-identical before and after.
   **Build 97** (2026-11-19, Brian on the Pi: "there should also be a quit option on the
   title page"). `ace.TITLE_QUIT` (False on the badge, where F leaves): a host sets it for a
   QUIT line at the end of the title menu, which leaves as F does. The Pi sets it. Also on
   the Pi only: no mouse pointer over the game, and no frame time counter in full screen.
   **Build 98** (2026-11-20, Brian on the badge: after buying a new ship the docking
   computer's view from behind still showed the old ship). `cockpit._my_ship` cached your
   ship's blueprint per `Game`, and the same `Game` is kept between flights (`_fit` only
   calls `set_ship`); it now also checks `g.ship_name`. Test in `tests/test_shipyard.py`.
   **Build 99** (2026-11-20, Brian: "make it the same as Elite"). The sun's heat as in the
   disc source (main flight loop part 15): the sun has no surface to hit; the heat kills you
   once the cabin temperature would pass 255 (`game.FATAL_CABIN`), about 0.91 sun radii from
   its centre (285 - 36 x (d / r)^2, the same formula and numbers as Elite's). Heat never
   drained energy in the original, so it doesn't here. The planet is still deadly at its
   surface. Elite checks the heat on one frame in 32; this checks every frame.
   Then (Brian: "would not the edge of the sun be on the horizon if collecting fuel?"): the
   sun vanished two seconds into the scooping band, because `_sphere` drops a sphere whose
   centre is under half a radius ahead and circles over `MAX_ARC` are skipped. Within
   `SUN_BANDS_K` (3) sun radii it is now drawn as bands of `SUN_BAND` (4) rows
   (`cockpit._sun_bands`, as Elite draws its sun in lines), each filled where a ray through
   the band's middle row meets the sphere: its true edge, a horizon across the view that
   slides off the side as you pass; inside the edge, all sun. Within 0.5% of the pixels of a
   per-pixel ray test. Not measured on the badge: up to 60 rectangles (about 2 ms) and
   roughly 30 float results a band, so watch the frame time and collections near the sun;
   a bigger `SUN_BAND` costs less. Tests in `tests/test_game.py`.
   **Build 100** (2026-11-20, the platform layer's step 1, `hosts/NEXT_SESSION.md` B1:
   settings and storage). New `config.py` (imports nothing): `data_dir` (the save,
   options.json and debug.txt; None = the app's folder, as on the badge) with `data(name)`,
   and a host's switches `debug_menu`, `perf_log`, `log_keys`, `title_quit`, `wire_min`.
   `content.py`, `ace.py` and `cockpit.py` read them as they load; `app.py` loads it first.
   The Pi's `load_game` sets config before importing the game, so its tricks are gone
   (content.py under a false `__file__`, SAVE_PATH / TITLE_QUIT / DEBUG_MENU / PERF_LOG /
   LOG_KEYS overwritten after import, and `__defaults__` changed for WIRE_MIN); only a
   second Host in one process (the tests) still points the loaded game at its folder.
   The badge is unchanged: all 59 `tests/render.py` frames pixel-identical before and
   after. The app store package gains `config.py`. Not yet run on the badge or the Pi.
   **Build 101** (2026-11-20, the platform layer's step 2, `hosts/NEXT_SESSION.md` B2:
   input as control names). `ace.Pad` split in two: `controls.Controls` (no imports: the
   names held, hit, typed, the keyboard flag, `as_buttons`), fed by `press(key, names, ch,
   badge)` / `release(key)`; and `platform_tildagon.Input` (the badge: today's matching of
   firmware buttons to names, moved, not rewritten; `config.log_keys` prints each event).
   `ace.py` no longer imports `events.input`, `events.joystick`, `events.keyboard` or
   `frontboards.common`, and loses `Pad`, `BY_NAME` and `LOG_KEYS`; it makes a `Controls`
   and either calls `config.input(controls, host)` or makes a `platform_tildagon.Input`.
   The Pi sends names itself: `hosts/pi/controls_pi.py` (every key and button with the
   names, letter and badge button the badge would give it; `Feed`), so `pi_firmware.py`
   lost its buttons and button events (204 to 108 lines). `tests/test_pi_controls.py`
   checks all 91 Pi keys against `platform_tildagon.Input` on the test stubs. The badge
   is unchanged: all 59 frames pixel-identical; per frame nothing new (a press costs one
   more call). The app store package gains `controls.py` and `platform_tildagon.py`.
   Not yet run on the badge or the Pi.
   **Build 102** (2026-11-21, Brian's requests). The Pi: Esc (cancel) on the title screen
   no longer quits, only its QUIT line does (`config.title_cancel`, default True: the badge's
   F still leaves); the DEBUG menu stays behind `--debug`, now in both desktop shortcuts.
   Off the flight (not while typing) a keyboard's Enter and Esc count as the badge's C and F,
   as A-F already did (`platform_tildagon.Input.badge_keys`, `controls_pi._AS_BADGE`): Enter
   buys on the Market, Esc goes back. Docking computer chase view: your ship's pitch was
   drawn the wrong way (nose up while the computer pitched down; `cockpit._my_ship`); on the
   run in it now shrinks over the last `CHASE_SHRINK` (600) to fit the slot (`_slot_fit`:
   a Cobra is 256 across, a Coriolis slot 60) and is drawn over the station, so it is seen
   going in; the computer slows to `AUTO_CRAWL` (0.25) of DOCK_SPEED inside `AUTO_SLOW`
   (300) of the face and docks `AUTO_IN` 70 inside (40 before; 100 missed on a Dodo, too
   near its middle). The tunnel scene is unchanged (DOCK_TIME). Run on the badge (as
   .mpy) and played by Brian: all OK.
   **Build 103** (2026-11-21, the platform layer's step 3, `hosts/NEXT_SESSION.md` B3).
   `ace.py` imports no firmware any more (it lost `app`, `system.eventbus`, `imu`,
   `system.scheduler`, `tildagonos`, `system.patterndisplay.events`, `settings`,
   `system.hexpansion.app`, `app_components.dialog` and `asyncio`). What only the device can
   do is `self.platform`, from `PLATFORM.Platform(self)`: `platform_tildagon` on the badge,
   or `config.platform` (a host's module with `App`, `Platform`, `owner_name`). Moved, not
   rewritten: the LED takeover and writes (`leds_rgb`, `leds_each`, `leds_release`, with
   `leds_on` / `led_level`; ace keeps which effect to show and the LEDS option), tilt
   (`tilt()` sets `tx` / `ty`, no new object per frame), `keyboard_fitted()`,
   `text_dialog(title)` (the small TextDialog on the host), the frame loop `run` and
   `minimise`; `App` is the game's base class (the firmware's `app.App`). The Pi's
   `hosts/pi/platform_pi.py` replaces `pi_firmware.py` (no stand-in modules at all now;
   its LED ring goes dark when the game lets go, as the badge's pattern takes over). The
   badge is unchanged: all 59 frames pixel-identical; the release gains no file. Run on
   the badge (as .mpy) and played by Brian, 2026-11-21: LEDs, tilt, text entry, the
   keyboard pages, frame rate and leaving all OK.
   **Build 104** (2026-11-21, Brian: "is the planet horizon the same as the sun? the horizon
   just pops out of view"; after a first try with bands near the planet: "looks rough
   compared to the full planet, and it should not lose the bright ring", "should not see the
   transfer", "make the same for the sun as well"). The planet was always a circle round its
   centre's image (`_sphere`), dropped once the centre was under half a radius ahead, so
   skimming past it vanished. And a sphere in perspective isn't that circle: measured, 12
   pixels out at 40 pixels across near the side of the view, worse close by, so no switch
   between the circle and the true edge could go unseen. Now the sun and the planet are both
   drawn to their true edge unless tiny (`GLOBE_MIN` 6 pixels across in radius, where the
   circle is within a pixel): `cockpit._globe` works out each row's ends every `GLOBE_STEP`
   (4) rows (closer for a small one) and at the exact top and bottom, then fills one shape
   down the left ends and up the right (`_globe_draw`), and for the planet strokes its bright
   ring along the true edge, not along the screen's. The sun's build 99 bands went
   (`_sun_bands` is kept as a name), and `_covers` / `MAX_ARC`. Tests: `tests/test_game.py`
   checks the shapes against a ray through each pixel; `test_commander.py` checks the draw
   order by colour. Frames with the planet in view changed by its truer edge, nothing else.
   Speed, measured on the badge (the maths and calls, drawing not included): row by row
   everywhere took 20-35 ms, so wholly in front of you (the usual case) the edge is the exact
   ellipse it is, from tan(angle off ahead +- angular radius) and f sin(r) / sqrt(cos^2 -
   sin^2), its points from a table (`GLOBE_N` 48; 24 or 12 for a smaller one) worked out
   once for the fill and the ring; rows only close by (`GLOBE_ROWS` at most 28, over the rows
   it covers, constants once per frame). Then: a dot 0.7 ms, approaching 1.2 ms, big or
   huge 3 ms, skimming the planet 9 ms, close to the sun 17 ms (build 99's sun used about
   60 rows).
   Brian's play test: good, but the colours of the planet (and the sun) and space swapped
   now and then: the shapes reached up to 2700 pixels off the screen, where the badge's
   drawing overflows (no such fault on a PC; the old circles stopped at `MAX_ARC` 2000). Past
   `GLOBE_SAFE` (600) the ellipse is now cut to the screen plus `CLIP_M` (4) first
   (`_poly_clipped`: Sutherland-Hodgman for the fill, Liang-Barsky for each line of the ring,
   so the ring is never drawn along the cut); the largest coordinate in a 1500-position sweep
   is now 590. And (Brian) the altitude gauge near the planet: within `PLANET_GAUGE_ALT` (1)
   radius of its surface, AL alone, centred under the frame time (Brian), full at 1 radius, red in its last
   tenth (`_planet_gauge`). Played by Brian on the badge (as .mpy): all working, no colour
   swap, frame time about 50-56 ms near the planet.
   **Build 105** (2026-11-21, the platform layer's step 4 begun, `hosts/NEXT_SESSION.md` B4).
   New `layout.py` (imports nothing): `Layout`, how flight sits on the screen: the 3D view's
   and the tunnels' half sizes (`view_hw` / `view_hh`, `tunnel_hw` / `tunnel_hh`) and
   `view(ctx)`, `tunnel(ctx)`, `hud(ctx, g, ms, ring)` (True if it drew its own HUD; False:
   the round one) and `done(ctx)`. `cockpit.draw_world`, `draw_hud` and `draw_tunnel` ask
   `config.layout` (`layout.BADGE` when None) and set `VIEW_HW` / `VIEW_HH` from it, then put
   them back; the bodies are `_world`, `_hud`, `_draw_tunnel`, unchanged. `Game` keeps the
   stick last given to `step` (`stick_pitch`, `stick_roll`: two floats, no new object). The
   Pi's `hosts/pi/layout_pi.py` (`PiLayout`, following F10 and the window's size) replaced
   its hooks on the three functions and its wrapper round `Game.step`. Unchanged: all 59
   badge frames and five seeded Pi frames (both layouts, flight and tunnel, the roll and
   dive meters moving) pixel-identical. The release gains `layout.py`. Played by Brian on the
   badge: as before (the slower frames near the planet were the planet's own: build 106).
   **Build 106** (2026-11-21, Brian: build 105's frame time was 10-15 ms slower near the
   planet). It wasn't build 105: on the badge its layout wrappers cost under 1 ms, and an
   A/B flight with PERF lines (build 104's files put back, then 105 again) showed both at
   104-117 ms frames near the planet, about half of them 150-195 ms. Measured on the badge
   from the REPL: filling the planet's shape costs 1-1.5 ms; the cost was garbage, the
   floats of `_globe`'s rows (6-8 KB a frame near the planet), bringing the 103 ms
   collection every few frames (CLAUDE.md, firmware facts). Now `_globe` goes round the
   edge: the circle of directions at the sphere's angular radius round its centre's,
   `GLOBE_N` (96; 48 or 24 for a smaller one) from a table in whole numbers (`GLOBE_ONE`
   4096), each put on the screen with whole-number division; directions more than 60
   degrees off ahead (z under `GLOBE_ZMIN`, half) are cut off, where nothing is on the
   screen (its corners are 39 degrees off), so no point lands more than about 361 pixels out
   and nothing needs cutting to the screen (a first try cut just in front of you: points
   13000 pixels out, and cutting them back took 20 ms); where the edge passes the cut the
   shape is closed by an arc off the screen from the same table (`_far_arc`, the way round
   that is inside the sphere's image). The rows (`_globe_row`, `_globe_draw`) went; the
   ellipse case is the same code. `_poly` / `_poly_clipped` stroke only the lines that are
   the sphere's edge (`_EL`), in whole numbers (`_clip_side`, Cohen-Sutherland `_clip_seg`).
   On the badge near the planet: garbage 7.5 -> 1.4 KB a frame, about 7.5 ms. A sweep of 1500
   positions (down to 0.5% of a radius up, beside and behind you) matches a ray test
   everywhere. PERF lines now split the drawing: `(world, space, hud)`, space being the sun,
   planet and station (`cockpit.T_SPACE`, timed only while PERF lines are printed). Brian's
   flight: 62-73 ms frames near the planet (from 104-117), slow frames 5-7 per 60 as in plain
   flight; he saw about 50 ms at half the AL gauge and 60 closer. Still in the game near the
   planet: space 15-28 ms, against 7.5 ms for the planet at the REPL (not yet explained).
   **Build 107** (2026-11-21, the platform layer's step 4 finished). `Layout.dust_x`: how far
   the stardust spreads (500 on the badge); `cockpit.draw_world` gives it to the game
   (`Game.dust_x`, which `reset`, `enter` and `_rotate` use instead of the module's
   `DUST_X`), so the Pi no longer overwrites `game.DUST_X` (`PiLayout.fit`: 800 at 384
   wide). `Layout.leds`: False if no LEDs can be seen round the screen; `cockpit.draw_hud`
   then shows being hit on the screen (the round HUD's red ring, or the layout's own: the
   Pi's dashboard frame) whatever the device's LEDs do (`PiLayout`: True in the badge layout,
   which draws the ring, False in the Elite one). The shared Elite dashboard waits for the
   Tufty (step 5). Badge: all 59 frames pixel-identical. Seeded Pi frames: the stardust
   starts at 500 wide until the first frame (it was 800 from the start), so the specks and
   the random choices after them (the ships parked in the bay) differ. Played by Brian on the
   badge (as .mpy): fine.
   **Build 108** (2026-11-21, Brian: "a stutter in the space dust", "more notable at speed").
   Not build 107 (the stardust moves identically to 106, checked frame by frame on a PC).
   A diagnostic noting memory in use on every slow PERF frame showed all of them were
   collections (each right after one: ~452 KB in use, climbing to 470-510 between). The
   badge's heap grows only when a collection can't free enough and hands back empty areas
   (MicroPython's split heap), so with the game's ~450 KB it had ~60 KB of room: a 100-150 ms
   collection every 10-15 frames, the stardust jumping furthest at speed. A try that moved
   the game on by only an average frame after a long one ("no catch-up") didn't help and was
   dropped. `platform_tildagon.Platform._grow_heap`, once at start: if the heap has under
   `HEAP_ROOM` (512 KB) free and the system would keep `SYSTEM_KEEP` (300 KB), it allocates
   16 KB chunks until one makes the firmware add an area (seen as the system's largest
   free block shrinking), keeps that chunk as an anchor so the area isn't handed back, and
   lets the rest go. Prints a HEAP line with the PERF lines. On the badge: "HEAP 499 KB, 71
   free, system 1344: grown, now 558 free, system 848"; slow frames 0-1 per 60 (from 5-7),
   average frame 40-53 ms (from 46-58), each collection 165-180 ms, every ~4-5 s. Brian: the
   stutter is much better and the frame rate improved. The release is unchanged in files.
   **Build 109** (2026-11-21, the platform layer's step 5: the Tufty 2350 into `hosts/tufty/`).
   The Tufty port (`Corteil/tufty_ace_commarder`: a vendored game, 11 patches, firmware
   stand-ins, Badgeware v2) is now host files on the shared game, as the Pi's: platform,
   controls, layout + its dashboard (gauges following the ship: SP against `max_speed`, FU
   against `fuel_max`, a lamp per pylon), the ctx adapter brought to Badgeware v3, the host
   and app entry (`run(update)`), and `build_tufty.py`. Badgeware v3.1.1 on the Tufty is older
   than the picovector source in places; four crashes on the way, each fixed and then every
   call tried on the Tufty from the REPL: builtins found by plain name; `screen.text(s, x, y)`
   (a point was ignored: all text top left); `shape.custom` takes one list of `vec2`, not a
   list of outlines nor `array('f')`; `screen.circle(vec2, r)`. The PC stand-ins are as strict.
   On the Tufty (Brian): it works, frames about 60 ms (PERF: 59-64; world 13-17, of which space
   8-11, HUD 31-33: the dashboard; almost no slow frames: ~8 MB of RAM). Not yet tried: the Pad
   in detail, saving and loading, search and name entry (no keyboard: the keyboard page can't
   be typed into with the Pad).
   Then (Brian): a loading screen as the badge's (a module a frame, `host_tufty.STEPS`: the
   name, a bar, the module, LOADING where the menu line will be; LOAD FAILED and the reason
   instead of a crash), with one of the game's own ships tumbling on it (the Kestrel, from
   `original_ships`, loaded second), held at least `LOAD_HOLD` (3 s) to see it.
   `build_tufty.py --mpy` compiles every module but the two `__init__.py` with MicroPython
   1.29's mpy-cross (mpy v6.3, as the Tufty's `sys.implementation._mpy` 7942; installed in
   `~/.local/share/venvs/mpycross129`): 557 KB -> 215 KB, about 340 KB less on the TUFTY drive,
   and the game loads in 1.5 s (a LOADED line on serial).
   **Build 110** (2026-11-21, Brian: the Tufty's loading screen "should have a ship on it from
   one of our ships", then the icons, and "change the loader for each system"). `letters.py`
   draws the loading screens' ship (`load_ship`, `draw_ship`: the Kestrel, the game's own
   design in the Cobra Mk III role, turning, its name under it; `SHIP_Y`, `SHIP_SIZE`,
   `BAR_Y`), shared by the badge's `app.py` (which loads `original_ships` straight after
   `letters`; a build without them shows none), the Tufty's host (held 3 s) and the Pi's
   new loading screen (`run.Host.loading`, 3 s, any key skips it; not in the tests or with
   `--frames`). `tools/make_icons.py` draws the Kestrel as the icons: the Tufty's 24 x 24
   pixel art (`hosts/tufty/app/icon.png`) and the Pi's 256 x 256 (`hosts/pi/icon.png`,
   installed as `~/.local/share/icons/ace-commander.png`, the old one kept as
   `ace-commander-title-old.png`). On the badge the ship turns in steps (the loader draws
   only between imports). Not yet on the badge.
   **Build 111** (2026-11-21, Brian: the Tufty's own buttons "need to act as cursor keys, A
   left, B select, up up, down down; act as the joystick in flight, B = fire; should only work
   for combat practice"). Without a Pad (`host_tufty` finds none at start) the Tufty's five
   buttons use `controls_tufty.ALONE`: A / C / UP / DOWN are the joystick (cursor keys off the
   flight, steering in flight), B is the badge's C (select, fire), and `config.practice_only`
   (new, off on the badge and the Pi) leaves only COMBAT PRACTICE on the title screen
   (`ace.choices`). With a Pad, everything as before. Test: both, in
   `hosts/tufty/tests/test_tufty_host.py`. On the Tufty, not yet tried by Brian.
   **Build 112** (2026-11-21, Brian: "the buttons should be the same for both modes, the labels
   need renaming in badge only mode, auto missiles and more drops of missiles", then "the lock
   time should be increased and if the laser is firing the launch is delayed"). The Tufty's
   buttons are always `controls_tufty.TUFTY` (A / C / UP / DOWN the joystick, B the badge's C),
   Pad or not. Without the Pad the host also sets `config.auto_missiles` (new: `Game.auto_missile`
   fires one missile at each ship once locked, after `AUTO_LOCK_TIME` 4 s rather than
   `LOCK_TIME` 2 s, and not while the laser fires: it goes when you let go) and
   `config.practice_missile` 1.0 (new: `Game.pickup_missile`, every scooped canister in combat
   practice holds a missile; `PICKUP_MISSILE` 0.5 otherwise), and the hints name the Tufty's
   buttons (`ctx_tufty.relabel`, `controls_tufty.LABELS`: C is B, F is HOME). All off on the
   badge and the Pi. `tests/test_install.py` now writes the release as ustar, as `git archive`
   does (Python's default PAX added ~40 KB and tipped it past its 600 KB bar: the release is
   573 KB). Equipment upgrades for practice: to think about (Brian).
   **Build 113** (2026-11-21, Brian: option 1 of the upgrade ideas, "remove the screen LED
   effects for lasers all modes on the Tufty and Pi", "should refill the missiles if auto
   missiles are on", "the canister is indestructible and the next wave starts after a 5 second
   count down; include this for all versions"). Combat practice (`config.practice_upgrades`,
   on for every device): each wave cleared drops an upgrade canister (`Obj.upgrade`, drawn
   green on screen and radar, `cockpit.UPGRADE_RGB`; the laser passes it by, the bomb already
   spared canisters) and the next wave waits `WAVE_WAIT` (5 s), "WAVE n IN 5..1" then "WAVE n"
   (`Game.wave_wait`, nobody new meanwhile; ships already there stay). Scooped, it fits the next
   of `UPGRADES` (beam laser, energy unit, military laser, energy bomb), then a used bomb
   back, else full shields (`Game._upgrade`); with `auto_missile` it also fills the missile
   rack. `config.laser_leds` (off on the Tufty and the Pi): your laser no longer colours the
   LEDs (the Tufty's border, the Pi's drawn ring); the badge keeps it. The badge's practice
   changes too (upgrades, countdown). Then (Brian) the canister appears just ahead,
   `UPGRADE_AHEAD` 400 (was 1200), so flying on picks it up; and the countdown starts only
   once it is collected (`Game.wave_hold`, "UPGRADE AHEAD"; missed, it goes after
   `UPGRADE_WAIT` 20 s and the countdown starts anyway).
   **Build 114** (2026-11-21, Brian: "labels should reflect local button names, auto target
   time 2 s, increases with level, need a way to change speed in the game, press two buttons
   at the same time?", and HOME leaves for the app select screen). The auto-missile lock is
   `AUTO_LOCK_TIMES` by level (EASY 2 s, NORMAL 3, HARD 4). On the Tufty two buttons together
   are the badge's F and E (`controls_tufty.PAIRS`): A + C speeds up (and is "back" off the
   flight), UP + DOWN slows down; and the hints name the Tufty's buttons with or without the
   Pad (`LABELS`: C is B, F is A+C, E is UP+DOWN; HOME no longer, as it leaves the app). A
   button pressed a moment before its pair counts alone for that moment.
   **Build 115** (2026-11-21, Brian: "add gamepad off in debug menu and add debug.txt so the
   debug menu works"). DEBUG > DISPLAY > GAMEPAD: ON / OFF, shown when the platform has a
   `gamepad` setting (`platform_tildagon`'s interface: optional `gamepad` + `set_gamepad`):
   the Tufty's, when a Pad was found at start. OFF plays as without the Pad (practice only,
   auto missiles, a missile in every canister: `host_tufty.set_gamepad` / `_alone`; in a
   flight at once), ON as with it. `/state/ace_commander/debug.txt` made on the Tufty, so its
   DEBUG menu shows (`ace._debug_wanted`); that folder already held its save and options.
   **Build 116** (2026-11-21, Brian: "change the speed on the Tufty: A+B to slow down and B+C
   to speed up", "only in flight mode"). `controls_tufty.PAIRS`: A + B the badge's E (slower),
   B + C its F (faster), in flight only (not paused); off the flight every button counts at
   once, alone. In flight B alone waits `PAIR_WAIT` (60 ms, on the host's frame clock) for its
   partner, so an uneven pair doesn't fire first. The hints: `LABELS` in flight (C is B, F is
   B+C, E is A+B), `LABELS_OFF` off it (C is B).
   **Build 117** (Brian: "A and C to go back has stopped working, and F = back"): off the
   flight A + C is the badge's F, back (`PAIRS_OFF`; on the title screen that leaves the game,
   as F does). Any button in the current pairs, held alone, waits `PAIR_WAIT` for its partner
   (`host_tufty.waits`), so an uneven A + C doesn't move the cursor first. Hints off the
   flight: C is B, F is A+C.
   **Build 118** (Brian: "hold A + C to toggle up/down buttons to change speed"): in flight A + C
   held is a shift (`controls_tufty.SHIFT`, `SHIFTED`): UP then the badge's F (faster), DOWN its
   E (slower), no roll or pitch meanwhile; A + B / B + C are gone, so B alone fires at once.
   Off the flight A + C is still back. A or C alone waits `PAIR_WAIT`. Hints in flight: F is
   A+C+UP, E is A+C+DOWN.
   **Build 119** (Brian: "hold A + C will turn the up and down buttons into speed control
   buttons"): a toggle, not a shift. In flight each press of A + C switches UP / DOWN between
   pitch and speed (`host_tufty.speed_mode`; "UP/DOWN: SPEED" / "UP/DOWN: PITCH" said), staying
   so once let go; a new flight starts in pitch. Off the flight A + C is back.
   **Build 120** (Brian: "both up/down need to be held for the pause menu"): in flight, paused
   or not, UP + DOWN held is the badge's A (`controls_tufty.MENU_PAIR`, `MENU`): the pause menu,
   and closing it; UP or DOWN alone waits `PAIR_WAIT` there. In the menu UP / DOWN move, B
   chooses, A + C goes back.
   **Build 121** (Brian: "the gamepad should still operate outside of combat practice"): DEBUG >
   GAMEPAD OFF now plays only combat practice as without the Pad (`host_tufty.pad_off`: the Pad
   ignored in a practice flight, auto missiles, a missile in every canister); the Pad works
   everywhere else and the title keeps the whole game (only a Tufty with no Pad at all is
   practice only). Auto missiles are practice only on every device (`ace._start_flight`).
   **Build 122** (Brian: "sort out text entry for the Tufty: up/down change letter, B selects
   it, C backspace, A enter"). `hosts/tufty/dialog_tufty.py`, `LetterDialog`: what
   `platform_tufty.text_dialog` now gives the game (the badge's firmware TextDialog interface:
   `.text`, `.message`, `._result`, `draw`), for the Galactic chart's search and the commander's
   name. UP / DOWN go through `LETTERS` (space, A-Z, 0-9, "-"; held, they repeat), B adds the
   letter, C deletes the last, A is done (nothing typed: no match / the suggested name). While
   it is open `host_tufty._typing` gives it the Tufty's buttons and the game none. The letter
   stays where it was after adding.
   Then (Brian: "select letter, cursor moves right when selected"): drawn as a row of
   `MAX_LEN` places (`SLOT` 12 px) with the cursor's place highlighted; B keeps the letter and
   the cursor moves right (the same letter there to start from); C moves it back onto the
   last letter to change it.
   **Build 123** (Brian: "buttons for the gamepad so it can be used as well"): typing on the
   Qw/ST Pad too (`controls_tufty.PAD_TYPING`): the D-pad's up / down the letter, A or right
   keeps it, B or left goes back, + is done.
   **Build 124** (Brian: "also build for the Pi version when using the game pad, plus for the
   badge as an option"). The letter picker is the game's own now, `picker.py` (`LetterPicker`;
   the Tufty's `dialog_tufty` just makes one). Where the game drives it (`driven`:
   `ace._drive_picker`, from its controls): the joystick's up / down the letter (held, it
   repeats), C or right keeps it, left goes back, A done, F cancels; while it is open the game
   doesn't clear its controls (so holding works), only when it closes. The badge: Options >
   TEXT ENTRY: BADGE / PICKER (`use_picker`, options.json "picker"; `platform_tildagon`'s
   `picker_choice` and `text_dialog`); BADGE (its firmware dialog) stays the default. The Pi:
   with the game pad used last (`platform_pi.pad_in_use`, from `run.Host.pad_last`) text entry
   is the picker (pad: D-pad up / down, south or right keep, left back, Start done, east
   cancel), with the keyboard its typing pages as before. Not yet on the badge.
   **Build 125** (Brian: "button on pad to enter search, maybe Y?"): the Tufty's Qw/ST Pad, off
   the flight, has Y as the badge's B too (`controls_tufty.PAD_MAP_OFF`): the search on the
   Galactic chart (cursor on, C, first), the next tab elsewhere; in flight Y stays E (slower).
   The Pi pad's Y already was the badge's B.
   **Build 126** (Brian: "hints must use local buttons / keys names"). The Tufty's hints name
   whatever was pressed last (`host_tufty.pad_last`): the Pad's buttons (`PAD_LABELS` in
   flight: A is +, B is -, C is A, D is B, E is Y, F is X; `PAD_LABELS_OFF`: B is Y) or the
   Tufty's own (`LABELS`, `LABELS_OFF`). The Pi's keyboard in flight, where it is Elite's keys:
   C is ENTER, F is ESC, A is P (`run.KEY_LABELS_FLIGHT`); off the flight its A-F are the
   badge's buttons and the hints stay; the Pi pad's names as before (`pad_pi.labels`). The
   badge's hints were always its own.
   **Build 127** (Brian: "the letter picker does not update its hints on the Tufty"): the
   picker's own two hint lines can come from the host (`LetterPicker.hints`); the Tufty's sets
   them each frame by what was pressed last (`controls_tufty.TYPING_HINTS` / `PAD_TYPING_HINTS`).
   **Build 128** (Brian: "the + launches the ship when exiting the letter picker"): the press
   that closes the Tufty's picker was still held next frame and counted as the badge's A
   (launch when docked). Now any Tufty button or Pad button held when it closes is ignored
   until let go (`host_tufty.stale` / `stale_pad`).
   **Build 129** (Brian: "hints should reflect the selected controls, there's enough room in the
   Pi / Tufty versions to show hints on most screens"). `config.more_hints` (the Tufty; the
   Pi's Elite layout, set in `run.Host._fit`; off on the badge and the Pi's round badge
   layout, which have no room): a hint line on both charts (`chart._hint`: docked before C
   "C: cursor  < > screens  F: status", then "C: target  D: data  B: find  F: back", the
   local chart without B; its texts move up a little) and on the title screen ("< > choose
   C: select"). The Tufty's own buttons name "< >" as "A/C" (`LABELS["< >"]`, `relabel`).
   **Build 130** (Brian: "the labels on the Pi picker don't match when the gamepad is being
   used"): the picker's own hints had no colons ("C next"), so `relabel` left them; now
   "C: next", "A: done", "F: cancel", which the Pi pad names A, START and B.
   **Build 131** (Brian: "the hints clash with the menu on Options on the badge"): with TEXT
   ENTRY, Options has nine lines (docked and the title's), one more than fits above the hints.
   `cockpit.menu_lines` shows eight and scrolls with the selection, a small bar above / below
   when there is more.
   **Build 132, release 0.4.0** (Brian: "how do we sort out the releases for the Pi and Tufty
   versions? EMF badge, next version number and compiled files to reduce the size"). The app
   store installs GitHub's tarball of the tagged commit (`firmware_apps/app_store.py`:
   `install_app`, from the listing's `tarballUrl`), so a compiled release must be committed:
   `tools/make_release.py V [--commit] [--push]` builds the badge app compiled (no Elite
   files) onto the `release` branch, one commit a release, tagged there; main stays source.
   Tarball 230 KB against 584 KB of source (limit 600 KB). The store's update writes over the
   old folder and deletes nothing, so 0.3.2's .py would stay and be imported before the new
   .mpy: `app.py` (still source) now removes every x.py with an x.mpy beside it before
   importing anything. Checked on the badge: v0.3.2 installed store-style into
   /apps/Corteil_ace_commander, 0.4.0's tarball written over it, the loader removed the 23
   old .py files. Also built: `ace_commander-tufty-V.zip` (build_tufty --mpy, unzip into the
   TUFTY drive's apps/) and `ace_commander-pi-V.zip` (source with hosts/pi, README_PI.txt),
   attached to the GitHub release. Compiled code needs the badge's MicroPython (1.28's mpy
   format): a firmware with another would need a new release.
   **Build 133** (Brian: "Hardcore mode, auto save switched off. Add a save option to the docking
   menu"). A Hardcore commander isn't saved by itself any more: not on docking, launching,
   leaving for the title, or a mission's news (`ace._auto_write`; `rules.manual_save` names it).
   Docked, Options has SAVE COMMANDER at the top (C saves; it reads "SAVE COMMANDER: SAVED"
   until Options is left). Being destroyed goes back to the last save, as before. Still saved
   in Hardcore: a new commander as it's made, and the settings and DEBUG changes that write
   one field into the last save (`_write_setting`). Standard mode unchanged. Test in
   `tests/test_hardcore.py`.
   **Build 134** (Brian couldn't find SAVE COMMANDER: his "Hardcore" commander was saved with
   HARDCORE off; on NEW COMMANDER C starts from any line, so C on HARDCORE: OFF started a
   standard one). The hint there reads "< > change   C: start" on LEVEL and HARDCORE, and the
   HARDCORE note "ECM, missiles, saving by hand" (practice's page keeps "ECM by hand, armed
   missiles": practice saves nothing).
   **Build 135** (Brian: "when the game is saved the menu option should say COMMANDER SAVED"):
   the line reads COMMANDER SAVED after C, until Options is left (C there saves again).
   **Release 0.4.1** (2026-11-22): builds 133-135 (Hardcore saving by hand), by
   `tools/make_release.py 0.4.1 --push`.
   **Build 136** (Brian: "on the systems where tilt steer is impossible just show the pitch swapped
   status", "also remove the background box around the selected option"). Without a tilt sensor
   (the Pi, the Tufty, a badge whose sensor failed) Settings / Options have no STEER line and
   CONTROLS becomes PITCH: NORMAL / SWAPPED (bit 1 of `tilt_flip`; a roll flip left from tilt
   isn't used then). The chosen line on menu pages (Options, the pause menu and Settings, the
   DEBUG pages, NEW COMMANDER, practice) is green text without the box behind it; the market,
   Equip and shipyard lists keep their row highlight.
   **Build 137** (Brian: "the tractor beam was on at the space station with Hardcore on"). A
   launch carries on the `Game` from the last flight and rebuilt its rules only when the level
   or career changed; a new commander docks at once (career again), so a new Hardcore commander
   flew with a standard one's rules: ASSISTED docking, the tractor beam. `_start_flight` now
   starts afresh when HARDCORE differs from the last flight's, for a commander as for practice.
   Test in `tests/test_hardcore.py`.
   **Build 138** (Brian: "when a new commander is created all flags should be reset").
   `ace._forget_flight()` on NEW COMMANDER: the game left from before is dropped (its rules,
   docking style, ship, kills; a part-way practice fight too), and the target, countdown,
   witchspace, open screen / chart / search, banked kills and cash, last save, DEBUG page
   and LED effects are cleared. Kept: the settings (options.json), the galaxy (remade if it
   differs), the tilt sensor's level. Test in `tests/test_hardcore.py`. Then (Brian: "the galaxy
   map should be reset to the first galaxy as well"): the galaxy is dropped too and made afresh
   for the new commander, galaxy 1.
   **Build 139** (Brian: "the radar grid should be brighter on the badge"): the round HUD's radar
   ellipse and cross, and the compass ring beside it, are `cockpit.RADAR_GRID`, was 0.38, 0.38,
   0.48. Then ("they should be the same colour as the Tufty and Pi versions"): near white, the
   Pi dashboard's `SCAN_RGB` (0.85, 0.85, 0.9), and the Tufty's scanner and compass, which were
   still the dim grey, use `RADAR_GRID` too.
   **Release 0.4.2** (2026-11-22): builds 136-139, by `tools/make_release.py 0.4.2 --push`.
   **Build 140, sound** (Brian: "add sound"; the badge has no speaker and the Tufty 2350 no
   buzzer, so a SparkFun Qwiic Buzzer on I2C for both, or I2S amp hexpansions later). One table,
   `sfx.py`: each sound a short run of (Hz, ms) steps (0 a rest, `NOISE` a noise burst) with a
   priority. The game asks by name (`Game.sfx`, a list `Game.sounds` that `ace._sounds` hands to
   the device each frame, flying and not paused): laser, overheat, hurt, explode, die, lock,
   missile, incoming, ecm, bomb, tick (hyperspace and wave countdowns), jump, scoop, upgrade,
   wave, tractor; ace.py plays launch and dock. `buzzer.py`: the Qwiic Buzzer (0x34, ID 0x5E;
   register 0x03 frequency / volume / duration, 0x08 on) stepped each frame, never blocking, a
   lower-priority sound not cutting in. The badge looks on the six hexpansion ports' I2C buses
   at start (`platform_tildagon._find_buzzer`), the Tufty on its Qw/ST port (`host_tufty._buzzer`).
   The Pi: `hosts/pi/sound_pi.py` makes each sound once as square waves and noise for pygame's
   mixer, with `--sound` (added to both desktop shortcuts). Options > SOUND: ON / OFF
   (options.json "sound") only where there is sound. Platform interface: optional `sound_ok`,
   `sound(name)`, `sound_step()`. Tests: `tests/test_sound.py` (a stand-in I2C bus), the Pi and
   Tufty host tests. **Not tried on a real buzzer** (Brian hasn't got one yet).
   **Build 141** (Brian: "how close are the sounds to Elite's?", then "match Elite"). They were
   invented; now, with Elite's data, Elite's own. `tools/import_sfx.py CLONE` reads the SFX table
   (main source) and the four envelopes E% (loader), plays each SOUND on a model of the BBC
   Micro's sound system (envelopes stepped each centisecond; pitch 53 = middle C, 4 a semitone;
   the noise channel's rates, and rate 3 following channel 1, which Elite's death sound sweeps
   unheard to colour the noise) and writes `elite_sfx.py` (gitignored, Elite-derived; with
   `build_mpy --elite` / `build_tufty --elite` if made, never in a release: `DERIVED`). Events
   as the original calls them: laser 0, hit and explode 24 (EXNO), hurt 8, crash and die 16+24
   (EXNO3: a collision, hit with no shields), lock 32 (BEEP), unarm 40, missile / incoming /
   launch 48, jump 56 (LL164), ecm 64; the rest silent, as in Elite. `sfx.py` uses it when
   `content.OWN` is False, else the game's own (now with hit, crash, unarm too). Format: a sound
   is (priority, part, ...), parts played together; steps (Hz, ms[, level 0-126]), negative Hz
   noise at that rate; `CHANNELS` (the Pi restarts a sound on its channel, Elite's flush). The
   buzzer plays the first part, levels as its volume 1-4, and skips steps shorter than a frame
   to keep time; the badge checks for the buzzer before importing it (heap).
   **Build 142** (Brian: "the sounds should be as close to Elite as possible in both games; add
   the missing sounds and warnings"). Every NOISE / BEEP / EXNO call in both halves of the
   source, flight and docked, now has its event: `beep` (32, short high: FUEL SCOOPS ON and
   ENERGY LOW, whose messages hold a {beep}, and docked after each trade message or refusal,
   Elite's dn / dn2: `Docked.msg_n` counts them), `boop` (40, long low: the jump drive refused,
   WA1, once a second while speed is held up at full; a search that finds nothing, HME6),
   `crash` (EXNO3) also for a missile exploding (TA34) and a canister lost scooping (MA59).
   New warning ENERGY LOW (Elite: energy under 50 of 255, checked every 32 main loops): the
   hull under `ENERGY_LOW` (20), every `LOW_EVERY` (2 s). The game's own sounds (no
   elite_sfx.py, or DATA: OWN, so the store release) were rewritten for the same events in
   Elite's style, by ear, not taken from it (a repeating low-then-falling zap, a shield warble,
   noise bursts, 1.9 kHz and 150 Hz beeps), on the same channel layout (`OWN_CHANNELS`), and
   silent where Elite is (countdowns, scooping, docking, the bomb, practice's waves and
   upgrades). `test_install` now measures the compiled release tarball (with the badge's
   mpy-cross), not the source.
   **Build 143** (Brian: "the fuel scoops should stop filling above a fixed point above the sun,
   even if the cabin temperature is high"; "also add a fuel full message"). Suns are 11,000 to
   28,000 units in radius, so the heat band (cabin 224, 1.3 radii) reached 3,400 to 8,300 units
   above the surface. Now the scoops also need to be within `SCOOP_ALT` (2000 units) of the
   surface (`Game._sun`), marked in yellow on the AL gauge (`cockpit.SCOOP_ALT`, the same). With
   a full tank in the band: FUEL FULL, once a pass (`Game.full_said`). DEBUG > TO THE SUN now
   passes half SCOOP_ALT above the surface. Tests in test_game, test_commander, test_leds; a
   market check in test_commander made safe for a stock of exactly 20 (NONE LEFT).
   **Build 144** (Brian: "the mass lock should only bleep once when held in the same mass field,
   and can sound if a new mass field stops the jump"). `Game._blocker` names what keeps the jump
   drive off: "station" (its safe zone), "planet" / "sun" (mass lock), "heat", "ships"; the boop
   plays when that changes to something new while speed is held up at full (`Game.refused`),
   and letting go resets it. (Was: once a second while held.)
   **Release 0.4.3** (2026-11-22): builds 140-144 (sound, ENERGY LOW, the fixed scooping height,
   FUEL FULL); the Pi zip's README names --sound.
   **Build 145** (Brian, 2026-11-23: a MAX98357A I2S amp on port 2; "can this be used for
   sound for ace instead of the buzzer, remove the buzzer code"; "needs a volume control and
   mute on the options menu"; "make it 11"). Built from `plans/I2S_SOUND.md`. `i2s_sound.py`:
   `Synth` plays `sfx.py`'s sounds as they go (nothing stored), one voice per part (at most 4;
   the lowest priority goes first), a sound restarting its channel (`sfx.CHANNELS`), square waves
   from a 16.16 phase and noise from xorshift, mixed into one reused 512-sample buffer, 11025 Hz
   mono 16 bit. Each frame `step()` writes only what plays before `LEAD_MS` (120 ms) from now, so
   the I2S buffer (`IBUF` 8 KB, ~370 ms) is never full and the frame doesn't wait; after a long
   frame it starts again from now (the gap is silence); nothing is written while idle (the
   firmware's I2S has `auto_clear`: it sends silence when it runs dry). Inner loops are viper on
   the badge, plain Python on a PC (same numbers). `open_i2s(port)` as BadgeRadio: I2S 0 on the
   port's HS1 BCLK, HS2 LRC, HS3 DIN, opened small and closed first. `platform_tildagon`: sound
   whenever `machine.I2S` exists (an amp can't be detected), opened on the first sound, closed in
   `minimise` (so BadgeRadio can have it); a port that won't open stays silent until SOUND PORT
   changes. Options: SOUND: ON / MUTED (muting cuts off what plays: `sound_stop`), VOLUME: 1-11
   (`sfx.VOLUMES`, about 4 dB a step, 11 one past 10; stops at the ends; beeps at the new
   level), SOUND PORT: 1-6 (wraps; beeps), the last two hidden while muted; saved as "volume" and
   "sound_port". The Pi has VOLUME too (sounds made at the loudest, channels turned down).
   **The Qwiic buzzer is gone** (`buzzer.py`, `_find_buzzer`, the Tufty's `_buzzer`): the Tufty
   has no sound now (no free I2S pins). Tests: `test_sound.py` (pitch, levels, rests, mixing,
   noise, voices, channels, keeping ahead, every sound of both tables, VOLUME, MUTED, SOUND
   PORT), the Pi and Tufty host tests. **PC only: not yet heard on the badge**; the frame-time
   cost of the viper loops isn't measured.
   Build 145 on the badge (2026-11-23, MAX98357A on port 2, played from the REPL): each 551-sample
   write first blocked as long as it plays (46 ms): the firmware keeps 16-bit stereo in DMA
   (`IBUF` 8 KB = ~186 ms) and right after opening all of it is in use, so the first sound cost
   43-67 ms. Now the I2S opens at start with SOUND ON (`Platform.sound_warm`) and `Synth.settle()`
   writes nothing for `SETTLE_MS` (250 ms) after opening; the buffer clear is viper too
   (`_clear`). Measured: a sound's first frame 0.6-1.9 ms (the lead written), then 0.3-0.7 ms a
   frame; about 60 bytes of garbage a frame while playing (memoryview slices, voices).
   **Build 146** (Brian, 2026-11-23: "are they the same sounds on the pi build?" — "yes and add
   back sound for the tufty build"; "use the sparkfun buzzer or the arduino modulino buzzer").
   The Pi now makes its sounds with the badge's synthesiser (`i2s_sound.Synth.render`, at the
   mixer's 22050 Hz and VOLUME 11, then turned down by VOLUME): exact pitches (its own square
   waves rounded the period to whole samples: 1838-2100 Hz all came out 2205 Hz, 700 Hz 735),
   the same noise and mixing; 15 sounds in 0.13 s at start on the Pi 5. `test_sound` checks
   `render` gives the very samples the badge streams. The Tufty's sound is back as a host file,
   `hosts/tufty/buzzer_tufty.py` (in `HOST_FILES`; `i2s_sound.py` is `BADGE_ONLY` now): the
   build 140 SparkFun Qwiic Buzzer (0x34) or, if not, an **Arduino Modulino Buzzer** (7-bit
   0x1E, Arduino's 0x3C; from arduino-modulino-mpy: one `writeto` of 8 bytes a tone, frequency
   then ms, each 32-bit little-endian, all zeros to stop; no volume; nothing under 180 Hz, so
   lower notes are raised to 180), on the Qw/ST port (`host_tufty._buzzer`, `open_buzzer`).
   VOLUME 1-11 maps onto the SparkFun's 1-4 (8 gives its old default 3); MUTED stops it. Tests:
   `hosts/tufty/tests/test_buzzer_tufty.py` (new, in run_all), the Tufty host test. **Neither
   buzzer tried for real** (PC only).
   **Build 147** (Brian, 2026-11-23, on the Tufty with the Modulino: "is there no way for the
   static sound on the tufty"). Seven test bursts from the REPL (a new random pitch every 20, 5,
   3, 2 or 1 ms; 250-1333 Hz or 200-8000 Hz): Brian couldn't tell 3 ms from 2 ms, and the wide
   range "sounded like bleeps with static". So noise steps on a Tufty buzzer now change pitch
   every `NOISE_FAST` (3 ms) from a `machine.Timer` (soft callback, `Buzzer._tick`), over the
   same pitches as before (rate / 16 to rate / 3, 80-4000 Hz); on only during a noise step
   (`_slow` turns it off at a tone, a rest, the end, stop). Without a timer (a PC) the old
   way: a new pitch each frame at most (`NOISE_STEP`). Both buzzers. About 333 I2C writes a
   second while noise plays (each ~0.25 ms). Tests in test_buzzer_tufty.
   **Release 0.4.4** (2026-11-23): builds 145-147 (I2S sound on the badge with VOLUME 1-11 and
   MUTED, the Pi's sounds made as the badge's, the Tufty's SparkFun or Modulino buzzer).
   **Release 0.5.0** (2026-11-25): DUEL, two badges over ESP-NOW (plans/MULTIPLAYER.md): a
   lobby with commander names and ship colours, one player hosts and starts; lasers, missiles
   and ramming do damage, the E.C.M. by hand (B); rounds with a fresh loadout and the score;
   either leaving ends it. The Pi duels over UDP with --duel. Key guides for the Pi and Tufty
   in their zips.
   **Build 148** (Brian, 2026-11-25: "make it support up to four players. Modes Free for all,
   teams and capture the flag. Protect the convoy ship from pirates"; capture the flag: "Two
   rings in teams colours set distance apart ... fly through the ring then changes colour and
   you must fly back to your ring and pass though to score. Destroyed ship spawn close/behind
   to their home ring after a set time"; the convoy "could be coop or p v p. Convoy ship will
   need to be a new large design"). DUEL on the title screen is now **MULTIPLAYER**; the host
   picks the mode (left / right on HOSTING) and takes up to three guests (`duel.MAX_PLAYERS`);
   slot 0 is the host, then the guests in the order they joined; in team modes even slots are
   RED and odd BLUE. Modes (`duel.MODE_NAMES`): DUEL (as before: two, rounds by C), FREE FOR
   ALL (`FFA_WIN` 10 kills), TEAMS (`TEAM_WIN` 10, no friendly fire: a teammate is
   `Obj.friend`, not locked or hit), CAPTURE FLAG (rings `RING_Z` 5000 either side of the
   middle, `RING_PASS` 460 to count as through; a ring goes grey while its flag is away;
   `CTF_WIN` 3; a carrier destroyed: the flag goes home; the compass points at the ring to
   fly to), CONVOY CO-OP (1-4 players guard the new BULK FREIGHTER, `convoy_ship.py` from
   `tools/make_convoy_ship.py`, on a straight run of `CONVOY_TIME` 150 s to a station; pirate
   waves every `WAVE_EVERY` 25 s) and CONVOY RAID (red defends, blue raids; the pirates are
   blue's friends). Except a duel, destroyed ships come back after `RESPAWN` 5 s at their
   start (`spawn_pose`; behind the home ring in Capture Flag, by the convoy for defenders); a
   result shows `RESULT_FOR` 10 s, then the next match. **The host decides** the score, the
   flags, the convoy and the pirates (`STATE` 4 a second and on a change; `CLAIM` for a ring
   passed, `KILLED` with who did it, the last hit within 10 s); the pirates are ordinary ships
   in the host's game (`Game._pick_prey` asks `Duel.prey_for`: the convoy, the host or another
   player), sent as `NPCS` 10 a second (22 bytes each, up to 10 in a packet: 224 bytes, inside
   ESP-NOW's 250); the others draw them as kind "npc" and send hits (`NPC_HIT`) and missiles
   (`MISSILE` with `NPC_BIT`) to the host. A pirate hitting another player sends that player a
   `HIT` (who: `NPC_SRC`). HIT and MISSILE now name their target's slot. The host respawning
   keeps its pirates where they were in the shared world. Leaving: the host ends it for all; a
   guest drops out, and it ends when nobody else is left (CONVOY CO-OP goes on alone). HUD: the
   score (or the convoy's energy and time left) along the top (`cockpit.draw_net_line`, the Pi
   and Tufty dashboards too); the compass (`cockpit.compass_target`) on all three. Tests:
   `tests/test_multiplayer.py` (new, in run_all; four Games on a pretend radio), test_duel and
   test_duel_combat updated. **PC only: not yet on badges** (and nothing yet known of the
   frame time with four ships, the convoy close up (92 lines, 6 parts) or 8 pirates).
   **Build 149** (Brian, 2026-11-25: "Not sure about the ship design, have to see it in the
   game ... yes add it to the ship viewer"). The convoy's ship is last in the Ship Viewer
   (`viewer.with_convoy`), and is called BULK FREIGHTER (the game's own ships already have a
   HAULER). The viewer now draws a ship made of convex parts as the game does: back to front,
   a nearer part blacking out what is behind it (`viewer._fill_hull`; the Halo and the freighter
   gain hidden lines there). `test_app`'s viewer check counts 32. Not yet seen on the badge.
   **Build 150** (Brian, 2026-11-25: "The convoy game should have a p v p mode as well" (it
   had: CONVOY RAID) ... "add team choice in the lobby and a no-pirates option. The defenders
   should not be overwhelmed"). Team modes: each player picks red / blue (in a raid DEFEND /
   RAID) with left / right, the host on its HOSTING page's YOU line (up / down picks MODE,
   YOU, PIRATES); anyone who hasn't picked (`NO_TEAM`) joins the smaller team, red if level
   (`Duel.lobby_teams`). HELLO grew to 52 bytes: the team asked for, the host's options
   (`OPT_PIRATES`) and each slot's team, which START fixes (`Duel.teams`, `Duel.team_of`).
   It can start only with a player on each team. Teammates start side by side (`MATE_X`).
   CONVOY RAID: PIRATES ON / OFF (the host's; off, none come). Balance: defenders come back
   after `DEFEND_RESPAWN` 3 s; each raider more than there are defenders adds
   `RAID_EXTRA_RESPAWN` 2 s to the raiders' wait and a defender's worth of energy to the
   convoy (1 v 3: three times `CONVOY_ENERGY`); a pirate wave is 1 + defenders - raiders
   ships (none if the raiders are more). Tests in test_multiplayer (team choice, 1 v 3, 2 v 1,
   pirates off, the app's TEAM line). PC only.
   **Build 151** (Brian, 2026-11-25: "Remove the none ship items from the view. In combat mode
   the wave and kills overlap the view labels. The pirates skill level should be selectable.
   In the loading scene you can see though ships. Also can see lines that should be hidden
   when the station is in view and on the loading and start screens"). The Ship Viewer leaves
   out what isn't a ship (`viewer.NOT_SHIPS`: canister, plate, the three rocks, the missile;
   26 entries with the freighter; stations and the escape pod stay). The view label (REAR
   VIEW...) moved below the practice score / multiplayer line: y -84 on the round screen, 26
   below the top of a dashboard layout's view (the Pi's own label went; the Tufty's was off
   its view). Multiplayer: PIRATES on the HOSTING page is their skill, EASY / NORMAL / HARD
   (and OFF in a raid; CONVOY CO-OP has the line too), the game's level (`game.LEVELS`) set on
   the host's game (`Duel.pirate_level`, options bits 1-2). Hidden lines: the loading screen's
   ship drew every line; the title screen and Ship Viewer judged a face by its normal alone, as
   if from far off, so close up the far side showed. All three now judge from a point on the
   face, in perspective, as cockpit.draw_ship does (`letters.face_dots`: n.v + distance x the
   turned normal's z < 0), and draw ships made of parts back to front (`letters.draw_edges`,
   `fill_hull`). In flight, ships beyond the station are drawn before it and it is drawn solid
   over them (`cockpit._draw_space(..., g)`, `_draw_obj`), and it is solid wherever it is over
   the planet's or sun's filled disc (before: only over the planet's outline). PC renders only.
   **Build 152** (Brian, 2026-11-25: "Can see the spokes line entering the wheel on the halo
   render"). The Halo (the game's own DODO) had its ring's six pieces black out what is behind
   them only side-on (`HIDES_SIDE_ON`), so seen at a slant a spoke's end was drawn across a
   nearer piece of the ring. Now `HIDES_ALWAYS` (tools/make_original_ships.py, original_ships.py
   remade): a piece nearer than the middle hides what is behind it, in flight, on the title
   screen and in the Ship Viewer. Seen dead face-on the spokes still meet the ring's inner wall
   in its middle, which is right (and no piece is nearer than the middle then, so none fills).
   Cost: up to three more fills a frame close to a Halo (about 2 ms each on the badge, from the
   earlier measurements); Elite's Dodo is one convex shape and is unchanged. PC renders only.
   **Build 153** (Brian, 2026-11-25: "build it, two new modes, 1 and 2 should be selectable
   all 4 station types depending if elite data loaded, if more than a set number of pirate
   ships dock or the station is destroyed game over"). STATION CO-OP (1-4, everyone defends)
   and STATION RAID (red defends, blue raids; the convoy raid's team choice, PIRATES setting
   and help for outnumbered defenders). The station sits at the world's middle, slot to +z;
   `STATION_ENERGY` 2500. The host picks on HOSTING: STATION (`duel.STATIONS`: the game's
   own Drum and Halo, Elite's Coriolis and Dodo only when `ship_data.py` imports;
   `available_stations`; a guest without Elite's data draws the game's own of the same role,
   `station_blueprint`), TIME (`STATION_TIMES` 2 / 3 / 5 minutes, 3 by default) and WAVES
   (STEADY, or GROWING: one more pirate a wave each `GROW_EVERY` 60 s). Options byte: bit 0
   pirates, 1-2 skill, 3-4 time, 5 growing, 6-7 station. Pirates come from every side; every
   other one makes to dock (state "trade", `net_prey` "dock": `Game._think`'s trading
   steering towards `Duel.dock_target`; reaching the station sets `Obj.docked`). The host
   counts dockings (`Duel.docked`, in STATE, now 23 bytes; NPCS flag `DOCKED`: gone without an
   explosion), says PIRATE DOCKED n/3. Lost when the station is destroyed or more than
   `DOCK_LIMIT` (3) have docked (the 4th); held for the time: won (STATION HELD / STATION
   LOST, and PIRATES DOCKED n when that lost it). A docker shot turns to fight. HUD: STATION
   energy and time on the top line, DOCKED n/3 under it (red at 3; `Duel.hud` entries can
   now have a second line), the view label below that. Tests in test_multiplayer (options to
   the guest, the station for both, dockers closing in and docking, the limit, time up,
   destroyed, growing waves, the raid, Elite's four with a stand-in ship_data). PC only.
   **Build 154** (Brian, 2026-11-25: "the shield must be destroyed before a pirate ship can
   dock"). The station modes' station has a shield (`STATION_SHIELD` 1000; in a raid scaled as
   its energy is). The host's `Duel._shield_step` sees each frame's hits as the station's lost
   energy (whoever made them: the host's pirates, lasers, missiles, the guests' NPC_HIT) and
   gives back what the shield takes. Pirates that mean to dock (`Obj.net_docker`, every other
   one) attack the station (`net_prey` "c") while the shield is up, and only with it down turn
   to dock (state "trade", "dock"); `dock_target` gives no station while the shield is up, so
   even one at the slot can't dock. Unhit for `SHIELD_WAIT` 5 s it recharges `SHIELD_RECHARGE`
   20 a second; back up, the dockers still outside go back to attacking. STATE 24 bytes (the
   shield, 0-255); STATION SHIELDS DOWN / UP said to everyone; HUD's second line SHIELD n%
   DOCKED n/3 (red with the shield down). Tests in test_multiplayer. PC only.
   **Build 155** (Brian, 2026-11-25: "Defending Player respawn launch from the station, just
   the tunnel screen, there should be time penalty and one life option"). Station modes: a
   destroyed defender waits `STATION_PENALTY` 10 s (the end screen says LAUNCH IN n), then
   `Duel.wants_launch`; ace shows the launch tunnel (new mode "mlaunch", `_mp_launch`: a
   `cockpit.Tunnel` for the station being defended, your ship in your colours, LAUNCH_TIME, C
   skips; `flight_step` and, while destroyed, `Game.step` keep running so the radio stays up
   and the host's pirates fly on), then `Duel.launched` puts you `LAUNCH_OUT` 300 in front of
   the slot, facing out (teammates 250 further each). Raiders (station raid) come back as
   before. HOSTING has a LIVES line in the station modes (UNLIMITED / ONE; HELLO 53 bytes, the
   new last byte `OPT2_ONE_LIFE`); the mode's note line is left out when there are 6 or more
   lines. One life: destroyed, you are out till the next match (OUT: ONE LIFE; every device
   keeps `Duel.out` from KILLED); every defender out: STATION LOST (DEFENDERS ALL OUT); in the
   raid every raider out: STATION HELD (RAIDERS ALL OUT). Tests in test_multiplayer, one
   through the app. PC only.
   **Build 156** (Brian, 2026-11-25: "Or fixed lifes"). LIVES in the station modes is now
   UNLIMITED, 1, 2, 3 or 5 (`duel.LIVES_CHOICES`, `Duel.lives`, `step_lives`; HELLO's last byte
   is the number, `OPT2_ONE_LIFE` gone). Every device counts each slot's deaths from KILLED
   (`Duel.lives_lost`); at the number the player is out till the next match (OUT: NO LIVES
   LEFT). Before that the end screen's last line says "n LIVES LEFT   F: leave". A whole side
   out ends it as before. Tests in test_multiplayer. PC only.
   **Build 157** (Brian, 2026-11-25: "defenders colour should be configurable"). CONVOY RAID
   and STATION RAID have a DEFENDERS line on HOSTING: any of the ship paints
   (`cockpit.SHIP_COLOURS`, RED by default, `duel.DEFEND_COLOUR`), drawn in that colour;
   `Duel.step_defend_colour`. The raiders stay blue, or are red when the defenders are blue or
   cyan (`duel.raid_rgb`, `BLUES`). HELLO and START carry it (54 bytes, the last byte);
   the ships in flight, the radar and the party lists on HOSTING and JOINING use it
   (`Duel.team_rgb`). Other team modes keep red and blue. With eight lines (STATION RAID)
   the HOSTING page is closer packed. Tests in test_multiplayer. PC only.
   **Build 158** (Brian, 2026-11-25: "Just between red and blue is ok"). DEFENDERS is RED or
   BLUE only (`Duel.defend_colour` 0 / 1, left or right switches); the raiders are the other
   (`duel.raid_rgb`: `TEAM_RGB[team ^ defend_colour]`). Build 157's eight paints and the
   cyan rule are gone. Tests in test_multiplayer. PC only.
   **Build 159** (Brian, 2026-11-25: "Add a random player colour selection. Team size to be
   defined by the host"). Team modes (TEAMS, CAPTURE FLAG, both raids) have two more HOSTING
   lines: SIDES (`duel.SIDES_CHOICES`: ANY, or red / defenders v blue / raiders 1v1, 1v2,
   2v1, 2v2, 1v3, 3v1; `Duel.sides`, `most_players`: the game is capped at their sum, so a
   full game drops out of the others' lobby and further joins are refused) and PICK: CHOOSE /
   RANDOM (taken to mean the team colour drawn at random). CHOOSE: a player's pick is kept
   while that team has room, else the one with more room (`lobby_teams`). RANDOM: the YOU line
   goes, the party shows "?" (`UNKNOWN`), and START carries teams drawn then
   (`lobby_teams(final=True)`: red's share of the sizes, at least one each side, a shuffle by
   hand as MicroPython has no `random.shuffle`). HELLO 55 bytes (the last byte: SIDES number,
   bit 4 `RANDOM_TEAMS`). JOINING shows SIDES and CHOOSE / RANDOM, and "TEAMS DRAWN AT THE
   START". The HOSTING page shows `AceCommander.SHOWN` (6) lines at a time, scrolling with the
   one picked, "..." above / below; the mode's note only with fewer than 5 lines. Tests in
   test_multiplayer. PC only.
   **Build 160** (review of PR #61, 2026-11-25). The station's shield is part of its energy
   (`c.energy` = its own + the shield; `Duel.hull` its own, for the HUD's STATION %): before,
   the game took a hit from its energy and `_shield_step` gave it back on the host's next frame,
   so a hit bigger than the energy left destroyed it at once with the shield up (a guest's
   laser, pirate fire, the host's laser in a raid, a missile). Recharging adds to both.
   test_multiplayer's station section runs as without Elite's ship data even where it is on
   disc (`sys.modules["ace_commander.ship_data"] = None`), so it passes on both. PC only.
   **Build 161** (a STATION CO-OP host crashed on the badge with four playing, 2026-11-25:
   `ValueError: ESPNow.recv(): buffer error` in `net_espnow.Link.recv`, and the firmware's
   own ESP-NOW service crashed with it). Read from the firmware (`system/espnow/service.py`,
   started at boot) and MicroPython 1.28's `modespnow.c`: the service's background task reads
   every packet too, from the one radio into the one class buffer, so it took some of ours;
   the radio writes a packet in three pieces from the Wi-Fi task, and a read between them
   raises "buffer error" and leaves the buffer out of step; `rxbuf` applies only when ESP-NOW
   starts, which the service had done (so RXBUF never applied); the service turns Wi-Fi power
   saving on (dropping packets) every 10 s unless someone listens. `net_espnow.Link` now pauses
   the service's reader (cancels its task; started again by `close()`, from
   `Platform.minimise`; opened again on use), listens for its event so the radio stays awake,
   restarts ESP-NOW so RXBUF applies, reads only as many packets as `stats()[3]` (rx_packets,
   counted once a packet is all written) says, and restarts the radio on a buffer error
   instead of crashing. Test: `tests/test_net_espnow.py` (pretend radio and service). On four
   badges over the REPL (the service not running there): 4096 bytes, no errors, every counted
   packet read. Not yet in a real game.
   **Build 162** (Brian, 2026-11-25: "the station does not need to be named"). The station
   modes' station and the convoy's end station have no label (the convoy keeps CONVOY). The
   HUD's STATION % is rounded: on the badge (32-bit floats) its own energy, the total less
   the shield, came out a hair under full unhurt, showing 99% (seen in the four-badge test).
   That test (four badges, STATION CO-OP, build 161): no crash, no radio restarts; the
   firmware's service kept the radio awake for our listener. Frames averaged 90-108 ms (about
   10 a second) on all four, HUD 32-35 ms of it (its text lines), and 5-7 frames in 100 were
   collections of 140-340 ms. Not yet improved.
   **Build 163** (Brian, 2026-11-25: "do both and remove convoy label", "use integer maths").
   The convoy has no label either. Multiplayer's HUD line is gauges and rectangle digits, no
   text (`Duel.hud_rows`, drawn by `cockpit.draw_net_line`; `hud()` keeps the text for the
   tests): the station modes a yellow energy bar, the time left as m:ss, a cyan shield bar
   and DOCK_LIMIT marks lit red per pirate docked; the convoy modes its bar and the clock;
   TEAMS / CAPTURE FLAG the two team scores in their colours; FREE FOR ALL your kills, a bar,
   the best. (The screen reader no longer reads it.) Whole-number placement: `Game.anchor_ints`
   (the anchor as ints once a frame: axes x 16384 and x 4096), `Game.place_i` (ints in, only
   o.m's nine values floats; ~65 floats a call before), `netplay.read_pose_i`; remote ships
   and the host's pirates are placed only when a pose comes and coast along their nose in
   `Game._think` between (your own flight already moves every object); the rings and station
   every MARK_FRAMES (12) frames, the convoy every CONVOY_FRAMES (3); the host packs its
   pirates' poses in ints and stops copying lists each frame. Measured on the badge (three
   games on one badge, MicroPython's gc.mem_alloc): multiplayer's own garbage 6.6 KB (host)
   / 9.3 KB (guest) a frame -> 2.0 KB; `Game.step` (the shared rules, mostly the pirates'
   AI) is now the largest, 4.9-6.6 KB. A scripted game on all four badges (`bot.py` over the
   REPL: the real Duel, Game and ESP-NOW link, a bot pilot, every frame drawn; no LEDs, sound
   or input, the app not running), STATION CO-OP, four players, eight pirates, 60 s, the
   same script on both builds: build 162 averaged 83-90 ms a frame (draw 63-65, update 20-27),
   a collection every 20-21 frames; build 163 56-64 ms (draw 39-42, update 16-21), every
   33-43 frames. Not yet played by hand.
   **Build 164** (Brian, 2026-11-25: "can shared game rules use integer maths?", then
   "measure first then do step 1"). Measured first (three games on one badge, build 163):
   `Game.step` made 6.8 KB (host) / 5.1 KB (guest) a frame, of it `_rotate` 3.5 / 3.4 KB
   (each object's position and axes turned in whole numbers but stored back as floats,
   ~26 floats an object), `_think` 2.2 / 0.6 KB (the AI's planning, and moving along the
   nose every frame), collisions and weapons ~0.6 KB. Step 1: every object turns and moves
   on whole-number masters, `Obj.q` (position in quarter units), `Obj.qf` (what `_move` has
   left over below a quarter, so slow drifts add up) and `Obj.mi` (axes x 16384);
   `o.x / y / z` are stored as whole numbers (rounded from q) and `o.m` as floats made from
   mi (its nine, no temporaries); `game._move` moves along the nose in whole numbers. The
   230-odd readers of o.x / o.m are unchanged: anything else that moves or turns an object
   (spawns, the AI's `_turn` / `_look`, duel's `place_i`, view flips, `_shift`, a new o.m
   list) is seen by x, y, z no longer matching q (by value) or o.m's numbers no longer
   being the very floats last put there (`Obj.mf`, by identity), and the masters are read
   again (`_pos_q`, `_axes_i`). `Game.step` makes a new objs list only when one has gone.
   Turning error against exact floats over 200 frames is as before (18 units at 2500: the
   rounded sines). Tests: `tests/test_int_masters.py`; test_game's game-over check compares
   kills before and after (an idle ship rammed by a rock now counts one, the random fight
   being a hair different). Measured the same way: `Game.step` 3.7 KB (host) / 3.3 KB
   (guest), `_rotate` 2.2 / 2.3 KB (o.m's nine floats an object, and the multiplayer anchor,
   kept in exact floats on purpose), `_think` 0.8 / 0.3 KB. The four-badge bot game
   (STATION CO-OP, as build 163): a collection every 44-57 frames (33-43 before), average
   frame 56-61 ms (56-64), update 15-19 ms (16-21); slow frames about the same or a few
   more (53-103 against 53-92: one run each, not enough to tell). Not yet played by hand,
   and the main game (docking, the sun, practice) only by the PC tests.
   Brian played build 164 by hand (four badges, Capture Flag): "game play seems ok"; the
   logs had no tracebacks or radio errors, frames 52-95 ms (about 75; build 161's station
   game ~100), still 2-3 collections a minute of 200-330 ms.
   **Build 165** (Brian, 2026-11-25: "the flags do not need to be labeled", "add a number
   to repeated names", "have an option to drop player names"). The flags (CTF's rings) have
   no label; a carrier still has NAME *FLAG*. Two players with one name (two JAMESONs, the
   default, seen in that game): `Duel._number_names` gives the one with the lowest radio
   address the name and the others NAME 2, NAME 3 (`Player.base` as sent, `Player.name` /
   `Duel.name` as shown, `Duel.my_name` sent); every badge hears the same names and
   addresses, so all number them alike; not while flying. Options and in-flight Settings,
   where there is a radio: NAMES: SHOWN / HIDDEN (`AceCommander.use_names`, options.json
   "names", `cockpit.SHOW_NAMES`); hidden leaves only a carrier's *FLAG*. Tests in
   test_multiplayer.py; test_find's "no NAME line in flight" now looks for "NAME:".
   Build 165 played by hand (four badges, duels; two named JAMESON): confirmed by Brian,
   NAMES: HIDDEN hides the names. The logs: no tracebacks or radio errors; the lobby showed
   "BRIAN, JAMESON 2, THOMAS" and each badge agreed who was JAMESON 2 (a badge that had
   joined before hearing the other JAMESON renamed its host while waiting, as designed:
   not once flying); duel frames 41-75 ms.
   **Build 166** (Brian, 2026-11-25: "freeze the names once joined"). `Duel._number_names`
   keeps the names of our party (joined and accepted: the host and its guests; hosting:
   ourselves and our guests) as they are; anyone heard after is numbered round them (the
   lowest number not taken). So a badge that joined JAMESON before hearing a second one
   keeps calling its host JAMESON, and the newcomer is JAMESON 2 to it. Badges outside the
   party still number by address, so they may see the names the other way round (the
   newcomer calls itself JAMESON); inside the party everyone agrees. Test in
   test_multiplayer.py.
   Build 166 on the badges (Brian, 2026-11-25): no errors; names agreed on every badge and
   none changed after joining (the frozen case itself didn't come up: the lower-addressed
   JAMESON was always there first). It showed a lobby bug from before: BRIAN hosted a DUEL,
   both JAMESONs joined (the lobby offered it at "DUEL 2/2") and the game couldn't start.
   **Build 167** (Brian: "yes, fix it"). The guest limit (`Duel.most_players`,
   `Player.open_slots`) used four for every mode without teams; it is now no more than the
   mode's MODE_MAX (a duel: 2), so a full game isn't offered and a host takes no more guests
   than it can start with. Changing the mode or the sides to fewer places keeps the first
   guests (`Duel._trim_guests`); the others are back to "asking to join" and are taken again
   if room comes. test_duel's lobby section hosts FREE FOR ALL now (it relied on a duel
   taking four); new tests in test_multiplayer.py.
   Build 167 on the badges (Brian, 2026-11-26): a full duel wasn't offered, FREE FOR ALL
   took a third, back to DUEL kept the first guest. Then four-player FREE FOR ALL games
   (45-92 ms a frame) and a docking flight with the docking computer, no errors. But the
   names: one badge listed "BRIAN, JAMESON, JAMESON", and both JAMESON badges called
   themselves JAMESON. Build 166's freeze kept what each badge had, and a player heard
   afresh was kept with its plain name.
   **Build 168**. `Duel._number_names`, run each `lobby_step`: in a game (joined and
   accepted, or hosting with guests) repeated names are numbered by the game's order, the
   host then its guests as they joined; every member has that order from the host, so all
   agree, and a newcomer, last, renames nobody. Outside a game, by radio address, round
   the game's names. So on joining, a name may change once (address order to the game's).
   Test in test_multiplayer.py (fails on build 167: the late JAMESON called itself JAMESON).
   Build 168 on the badges (Brian, 2026-11-26; BRIAN hosting FREE FOR ALL, two JAMESONs):
   every badge agreed. The first to join was JAMESON and the second JAMESON 2 on all
   three; when the first left and joined again it came second, so the two swapped (the
   game's order), and in the game the kill messages matched on every badge ("JAMESON
   DESTROYED BY JAMESON 2" on the host, "YOU DESTROYED JAMESON" on JAMESON 2, "YOU
   DESTROYED JAMESON 2" on JAMESON). No errors; frames 44-88 ms.
   **Build 169** (Brian, 2026-11-26: "reduce the remaining garbage in Game.step").
   `Obj.m` is a property: `_rotate` turns only the whole-number axes (`Obj.mi`) and sets
   `Obj.mstale`; the nine floats are made again (`game._fresh_m`) only when something
   reads o.m (the AI's steering, a laser drawn, a view flip). `draw_ship`, `_move16` and
   duel's `_send_npcs` read mi; `Game.place_i` writes mi (no floats at all now). The
   anchor's exact turn is written out (no tuples) and, like `_rot3` (the planet, sun and
   station), skips the axis not turned (a digital joystick turns one at a time); the
   sines once a frame; `Blueprint.crash_r` (the crash radius, once per type; `_collide`
   made two floats an object a frame); no arithmetic on zero throttle, pitch or roll;
   coasting ships move by `round(speed * Game.k16)` (one float, was three). Measured
   (three games on one badge, as builds 164-168): `Game.step` 2.2 KB (host) / 1.5 KB (guest)
   a frame steering on both axes at once, 1.8 / 1.1 KB on one (build 164: 3.7 / 3.3; 163:
   6.8 / 5.1); `_collide` 0. Left: the anchor (0.5-0.9 KB, exact floats on purpose) and
   the host's pirate AI planning (~0.75 KB). The four-badge bot game (STATION CO-OP, as
   before): a collection every 61-94 frames (164: 44-57), frames 56-61 ms as before (the
   drawing, ~40 ms, is most of a frame now). The main game's (planet, sun, station) not
   measured on the badge.
   **Release 0.6.0** (2026-11-27): builds 148-169. Multiplayer for up to four: FREE FOR ALL,
   TEAMS, CAPTURE FLAG, CONVOY (and CONVOY RAID), STATION CO-OP and STATION RAID; teams picked
   in the lobby or drawn at random, SIDES set by the host, pirates on / off and their skill,
   LIVES, the defenders' colour; repeated names numbered, Options > NAMES. The ESP-NOW buffer
   error crash fixed (the firmware's service paused). HUD in gauges and digits, whole-number
   placement and turning (frames 83-90 -> 56-61 ms in a four-badge station game).
   **Build 170** (2026-11-27/28, branch cardputerzero-phase1; CardputerZero Phase 1, notes/
   cardputerzero_phase0.md). Game-side, all off on the badge, the Pi and the Tufty:
   `config.menu_k` (list menus' lines further apart, fewer shown, scrolling: `cockpit.menu_rows`,
   used by `menu_lines`, the pause / Settings menu, the DEBUG lists, the lobby and HOSTING; a
   small arrow at the right says there is more) and `config.wide` (the charts' line under the
   name and RANGE side by side; Brian). The badge's screens change in one way (Brian: "would it
   not be more efficient for the duplicated screens to be the same, docked and in flight?" ...
   "merge both"): **Status and Market are one screen each, docked and in flight**
   (`screens.draw_status`, `screens.draw_market`). Status is Elite's Commander Status; docked,
   its condition says DOCKED in the station's colour, a level row is added, then A: LAUNCH and
   the hints right under the rows (no equipment: Equip ship lists it). The docked Status no
   longer shows the government and economy / tech (System data has them); the hyperspace line
   is red when the target is beyond the fuel (was docked only). The market shows
   `screens.MARKET_ROWS` (7) goods docked and in flight (docked 6, in flight 8 before), its
   header and rows lower so "hold" is inside the round screen; docked it keeps the bar behind
   the good picked, the message and C / D. Inventory, the charts and System data were already
   shared. Tests changed to match (test_commander, test_keys). PC only: not yet on the badge.
   The CardputerZero host (`hosts/cardputerzero/`) and `fit_cz.py` are in its README.
   Then (Brian: "hangar and ship yard don't make use of the wide screen"): `config.wide` is a
   number, how many times wider than tall the host draws the 240 screens at most (0 on the
   badge; the CardputerZero 1.5, `fit_cz.MAX_ASPECT`). With it the Shipyard's pages and the
   Hangar put the ship turning on the left and the rest down the right
   (`Docked._wide_page`, `_ship_facts`, `_fitout(e, wide)`: shorter lines), and
   `_spin_ship` draws ships that much narrower so the stretch leaves them their shape.
   The local chart with config.wide (Brian: "the range should be round but the star field should
   fill out the sides"): `Chart` takes systems out to wide times further left and right
   (`_inside`: a box, not the circle) and draws everything wide times narrower (`_Cursor.kx`:
   dots, the range as a 48-point oval, the box, cursor and you-are-here), so the host's stretch
   leaves the range round; the cursor and distances are unchanged. The Pi gets it with --wide too.
   **Wide by default** (2026-11-28, Brian: "the wide screen should be for the pi and tufty" ...
   "wide should be on by default"). The fitting's shared part is `hosts/fit_core.py` (plain
   Python, MicroPython too: `is_hint` without `re`, `screen_key`, `fit` with an `aspect`,
   `fits`, `clear`, `nudges`, `Recorder` that stands in for a ctx, `replay` through any ctx,
   `Placer`); `hosts/pi/fit_pygame.py` uses its maths. The Pi: wide is the default (`--no-wide`
   turns it off). The Tufty (`host_tufty.WIDE`): whole-frame screens drawn into a Recorder,
   placed (aspect 4 / 3, its fonts keep their pixel sizes: `Ctx.measure`) and replayed, the
   hints in one row along the bottom; `config.wide` 4 / 3, so its charts, Shipyard and Hangar
   use the wide pages; build_tufty copies fit_core.py in. Not yet on the Tufty itself (tested
   on the sim_badgeware stand-ins only).
   **Release 0.7.0** (2026-11-28): builds 170-171 and the hosts since 0.6.0. The badge: one
   Status and one Market screen docked and in flight (170); in-flight menus on black, DEBUG
   pages 5 lines, long menus loop (171). The M5 CardputerZero (hosts/cardputerzero, in the Pi
   zip); wide screens on by default on the Pi (--no-wide) and the Tufty (hosts/fit_core.py);
   the 8BitDo Micro's own layout. make_release: the Pi zip carries hosts/fit_core.py and
   hosts/cardputerzero, and is started (pi_smoke) before anything is published.
   **Build 172** (2026-11-28, Brian: "tilt needs a test and setup screen. Think the cardputer
   has an IMU sensor as well"). TILT SETUP in Options (title and docked; wherever there is a tilt
   sensor): a live test (a circle for full tilt, one for the dead zone, a dot where tilt steers
   now, roll / pitch %) and FULL TILT (17-44 degrees), DEAD ZONE (3-12 degrees), SWAP AXES, TILT
   PITCH / TILT ROLL (flipped for tilt only; CONTROLS still flips all steering) and LEVEL: SET NOW;
   saved in options.json ("tilt_setup"). Tilt is now measured across the level pose's gravity
   (`_level_axes`, `_tilt_xy`), so the device can be held at any angle; flat, a badge's x and y as
   before (the badge's platform reads z too). The CardputerZero's BMI270 (iio, run_cz.Accel, on
   by default, --no-tilt) gives it STEER: TILT; `platform_pi.TILT` is the hook. On wide hosts the
   test's circle is drawn 1/config.wide as wide so it stays round. Tests: test_cz_tilt (new),
   test_app, test_leds, test_commander. PC only: not yet on the badge or the CardputerZero.
   Build 172 on the badge (Brian, 2026-11-28): TILT SETUP's dot was "left is up, right is down"
   with the IMU's x taken as across, so the badge's tilt had been turned a quarter all along;
   with `Platform.tilt_axes = (1, 1.0)` (y across) "dot goes the correct way", both ways. The
   CardputerZero's (1, -1.0) set from Brian's "tilt up is left"; its roll direction not yet
   confirmed. FULL TILT / DEAD ZONE a degree at a time (17-44 / 3-12); an all-zero first IMU
   read (seen on the badge right after start) isn't taken as level.
   **Release 0.7.1** (2026-11-28): build 172 and the hosts since 0.7.0. TILT SETUP (a live test,
   FULL TILT / DEAD ZONE a degree at a time, SWAP AXES, TILT PITCH / ROLL, LEVEL), tilt at any
   holding angle, the badge's tilt axes corrected and each device's in device.json; the
   CardputerZero's accelerometer and its key guide; the game pad guide (PAD_GUIDE.pdf) and
   --pad; the fitted title screen steady; README and README_PI for Windows and --duel.
   **Build 173** (2026-11-28, Brian: "22 badge link", "should there be an ip info sub menu"):
   the Pi and the CardputerZero play badges through a dongle, Brian's 2022 EMF badge (TiDAL)
   flashed with stock MicroPython 1.28 (its own 1.18 firmware has no espnow; full flash backup
   kept off the repo) running `tools/bridge/main.py` with a status page on its screen
   (`tools/bridge/tidal_screen.py`); `run.py --bridge DEVICE` (`hosts/pi/net_bridge.py`). The
   dongle hunts the badges' Wi-Fi channel (6, 1, 11, then the rest): a badge on a network is on
   its channel (Brian's: 6), not 1. The link's id is the dongle's radio address (MAC_ASK). The
   lobby's last line NETWORK INFO: the link (ESP-NOW, UDP or bridge), channel, Wi-Fi and IP,
   your id, who is heard; on a badge on Wi-Fi, C leaves it for channel 1. Dongle tried with
   Brian's badge (packets both ways, channel 6 found); NETWORK INFO tested on the PC only.
   **Build 174** (2026-11-28): the badge link is now text lines (">" / "<", address and packet in
   hex), so a 2024 badge's firmware prints can share the port and no byte is Ctrl-C;
   `--bridge` probes Espressif ports, then badges, for one that answers MAC_ASK. The 2024
   badge's side is its own app, ESP-NOW Link (`~/Code/espnow_link`, Brian: "the link app
   should be it own app", "a general tool"); the 2022 dongle's main.py speaks the same lines
   (not yet copied to it). The 2022 dongle was one-way: the Pi heard Brian's badge, the badge
   never heard the Pi (104 packets sent, no failures, same channel); cause not found.
   **Build 175** (2026-11-28, Brian: "pi version not connecting to local network at same
   time", "should the packets not have an uid for each player so the sender id does not matter
   including the badges", "and flag update required", "network info as a button option",
   "change here to lobby"): every packet on every link is in an envelope (`hosts/pi/envelope.py`;
   inline in `net_espnow.py`, no garbage): VERSION 0xA1, the sender's 6-byte player id, the
   game's packet. The id, not the radio address, says who sent it, so `--bridge --duel` relays
   packets unchanged (`hosts/pi/net_relay.py`: radio to network, network to radio, echoes
   dropped; one id, the link badge's; one relay a game). Players on another version (no
   envelope, or another VERSION) are skipped and flagged: UPDATE REQUIRED: n PLAYERS (older) or
   UPDATE REQUIRED: THIS ONE (newer heard), in the lobby (before its notice) and on NETWORK
   INFO. Every badge and computer needs build 175 to play together. Also: B opens NETWORK INFO
   from the lobby (B or F closes it); HERE: is LOBBY:; the badge-link desktop icon uses both
   links. Tested on the PC and over UDP on this Pi; not yet on badges.
   **Build 176** (2026-11-28, Brian: "check how hardcore flags effect the multi players, had to
   plug in a keebd to target the badges missles and on cardputer speed up is disabled, maybe r
   should be the ecm button", "i want manual ecm in multiplayer games, auto makes the missiles
   pointless"): a multiplayer flight was a practice one, so practice's HARDCORE gave it armed
   missiles (T on a keyboard) and manual docking. Now multiplayer is on standard rules
   (`_start_flight(duel=True)`) except the ECM, which duel.py keeps by hand. Hardcore's (and
   multiplayer's) manual ECM key is R, no longer E: E is speed up in every mode, which the
   CardputerZero needs (its + is awkward). R added to the keys the badge and the Pi pass on.
   Key guides changed to match.
   **Build 177** (2026-11-28, Brian: "add a 'return to lobby' option in the pause menu in multi
   player"): RETURN TO LOBBY in the pause menu during a multiplayer game (before QUIT TO TITLE):
   leaves the game (END to the others, who see HOST LEFT / LEFT) and goes to the MULTIPLAYER
   lobby instead of the title screen.
   **Release 0.8.0** (2026-11-28): builds 173-177. The badge link: the Pi and CardputerZero
   play badges through a 2024 badge running ESP-NOW Link (its own app, Corteil/tildagon-espnow-link)
   with --bridge, and --bridge --duel puts badges and computers in one game (this Pi relaying).
   A player id in every packet (the envelope) and UPDATE REQUIRED for another version: every
   player needs 0.8.0. NETWORK INFO (B in the lobby), RETURN TO LOBBY in the pause menu,
   multiplayer on standard rules with the ECM by hand, R the ECM key (E speed up everywhere).
   **Release 0.8.1** (2026-11-28, Brian: "windows pc - wifi status not seen"): NETWORK INFO's
   WI-FI line on Windows (netsh) and macOS (networksetup), asked every 10 s. No game change:
   0.8.0 and 0.8.1 play together (the envelope's version is the same).
   **Build 178** (2026-11-28, Brian: "plan for a server ... follow mode, plus over all
   window", "pi and pc only build", "also need to track misules"; plans/SPECTATOR.md):
   `hosts/pi/spectate.py`, the spectator's listener. Pi and PC only; nothing changes on the
   badges. It watches a game with no ship and never sends.
   - From HELLO, START, POSE, STATE, NPCS, KILLED, MISSILE and GONE it has: the games,
     the roster, every player (carried on between poses), the pirates, the scores (counted
     from the poses in a duel), the convoy, the station and the rings.
   - It also has a kill feed and the explosions, and handles players leaving and the host
     ending the game. A late arrival has the roster within a second.
   - Missiles: it flies its own copy of each with the game's homing. On the pretend radio
     the copy stays within ~50 units of the real one, at a still target and a turning one.
   - No views yet: hosts/pi/tests/test_pi_spectate.py.
   **Build 179** (2026-11-28): the spectator's window, `hosts/pi/spectate_view.py`, opened by
   `run.py --spectate` with `--duel` and/or `--bridge` (it needs one). Pi and PC only.
   - FOLLOW: a camera behind and above a player, at the game's chase-view spot
     (`cockpit.CHASE_BACK`, `CHASE_UP`). It's eased, so 15 poses a second don't jitter.
     1-4 picks a player, left / right steps through them, F11 is full screen, Esc or F
     leaves.
   - Drawn with the game's own `cockpit._draw_world` on a Game of its own, whose anchor is
     the camera. It shows the players in their paint or team colours with their names, the
     pirates, the missiles, the rings, the convoy and the stations. Stardust is fixed in the
     world so motion shows. Lasers (twin beams) and explosions are drawn here in the world.
   - On screen: FOLLOWING <name>, the mode and match time, the kill feed (top right), each
     player's key, name and score along the bottom, and a waiting screen listing the games
     until one flies (and after it ends).
   - A FOLLOW frame at 960x540 draws in ~3 ms on this Pi.
   - `run.py`: `radio_maker()` (the link for --bridge / --duel) shared by the game and the
     spectator.
   - Tests: `hosts/pi/tests/test_pi_spectate_view.py` (headless); the pretend radio is
     `spectate_rig.py`, shared with test_pi_spectate.
   **Build 180a** (2026-12-01): the spectator's polish (smooth motion, game-style
   explosions, twin beams meeting ahead, lower camera, 60 fps, the link's keepalive) and the
   Esc guard: in full screen Esc goes back to a window; in a window Esc twice within 2 s
   leaves ("PRESS ESC AGAIN TO LEAVE"); F no longer quits.
   **Build 181** (2026-12-01, Brian: "a multiplayer menu with options for switch on/off badge
   connections in the raspberry pi build"): the lobby has a line for each link a host offers.
   On the Pi (`hosts/pi/links_pi.py`) these are BADGES (ESP-NOW Link, --bridge) and NETWORK
   (UDP, --duel). C or left / right switches one, and the link is opened again (both: relayed).
   The last one on stays on; a link that won't open switches back and says why. The flags set
   the start. Nothing on the badge (its radio has no rows).
   **Build 182** (2026-12-01, Brian: "time limits, number of lives, number of rounds, when a
   game finishes it should return to the lobby", "a party mode ... asks for their name, and
   ship and laser colours", "the colours ... the rainbow plus white"). **New message
   version (envelope 0xA2): every badge needs this build; older ones show UPDATE REQUIRED.**
   - TIME, LIVES and ROUNDS on the HOSTING page for every mode, kept per kind of mode
     (`duel.mode_kind`: duel, fights, stations, convoys). TIME: OFF / 3 / 5 / 10 MIN for the
     fights (most kills or flags wins, level = DRAW), the station's 2 / 3 / 5 MIN, the
     convoy's trip 1:30 / 2:30 / 4:00 (the same way, faster or slower). LIVES: UNLIMITED / 1 /
     2 / 3 / 5 in every mode: out of lives, out of that match; the last player or team left
     wins; all the defenders out, the convoy or station is lost. ROUNDS: 1 / 3 / 5 /
     UNLIMITED matches; after the last, GAME OVER with the game's score (FINAL_FOR 12 s),
     then everyone back in the lobby, which says who won ("ANN WON 2-1").
   - DUEL is scored by the host like the other modes (KILLED, STATE); LIVES 1 by default, so
     one kill ends a match ("ROUND 2" after). No more C for the next round.
   - HELLO and START carry ROUNDS and the sender's laser colour; STATE carries matches won and
     FINAL. The spectator reads them (and counts a duel from KILLED / STATE now).
   - PLAYER page: NAME, SHIP and LASER colour (the rainbow plus white; laser also STANDARD,
     by laser type, others see enemy orange). The lobby's PLAYER line opens it any time.
     (Party mode was first an Options switch; build 183 moved it to the HOSTING page.)
     The laser colour is remembered (options.json).
     Others' lasers are drawn in their colour (`Obj.beam_rgb`), yours too (`Game.laser_rgb`).
   - Paint: PURPLE is now VIOLET, and INDIGO was added last (saved paint numbers keep their
     colour); the Repair Shop has nine swatches.
   - Tests: test_duel (links, PLAYER, party), test_duel_combat (rounds, game over, TIME,
     DRAW), test_multiplayer (LIVES, TIME, convoy trip, ROUNDS 1), hosts/pi test_pi_links.
     **PC only: not yet on a badge.**
   **Build 183** (2026-12-01, Brian: "party mode should in the host menu", "the defenders in
   the games should be blue"):
   - PARTY: ON / OFF is the HOSTING page's last line (every mode), sent to the guests (team
     set-up byte, `duel.PARTY` 32). Switched on, the host's PLAYER page opens, fresh. A guest
     joining a party host gets the PLAYER page once, fresh (name blank, ship red, laser
     STANDARD); START while on it flies with what they have. After a party game's GAME OVER
     everyone gets the PLAYER page again (the next players). B on the JOINING page opens
     PLAYER too. Options > PARTY MODE is gone.
   - The raids' defenders are blue by default (`DEFEND_COLOUR` 1), raiders red; the host can
     still switch it.
   **Build 180** (2026-12-01, Brian: "finish phase 1"; plans/SPECTATOR.md): the rest of the
   spectator's phase 1, Pi and PC only (`hosts/pi/spectate_panes.py`, `spectate_view.View`).
   - OVERALL: an orbiting 3D camera (`Orbit`) round the players' middle, far enough out to
     keep them all in frame (zooms out at once, in slowly), no stardust. M: the map instead
     (`Map`): top-down arrows in each player's colour with 4 s trails, pirates grey, rings,
     the convoy's route, the station, missiles, kills as growing rings; its box eases.
   - Scoreboard (`score_lines`): mode, match / round of ROUNDS, time left (or HOLD), team
     score, each player's score, lives, matches won, flag, DOWN / LOST; matches won by team;
     convoy or station energy, shield, DOCKED; MATCH / GAME OVER; the feed under it.
   - Layouts (L): MAIN (the main view, players along the bottom, feed), STRIP (the main view
     plus each player's FOLLOW and the scores down the side), GRID (four FOLLOW panes, the
     map, the scores). Small panes keep text readable (`TEXT_MIN`). A GRID frame ~8 ms here.
   - Director (`Director`, on at the start; A toggles; 1-4, left / right and O turn it off):
     a kill follows the victim 3 s, then a flag carrier, a fight (firing at someone within
     3000), the convoy or station under attack (OVERALL), else OVERALL; holds 3 s at least,
     10 s at most on a player (then OVERALL, that player rests 5 s).
   - Keys O, M, L, A; a game pad: A director, B overall, X map, Y layout, d-pad / shoulders
     players, START full screen, BACK / guide Esc.
   - Tests: test_pi_spectate_view (orbit keeps all four in frame, map arrows, scoreboard,
     layouts' panes drawn, director kill / fight / DIR_MAX, keys, pad map).
   **Build 184** (2026-12-01, Brian: "start phase 2 build in badge support"; "The spectator
   should host the game, server setup on first screen, on one, lobby on the other. When game
   started switches to spectator mode. Server has option to end match and return to lobby.
   Players have a count down for the start of the game across their screens").
   **New message version (envelope 0xA3): every badge needs this build.**
   - Badges (duel.py): a host with no ship. HELLO role SERVER (4) in the lobby; the team
     set-up byte's SERVED (64) in every HELLO and START; guests field 4 ids (24 bytes). In a
     server's game the guests are slots 0-3 and the server is SERVER_SLOT (4), heard but
     with no ship (in by_id, not the roster). "Slot 0 is the host" became `hslot` /
     `hosting()`; `seat()` (1, or 0 for a server) in the lobby's places, teams and party.
     The server ending the game: "SERVER ENDED THE GAME" (or SERVER LOST after 10 s quiet).
   - COUNTDOWN 3 s before every match (new game and each new match), every mode, host or
     server: ships held at their starts (ace gives no controls, `Duel.frozen()`), "3", "2",
     "1" then "GO!" on screen; the match clock and the host's pirates wait.
   - Pi (`hosts/pi/server.py`): `Server` hosts with `duel.Duel(is_server=True)` and a Game
     of its own (its ship parked at SERVER_PARK, invulnerable, no POSE sent; pirates go for
     the players or the convoy). `Tee`: one link, two readers (server, spectator); the
     server's own packets go to the spectator too.
   - `hosts/pi/server_view.py` (run.py --spectate): SERVER SETUP (HOSTING, MODE and the
     badges' host settings but their own team) | LOBBY (joined with teams, who is about,
     other games, W watches one); Enter starts; then spectate_view.View with the countdown
     over it; E twice ends the game. `--spectate --bridge` without a link badge falls back
     to the network. Shortcut renamed "AC: Server / Watch" (now --bridge --duel).
   - The spectator reads server games (slots 0-3, STATE / NPCS from the server's slot) and
     no longer takes a JOIN sent before START as leaving.
   - Tests: hosts/pi/tests/test_pi_server.py (four badges join, slots, no server pose,
     scoring, pirates, GAME OVER, end game, countdown, the window); the other multiplayer
     tests run with COUNTDOWN 0. **PC only: not yet on a badge.**
   - Size on the badge: duel.mpy 34,614 -> 35,677 bytes, ace.mpy 55,702 -> 55,716 (~1 KB).
   **Build 185** (2026-12-01, Brian: "Should [show] sides in the server lobby"; "Players should
   start at 1, server at zero, so number of players could be increased"):
   - The server is slot 0, as any host, with no ship (`Duel.served`); its players are 1-4
     (`hslot` is always 0 again; SERVER_SLOT = 0). A server's game's players start where a
     host's 0-3 would.
   - Every per-slot table and packet field is `MAX_SLOTS` (= MAX_PLAYERS + 1) long: HELLO's
     teams and guests (6 x MAX_PLAYERS bytes), STATE's scores and matches won (formats built
     from the constants), scores, wins, lives. Raising MAX_PLAYERS raises them all.
   - Shown numbers: a server's players 1-4 (`Spectator.number`); spectator keys 1-9 follow.
   - The server lobby lists the joined players by side (RED / BLUE, or a raid's colour and
     DEFEND / RAID) with how many each side has; drawn sides wait for the start.
   - Fixes: the spectator found a server's game's host in roster[0] (now by id), and a
     server's team game couldn't start (its teams were read from slot 0).
   - Same envelope (0xA3: build 184 never went on a badge). duel.mpy 35844 bytes.
   **Build 186** (2026-12-01, Brian asked how many players the Pi version could handle, then
   "Yes" to a fake-player tool; no badge plugged in, so measured between programs on this Pi):
   - `hosts/pi/fakes.py`: N fake players, each duel.Duel + a Game (the badges' own code)
     flown by a pilot (the nearest enemy rolled to the top, nose pulled up, fire in a 0.06 rad
     cone within 3000; each pilot its own touch 0.7-1.3 and slowing in hard turns, or two
     fakes loop round each other for ever). UDP: a socket each; `--bridge`: one link badge
     shared (Mux, an envelope id each). `--join NAME`, `--host MODE` (the first fake hosts and
     starts at `--start-at`), `--seconds`, a report every 5 s (packets out / in, loop time,
     states, the host's scores).
   - The player count is a host setting: `config.max_players` (4; the badges keep it), read
     by duel.py as MAX_PLAYERS; MODE_MAX follows it. run.py and fakes.py `--players N`:
     every computer in one game must use the same N (the packets' sizes follow it).
   - Start places for more players: free for all round the circle in max(4, N) places; a
     team's side by side -500, 500, -1500, 1500, -2500...; co-op likewise. 4 players start
     exactly where they did.
   - Measured on this Pi 5 (UDP on the loopback/broadcast, one process): 8 players fly and
     score (2 ms a frame for all eight fakes, each hears ~117 packets a second); 16 players
     fly (~7 ms for all sixteen, ~243 packets a second each). HELLO with the envelope is 99
     bytes at 8 players, 155 at 16; ESP-NOW's 250 is reached at 30. **The badges' own
     limit is not measured** (frame time and radio loss at 8 or more need a badge).
   - Tests: hosts/pi/tests/test_pi_fakes.py (the pilot aims and fires; four fakes join a
     server, fight, GAME OVER, rejoin; a fake host starts its game).
   - duel.mpy 35,894 bytes.
   **Build 187** (2026-12-02, Brian: "i did not get any kills, want to make sure that not a
   bug", then "both": freeze on MATCH OVER, and prove the link limit):
   - MATCH OVER holds everyone, as the countdown does: `Duel.frozen()` covers the result
     screen (ace gives no controls), speed 0, guns quiet; held ships come to no harm (HIT
     ignored, the Game's god flag while held for pirates, missiles and ramming, the
     cheat's own setting put back after, `_hold`).
   - fakes.py `--verbose` (every hit a fake takes, every kill the host scores) and, over the
     link badge, packets a second sent to the radio and heard from badges.
   - Badge tests (Brian playing on 7c4fad, the link on 64e83372252c): the 4-player rerun
     scored as it should (the badge "TEST" won match 1 with 10 kills; its own screen said
     YOU DESTROYED x12, YOU WIN, YOUR KILLS 10). The 8-player run's 0 kills: the badge's
     packets hardly reached the Pi (under one a second, even in the lobby), so the fakes never
     heard its hits and the host dropped it after 10 s. Cause, from ESP-NOW Link's code: it
     reads USB a byte at a time in Python until none are left, and the Pi's hex lines were
     ~6,000-10,000 bytes a second, so the radio-to-USB side starved. 4 players (~4,000 bytes a
     second) got through. Not the game's scoring.
   ESP-NOW Link 0.1.2 (its own repo, branch usb-lines, 2026-12-02): reads whole USB lines
   (readline, measured on a badge 7.2 us a byte against 27) and shares each pass (24 lines
   from USB, 32 packets from the radio). Rerun of 8 players through it, on 64e83372252c: the
   badge's packets at the Pi 12-16 a second (under 1 before), 143 hits and 12 kills by the
   badge counted; the badge ran ~79 ms a frame. The next limit: the link sends ~73 packets a
   second to the radio (7 fakes want ~105), so fakes updated ~10 times a second.
   **Build 188** (2026-12-02, Brian: "in the server app the ships are visible through each
   other"): `cockpit.SOLID_SHIPS` (off: the badge, which saves the fill) fills each ship black
   under its lines, so a nearer ship hides a farther one (objects are drawn far to near); the
   Pi's spectator and server turn it on. Test: a ship in front of another hides its lines.
   **Build 189** (2026-12-02, Brian: "the star fields should cover the whole of their view, and
   the strip the ship views should be 4:3 ratio like an old tv"): the spectator's views have a
   sky: 1,500 distant stars all round (directions only: turning moves them, flying doesn't),
   drawn as stardust, in FOLLOW, OVERALL and every pane, besides the nearby stardust. STRIP:
   four 4:3 player views down the right, the scores over the main view's right side. FOLLOW
   ~4 ms, GRID ~12 ms a frame here.
   **Build 190** (2026-12-02, Brian: "in the matches with round the it should be round 1, round
   2 .... not match 1, match 2"): every mode says ROUND on screen (ROUND 2 at the start,
   "ROUND 1 OF 3: NEXT IN", "ROUND DRAWN", "... WIN THE ROUND", ROUND OVER), and so do
   the spectator's feed and scoreboard. (Inside the code it is still `match`.)
   **Build 191** (2026-12-02, Brian: "the round x of x: done does not need done"): the result
   line reads "ROUND 1 OF 3: NEXT IN 10".
   **Build 192** (2026-12-02, Brian: "the server screens can use HD gfxs", then "also for the
   normal game as well"): `run.py --hd` (a flag, in all three shortcuts now): `Ctx.hd` draws at
   the screen's own pixels: anti-aliased lines 1 px at 540p, 2 at 1080p (`HD_LINE_K` 0.3 per
   canvas point), filled shapes with smooth edges, dots (stars, stardust, sparks) as fine
   points; text was already smooth. For the game (both layouts), the server and the
   spectator. Drawing cost about the same (FOLLOW ~5 ms, GRID ~12 ms).
   **Build 193** (2026-12-02, Brian: "I have a m5stack atoms3 lite to use as a usb serial to esp
   now bridge"): `tools/bridge/main.py` runs on the AtomS3 Lite (ESP32_GENERIC_S3). Copied with
   `atoms3_led.py` instead of `tidal_screen.py`, it uses the Atom's button (GPIO41) to not
   start, and its RGB LED (GPIO35) for the state: blue blinking hunting, green badges heard
   (brighter while the computer talks), a white flicker per packet, red after a refused send.
   Any line from the computer (INFO_ASK too) now counts as it talking, on the 2022 badge's
   screen as well. Setup steps in `atoms3_led.py`. The Pi's `--bridge` needs no change (the
   Atom's USB is Espressif's, 0x303A). Checked on a PC only (stand-ins for the radio, LED and
   USB; compiled with MicroPython 1.21's mpy-cross); not yet on an Atom.
   **Build 194** (2026-12-02, Brian: "apply the 0.1.2 fix to the bridge"): `tools/bridge/main.py`
   takes ESP-NOW Link 0.1.2's fix (Corteil/tildagon-espnow-link, branch usb-lines): USB read a
   whole line at a time (`readline`, not a byte at a time until empty), and each pass shares
   the loop: at most `RADIO_MAX` (32) packets from the radio to USB and `USB_LINES` (24) lines
   from USB to the radio; lines over `LINE_MAX` (600) are skipped. So the 8-player load
   (~10 KB/s of lines from the Pi) can't starve the badges' packets on the 2022 badge or the
   AtomS3 Lite. Checked on a PC only (stand-ins: 40 packets and 30 lines queued went 32 / 24,
   then 8 / 8; compiled with MicroPython 1.21's mpy-cross); not yet measured on a device.
   **Builds 193 / 194: the dongle moved** (2026-12-02) to Corteil/espnow-bridge (`dongle/`,
   on that repo's library: `radio`, `pump`, protocol 1), which supersedes `tools/bridge/` here.
   Its first run on Brian's AtomS3 Lite (MicroPython v1.29.0), with badge 7c4fad: the duel with
   `hosts/pi/run.py --bridge` worked (both saw each other, hits counted, NETWORK INFO showed
   the channel), the LED as described above. 8 players (7 fakes, `fakes.py -n 7 --players 8`,
   the badge hosting FREE FOR ALL with `config.max_players = 8`, 300 s): 111 sends a second
   to the radio (0.1.2: ~73, its limit), 0 refused, no lines lost; the badge's packets at the
   Pi 14 a second (0.1.2: 12-16); the badge's 10 kills. Once, the Pi's write to the Atom
   timed out (`net_bridge.py`'s 50 ms `write_timeout`, warned once): nothing lost.
   Details: espnow-bridge's CLAUDE.md, "Confirmed on devices".
   **Build 195** (2026-12-02, Brian: "the ai ships are clumping, they don't avoid each other"):
   fakes.py's pilot breaks off: any ship (a friend too) nearer than `BREAK_R` (600; ramming is
   ~200) and it turns away from it flat out, not firing, until it is `BREAK_END` (1500) off
   (the Fake's `mem` keeps which ship). Measured here (4 fakes on a server, 3 x 60 s, pretend
   radio): each fake's nearest ship median 235 -> 1734, under 300 in 54% -> 7% of frames;
   kills 46 -> 21 (before, many were close-range and ramming). Tests: an enemy 300 ahead
   (away, no fire), away until BREAK_END then hunting, a friend too; the nose test stops at
   BREAK_R. Not yet watched with a badge in the game.
   **Build 196** (2026-12-02, Brian: "yes, start parts 1 and 2", espnow-bridge's step 3):
   - `hosts/pi/net_bridge.py` is espnow-bridge's `host.Link` (library 0.1.1, a copy in
     `hosts/pi/espnow_bridge/`: `tools/vendor.py hosts/pi --host --no-device`) plus the game's
     parts: the envelope, the version check, NETWORK INFO. Same interface (id, send, send_raw,
     recv, recv_raw, net_info, version_issues, stop_dongle, close). New from the library: a
     bridge that restarts (a badge reset, ESP-NOW Link started again) is opened again by name
     (NETWORK INFO says LINK RESTARTING: WAITING meanwhile), and a link at its REPL echoing our
     ">" lines isn't read as packets (only "<" lines are taken).
   - `tools/bridge/` is a pointer (README.md) to Corteil/espnow-bridge, whose `dongle/`
     replaced it; run.py's and run_cz.py's `--bridge` help say so.
   - Tests: test_pi_bridge's pretend dongle sends "<" lines (as real bridges do; the old
     reader took both); new: an echoed ">" line skipped, NETWORK INFO while restarting, and
     `vendor.py --check` against an espnow-bridge checkout beside this one. tests/run_all.py
     passes. On devices (no game yet): `net_bridge.Link` on the AtomS3 and on ESP-NOW Link
     0.2.0 (64e833721138) gives the address, protocol 1 and the NETWORK INFO lines; `auto`
     finds the Atom first.
   **Build 197** (2026-12-02, Brian: "carry on", espnow-bridge's step 3, the last part):
   `net_espnow.py`'s Link is espnow-bridge's `radio.Link` (a copy in `espnow_bridge/`:
   espnow-bridge's `tools/vendor.py .`; tests/test_net_espnow.py checks it) plus the game's
   parts: the envelope made once for send, the player id from it in recv (a loop, not the
   recursion), other versions noted, NETWORK INFO. The radio code was the same already
   (radio.py came from this file), so nothing about the radio changes.
   - Measured first, as this file says (garbage, build 108): on badge 7c4fad, from the REPL,
     both compiled with the badge's mpy-cross, 10,000 recv() calls each with game-shaped
     packets arriving at 100 a second (the Pi through espnow-bridge's AtomS3), ~3,800 read:
     old 332 us a call, 39.8 bytes of garbage a call (104.8 a packet read); new 341 us,
     39.9 bytes (104.5). The same garbage; +9 us a call is within the noise (the warm-up
     runs went the other way). (The ~105 bytes a packet is the envelope's, in both: one
     to look at another day.)
   - The build takes the one folder: `build_mpy.py` (LIB: files under espnow_bridge/, its
     __init__.py kept as source; --copy makes the folder and checks sizes there),
     make_release.py checks espnow_bridge/radio.mpy is in the badge build, build_tufty.py
     leaves it out (no ESP-NOW there). `.gitattributes`: pump.py and protocol.py stay in
     the repo (for vendor.py --check) but out of releases (the badge uses only radio).
   - test_pi_relay loads net_espnow.py in a package rooted at the repo (its relative import).
     tests/run_all.py passes.
   **Build 198** (2026-12-02, Brian: "trim the envelope garbage"): `net_espnow.recv()` makes
   no garbage. Where it came from (read in the firmware's modespnow.c and espnow.py, then
   measured): `stats()` makes a 5-item tuple (32 bytes) and was called on every empty read
   (each frame ends with one); `open_env` made a memoryview and a slice of it (16 + 16) and
   the result a tuple (16) for every packet. `irecv()` itself makes none (its buffer and the
   peer table's addresses are reused).
   - espnow-bridge 0.1.2 `radio.recv`: `any()` first (no allocation); `stats()` only when
     something is in the buffer, still reading only whole packets (build 161).
   - `net_espnow.recv`: the view past the envelope is made once per packet length and kept
     (the radio's buffer is `espnow.ESPNow._data[1]`, the same bytearray every time, its
     memory never moving; another buffer clears the views); the pair is one reused list
     (duel._hear reads each packet at once and copies what it keeps). `open_env` stays for
     the version notes (and test_pi_relay).
   - Measured on badge 7c4fad (old = build 197, both compiled, alternating in one script):
     garbage per empty read 32 bytes -> 0; with packets at 100 a second ~33 bytes a call ->
     ~2-10 bytes a packet (a `stats()` when packets wait). Time: new faster in every pair
     (idle 44-493 against 1720-1865 us a call): on that badge's big heap (~1.9 MB after the
     game) each allocation is slow, a `stats()` ~1.2 ms. The times wander from run to run
     (not understood); `gc.disable()` for long loops made every allocation slower still,
     so timings there were taken with gc on.
   - Tests: test_net_espnow: empty reads ask no `stats()`; the same buffer and length give
     the same view; the pair is reused; another buffer gets its own view. run_all passes.
   - Played on 7c4fad against the Pi through the AtomS3 (`run.py --bridge`): a duel, "seems
     fine" (Brian).
   **Build 199** (2026-12-02, Brian: "when changing view, the yellow messages saying left
   view, right view are not required"): `Game.set_view` no longer calls `say()`, so a view
   change flashes no yellow message; the grey "LEFT VIEW" etc. label at the top while not
   looking ahead stays. test_views checks no message is set. run_all passes.
   **Build 200** (2026-12-02, Brian: "does ecm have a set range? if not it should, also when
   a missile is in range for the ecm there should be a warning"): the automatic ECM fired at
   `ECM_RANGE` (2500) but then destroyed every enemy missile in space, and the ECM key
   (Hardcore, duels) had no range at all. Now both reach only missiles within `ECM_RANGE`
   (`Game._in_ecm_range`). With the ECM by hand and one fitted, an enemy missile inside the
   range shows "MISSILE IN ECM RANGE" (kept up while it's there) and beeps once as it comes in
   (`Obj.ecm_warned`). The automatic ECM needs no warning (it fires at once: "ECM").
   - At 1100 units a second a missile is ~2 s from the edge of the range to a hit.
   - Duels launch inside the range, so the warning replaces "INCOMING MISSILE" at once
     (test_duel_combat accepts either). test_hardcore: near missile warned + destroyed, far one
     kept, one beep, no warning without an ECM, automatic ECM range. run_all passes.
   **Release 0.10.0 fix** (2026-12-02): `tools/make_release.py` copied `build_mpy.release_files()`
   flat into the Pi zip, so `espnow_bridge/__init__.py` (build 197) wrote over the game's
   `__init__.py` and the zip didn't start (pi_smoke caught it); and `commit_release` copied the
   badge build's top level with `copy2`, which can't copy the `espnow_bridge/` folder. Both keep
   folders now.
   **Build 201** (2026-12-03, Brian: "on the Pi, switching between full screen and window mode
   the text is at the top of the screen in full screen"): the Pi's `--wide` fitter
   (`hosts/pi/fit_pygame.Fitter`) remembered each whole-frame screen's placement (spread and top,
   in pixels) by the screen alone. A placement made for the window still "fit" the full screen,
   and placements only ever move closer together, so after F11 (or making the window bigger) the
   page stayed in the window's top part. Each placement is now kept per window size
   (`(key, hints, W, area)`). Pi host only; the badge and the Tufty (`fit_core`, a fixed screen)
   are unchanged. test_pi_wide: the title screen in the window, then 1920 x 1080, uses the whole
   height (failed before: rows 4-492 of 1080), and back.
   **Build 202** (2026-12-03, Brian: "I should be able to change all settings for the game in a
   single menu"; plan agreed in `plans/MENUS.md`): **OPTIONS, one menu with pages**, the same from the
   title screen, docked (C on Status, `=`) and the pause menu (its SETTINGS line renamed OPTIONS).
   `optmenu.py` keeps the place (`Menu`); `ace._opt_lines(page)` gives each page's lines as
   `(label, why)`, why None if it can change here, else drawn faded (`cockpit.menu_lines(faded=)`)
   with the reason under the list; C on a faded line says why and changes nothing. Pages: GAME
   (the commander's LEVEL and HARDCORE, faded: fixed at NEW COMMANDER, only DEBUG changes them;
   PRACTICE LEVEL, changing a practice flight at once with `Game.set_level`; PRACTICE HARDCORE, faded
   in any flight; DATA, the title screen only), COMMANDER (SAVE COMMANDER in Hardcore docked, NAME
   now in flight too, DOCKING, CONSTRICTOR; faded in practice and multiplayer flights), CONTROLS
   (STEER / CONTROLS / TILT SETUP, now in flight too but not multiplayer's, or PITCH; TEXT ENTRY;
   GAMEPAD, moved from DEBUG), SOUND & LIGHTS, DISPLAY (FRAME TIME, moved from DEBUG and saved as
   options.json "frame_time"; a host's own lines from `platform.settings()`: the Pi's LAYOUT, FULL
   SCREEN and **HD** (new: `run.Host.toggle_hd`, kept in pi.json "hd"; `--hd` is for one run), none on
   the CardputerZero), MULTIPLAYER (PLAYER, the lobby's page, coming back to OPTIONS; NAMES) and
   DEBUG (moved off the pause menu). The game mode is still chosen only on the title screen (Brian).
   VIEW stays on the pause menu (Brian). Docked OPTIONS: left / right now change a line (they used
   to change tab); E / B, A and the number row work as on any tab. The Tufty without its Pad has
   OPTIONS on its title (one page: practice's level and HARDCORE, PITCH, sound, LEDS). The fitted
   screens (fit_core.screen_key) key OPTIONS by page. New test: test_options (own content); updated
   test_hardcore, test_views, test_keys, test_bench, the Pi's, the Tufty's; test_app, test_commander,
   test_find, test_leds, test_missions and render.py updated by reading only (they need Elite's files).
   **Build 203** (2026-12-03, Brian: spectator lasers, "the missile lock should only change green
   when the target is in range and after the set lock time", practice waves, "in the multiplayer
   games before the round/match starts all weapons and targeting should be disabled"):
   - Spectator (`hosts/pi/spectate_view.py`): the followed player's laser is one beam from the
     centre of the ship's front (`bp.front`), not twin beams from the wings meeting ahead
     (BEAM_MEET / BEAM_WING gone). The pose packet has only FIRING, not the view, so it is always
     the front. Others' beams as before (from the gun vertex).
   - Laser ranges (asked, unchanged): yours `LASER_RANGE` 14,000 (= DESPAWN: anything about, as
     Elite's HITCH); an enemy's only within `ENEMY_REACH` 8,192 along each of x, y, z.
   - Missile lock: the time in the sights counts as before, but `locked` (green) needs it and the
     target within `MISSILE_RANGE` 10,000 (= RADAR_RANGE; the missile flies 1,700 a second for
     8 s), worked out each frame: green at once on coming into range, red again on leaving it.
     A missile out of range says "OUT OF RANGE" (not yet LOCK_TIME: "NO LOCK"); auto_missile
     waits too.
   - Combat practice (`Game._clear_wave`, practice only: `net` None): a wave cleared removes the
     pirates still about and their missiles (no score, no explosion; canisters stay), and the
     next wave comes after the `WAVE_WAIT` (5 s) countdown with or without upgrades (without, it
     used to carry straight on).
   - Multiplayer: `Game.weapons_off`, set each frame by `duel._hold` while `frozen()` (the
     countdown and MATCH OVER): no lock or targeting, no laser or missile, no ECM, arming or
     energy bomb, and the pirates don't fire. From GO the usual rules (LOCK_TIME, range).
   - Tests: test_lock_waves (new, own content), test_duel_combat (the countdown). PC only: not
     yet on a badge.
   - On the badge 7c4fad and the Pi (2026-12-03): builds 201-207 tested by Brian, no errors in
     the log; a three-round duel with the Pi as host. Brian: `MISSILE_RANGE` 10,000 "is fine";
     player against player on the Pis "works great".
   **Build 204** (2026-12-03, Brian: "make the serial test only on real hardware or fake a serial
   port for test"): test_pi_bridge already played the dongle on a pty, but opened it with pyserial;
   without pyserial (a cloud container) `Link` raised in its constructor while the dongle thread
   waited on the pty for ever, so the test hung (and run_all with it). Now the pty goes to the Link
   as `PtyPort` (write, read, in_waiting by FIONREAD, reset_input_buffer, close: what the Link uses
   of a pyserial Serial, through its `ser=`), so it needs no hardware and no pyserial (0.4 s); the
   dongle thread is a daemon and `faulthandler.dump_traceback_later(60, exit=True)` fails a hang
   with where it was. `tests/run_all.py` runs each file with a `TIMEOUT` of 600 s: one that runs
   over is stopped and reported FAILED, and the run goes on. The real pyserial path (opening a
   named port) is still tried only with a device, by `run.py --bridge`.
   **Build 205** (2026-12-03, Brian: "make the countdown on multi player in the centre and
   large"): `cockpit.draw_countdown` draws duel's 3, 2, 1 (`COUNT_SIZE` 72) and GO! (`GO_SIZE`
   52) in the middle of the view, yellow with a black shadow, instead of on the message line
   (the countdown still says them with `g.say`: the drawing picks them out by the duel's
   `count_t`, and GO! by name). Used by the badge's HUD (`draw_hud`), the Pi's and the Tufty's
   dashboards (their views are centred on 0, 0). The Tufty's largest font is ~28 px, so there it
   is as big as its fonts go. The server's own screen already drew it large. test_duel_combat
   checks size and place, and that other messages stay on the message line. PC only.
   **Build 206** (2026-12-03, Brian: "there should be 1st, 3rd views selectable for the players
   and the players select keys up to 8 players"): the spectator (and the server, which uses its
   views):
   - V (or the pad's D-pad up / down) switches every follow view between 3rd person (behind the
     ship, as before) and 1st person (`Camera.cockpit`: at the player's ship, on its axes, not
     eased). From the cockpit its own ship isn't drawn, its lasers are the game's twin beams to
     the crosshair (`g.beam`, their laser colour) and the game's crosshair is drawn; others'
     beams as before. The main view's caption says COCKPIT: name (FOLLOWING: name behind).
   - Keys 1-8 pick players 1-8 (was 1-9 in the code, 1-4 in the hints). STRIP and GRID show up
     to `MAX_PANES` 8 player panes: the strip's get smaller past four, the grid goes 4 x 2. Eight
     players need `--players 8` on every computer (the badges take four).
   - test_pi_spectate_view: the cockpit camera, no own ship, the twin beams, the panes, keys 1-8,
     8-player STRIP and GRID. PC only.
   **Build 207** (2026-12-03, Brian: "build replays, record on a key press, with video export"):
   `hosts/pi/replay.py`.
   - Recording: `spectate_view.View` puts a `Recorder` round the spectator's link (not for a
     replay: `record=False`). R starts, R again stops and saves `match_YYYYMMDD_HHMMSS.acr` (`_2`
     and on if one is there) in `~/Videos/Ace Commander/`; REC m:ss blinks at the top while it
     records, SAVED name after. Closing the window saves one under way (`loop` calls the view's
     `finish`; the server's ServerApp passes it on). The views' clock (`tick(dt)`) times the
     packets, so a replay steps the same. A recording started mid-game opens with everyone's
     last START and HELLO and the host's last STATE at 0, so the spectator has the roster at once.
   - The file: MAGIC, a JSON header (format 1, envelope version, `duel.MAX_PLAYERS`, when), then
     per packet ms, sender id, length, bytes. Another envelope version or player count is
     refused ("recorded by another version"): the packets' layout depends on both. Measured on
     the PC test: 3.1 KB a second with four players (~1 MB for 5 minutes).
   - Playing back: `run.py --replay [FILE]` (newest without FILE): `Player` feeds a `ReplayLink`
     into a fresh Spectator and View (every view as live: 1-8, V, O, M, L, A). Space pauses,
     - / = speed (0.25x to 8x, run in 1/60 s steps so fast plays the same game), , / . seek 10 s
     (back: from the start again, undrawn, the view's choices kept), Home, a bar along the bottom.
     Missiles and explosions are worked out again, so details can differ from live.
   - Video: E in a replay (progress on screen, Esc stops), or `--replay FILE --export [OUT]` with no
     window: the views drawn off screen at 1280 x 720, 30 fps, piped to ffmpeg (libx264, yuv420p).
     No ffmpeg: says "sudo apt install ffmpeg". A stopped export leaves no file.
   - test_pi_replay (new): record mid-game, save, load, the replay's roster, positions within 60
     of live at the end, the kill in the feed, pause, speeds, seeks, the end, refusals, saving on
     close, video length (ffprobe), run.py --replay / --export. PC only: not yet on the Pi.
   **Build 208** (2026-12-04, Brian: results for every mode on the Pi server: "kill table, kills to
   death ratio, elite ratings for the match, badges like golden eye 64 ... sitting duck, cannon
   fodder, missile magnet"; plan `plans/MULTIPLAYER_EXTRAS.md`, Build A): server only, no
   protocol or badge change.
   - `hosts/pi/tally.py` (new): a `Tally` per round, summed into the game's (`add`). The spectator
     feeds it from what it already hears: KILLED (kills, deaths, crashes = by NOBODY, pirates =
     NPC_SRC, SITTING DUCK = destroyed at pose speed <= `SLOW`), HIT and NPC_HIT (now read: laser
     hits given and taken; a pirate's killer is whoever hit it last within `NPC_CREDIT`), MISSILE /
     GONE (fired, taken, beaten by ECM), NPCS (pirates destroyed, near the convoy = GUARDIAN),
     STATE (flags taken / captured, the round over), POSE (time alive, firing time).
   - Match score (`PTS_*`) and the Elite rating from points a minute (`RATE`, the game's ten ranks
     with its own ACE). Awards (15, `AWARD_NAMES`, order kept for Build B's mask): the most of each
     wins (ties: lower slot); anyone with none gets the one they came closest to. The most-kills
     award is MOST WANTED (ACE is a rank). A team kill isn't a kill: TRAITOR, -10. Brian added
     SLOTH (the lowest average pose speed alive, at least `SLOTH_MIN`) and MARATHON RUNNER (the
     furthest flown: pose speed x `game.SPEED_K` while alive), 17 awards.
   - `hosts/pi/results_pane.py` (new): the table (player, K, D, K/D, score, rating; awards on a
     line under each), the kill table (row destroyed column; the diagonal = crashes). Over the
     spectator's views while a round's result shows (`View._draw_results`; replays too), the game's
     totals after the last round; in the server's lobby after the game until any key
     (`ServerApp.final_up`). Each line keeps its colour and number (`Spectator._dress`), since the
     roster is cleared when the game ends.
   - Tests: test_pi_tally (new: the rules, a real duel on the pretend radio, the panel drawn),
     test_pi_server (results kept after GAME OVER, the lobby panel, any key). PC only: not yet on
     the Pi's server with players.
   **Build 209** (2026-12-04, Brian: "only kill / deaths shown at the end of rounds, badges later,
   ramdomly pick badges to be used, max 2 per player", "10 delay at the end of the last round
   then the results"): server only.
   - A round's end shows only kills and deaths (`results_pane.draw_round`, the most kills first).
   - The game's full results (score, rating, kill table, awards) come `tally.FINAL_DELAY` (10 s)
     after the last round ends (`Spectator.results_t`, `final_shown()`): over the views (the last
     result holds `duel.FINAL_FOR` 12 s), then in the server's lobby until any key.
   - Awards: the earned ones taken in a random order each game (`Tally.results(rng)`), each to
     the one with the most unless they have `MAX_AWARDS` (2) already; anyone with none then gets
     the one they came closest to.
   - Tests: test_pi_tally (award rules over 300 seeded games, the delay), test_pi_server.
   **Build 210** (2026-12-04, Brian, after going through the awards: "pass to the runner-up,
   random ties, fix mostly harmless"): server only, `hosts/pi/tally.py` `_awards`.
   - An award whose winner already has `MAX_AWARDS` (2) passes to the runner-up, and on down the
     ranking to the first with room; before, it was given to nobody.
   - Ties are picked at random (a random number per player per award), not the lower slot.
   - MOSTLY HARMLESS goes to the longest time alive with no kills and no deaths; it went to the
     shortest.
   - Tests: test_pi_tally (the runner-up, ties either way, MOSTLY HARMLESS). PC only.
   **Build 211** (2026-12-04, Brian: "most wanted change to the grim reaper, mostly harmless
   should be awarded to the player lowest numbers of kills during the match. Sharp shooter should
   be based on accuracy"): server only, `hosts/pi/tally.py`.
   - MOST WANTED is GRIM REAPER (`GRIM_REAPER`, still bit 0 of Build B's mask).
   - MOSTLY HARMLESS: the fewest kills, deaths or not (a tie at random); replaces build 210's rule.
   - SHARPSHOOTER: accuracy, laser hits (players and pirates) for each shot, at least
     `SHARP_SHOTS` (20) shots. The pose carries only a FIRING flag, so the shots are worked out:
     every multiplayer ship has the pulse laser, whose shot shows as FIRING for 0.07 s
     (`SHOT_ON`, game.py's beam), so shots = firing seconds / 0.07. Near enough at 15 poses a
     second; an exact count would need a shot counter in the pose (envelope change: Build B).
   - Tests: test_pi_tally (GRIM REAPER, MOSTLY HARMLESS, shots, accuracy, too few shots). PC only.
   **Build 212** (2026-12-04, Brian: SPRAY AND PRAY on accuracy too): the worst laser accuracy
   (build 211's shots), at least `SPRAY_SHOTS` (20) shots; it was seconds of firing less 10 a
   hit. Tests: test_pi_tally. PC only.
   **Build 213** (2026-12-04, Brian: SPRAY AND PRAY "should have a time element as well"): the
   most missed shots (`Stat.misses`: shots less hits), so firing for long with poor aim beats a
   few wild shots; at least 20 shots. Tests: test_pi_tally. PC only.
   **Build 214** (2026-12-04, Brian: "for the least accuracy could be can't hit a barn door for
   trying"): a new award, CAN'T HIT A BARN DOOR (`BARN_DOOR`, the 18th, added at the end so the
   mask's order holds), to the worst laser accuracy, at least `SPRAY_SHOTS` (20) shots. 18
   awards no longer fit Build B's planned 16-bit mask: the plan now says 32 bits. Tests:
   test_pi_tally. PC only.
   **Build 215** (2026-12-04, Brian, after renders of the end screens: "fix both, if there a
   single round in a match, no need to display 1 of 1. Also check how win and won are used.
   Also what does 1-0-0-0 mean it not clear"):
   - The end screens (badge, Pi, Tufty: `duel._result_lines`) say what happens now: "YOU WIN",
     "ANN WINS", "RED TEAM WINS", "DEFENDERS WIN"; the lobby's notice afterwards says "WON".
     The final screen mixed them ("YOU WIN THE ROUND" over "YOU WON 1-0-0-0").
   - A one-round game: the round's own lines (who won, your kills or the score), GAME OVER, LOBBY
     IN; no round line. Several rounds: the last round's winner, GAME OVER, "ANN WINS THE GAME",
     then the rounds in words (`_rounds_line`): "2 OF 3 ROUNDS", "2 ROUNDS TO 1" (teams), "1
     ROUND EACH" (a draw). "1-0-0-0" was every player's rounds won, in order: gone.
   - The lobby's notice (`final_text`): "ANN WON", "RED TEAM WON", "GAME DRAWN"; over several
     rounds "ANN WON, 2 OF 3 ROUNDS". A raid's sides are DEFENDERS / RAIDERS (it said DEFEND /
     RAID), co-op's DEFENDERS / PIRATES.
   - The server: a one-round game's round table is titled RESULTS, not ROUND 1 OF 1 RESULTS; the
     final results darken the whole window first (the views' own lines showed at the edges); the
     scores pane says ROUNDS n / ROUNDS WON for rounds won (it said WON).
   - Awards: SHARPSHOOTER never with SPRAY AND PRAY or CAN'T HIT A BARN DOOR on one player
     (`tally._awards`: it passes to the next, as when they have two).
   - Tests: test_duel_combat, test_multiplayer, test_pi_server, test_pi_tally. PC only.
   **Build 216** (2026-12-04, Brian: "the line your kills should show kills deaths"): a duel's and
   a free for all's round screen says "KILLS 2  DEATHS 1" (it said YOUR KILLS 2): this round's,
   your own (`Duel.my_deaths`, counted as your ship is destroyed, back to 0 each round).
   Tests: test_duel_combat, test_multiplayer. PC only.
   **Build 217** (2026-12-04, Brian: "There should be tallys for each rounds kills, deaths and
   overall tally for the match. Also be fun to say who the players nemesis is after the first
   round and match end"):
   - Each player's own tally (`duel.Duel._tally_kill`, from the KILLED every game hears): kills
     (other players, not team-mates) and deaths this round (`my_kills`, `my_deaths`) and this
     game (`game_kills`, `game_deaths`), and who destroyed them how often (`killed_by`, pirates
     as NPC_SRC). Replaces build 216's line, which took the kills from the host's score.
   - The nemesis (`Duel.nemesis`): who destroyed you most this game; a tie goes to the one who
     did it last; the pirates can be it ("THE PIRATES"); a crash is nobody's; none, no line.
   - The end screens (`_result_lines`): a round of several says "ROUND: KILLS 1  DEATHS 2",
     "GAME: KILLS 3  DEATHS 4" and "NEMESIS: CAT (2)" in the nemesis's colour (co-op: deaths
     only); a one-round game "KILLS 1  DEATHS 2" and the nemesis; the last round of several the
     game's tally and the nemesis under "2 OF 3 ROUNDS". "F: leave game" only where there's room
     (seven lines at most). `cockpit.draw_duel_over` spaces and lifts more lines to fit the
     badge, the Pi and the Tufty.
   - The server (`tally.py`): each `Stat` keeps who destroyed it (`killed_by`, `last_by`), each
     `Line` its `nemesis` (name, times; "PIRATES"). A round's table of several rounds has ROUND K D,
     GAME K D (`Spectator.game_so_far`) and NEMESIS; a one-round game's KILLS, DEATHS, NEMESIS;
     the final table a NEMESIS column.
   - Tests: test_duel_combat, test_multiplayer (the nemesis rules), test_pi_tally. PC only.
   **Build 218** (2026-12-04, Brian: "Nemesis should only be real players and only on p v p game
   types"): the nemesis is only ever another player (the pirates no longer count, on the badges
   or the server), and there's none in the co-op modes (CONVOY CO-OP, STATION CO-OP; the raids
   are player against player). The server's tables leave the NEMESIS column out when nobody has
   one. Tests: test_multiplayer, test_pi_tally. PC only.
   **Build 219** (2026-12-04, Build B begins, `plans/MULTIPLAYER_EXTRAS.md` section 2): the
   envelope goes to **0xA4** (`net_espnow.VERSION`, `hosts/pi/envelope.VERSION`), so a badge,
   Pi or Tufty not updated shows UPDATE REQUIRED, and replays recorded before can't be played.
   Build B's later steps (RESULTS, the tunes, a shot counter) go under the same version.
   - **FRIENDLY FIRE** (Brian, 2026-12-04): a HOSTING line, ON / OFF (OFF by default, as before),
     in every mode with team-mates (TEAMS, CAPTURE FLAG, the convoy and station modes), on the
     badge's and Pi's HOSTING page and the server's SETUP page. Sent as bit 128 of the team
     set-up byte (`duel.FRIENDLY_FIRE`, in HELLO and START). `Duel.ff_on` is the host's setting,
     `ff_game` the game being flown (`friendly_fire()`). With it ON a team-mate's ship isn't
     `friend`, so it can be locked and hit like anyone else's; the convoy and station stay
     friends. A team kill still scores nothing (the server's tally gives TRAITOR, -10).
   - Tests: test_multiplayer (the switch, host and guest, co-op, the HOSTING line), test_net_espnow
     and test_pi_relay (the new version). PC only; duel.py, ace.py and net_espnow.py compile with
     the badge's mpy-cross 1.28.
   **Build 220** (2026-12-04, Brian: the shot counter "in flags"): `Game.shots_fired` counts each
   laser shot (each time the laser's period starts, a beam laser too), never reset. Each pose
   carries it & 7 in bits 2-4 of its flags byte (`netplay.SHOT_SHIFT`, `SHOTS`; the packet stays
   32 bytes). The spectator takes the difference from the last pose it heard, wrapping at 8,
   so a few lost poses lose nothing (7 shots is about half a second), and gives it to the tally
   (`Tally.shots`; `Stat.lasers`, `counted`). `Stat.shots()` is the counted shots when there are
   any, else the old firing-time estimate. So SHARPSHOOTER, SPRAY AND PRAY and CAN'T HIT A BARN
   DOOR use real shots. Under build 219's envelope 0xA4. Tests: test_pi_spectate (the count, with
   lost poses), test_pi_tally. PC only; game.py, duel.py and netplay.py compile with mpy-cross 1.28.
   **Build 221** (2026-12-04, Brian: the player's results on "own page after" the game over
   screen): **RESULTS** (`duel.RESULTS_PKT` 14, `RESULTS_FMT`, 13 bytes): at a server game's end
   the server (`hosts/pi/server.py`) sends each player its own line from the spectator's
   `game_results` once: slot, kills, deaths, Elite rating 0-9, score and the awards as a 32-bit
   mask (`Duel.send_results`, repeated for START_FOR as START is). Each player keeps its own
   (`Duel.results`, cleared when a game starts); only from its server (`served`, the host's slot).
   - **YOUR RESULTS** (`ace._draw_mresults`, mode "mresults"): when the game over screen ends
     (FINAL_FOR), a player that heard its RESULTS gets a page first: the rating (the rank's name),
     SCORE / KILLS / DEATHS, then each award (at most 2) with its reason, until C or F, or
     `MRESULTS_FOR` (15 s); then the lobby (a party's game then asks for the next players). A
     game hosted by a badge or a player's Pi has no results: straight to the lobby, as before.
     The same page on the badge, the Pi and the Tufty (the 240 canvas).
   - `awards.py` (new, imports nothing, only the page imports it): the award names and reasons,
     moved out of `hosts/pi/tally.py` (which keeps `AWARD_NAMES` / `AWARD_WHY` as names for them),
     so the players' games can name the mask's awards. Keep the order; add at the end.
   - Tests: test_pi_server (each badge gets its own line, sent once), test_multiplayer (the page,
     C, the time, none without RESULTS). PC only; duel.py, ace.py and awards.py compile with
     mpy-cross 1.28. Under build 219's envelope 0xA4.
   **Build 222** (2026-12-04, Brian: "tune plays at the game over screen"): three tunes, our own
   melodies, in `sfx.TUNES` (added to Elite's sounds too, which have none): "win" (C major, up
   the chord to a high finish, 2.9 s), "lose" (A minor, a slow walk down, 3.3 s) and "draw" (the
   same walk, quieter, turning back up, 2.5 s); a melody and a bass line, so the Tufty's
   one-voice buzzer plays the melody. When the last round's result comes (`_set_state`, the game
   over screen), each player's game plays one by `Duel.outcome()`: 1 we (or our team, or the
   defenders in co-op) won the most rounds, 0 drawn, -1 lost. Not on the server. Every game,
   badge-hosted too. test_sound allows the tunes 4 s (the effects 2 s). Tests: test_multiplayer
   (who plays which, once; by team; a draw), test_sound. Heard only on a PC (rendered with
   `i2s_sound.Synth.render`); not on the badge's I2S amp or the Tufty's buzzer yet.
   **Build 223** (2026-12-04, Build C, `plans/MULTIPLAYER_EXTRAS.md` section 3; Brian: "formation
   should be a v shape like how birds fly long distances. Pirates can come from different
   directions after first contact of the start of the wave. Energy looks good"):
   - **The convoy's toughness:** a CONVOY line on the HOSTING / SETUP page (convoy modes), EASY /
     NORMAL / HARD: `CONVOY_ENERGIES` 9000 / 4500 / 2250 (NORMAL three times the old 1500). A raid's
     extra for more raiders is on top, as before. `CONVOY_ENERGY` is kept only as the old number.
   - **PIRATES MAX** (convoy modes): 2 / 4 / 6 / 8 (`PIRATES_MAXES`, 6 by default). In CONVOY CO-OP
     the first wave is one pirate a player (the server has none) and each wave after one more
     (`Duel.wave_n`), up to it; a raid's pirates keep their rule (only while the raiders are
     fewer), capped by it. The station modes are as before.
   - The two settings go in a new byte at the end of HELLO / START (`Duel.copt`: bits 0-1 the
     convoy, bits 2-3 PIRATES MAX), under build 219's envelope 0xA4 (no device has had 0xA4 yet).
     The spectator reads the longer packet.
   - **The V:** the convoy's escorts start (and come back after being destroyed) in a V behind it,
     level with it, facing the way it goes: pairs left and right, each pair `V_STEP` (350) further
     back and out (`spawn_pose`). Raiders still start ahead of it.
   - **Pirates' ways in:** each wave's first half from ahead of the convoy, within ~15 degrees of
     its path (`LEAD_CONE`); the rest `FLANK_DELAY` (5 s) later from any side, about level
     (`_flankers`). The way is drawn after the ship type, as before (`_add_pirate(g, way, ...)`),
     so the station modes' seeded games are unchanged.
   - **A solid convoy:** the convoy (and every player's copy of it) has `Obj.box` (`solid_box`: its
     corners' box in its own axes). `Game._solid` puts your ship out of the box the nearest way
     (`Game.nudge` moves you in the shared world) and hurts as a bump (10 + speed / 2, once a
     `RAM_AGAIN`); you can't fly through it. The host does the same for its pirates
     (`Duel._solid_convoy`): out of the box, a bump's damage (never destroyed by it), and they break
     away for a moment. They don't steer round it before touching.
   - Tests: test_multiplayer (the V, the settings reaching the guests, HARD's energy, the waves
     growing to PIRATES MAX, ahead then round about, a pirate put out, a player never inside, the
     earlier convoy tests for the new numbers), test_pi_server. PC only; duel.py, game.py and ace.py
     compile with mpy-cross 1.28. Not tried on a badge: the extra collision test every frame with
     the convoy in the game is not measured there.
   **Build 224** (2026-12-04, Build D, `plans/MULTIPLAYER_EXTRAS.md` section 4; Brian: "build D",
   "radar shows everything"): **Capture Flag's asteroid field.**
   - **The rocks:** `rock_ships.py` (committed, original), made by `tools/make_rocks.py` with
     `tools/shipmaker.py`: three designs, LUMP (an icosahedron's corners pushed in and out, 12
     corners, 20 faces), SPLINTER (a twisted six-sided rod with two points, 20 corners) and CHUNK
     (a squat block with its corners cut, rims on its biggest faces as lines, 32-48 corners), each
     SMALL (~150 across), MEDIUM (~600) and LARGE (~2000). Convex, so a rock hides its own back by
     its faces as a ship does. Loaded only when a Capture Flag game starts (`field.blueprints`).
   - **The field:** `field.py` (rules only). The host draws a 16-bit seed at `start_game`
     (`Duel.field_seed`) and sends it in a new `H` at the end of HELLO / START (under 0xA4: no device
     has had 0xA4 yet); every device makes the same field from it (`field.make`, our own xorshift
     generator, not `random`, whose MicroPython and CPython numbers differ): 4 large rocks within
     2500 of the middle along z, 8 medium within 4500, 12 small anywhere, x within 4500, y within
     2000; none within 1800 (plus its size) of the tube from 3500 to 7500 along z either side
     (each team's ring and starts are open), none closer than 300 to another.
   - **In the game:** each rock is a mark (`kind "mark"`) with `Obj.rock_r` (its middle radius) and
     `rock_fill` (medium and large); `Game.field` lists them. They turn slowly (0.02-0.07 rad/s,
     about one of their own axes: a splinter end over end) by the match's time, so every device has
     them the same way round: `Rock.axes_at(mtime)`, put back two a frame (`Duel._place_rocks`,
     whole numbers, a few floats for the angle).
   - **Solid:** lumps and chunks are spheres (`Game._ball`: out along the line from the middle, a
     bump's damage once a `RAM_AGAIN`), splinters boxes (`Obj.box`, `Game._solid`, as the convoy).
     A laser shot stops at the nearest rock covering the crosshair (its sphere, no aim assist):
     three sparks, no harm. A missile touching a rock's sphere explodes (`Game._rock_hit`, whole
     numbers, `Obj.rocked`); one at you from another player sends GONE with **`GONE_ROCK`** (3),
     not a hit, and the spectator says ROCK. **No lock through a rock** (`Game.hidden`: the line
     to the target through a sphere), looked at every `HIDE_EVERY` (0.25 s).
   - **The radar shows everything** (Brian): a ship behind a rock is still on it. The rocks are
     small dim dots without sticks (`cockpit.ROCK_RADAR`), so the ships stand out.
   - **Drawing** (`cockpit._draw_field`, only with a field): every object far to near (one
     `sorted` a frame); a big rock is filled black (it hides what is behind it) only when its box
     on screen overlaps something drawn before it, and only the nearest `FILLS_MAX` (3) on screen;
     small rocks never. With `SOLID_SHIPS` (the Pi's spectator and server) big rocks always fill.
     Stardust is drawn first, so a speck can show through an unfilled rock. A rock with a corner
     behind you isn't filled (`_fill_hull`). Masking (a clip) not tried: the badge test first.
   - **The spectator and server** (`hosts/pi/spectate.py`, `spectate_view.py`, `spectate_panes.py`)
     read the seed and draw the rocks, solid, in the 3D views and as discs on the map.
   - Renders: `python3 tests/render_field.py [SEED]` writes `tests/shots/field_*.png` (the map
     from above and the side, the view from red's start, a ship behind a rock with fills on, off
     and solid, flying close to a splinter).
   - Tests: `tests/test_field.py` (new: the shapes, the field for every 997th seed, the seed in
     START, the rocks where they belong in every game, ramming, lasers, lock, missiles, GONE_ROCK,
     the fills), test_multiplayer (rings counted apart from rocks), test_pi_spectate_view (the
     spectator's field, all four badges'). PC only; field.py, rock_ships.py, game.py, duel.py and
     cockpit.py compile with mpy-cross 1.28. **Not measured on the badge:** 24 more objects turned
     every frame (`Game._rotate`), the sort, the fills, the box tests, and the rocks' memory
     (`rock_ships.mpy` is 14 KB; the blueprints are made only in Capture Flag). Fewer rocks if
     slow: `FIELD_LARGE` / `MEDIUM` / `SMALL`.
   **Build 225** (2026-12-04, Build D step 5): **the flag lamp and the rings on the radar.** In
   Capture Flag a lamp left of the badge's radar (`cockpit.FLAG_LAMP`, across from the compass):
   a grey square while you carry nothing, filled with the colour of the flag you carry
   (`Duel.flag_lamp`, `cockpit.flag_lamp`); on the Pi's dashboard an F lamp left of S, on the
   Tufty's right of E. The rings on every scanner are a hollow 7 x 7 square in their colour on
   their stick (`cockpit.radar_kind`: "ring", "rock"). No text drawn (the screen reader). Tests:
   test_field (the lamp, the radar). PC only.
   **Build 226** (2026-12-04, Brian: "the path between the rings should be blocked by rocks so
   you can't take a direct flight to it"): **the blocker.** `field.make` puts the first large
   rock, always a lump, within `BLOCK_XY` (100) of the line between the rings and `BLOCK_Z` (300)
   of the middle; the other three large rocks are placed as before. Every straight line from
   one ring's disc to the other's crosses the middle within a ring's radius (480) of that line;
   the large lump's faces are at least 636 from its middle (the game's sphere is 881), so with
   the offset (141 at worst, diagonally) the rock covers every ring-to-ring line, to the eye as
   well as to the collision test. Fields differ from build 225's for the same seed (all players
   on the same build, as always). The fills (`cockpit._draw_field`) now take the nearest
   `FILLS_MAX` big rocks *that have something behind them*, in two passes (boxes far to near,
   then drawing); before, the nearest big rocks on screen took the fills, and from a ring the
   medium rocks at the edges took them all, so blue's ring showed through the blocker. Tests:
   test_field (the blocker's place over six seeds; 81 ring-to-ring lines through its real faces
   at three match times; checked to fail with the blocker moved 400 aside). Render:
   `field_ring_view.png` (from red's ring at blue's). PC only; field.py and cockpit.py compile
   with mpy-cross 1.28.
   **Build 227** (2026-12-04, Brian: "more rocks in the same space, there should also be some
   behind the rings as well", for Pi-only games): **DENSE, the device in HELLO, the test field.**
   - `field.make(seed, dense=True)`: 7 large (the blocker one of them), 16 medium and 24 small in
     the same space, plus 2 large, 4 medium and 8 small behind the rings (`BEHIND_FROM` 5600 to
     `BEHIND_TO` 9500 along z, the teams' in turn so each ring has as many), the tubes still
     open: 61 rocks for every seed tried.
   - **HELLO's last byte** (under 0xA4): bits 0-2 the sender's device (`duel.DEV_*`: 0 badge,
     1 RP2350 (the Tufty), 2 a Pi 4 / 5 or a computer, 3 the Pi Zero 2's class), bits 3-4 the
     host's FIELD (`FIELD_NAMES`). `config.device_type`, set by each host (`config.device()` was
     already the device file): the Tufty 1, the CardputerZero 3 (a CM0), the Pi's run.py by its
     board model (`run.device_type`: "Zero 2", "Pi 3", "Compute Module 0 / 3" are 3, else 2).
   - The HOSTING page (and the server's SETUP) has **FIELD: NORMAL / DENSE** in Capture Flag when
     the host is a `DENSE_DEVICES` device or a server; DENSE is used only if every player is on
     one (`Duel.dense_ok`, `field_now`), else the line says "FIELD: NOT ALL PIS" and the game is
     NORMAL. `DENSE_DEVICES` is (DEV_PC,) for now: the Pi Zero 2 class joins it once measured.
     START carries the game's field; the spectator reads it.
   - **DEBUG > DISPLAY > TEST FIELD: OFF / NORMAL / DENSE** (any flight but a multiplayer game's):
     the field round you at red's start, the two rings, rocks turning and put back as in a game
     (`duel.rock_objs` / `place_rocks`, shared with `Duel`), for timing a device without a network
     game (the CardputerZero's `--perf`). Gone when turned off or with a new flight.
   - `Game.n_objs()`: objects counted against `MAX_OBJECTS` (14) leave out the field's rocks (so
     practice's enemies still come in a test field); `cockpit._BOX` room for 96 objects.
   - Rocks still turn as before (each about one axis by match time, 0.02-0.07 rad/s).
   - Tests: test_field (DENSE over 33 seeds: counts, balance, tubes, gaps, the blocker; devices
     heard; DENSE with two Pis, NORMAL with a badge or a Pi Zero 2 class; no line on a badge host;
     a server; the model file; the test field on, DENSE, off, gone with a new flight, not in a
     multiplayer game). Renders: `field_dense_map.png`, `field_dense_start.png`,
     `field_dense_ring_view.png`. PC only; the changed badge files compile with mpy-cross 1.28.
     **Not measured:** the frame time of 61 rocks on a Pi 5, a Pi 4 or the CardputerZero.
   **Build 228** (2026-12-04, Brian: "you should be able to see through the rings, and the
   playing field should be wider, and far back to the sides of the rings"):
   - **Rings are hoops:** never filled, even with `SOLID_SHIPS` (the Pi's spectator and server,
     where a ring hid everything behind it); `cockpit._draw_obj` leaves out blueprint "RING".
   - **DENSE is wider and deeper:** x out to `DENSE_X` (8000; NORMAL keeps `FIELD_X`, 4500);
     9 large, 22 medium, 32 small across the field, and 4 large, 10 medium, 16 small beside and
     behind the rings (`BEHIND_FROM` 4500 to `BEHIND_TO` 12500 along z, either team's in turn):
     93 rocks for every seed tried, the starts and the tubes still open, the blocker in place.
     NORMAL (the badges') is unchanged. `cockpit._BOX` has room for 128 objects.
   - Tests: test_field (a ring draws no fill with solid ships, checked to fail when forced;
     DENSE's counts, width and its behind group's balance). PC only; field.py and cockpit.py
     compile with mpy-cross 1.28. Not measured: 93 rocks' frame time on any Pi.
   **Build 229** (2026-12-04, Brian: "on the render of the ring you could see the ring when it
   was behind a rock"): on the badge (`FILLS_MAX` 3 fills a frame, the Pi fills every big rock)
   three nearer rocks at the edges, each covering another rock, took the fills, and blue's
   ring showed through the blocker from red's start (`field_red_start.png`). Now
   `cockpit._draw_field` gives the fills first to the nearest rocks covering a ring or a ship
   (`_BOXR` marks which screen boxes are rocks), and only any left over to rocks covering
   rocks. Test: test_field (a rock before a ring and three nearer rock-on-rock pairs: the
   ring's is filled, still 3 fills; checked to fail on build 228's code). The render
   `field_flag_home.png` keeps its camera clear of the rocks (`_clear_of`). PC only;
   cockpit.py compiles with mpy-cross 1.28.
   **Build 230** (2026-12-04, Brian: what can be done for "a rock with a corner behind you isn't
   filled"): **a rock partly behind you is cut at the near plane.** Before, a rock with any
   corner behind you wasn't filled, and one whose middle was behind you wasn't drawn at all,
   though its side could fill the view. Now (rocks only; ships and stations as before)
   `draw_ship` treats a rock whose middle is nearer than its furthest corner as `near` and
   draws it with `_draw_cut`: edges in front as before, an edge running behind you drawn to
   where it crosses the near plane (`_cut`, whole numbers), and the fill round its corners in
   front and those crossings (a convex rock's cut, `_fill_pts`). `_screen_box` gives such a
   rock the box of its part in front of you (off the screen if that is, so a near rock to the
   side takes no fill). Stardust through an unfilled rock is still a limit (Brian: not a worry).
   Found on the way: `_fill_pts` with fewer than three points (a rock cut to almost nothing)
   raised IndexError, and `draw_ship` on an object without `rock_r` (the tests' stand-ins, and
   any caller's own object) raised AttributeError: both fixed before committing. Tests:
   test_field (a rock beside you, its middle level or 300 ahead: lines drawn and filled over a
   ship behind it, both failing on build 229's code; wholly behind: not drawn; far to the side:
   off the screen; every distance from almost wholly behind to in front at two turns: no error).
   Render: `field_near.png` (right by a large lump, part of it behind you, a ship hidden behind
   it). PC only; cockpit.py compiles with mpy-cross 1.28. **Not measured on the badge:** the
   cut's cost (a few more points in a near rock's fill) and drawing with points far off the
   screen (a crossing can project thousands of pixels out).
   **Build 231** (2026-12-04, Brian: "the playing field should be a sphere", from a render first,
   then "sphere for Pi only, invisible edge, warning when getting to the edge of the playing
   field, leaving the playing will disqualify a player, count timer to return to the playing
   field"): **DENSE is a sphere, and the sphere is the playing field's edge.**
   - **The field:** `field._sphere`: after the blocker, 11 large rocks wholly inside
     `LARGE_K` (0.55) of `SPHERE_R` (10000), 36 medium inside `MEDIUM_K` (0.8), 60 small inside
     all of it: 108 rocks for every seed tried, crowded in the middle and thinning out, the tubes
     and starts open, some behind each ring. `DENSE_X` and `BEHIND_*` are gone. NORMAL (the
     badges') is unchanged.
   - **The edge (duel.py `_edge_step`, DENSE Capture Flag only, not a server):** never drawn.
     Within `EDGE_WARN` (1500) of it: "FIELD EDGE: TURN BACK" and a beep. Outside it: "RETURN TO
     FIELD 10", counting down once a second with a beep (`EDGE_TIME`, 10 s); back inside: "BACK IN
     THE FIELD", and the count starts again from 10 next time. At 0 (`_leave_field`): the ship is
     destroyed (the DEBUG invincibility too) and KILLED goes out with `by = DQ_SRC` (253).
   - **Disqualified:** every device's `_killed` puts the player in `Duel.dq` and says "NAME LEFT
     THE FIELD"; `_is_out` counts it (no respawn) till the next match (`_match_reset`); last
     standing (`_side_out`, `_end_result`) counts it with LIVES off too, so a team all out loses.
     Their end screen: DISQUALIFIED / YOU LEFT THE FIELD / OUT TILL THE NEXT MATCH. The spectator
     says "NAME LEFT THE FIELD"; the server's tally counts it as a crash (nobody's kill). No
     packet changed.
   - Found on the way: the edge check first ran after the KILLED block, so the respawn timer
     (still 0) brought the ship straight back before KILLED went out: it runs before it now.
   - Tests: test_field (the sphere: counts, every rock inside, the large ones inside 0.55 R, out
     past NORMAL's box, rocks behind each ring; the warning, the count, back inside, out of time
     even with the cheat, the others told, the other side wins a 1 v 1, the next match back in; 3
     players: the DISQUALIFIED screen, the match goes on, no respawn; LIVES off: a team all out
     loses; NORMAL: no edge). Renders: `field_dense_map.png` (the edge in red, FIELD EDGE in
     amber), `field_dense_edge.png` (outside, the count on screen). PC only; field.py and duel.py
     compile with mpy-cross 1.28. Not measured: 108 rocks' frame time on any Pi.
   **Build 232** (2026-12-04, Brian: "during multiplayer play, the energy bomb and escape
   buttons should be disabled"): `Game.energy_bomb()` and `Game.eject()` do nothing while
   `Game.net` is set (a multiplayer game), whatever asks: the keyboard's Tab / Backspace (bomb)
   and Esc (escape pod), the Pi pad's held Home / Xbox button. Silent, so Esc pressed out of habit
   says nothing; a fitted bomb isn't used up. B was already the ECM in multiplayer. Single
   player unchanged. Tests: test_duel_combat (both refused in a duel, both still work alone). PC
   only; game.py compiles with mpy-cross 1.28.
   **Build 233** (2026-12-04, the field on the badge; Brian chose 1, 2 and 4 of the options):
   first timed on badge 7c4fad with `tools/badge_field_bench.py` (new; REPL, three places in
   NORMAL's field, the camera turning, seed 1234). Before: the same views without rocks draw in
   about 30 ms (HUD 13) plus `end_frame` 25; with the 24 rocks 101-120 ms at FILLS_MAX 0, 107-130
   at 1, 114-148 at 3 (each fill 6-9 ms, not 1-1.5). Per rock: a far one's dot through
   `draw_ship` 1.3 ms, a wireframe 5-7 ms, `_screen_box` about 0.3 ms and run twice an object.
   Placing all 24 rocks 70 ms (a game places 2 a frame, about 6 ms). The field's heap 61 KB.
   `ctx.clip()` exists (with save / restore) but one screen-minus-outline clip costs 29 ms and
   lines drawn after it about 22 ms more: masking is ruled out. The badge's Python: an empty loop
   step 2 us, a call 11 us, at 240 MHz.
   - `_draw_field` works out each box once (pass 1 keeps the object, its size and middle in
     `_FOBJ` / `_FVX` / `_FVY`); a rock smaller than `ROCK_WIRE` (`config.rock_wire`, 40 px, Brian's choice; first 24) on
     screen is a diamond (or a 2 x 2 dot under 3 px), never through `draw_ship`, queued and
     drawn in one path just before the next filled rock (only a fill hides anything) or at the
     end. A rock picked for the fill is drawn in full whatever its size (a big rock far off
     hiding a ring). `FILLS_MAX` is `config.rock_fills`, 1 (was 3). The Pi's `run.load_game`
     sets 0 and 3 (every rock a wireframe, as before), so the CardputerZero has them too.
   - After, on the badge (FILLS_MAX 1): 84-89 ms (from 107-130). With ROCK_WIRE 40: 57-65 ms;
     60 is no better. Runs vary by 10-20 ms. Brian: "use 40".
   - Tests: test_field (far rocks: no draw_ship, 4 lines each; ROCK_WIRE 0: all through
     draw_ship; a small-looking rock hiding a ship still filled). Renders checked.
   **Build 234** (2026-12-04, Brian on badge 7c4fad, TEST FIELD: now and then "a rock coloured
   line across the display"): the badge's ctx keeps coordinates times 8 in 16 bits
   (`CTX_SUBDIV 8` in the firmware's ctx.h: "max framebuffer width 4095"). A big rock's corner
   just past the near plane (z 30) lands thousands of pixels out (26,852 seen in the test), wraps
   round, and its line crosses the screen. The PC's renders never wrap, so no test saw it.
   `draw_ship` works out per object whether any corner could go past `LIM` (2000):
   `(|x| + |y| + isize) * IFOCAL >= LIM * (z - isize)`, or a rock cut at the near plane; only then
   its lines go through `_line` (cut to the square +-LIM, Liang-Barsky), the cut edges too. A
   fill's outline past it is cut by `_clip_poly` (Sutherland-Hodgman). Far objects keep the plain
   loop. Tests: test_field (a large rock swept round and past you, turned, wire and solid: nothing
   past LIM, and with the clipping off it fails; `_line`, `_clip_poly`). Badge (ROCK_WIRE 40,
   1 fill): draw 70-79 ms in two runs, against 57-65 before: the clipping on close rocks may
   cost up to ~10 ms (runs vary by 10-20 ms). Not yet seen by Brian.
   **Build 235** (2026-12-04, Brian after flying the field on badge 7c4fad: "I don't like how
   quick the change is" (the diamonds turning into wireframes at 40 px), "badge version not to
   have asteroids in"; then: no rocks for anyone with a badge in the game, none on the Tufty
   either): `duel.FIELD_NAMES` gets NONE (2, `FIELD_NONE`, sent in the same bits 3-4 of HELLO /
   START's device byte: no packet change, but a build before 235 would make NORMAL rocks from it,
   so every device updates together). `ROCK_DEVICES` (DEV_PC, DEV_ZERO): `rocks_ok()` needs the
   host (unless a server) and every guest on one, else `field_now()` is NONE; DENSE still needs
   DENSE_DEVICES (else NORMAL). No rocks: `field.make` isn't called (duel and the spectator),
   Capture Flag is the rings in open space. The FIELD line (on a Pi / computer host or a server)
   offers NORMAL / DENSE / NONE and says "FIELD: NONE (NOT ALL PIS)" with a badge or a Tufty in.
   DEBUG > DISPLAY > TEST FIELD only on a Pi or a computer (`config.device_type` 2 or 3). Builds
   233-234 stay: the Pi draws every rock as a wireframe (rock_wire 0), and 234's clipping helps
   any big object close by. The CardputerZero (DEV_ZERO) gets NORMAL rocks: not yet timed.
   Tests: test_field (a badge, a Tufty, badges alone: NONE, the game still runs with its rings;
   a Pi Zero 2: NORMAL; the FIELD line's texts; NONE can be picked; `ctf()` now uses Pis),
   test_pi_spectate_view (badges: no field heard; the rock checks with Pis).
   **Build 236** (2026-12-04, Brian: "cardputer can play dense"): `duel.DENSE_DEVICES` is
   (DEV_PC, DEV_ZERO). Timed on the CardputerZero first (its launcher's --perf log, TEST FIELD:
   DENSE, branch build-233-field-speed rsynced there): frames 25.8 ms on average (~39 fps), 21-25
   fps for a few seconds at a time facing the middle of the field (34-44 ms, one of 62; world up
   to 27 ms, HUD 10 against 5.5 with no field, update 3-8 ms); 20.5 ms (~49 fps) with no field. On
   the desk at 240 px: NORMAL draws in 6-8 ms, DENSE 9-19, 216 rocks 12-24. The Pi 5 class (CM5,
   desk): 108 rocks 2-3 ms, 864 5.5-8 ms + 4 ms step, 1,728 9-12 ms + 9 ms step. Tests: test_field
   (a CardputerZero in the game: DENSE; the FIELD line says DENSE).
   **Build 237** (2026-12-04, Brian: "max size for pi5", then 432 rocks from the timings):
   Capture Flag's FIELD gets HUGE (`duel.FIELD_HUGE` 3, in the same 2 bits as before):
   `field.make(seed, 3)` is DENSE times `HUGE_K` (4) at the same crowding inside `HUGE_R` (15874,
   a whole number so every device makes the same field), 432 rocks, 0.06 s to make on the CM5;
   the sphere is the playing field's edge as DENSE's (`field.sphere_r`). New device `DEV_FAST` (4,
   "PI 5"): the Pi host's `device_type` gives it on a Pi 5 / 500 / CM5 and on a computer (no board
   model); a Pi 4 / 400 / CM4 stays `DEV_PC`. `HUGE_DEVICES` (DEV_FAST): every player and a server
   too (it draws every rock, in several views) or the field drops to DENSE (or NORMAL, or NONE as
   before). The FIELD line goes NORMAL, DENSE, HUGE, NONE (`FIELD_ORDER`) and says
   "FIELD: HUGE (NOT ALL PI 5S)" when someone can't. DEBUG > DISPLAY > TEST FIELD has HUGE.
   Timed first in the real Pi host on this CM5 (headless, HD and wide, 480 px view, the ship
   turning; the Pi aims for 60 FPS): no field 2.3 ms a frame, DENSE 8.7 (worst 13.7), 432 rocks
   19.3 (worst 25.4), 648 26.7 (35.4), 864 30.8 (44.5), 1296 41.1 (50.3). A full screen costs more.
   Not timed: a real Pi 4 (estimated 2-3 times slower), a full-screen window.
   Tests: test_field (432 inside HUGE_R, the same from a seed; sphere_r; the FIELD line's order;
   a Pi 5 alone HUGE, a Pi 4 / CardputerZero DENSE, a badge NONE, a server on a Pi 4 DENSE; two
   Pi 5s get the same 432 rocks through START; a Pi 5 and a Pi 4 DENSE; the model names; TEST
   FIELD HUGE).
   Build 237, the server / spectator view with HUGE (timed on the CM5, headless, 4 players on Pi
   5s flying): 960 x 540 none 6.5 ms, DENSE 12.1, HUGE 30.8 (worst 44.5); 1920 x 1080 none 15.8,
   DENSE 19.7, HUGE 42.4 (worst 76.2). With the rocks drawn as a player's (not solid, 3 fills a
   view) HUGE was 18.8 / 27.3 ms. Brian: keep them solid ("solid as now").
   **Build 238** (2026-12-04, Brian: "in the lobby show client type as an icon next to name,
   players should be in two columns so 8 players can be seen", then "raise the limit to 8 too",
   both lobbies, and "inverted text would be OK for the icons"):
   - `config.max_players` 8 (was 4) on every device; `duel.MAX_PLAYERS` follows it, and so do
     the packets (HELLO 99 bytes with the envelope at 8, ESP-NOW's limit 250: build 186), so the
     envelope is **0xA5** (was 0xA4): an older build shows UPDATE REQUIRED. Old replays refused.
   - Free for all's circle has max(4, the ships in this game) places (`spawn_pose(ships=)`, was
     MAX_PLAYERS): up to four players start exactly where they did.
   - SIDES gets 2 v 3, 3 v 2, 3 v 3 and 4 v 4 (the team byte's 4 bits hold 16).
   - The device tags (`duel.DEV_TAGS`: B badge, T Tufty, P4 Pi 4, CZ CardputerZero, P5 Pi 5 or
     a computer; `cockpit.dev_tag`: black letters on a light box), `Duel.devices()` in
     `party()`'s order (a player's device from their HELLO).
   - The player lobby (`ace._draw_party`, every device): two columns, names to 10 letters; in a
     team mode one team a column (red / defenders left; a not-yet-drawn team fills the shorter);
     the team's name is no longer written after each name (the column and colour say it). The
     server lobby (`server_view._draw_lobby`): two columns, each side a column in team modes.
   - `tests/render_lobby.py` renders the badge's pages with eight players (lobby_*.png).
   - Not measured: a badge or a Tufty in an eight-player game (frame time, radio loss; build
     186 had a badge host eight over the link badge once, with no frame times).
   - Tests: test_duel (full at MAX_PLAYERS), test_multiplayer (eight in one free for all, apart,
     each sees seven; the lobby's tags and columns), test_pi_server (eight places), the
     envelope tests (0xA5; 0xA6 as the newer one).
   **Build 239** (2026-12-04, Brian: "the start points could be n, s, e, w, up, down all facing
   inwards as a 3D option as well"): free for all's STARTS line on the HOSTING page and the
   server's SETUP: RING (as before) or 3D (`Duel.starts3d`, bit 16 of the convoy options byte
   `COPT_3D`, in HELLO and START: no packet change). 3D: up to six players on the axes FFA_R out
   (north / south first, so two face each other; then east, west, up, down), seven or eight on a
   cube's corners; all facing the middle (`spawn_pose(three_d=)`). A guest's page says STARTS: 3D
   (`Player.copt` from the host's HELLO). Tests: test_multiplayer (2, 4, 6 on the axes, apart,
   facing in; two face each other; eight on the cube; RING by default; through START, someone
   starts above and below).
   **Build 240** (2026-12-04, Brian: "in multiplayer and combat the player can select a ship ...
   they have the same loadout, equipment and specs; the laser type could be selected by the
   host"; the list "everything apart from the station craft"; hits "each ship's own size";
   "build it all now"):
   - `ships.PLAY_SHIPS`: 18 ships by Elite's names (the game's own designs with DATA: OWN):
     Cobra Mk III first, then Cobra Mk I, Python, Boa, Anaconda, Moray, Sidewinder, Mamba,
     Krait, Adder, Gecko, Worm, Asp Mk II, Fer de Lance, Viper, Constrictor, Thargoid, Thargon.
     No Shuttle, Transporter or stations. HELLO sends the index (`duel.NET_SHIPS`): keep the
     order, add at the end. `ships.play_ship` falls back to the Cobra.
   - Every one flies as a Cobra Mk III inside (`Game.set_ship(COBRA)`: speed, turning,
     toughness, pylons; practice's ECM and missiles); only `Game.ship_name` (the chase view)
     and how others see and hit it change. A player's ship is hit at its model's size
     (`duel.player_area`: the Cobra's Elite area scaled by `isize`, the Cobra unchanged;
     `Obj.area` over `bp.area`), since Elite's own areas don't follow size (a Worm's is an
     Anaconda's). The host's pirates still aim by cone, whatever your ship.
   - The SHIP line on combat practice's page (third line) and on the PLAYER page (NAME, SHIP,
     COLOUR, LASER, DONE: the ship colour line is now COLOUR); one setting, options.json
     "ship_type"; it skips ships this device hasn't got.
   - The host's LASER line (every mode, after ROUNDS; the server's SETUP too): PULSE (as
     before), BEAM, MILITARY or MINING (Brian: "also add mining laser"), everyone's front laser in its game (`duel.LASER_KINDS`); a
     guest's page shows it with the TIME line.
   - HELLO two bytes longer (98; 105 on the air): the sender's ship and the host's laser. Same
     envelope 0xA5 as build 238 (nothing released since).
   - The spectator draws each player's own ship (`spectate_view._ship_bp(i)`).
   - Tests: test_multiplayer (the list, the Cobra fallback, BEAM through START, each flies its
     own look with the same specs, the host sees a Python and a Worm, hit sizes, practice's SHIP
     line and flight), test_duel (the PLAYER page's SHIP line, heard in HELLO). Renders:
     tests/render_lobby.py also writes player_page.png and practice_page.png.
   - `PROTOCOL.md` (Brian: "start with PROTOCOL.md, allow for the future"): every layer and
     packet byte by byte, the game's order of packets, who decides what, lost packets, replays,
     and how to change it (what forces an update, the size budget, the planned commander
     profile and tidying). `tests/test_protocol_doc.py` checks its packet table (kinds, sizes
     at eight players), the envelope version, the ship and laser lists and the UDP port.
   - The ship picker (Brian: "the ship select screen should be based on the shipyard and
     hangar screens"): C on the SHIP line (practice's page, the PLAYER page) opens CHOOSE SHIP,
     laid out as the Shipyard's: "n of 18", the ship turning in your paint, its name, what it is
     in the galaxy (`ships.PLAY_CLASSES`) and its size against the Cobra, "a Cobra Mk III
     inside", FLYING on the one you fly; up / down (or left / right) look, C chooses, F back
     unchanged; the wide layout as the Shipyard's. Left / right on the SHIP line still steps.
     The turning ship is `cockpit.spin_ship` now (was docked.py's), so practice doesn't load
     the docked screens. Render: tests/render_lobby.py writes ship_picker(_wide).png.
   **Build 241** (2026-12-04, Brian: "in the lobby, the players names should line up"):
   every device tag's box is two letters wide (`cockpit.dev_tag`), so the names after B / T
   line up with those after P4 / CZ / P5, on the badges' lobby and the server's.
   **Build 242** (2026-12-04, Brian: "the loadout should be the same as the ships in the main
   game", "and they should fly as the main game ships"; then full pylons, the host's laser on
   every mount, and Elite's data for the ships the Shipyard doesn't sell): build 240's "a Cobra
   Mk III inside" is gone. `ships.fit_play(g, name, kind)`: the ship's own flight
   (`ships.flight`: speed, turning, toughness, as the main game), its pylons (all loaded, every
   life: `Duel.loadout`), and the laser kind on each mount it has (1 front, 2 front and rear, 4
   all views); `ships.play_kit` gives the Anaconda, Thargoid and Thargon Elite's missiles (7, 6, 0)
   and four mounts. Multiplayer fits the host's LASER; practice fits pulse lasers, and a ship
   change starts the practice fight afresh. The picker shows speed, armour (toughness against
   the Cobra) and missiles, and the laser mounts; practice's page speed and missiles. Hit size
   by model as in build 240. Not done: another player's rear or side laser is still drawn from
   their nose (POSE has no view), and the HUD's missile slots for 7 (the Anaconda) are unchecked
   on the Pi and Tufty dashboards. Tests: test_multiplayer (each flies its own speed,
   toughness, pylons; lasers per mount; the Anaconda; the Sidewinder; practice's Cobra Mk I).
   **Build 243** (2026-12-04, Brian: "fix the other laser beam directions, the server/host
   should be able to select a ship, laser type, and where fitted. on the server lobby just a
   single column is ok, increase size of the player to fit the width available", then "the
   menu lines should group by function"):
   - Beams: the pose's flags carry the view (bits 5-6, `netplay.VIEW_SHIFT`; no size change),
     so another player's rear or side laser is drawn that way (`Duel._beam_at_me(s, view)`,
     `netplay.view_dir`); the spectator draws it from that side of the ship.
   - The host's SHIP (PLAYERS CHOOSE, or one of the 18 for everyone: `Duel.host_ship`, HELLO
     offset 98, `Duel.ship_of`) and FITTED (SHIP'S MOUNTS, FRONT, FRONT + REAR, ALL VIEWS:
     `ships.FIT_NAMES`, bits 2-3 of the LASER byte; `ships.fit_play(..., fit)`), on the badges'
     HOSTING page and the server's SETUP. HELLO 99 bytes. A guest's page names the host's ship.
   - The server lobby: one column as wide as the pane, bigger (tag 12, name 14), each player's
     ship on the right (`Duel.ships_i`, in `devices()`' order).
   - The HOSTING lines grouped by what they do (`ace._host_groups`): the game (MODE, STARTS),
     the teams (SIDES, PICK, YOU, DEFENDERS), the rules (TIME, LIVES, ROUNDS, FRIENDLY FIRE),
     the ships (SHIP, LASER, FITTED), what to fight or defend (PIRATES, CONVOY, PIRATES MAX,
     STATION, WAVES), the arena (FIELD), PARTY. The server's SETUP leaves a gap between groups
     and its text gets smaller when there are many lines.
   - PROTOCOL.md: the view bits, offset 97's bits, offset 98. Tests: test_multiplayer (beams by
     view, the view in the pose, FITTED, the host's SHIP through START, everyone a Python,
     the grouped order).
   **Build 244** (2026-12-04, Brian: "not working in lobby" about choosing a ship): it works
   on a PC from both pages (the lobby's PLAYER line, and B once joined, the host hearing the
   new ship), but the joined page never said B opens the PLAYER page: its foot now says
   "B: player   F: leave", and PARTY's line names the ship too.
   **Build 245** (2026-12-05, Brian, on the Pi):
   - The ship picker: no page name and no "n of 18"; FLYING, in white, is a banner over the
     top of the screen on the ship you fly now (cockpit.banner: the wide hosts' fitting
     leaves it out of the layout, hosts/fit_core.py split_banners, and draws it at the
     window's top, above the ship's middle on the wide hosts' side-by-side page); the
     ship and its facts sit midway between the screen's top and the hints. On the
     Pi (wide) it stays side by side, the two columns either side of the middle, the name
     and facts left-justified at one fixed edge so nothing moves between ships; the facts
     are size 9 off the badge (they clipped the window's edge), one a line. "C: select"
     (was choose), size the number alone ("size 1.7", against the Cobra).
   - The server's setup lines are left-justified.
   - A SHIP for each side in the teamed modes (TEAMS, CAPTURE FLAG, CONVOY RAID, STATION
     RAID): the lines are named by side (RED SHIP / BLUE SHIP, DEFEND SHIP / RAID SHIP);
     HELLO grows a byte (offset 99, team 1's; 100 bytes; still envelope 0xA5, unreleased).
     The server's lobby shows each player's side's ship; spectators draw them.
   **Build 246** (2026-12-08, Brian: "add a 2 screen/window mode, also need keys guide and
   mouse control to drag and drop players on the output screen, line up views to transfer to
   the output screen, the director's screen previews"):
   - `run.py --spectate --two-screens [DISPLAY]` (`hosts/pi/desk.py`): the server's window is
     the director's DESK and a second window the OUTPUT (the match only, no hints). DISPLAY: the
     screen it fills; none: the second screen if there are two, else a window; `window`. F10
     moves it to the next display, then back to a window; closing it leaves the desk running.
     A new shortcut, "AC: Server (2 screens)" (setup_pi.sh); the old one is unchanged.
   - The desk as a vision mixer: PROGRAM (red, a small copy of the output) and PREVIEW (green,
     the next shot); SWAP (Space / Enter / the button) swaps them. A shot (`Shot`) is a layout
     (FULL, 2-UP, QUAD, STRIP, GRID) with a source a pane: AUTO (the director's main view),
     FOLLOW a player, OVERALL, MAP, SCORES; an empty pane shows the players in order, then map,
     scores (STRIP: AUTO in the big pane). A row of buttons (layouts, SWAP, DIRECTOR, 1ST / 3RD,
     REC, KEYS) and live previews of every source (two redrawn a frame, in turn).
   - Mouse: drag a source onto a PREVIEW pane (lined up) or a PROGRAM pane (straight on air);
     a pane onto another of the same monitor swaps them; right click empties; click selects a
     pane, a click on a source fills it; the wheel over PREVIEW changes its layout.
   - Keys: 1-8 / A / O / M / S into the selected PREVIEW pane (Shift: onto the output), Tab /
     left / right select, L / up / down layout, C copies PROGRAM to PREVIEW, Backspace empties,
     D director (A is AUTO here), V, R, F10, F11, E twice (server), H / F1 the keys guide drawn
     on the desk. The one-screen server and spectator are unchanged.
   - The server on two screens: the lobby (who has joined) and the final results on the output
     between games, the countdown on the output, E's prompt on the desk.
   - `View.draw_source(surf, src, whole)` draws any source into a pane; `_draw_results(surf)`;
     `spectate_view.loop` hands mouse events to `view.mouse`, WINDOWCLOSE to `window_closed`, and
     calls `present()` after `draw()`.
   - `tools/make_key_guide.py --platform server`: the server, watching, replays and the desk
     (two pages); `make_release.py` puts it in the Pi zip as SERVER_GUIDE.pdf.
   - Measured on the Pi 5 (desk 1280 x 720 + output 1280 x 720 window, 4 players, HD): 31 frames
     a second with FULL on air, 20 with GRID (nine 3D panes; the one-screen GRID costs about
     the same). Tests: `hosts/pi/tests/test_pi_desk.py` (layouts, keys, mouse, SWAP, the server on
     two screens, a real second window). Not tried with a second monitor: whether SDL on the
     Pi's Wayland desktop puts the full-screen output on the chosen display is unknown.
   - Then (Brian: "take should be rename swap", "the text on score on the small tile is
     too large and is not scaled"): TAKE is SWAP (button, keys guide, `Desk.swap`). SCORES:
     `spectate_panes.draw_score` scales its text and spacing to fit the pane (`SCORE_CHAR_W`, the
     feed's width counted too): the text grew by `text_k` on a small tile but the spacing didn't,
     so the lines overlapped and ran off.
   - Then (Brian: "mouse should work on the menu and should be an option to show the match
     setup. also the director view with the two action cells and the below should be an option
     for the output screen. plus an option to display the controls for the systems connected.
     the click select should only be on the output cell on the desk not the 2nd screen"; asked:
     all three one-screen layouts; the setup on the output between games):
     - A click on a PROGRAM pane on the desk picks it (`Desk.live_sel`): sources and keys go
       straight onto that output pane until a PREVIEW pane is picked (Tab, arrows, a click,
       SWAP). The output window takes no mouse (a version that did was tried and dropped).
     - The server menu with the mouse (`ServerApp.menu_mouse`, one screen and two): a click
       picks a line, on the picked line a click on its left half steps it back, on its right
       half on; the wheel over a line changes it; a click on the START line starts; any click
       puts the final results away. Lines' rects are kept as drawn (`hits`, `start_hit`).
     - Two screens: a last SETUP line, OUTPUT BETWEEN GAMES: LOBBY / LOBBY + SETUP
       (`show_setup`): the match setup (`_draw_setup_list`) left of the lobby on the output.
     - Layouts DIR MAIN, DIR STRIP, DIR GRID (`desk.DIR_LAYOUTS`): the one-screen server's own
       views drawn whole (`Desk.draw_director`, View.panes with the window and layout swapped;
       no keys hints: `View.hints`).
     - CONTROLS (K, a source): each connected kind of device's multiplayer flight controls
       (`desk.CONTROLS`, from the printed key guides: change both together), the devices from
       the server's `duel.devices()` (`Desk.devices`; all kinds when unknown); a thumbnail shows
       only the device names (`CTRL_MIN_PX`). Sources are now 7 x 2.
   - Then (Brian: "the score view does not need to list the players at the bottom, double
     click make that cell full screen. output between games = lobby. the key guides should be
     displayed when the lobby is on, shown in the left column, swapping between game setup,
     with adjustable delay. also when party mode is selected on the raspberry pi players the
     player setup screen is two column, left side keys, right side player setup"):
     - SCORES whole (FULL) no longer has the players' line and feed under it
       (`View.draw_source`).
     - A double click on a PREVIEW or PROGRAM pane (`DOUBLE_CLICK` 0.4 s, `Desk.full_toggle`):
       that shot goes FULL on the pane's source; a double click on it again goes back to the
       layout and sources it had (`Shot.back`; a layout change forgets it).
     - The output between games is always the lobby: who has joined on the right; on the left,
       in turn, the match setup and a page of keys for each kind of device joined (every kind
       while nobody has), `ServerApp.lobby_pages` / `lobby_page` (from the clock), drawn by
       `_draw_keys_page` with "n / m". The OUTPUT line became LOBBY PAGES (OUTPUT): EVERY
       5 / 8 / 10 / 15 / 20 / 30 / 60 S (`LOBBY_EVERY`, default 10).
     - `hosts/pi/key_help.py`: the controls tables (moved out of desk.py) for CONTROLS, the
       lobby pages and the Pi's PLAYER page (`PI_KEYS`).
     - A party's PLAYER page on a wide host with `config.player_keys` (run.py sets the Pi's):
       KEYS (keyboard and game pad columns) on the left, the player's lines on the right
       (`ace._party`, `_draw_player_keys`). Otherwise unchanged (the badge, no party).
     - `fakes.py --device badge|tufty|pi4|zero|pi5`: what the fakes say they are (Brian:
       "set the computer pilots as rp and only 7": now 7 as Pi 5s).
   - Then (Brian: "the x/2 should be in the bottom right corner of the column, option to turn
     off names, and when in capture the flag, the players name should be hidden when behind a
     rock when a player is hidden by the rock from the view of another player", then
     "spectator can display the name"):
     - The lobby pages' "n / m" in the bottom right of the left column (the setup's lines leave
       room for it).
     - N (server, spectator, desk; a NAMES button on the desk): names under the ships and on
       the map off / on (`View.set_names`, `cockpit.SHOW_NAMES`; a flag carrier's *FLAG* stays).
     - In the game, a player behind a field rock has no name under them (`cockpit._draw_obj`,
       `Game.hidden`, the missile lock's test: a line to their middle through a rock's
       sphere); `cockpit.NAMES_THROUGH_ROCKS`, set by the spectator, keeps them on the
       server's and spectator's views. No rocks on the badge or Tufty (build 235), so this is
       the Pi, the CardputerZero and computers. tests/test_field.py checks it.
     - The output's MATCH SETUP leaves out PARTY (Brian: "party mode should not be displayed
       on the output screen").
   - Then (Brian: "yes" to other players' lasers on players' screens; "on the director's
     screen the button should follow the screen with focus, also the button names should fit
     the buttons, player views should always be a 4:3 screen"):
     - The game: another player firing at someone else (not at you) is drawn too: from their
       gun (or the side they fire from) to the ship it is aimed at within FAR_BEAM_CONE, else
       FAR_BEAM_LEN on, in their colour, cut at NEAR (`duel._beam_at_me(..., player=True)` sets
       `Obj.beam_far` / `beam_way` / `beam_view`; `cockpit._far_beam`). Players only, not the
       host's pirates. Every device needs this build to show it; no packet change.
     - The desk: `Desk.focus()` (PROGRAM while one of its panes is picked, else PREVIEW): the
       layout buttons, L and up / down change that monitor's layout; the lit layout is its
       own, in its colour, and its frame is thicker. The wheel over either monitor changes it.
     - Button labels sized to fit (`desk.fit_size`, `BUTTON_CHAR_W`).
     - A player's view is 4:3 in any pane, the output included (`spectate_view.fit43`, black
       bars), in `View.draw_source` and `_draw_pane` (the one-screen layouts too).
   - Then (Brian: "yes" to other players' missiles on players' screens): a missile at
     someone else (another player, or a guest's at the host's ships) is shown as a harmless
     copy (`duel._watch_missile`: Obj.ghost, homing on the target's ship as the game's own
     ghosts do, `Duel.watched`), removed with a burst when the target's game says GONE (the
     GONE packet already went to everyone). No packet change; every device needs this build.
     tests/test_multiplayer.py: C sees A's missile at B, it goes on GONE, C unharmed.
   - Then (Brian: "make other players hits silent. add the 9 cell layout, there should
     always be 4:3 box as a minimum, if the box is larger fill it. on small strip boxes the star
     field should scale and not overwhelm the box"; asked: the one-screen GRID 3 x 3):
     - Others' missile copies explode silently (`Obj.silent`, set by `_watch_missile`; their
       lasers made no sound already).
     - `fit43`: a pane taller than 4:3 gets the 4:3 middle; a wider one is filled.
     - Stars and stardust thinned by the pane's height (`STAR_FULL_H` 480 px: every one at or
       above, every n-th below), so small boxes aren't all stars.
     - The one-screen GRID (and the desk's DIR GRID) is nine cells, 3 x 3: the players, then MAP
       and OVERALL while there is room, SCORES always the last cell (`View.panes`; GRID_W gone;
       `_draw_pane` draws OVERALL).
   - Then (Brian: "I should be able to drag objects on all cells and screens"): the DIR
     layouts have real cells (`dir_n`, `layout_rects`, `Shot.source`: the one-screen views'
     shapes and defaults, following the number of players, `desk.players_n` set in
     `Desk.step`), so every cell on either monitor takes a drop, swaps, empties, double
     clicks. DIR STRIP's big cell keeps the scores over its right side (`_strip_scores`).
     `draw_director` is gone. The output window still takes no mouse (Brian's earlier rule).
   - Then (Brian: "option to choose where the small cells are located, 4 cells main middle 4
     cells", "two main cells, two rows of four below. the number of displayed cells change with
     the number of players", "left side full 4:3 and right players kills and flag captures",
     "drop the controls(k) from the desktop"):
     - STRIP has a small cell per player (`layout_n`, `players_n`), placed by `Shot.side`
       (SIDES: RIGHT, LEFT, BOTH SIDES: half each side, the main in the middle; `_strip`), for
       DIR STRIP too; the CELLS button and B step the focused shot's.
     - 2 + CELLS: two big cells (AUTO, OVERALL by default) over rows of four small ones, a
       player each (one row for up to four players); rows ROW_H of the height. MAX_PANES 10.
     - 4:3 + SCORES: a full-height 4:3 cell (AUTO) and SCORES in the rest.
     - The scoreboard in Capture the Flag: FLAGS n on each player's line (this round's
       captures, from the spectator's tally).
     - CONTROLS left the desk (source, K, its drawing); `key_help.py` stays for the lobby's key
       pages and the Pi's party PLAYER page.
     - The buttons in two rows (the layouts and CELLS, then the rest), so the names stay
       readable.
   - Then (Brian: "when there is an odd number of players, add a blank cell, in quads, 2 +
     cells, grid all cells. the swap button to the center of the row"): STRIP and DIR STRIP
     round the small cells up to even (`even`: as many each side on BOTH SIDES), 2 + CELLS
     to whole rows of four, DIR GRID always all nine cells; the spare ones are BLANK cells
     (`desk.BLANK`, drawn empty, take a drop like any cell). SWAP sits in the middle of the
     second button row, the other buttons either side.
   - Then (Brian: "the cell text is clipping the edge of the cells, smaller text"): small
     cells' labels go through `spectate_view.corner` (fitted to the cell's width, kept 3-5
     canvas units off its edges, whatever `text_k`), TEXT_MIN 1.1 -> 0.9, and the big
     caption (FOLLOWING / OVERALL with the mode line) only on a cell that needs no text_k.
   - Then (Brian: "the score table two columns for more than 4 players and have the text fill
     the space available, remove the dir views"): `draw_score` takes `score_lines(spec,
     parts=True)` (head, players, rest), puts the players in two columns over
     SCORE_COLS_OVER (4), and scales the board to fill its cell (up to SCORE_K_MAX times;
     feed lines shrink on their own so a long one doesn't hold the board down). This is the
     one-screen server's scores pane too. DIR MAIN / STRIP / GRID are gone from the desk
     (`dir_n`, `DIR_LAYOUTS`, the STRIP scores overlay); the one-screen server keeps its own
     MAIN / STRIP / GRID.
     4:3 + SCORES keeps its scoreboard in one column (Brian: "the 4:3 + scores is single
     column"; `draw_score(cols=1)` through `Desk.score_cols`).
   - Then (Brian: "the convoy ship should block the view of ships, objects behind it"): the
     convoy (kind "convoy") is drawn solid (filled black under its lines) on every device, the
     badges included, and when there is one the objects are drawn far to near
     (`cockpit._draw_world`, sorted by `_far`), so it hides ships, names, lasers and marks
     behind it; also in the spectator and server views. Costs on the badge: one sort of
     the objects and the convoy's fill a frame, convoy modes only; not measured.
   - Then (Brian: "the count down text should be large across all screens, the esc to exit to
     lobby does not work"):
     - COUNT_SIZE 72 -> 140, GO_SIZE 52 -> 100 (badge, Tufty, Pi, CardputerZero), and the
       server's output draws its countdown at COUNT_SIZE too (was 48), with a shadow.
     - Esc in a multiplayer flight was the escape pod, which multiplayer turns off (build 232),
       so it did nothing though the Pi's guide said it leaves. Now the first Esc says ESC
       AGAIN: LOBBY (2 s, `ace.ESC_LOBBY` / `ESC_AGAIN`), a second leaves for the lobby as the
       menu's RETURN TO LOBBY (`AceCommander._to_lobby`). Not on a screen (Esc is back there).
       Not tried on the badge.
   - Then (Brian: "on the second window/screen remove the game type and place the game timer
     in the top right hand corner and should stop at the game end. the follow text should be
     central at the top"): the desk's views have `View.out_style` (True in `Desk`):
     FOLLOWING / COCKPIT / OVERALL centred at the top, DIRECTOR under it, no game type (nor
     the feed's WATCHING ...: MODE line; the feed starts under the clock). The output gets the
     round's clock top right, once whatever the layout (`View.clock_text`: time left with a
     limit, HOLD for the convoy and station, else the time so far; held at its value once
     the round is over). The one-screen server and spectator are unchanged.
   - Then (Brian: "destroyed text only needs to be on screen for 1 second"): the spectator's
     and server's views (output, desk, one screen) show DESTROYED for DESTROYED_SHOW (1 s)
     after a player dies (`spectate.Seen.dead_t`, counted in `Spectator.step`;
     `spectate_view.destroyed`); OUT (no lives left) stays. The players' own screens and
     the kill messages are unchanged.
   - Then (Brian: "add picture in picture", "it should be floating"): layout PIP (after FULL):
     the whole shot (AUTO) and a 4:3 inset (the first player) PIP_W (0.3) of its width,
     where `Shot.pip` says (shares of the shot; PIP_AT at first; copied with the shot, so
     SWAP takes it on air). Dragging the inset on its own monitor moves it (`Desk._float`,
     live as the mouse moves; clamped inside); let go off the monitor it goes back; onto the
     other monitor its source goes there as any pane's. Clicks and drops find the top pane
     first (the inset), and a shot's later panes are filled before drawing, so the inset is
     solid.


- **Build 247** (2026-12-09, Brian: "a lighter shade of the wireframe line to be filled in ... for
  all modes on the pi builds including the servers", "make it a switchable option"):
  **SHIP FILL: BLACK / DIM** on the Pi.
  - `cockpit.FILL_TINT` (0: the hiding fill is black, as on every device before; else the share of
    the ship's own colour, `FILL_DIM` 0.25). `_fill_hull` / `_fill_pts` / `_draw_cut` and
    `draw_ship` pass the ship's colour; `_fill_rgb` picks the fill's. The same polygon, drawn
    once, in another colour: no alpha (the Pi's Ctx draws alpha on a full-screen layer, slow). The
    badges and the Tufty never set it, so they are unchanged. A hit ship's fill is dim red.
  - `hosts/pi/fill_pref.py`: kept in pi.json (merged, so the layout / full screen / HD
    settings stay). The game: OPTIONS > DISPLAY > SHIP FILL (`Host.toggle_fill`); the server,
    spectator, desk and replays read it when they start and **T** switches it (keys guide on the
    desk); `run.py --fill black|dim` sets it from a shortcut (kept too).
  - It colours the fills each mode already makes: the spectator, server and desk have
    `SOLID_SHIPS` on, so every ship and big rock; the game flying keeps its own rules (a ship's
    hidden parts, the convoy, up to 3 rocks), so DIM shows there only where something is filled.
  - Cost: a 24-ship solid frame drawn with the Pi's pygame Ctx at 1280 x 720: 1.4 - 1.5 ms black,
    1.3 - 1.5 ms dim (noise) on this computer, not a Pi. Not tried on a Pi 5 by eye, nor with
    the real second monitor. Tests: `test_pi_fill.py`; `test_pi_elite.py` expects "fill" in pi.json.

- **Build 248** (2026-12-09, Brian: "add a fill per ship, rocks too, the rings as well plus the
  space stations"): SHIP FILL is now **BLACK / DIM / OFF** and fills everything, in every Pi mode
  (the game flying, the server, spectator, desk, replays); BLACK is the default.
  - `fill_pref.apply(ck, mode)` sets `cockpit.SOLID_SHIPS`, `FILL_RINGS`, `FILL_SMALL_ROCKS` and
    `FILL_TINT`; OFF is the badges' rules (a fill only where something is covered). Cycle:
    OPTIONS > DISPLAY > SHIP FILL, T in the views, `--fill black|dim|off`; kept in pi.json
    (an old "black" is now this).
  - Ships and stations: every one filled (the station's fill no longer waits for a disc or a ship
    behind it: `_draw_space`). Rocks: the field's small ones too once they are drawn as lines
    (`vpr >= WIRE_MIN`; a far one stays a batched dot). Rings: a band, twelve four-cornered
    pieces between the outer and inner outlines (`_fill_band`), so the hole stays see-through
    (it was never filled, 227: a hoop). The convoy is as before, solid on every device.
  - Scene of seven objects, Pi's pygame Ctx at 1280 x 720, this computer, not a Pi: 0.8 - 1.0 ms
    OFF, 1.3 - 1.4 ms BLACK or DIM (the cost is the fills, not the colour). Tests: test_pi_fill.py
    (modes, ring band holds not the middle, station, small rocks, the line, kept).
- **Build 249** (2026-12-09, Brian: "there are fills between aerials and the body"): a ship's
  fill went round every vertex, so a gun or aerial tip (Cobra Mk I and III, Asp), the Krait's
  prongs, the Gecko's and Moray's front lines, the Missile's fins and the Constrictor's unused
  vertex pulled a black wedge out from the body. `Blueprint.core`: the vertices left once every
  line hanging off the body (a vertex on one edge only, again until none is left) is taken off;
  `draw_ship` fills round those. The lines are still drawn. Every device (the convoy's fill on
  the badges too). Tests: test_pi_fill.py (every ship's fill corners on two body edges; a Krait
  from above fills only its body).
- **Build 250** (2026-12-09, Brian, a duel on the server, shooting at each other: "auto on the
  server is not working, focus was not changing"): the director only counted a fight within
  3000 (`FIGHT_NEAR`), but lasers reach `game.LASER_RANGE` (14000), so a duel's shooting never
  counted and AUTO stayed on OVERALL. Now (`spectate_panes.Director`):
  - `FIGHT_NEAR = game.LASER_RANGE`: firing at someone a laser reaches is a FIGHT.
  - A missile after a player (`spec.shots`): follow that player (MISSILE).
  - Nothing happening: after DIR_MAX of OVERALL, the next live player in turn for DIR_MAX, then
    OVERALL again (TOUR), so AUTO never sits on one view.
  Every view with AUTO uses it: the one-screen spectator and server, and the desk's AUTO.
  Tests: test_pi_spectate_view.py (a fight 8000 off, a quiet game tours, a missile; they fail
  on the old director).
- **Build 251** (2026-12-09, Brian: "in between rounds F not returning to lobby"): a round's
  result screen says "F: leave game", but the ship is still flying (held), where F is speed up,
  so nothing happened; and destroyed, F went to the title. Now `Duel.f_leaves()` (a round's
  result showing, or disqualified) lets F (cancel; Esc on a keyboard) leave for the lobby
  (`ace._to_lobby`, END to the others), and destroyed in a multiplayer game F goes to the lobby
  too. In a round F is still speed up. Tests: test_duel.py (both fail on the old code).
- **Build 252** (2026-12-09, Brian: "is there any way for the smaller payload", "do 1 and 2"):
  the badge app 366 KB -> 300 KB, its store tarball 400 KB -> 330 KB (1.0.0's files).
  - No documents on the badge: `build_mpy` leaves out every .md (PROTOCOL.md, 20 KB) as well
    as README.md; `make_release` puts LICENSE and a short README (pointing to main) on the
    release branch instead of the full one (26 KB). The Pi zip keeps both. `app.py` deletes an
    old PROTOCOL.md (the store's update writes over the folder without deleting).
  - `-O3`: no line numbers in the .mpy files (307 -> 288 KB of code). A crash names the
    function, not the line; `build_mpy.py --lines` keeps them for a badge being debugged.
    The game has no asserts. Checked: a build has no .md, game.mpy 36.8 KB against 40.0 KB
    with --lines. Not yet loaded on a badge.
- **Build 253** (2026-12-09, Brian: "the spectator view the chase camera look over shoulder with
  the target in full view if possible", "for testing use the lines build"):
  - Spectator / server / desk follow views (`spectate_view.Camera.follow`): with an enemy ahead
    (a player not on the team, or a pirate, within `game.LASER_RANGE` and `TARGET_CONE` of the
    nose; nearest and most ahead first), the camera sits FOLLOW_BACK behind the ship on the line
    from the target, SHOULDER_SIDE to its right and SHOULDER_UP up, looking at the target: the
    ship low on the left, the target in the middle. A target is held TARGET_HOLD (2 s), then
    kept while still ahead unless another scores TARGET_STICKY better. Nobody: the plain chase
    view as before; the camera eases between them. 1st person (V) unchanged.
  - `build_mpy.py` keeps line numbers by default (testing on a badge); `--small` is -O3 as a
    release; `make_release.py` still builds releases with -O3 (291 KB of code for 1.0.0).
  - Tests: test_pi_spectate_view.py (over the shoulder, the target centred, team-mates and ships
    behind not targets, the hold, pirates, plain with nobody ahead), test_build_mpy.py.
- **Build 254** (2026-12-09, Brian: "set up some computer pilots, 7 max", then "max number cpu
  pilots should be eight" and "make them grab and chase the flag"; chose a server menu option
  and EASY / NORMAL / HARD): `hosts/pi/bots.py`. The server's SETUP has COMPUTER PILOTS
  (OFF, 1-8) and, with any, SKILL, in a group under HOSTING (`server_view.cpu_rows`; kept as
  `cpu_n` / `cpu_skill` on the server's Duel). The server flies them itself:
  - Each pilot is a player like any other: its own player id on the server's link
    (`server.Tee.add_bot`; `send_as` sends under that id: `send_raw` with the envelope, or a
    link's own `send_as`; `net_relay.Link` got `send_raw` and `own`, so the pilots' echoes
    aren't relayed again), a `duel.Duel` and a `Game`, so badges, Pis and the spectator see
    one more ship. Named "CPU ACE" ... "CPU HAWK"; a random ship when players choose. No
    packet change.
  - They join the server's game as far as there is room, a person first: someone asking to
    join a full game gets a pilot's place (`Bots.room`; the pilot says LOBBY, then goes after
    LEAVE_FOR). In the lobby they leave one place open (a full game isn't offered to a
    person's badge, so nobody could ask); at START the last pilot takes it (`Bots.fill`: the
    server adds it to its guests, it hears START as joined). After a game they join the
    next; HOSTING OFF sends them all home.
  - The pilot is fakes.py's (nearest enemy rolled to the top, nose pulled up to it, laser in
    the sights, turn away from anything within BREAK_R). SKILLS: EASY looks at its controls
    every 0.45 s, steers gently, aims up to 0.1 rad off and fires half the time, no missiles
    or ECM; NORMAL 0.12 s, small aim error, 80%, a missile every 20 s once locked, ECM after
    0.8 s; HARD every frame, no error, always, a missile every 8 s, ECM at once. First kill
    in a two-pilot duel (8 seeds): EASY 13-43 s or none in 90 s, NORMAL mostly 4-6 s, HARD
    mostly 3 s.
  - Capture Flag (`ctf_pilot`): carrying the enemy flag, home through its own ring; an enemy
    has ours: after the carrier; the enemy flag free: line up LINE_UP out on that ring's axis
    (the rings are on the world's z axis, worked out in the pilot's view from `Game.anchor`),
    then through the middle; a team-mate has it: fight as usual. Fires at any enemy in its
    sights on the way. Four NORMAL pilots, 150 s: 9 flags taken, 2 captured (the fight-only
    pilot took none). Any pilot turns away from a rock just ahead (ROCK_CLEAR), untested with
    a real field (the test rig's games have none).
  - Not done: the convoy and station modes (they just fight).
  - Cost: eight NORMAL pilots with the server and its spectator, 1.5 ms a frame on this Pi
    (no field). Tests: `hosts/pi/tests/test_pi_bots.py` (setup lines, joining, flying and
    killing, back after a game, a person first and the open place, eight at START, teams two
    a side, Capture Flag, HARD's missiles, EASY slower than HARD, hosting off);
    test_pi_server's setup rows moved by one.
- **Build 255** (2026-12-09, Brian: "unable to [see] the kill table on the results, the scores
  run over each other on the auto screen"): the server's results fit (`hosts/pi/results_pane.py`).
  - With eight players and their awards the final results ran off the bottom, so the kill table
    was never seen; long names ("CPU GHOST", build 254) and ratings ("MOSTLY HARMLESS") ran into
    the next column, worst on a 4:3 screen.
  - Columns now come from the text's own widths (`_width`: the window's font, `_columns`), and the
    whole panel shrinks (to `K_MIN` 0.6) to fit the screen's width and height. The round's panel
    is laid out the same way, centred, with a gap between ROUND and GAME.
  - Test (test_pi_tally): eight players with two awards each at 1280x720 and 1024x768: all eight
    kill-table rows drawn on the screen, and no text overlapping another on the same row. The old
    layout fails it.
- **Build 256** (2026-12-09, Brian, with a photo of the director's desk: "the scores on the bottom
  overlap each other, 2 rows", the same on the output screen): the players along the bottom of the
  spectator's MAIN layout (`View._draw_players`) are sized by their text (`results_pane._width`);
  when one row can't hold them all they go in two rows (each centred), and the text shrinks if a
  row still won't fit. Eight "CPU ..." names: two rows of four at 16:9 and 4:3; four stay on one
  row. Test in test_pi_spectate_view (no overlaps, inside the view). Needs build 255's `_width`.
- **Build 257** (2026-12-09, Brian, photo of the output screen: "the director messages and game
  messages can clip each other, make the game messages smaller and start lower down"): on the
  two-screen output (and the desk's monitors, `out_style`) the feed starts at `FEED_OUT_TOP` (52,
  under the caption's DIRECTOR line), at size 8 (was 10) every 11, and a line wider than the right
  half shrinks to fit. The spectator's own window is unchanged. Test in test_pi_spectate_view.
- **Build 258** (2026-12-09, Brian: "the scores text should justify to the left, on the double
  rows on the auto screen, players names should be small and not clip over other text"):
  - The players along the bottom, in two rows: in columns, each name from its column's left.
  - Players' names under their ships on the Pi's spectator / server / desk: `NAME_SIZE` 7 (was
    10), placed last: `cockpit.NAME_SINK` (None on the badge: drawn there as before) collects
    them, the views note where their own text went (`_rec_text`, `names_placed` round each
    pane), and `place_names` puts each name, nearest first, under its ship or moved down / up
    (`NAME_TRIES`) to clear that text and the other names, or leaves it out if nowhere is clear.
  - Tests in test_pi_spectate_view (columns from the left; names small, clear, left out).
    cockpit.py compiled with the badge's mpy-cross; no change on the badge.
- **Build 259** (2026-12-09, Brian: "the desk lobby when full screen the names and ships clip,
  don't when a window", then "the player name with their ship name under them, in smaller
  font"): the server's lobby (`server_view._draw_lobby`; the desk and the output's lobby):
  - Each entry is two lines: the player's number and name (14), their ship under it (9, grey),
    the device tag beside both (`ENTRY_H` 27, `ENTRY_NAME` 13). The whole list scales (to 0.5)
    to the height left above ABOUT. The clipping was on a squarer full screen (5:4, 4:3): the
    ship names, right-aligned, ran into long names ("CPU COBRA"), and the setup's hints off the edge.
  - `fit()`: a line shrinks to its column's width: the setup lines, START, the hints, JOINED,
    ABOUT, OTHER GAMES, the output's MATCH SETUP.
  - Test in test_pi_bots: seven pilots, FREE FOR ALL and TEAMS, at 1280x1024, 1024x768 and
    1920x1080: ship names under and smaller, no text overlapping.
- **Build 260** (2026-12-10, Brian: "the player scores visible during a round should vanish
  between rounds, not the round end score table"): the players' names and scores along the
  bottom (`View._draw_players`, MAIN layout, the desk's whole-screen sources and the output) are
  not drawn while a round is over (`spec.result`), so they don't sit under the round's table; they
  come back when the next round starts. The round's table is unchanged. Test: test_pi_tally.
- **Build 261** (2026-12-10, Brian: "the capture the flag game - option to change the distance
  between flags"): Capture Flag's HOSTING page (badge, Tufty, Pi, server's SETUP) has
  **RINGS: NEAR / NORMAL / FAR**, each ring 3000 / 5000 / 7500 from the middle
  (`duel.RING_DISTANCES`, `Duel.rings_pick` on the page, `rings_i` / `ring_z()` for the game).
  - Sent in bits 5-6 of the HELLO's device and field byte (`RINGS_SHIFT`, PROTOCOL.md 4.2.4): 0 is
    NORMAL, so no new envelope. A device on 1.1.0 or older in a NEAR or FAR game puts its rings at
    5000: everyone should be on this build when RINGS isn't NORMAL.
  - The rings, starts (still `RING_BEHIND` behind their ring), ring crossings, rocks, the
    computer pilots (`bots.ring_point`) and the spectator all use the game's distance.
  - The rocks: `field.make(seed, kind, ring_z)` moves the open tubes with the rings and spreads
    NORMAL's field along z with them; at NORMAL the fields are exactly as before (checked against
    main for every 3001st seed). DENSE / HUGE's edge (`field.sphere_r`) grows to at least
    `ring_z + EDGE_ROOM` (4000), so FAR starts aren't near the edge (DENSE FAR: 11500).
  - Tests in test_field (each distance and field: rocks clear of rings, starts and tubes; START
    carries it; a NEAR ring takes the flag; NORMAL by default); `tests/render_lobby.py` draws
    lobby_host_ctf.png. PC only; not on a badge.
- **Build 262** (2026-12-10, Brian: "for the server version, be able to set a distance value"):
  the server's SETUP line RINGS is a distance, left / right in 500s from 2500 to 10000
  (`duel.RING_MIN` / `RING_MAX` / `RING_STEP`), shown as "RINGS: 5000 (NORMAL)" on a preset.
  Badges, Tufty and Pi players keep NEAR / NORMAL / FAR (a server's own distance shows as its number
  in their lobby). `Duel.rings_pick` and `ring_dist` are distances now (were indexes).
  - On the air: a preset keeps its code (0 NORMAL, 1 NEAR, 2 FAR); any other distance is code 3
    with a step number 0-15, its low bits in the convoy options byte's bits 5-7 and its high bit in
    the device byte's bit 7 (`ring_code` / `ring_from`, PROTOCOL.md 4.2.3-4.2.4). No envelope change;
    a device before build 262 puts the rings at 5000 for code 3. Those were the last free bits in
    both bytes.
  - 2500 is the least: at 2000 the middle blocker came within ~700 of a ring.
  - Tests in test_field: the steps and their ends, every distance through ring_code / ring_from,
    START at 2500 / 6500 / 10000 (both games' rings and starts, convoy options and FIELD unharmed),
    every distance and field kind: rocks 1000 clear of the rings, 300 of the starts, out of the
    tubes, the starts inside a DENSE / HUGE edge. PC only.
- **Build 263** (2026-12-10, Brian: "player keeps flag when disqualified, keys should always be
  displayed in lobby in party mode, drop the v key to change views, make sure text does not clip
  on the keys display", then "below the left hand bars, display team colour"):
  - **The flag:** every route tried in tests already sent a disqualified carrier's flag home
    (a guest, the host, a server's game, the match ending on it), so the cause wasn't found. A
    safety net: each frame the host sends home any flag carried by a player out of the match
    (`_is_out`: disqualified or out of lives) in `_host_step`. Tests in test_field.
  - **V dropped:** no longer the next view in flight (1-4 and the menu's VIEW line stay). The
    game pads keep their next-view button (right stick click; the Micro's -) as a pad action
    ("view" in `pad_pi`), no longer through V. Key guides and `key_help` say 1-4.
  - **Keys in a party's lobby (Pi, wide):** hosting and joining a party show the keys left, as the
    PLAYER page does (`ace._Shifted` moves the lobby page right by `LOBBY_KEYS_DX`).
  - **No clipping:** the Pi's fitter now checks text side by side on one line (`fit_core.cols_clear`,
    `COL_GAP` half a line apart) and makes the text smaller, down to `MIN_COL_K` 0.6, until the
    columns are clear; a page too wide for the window is squeezed across down to `SQUEEZE` 0.6 of
    plain (it used to run off the edge). The PLAYER page's keys had run together at 800x600.
    Tests in test_pi_wide at 16:9, 4:3, 5:4.
  - **Team colour:** the Pi's Elite dashboard shows TM and a swatch in our team's colour with its
    name (RED / BLUE, DEFEND / RAID) under the left-hand bars in team modes (`Duel.team_mark`,
    `cockpit.team_mark`, `dash_pi._team`). Not on the badge or the Tufty.
  - PC only; not on a badge.
  - **Later the same day** (Brian: "team colour round the bridge screen and single line between
    tufty gauges and external display"): in a team mode the 3D view is framed in our team's colour,
    on the Pi's Elite layout (`dash_pi.TEAM_T`, its bottom the dashboard's top line, drawn in the
    team colour) and on the Tufty (`dash_tufty.draw_view_edge`, under the LED border, BORDER thick).
    The Tufty's view and gauges now have one line between them: the dashboard's own top rule is
    gone; the view's bottom edge (grey, the team colour, or the LED border's bottom when lit) is it.
  - **Then** (Brian: "the pi does not need the border and drop the team label"): the Pi has no
    frame round its view (the Tufty keeps it) and the swatch under its left-hand bars is just the
    colour, from the labels' edge to the bars' end, no TM or name.
- **Build 264** (2026-12-11, Brian: "when party mode on when player/server quit game should
  return to the server lobby. on the capture the flag the out of bounds did not trip when I
  flew out of bounds"):
  - **A party's game left or ended: back in the host's lobby.** `Duel.stop` in a party game:
    a guest asks its host again (`join(host_p)`, unless the host hasn't been heard for `GONE`:
    then the MULTIPLAYER page as before); a host hosts again in the same mode, PARTY still on
    (a server already did). Esc twice, the host or server ending it, or the last round: all
    the same path. Not a party: unchanged. `ace._party_next`: after a party's game the PLAYER
    page for the next player opens once the host has us back (the lobby's own ask), not twice;
    hosting, at once as before.
  - **Capture Flag's edge in every field.** It was DENSE and HUGE only (build 231), and FIELD
    is NORMAL by default, so flying off in a NORMAL (or NONE: a badge or Tufty playing) game did
    nothing. Now every Capture Flag game has the sphere `field.sphere_r` (10,000, more for FAR
    or far server rings) as its edge: FIELD EDGE, RETURN TO FIELD and the 10 s count, then
    DISQUALIFIED. NORMAL's rocks are all inside it (measured: at most 6,792 at 5,000 rings,
    11,875 at 10,000 against an edge of 14,000), and every start is inside the warning.
  - Tests (test_field): the edge on NORMAL and NONE; a party guest who leaves asks its host
    again and is back in its lobby; the host hosts again; not a party, the lobby; a host gone,
    the lobby. Tried only on the PC, not on badges or the Pi 500s.
- **Build 265** (2026-12-11, Brian: "add a waiting room for server games when a game is being
  played"; then "if a player quits in play mode and a game is running they are sent to a
  waiting room, with option rejoining game unless disqualified"):
  - **The waiting room.** A server with a game on is listed on the MULTIPLAYER page
    (`duel.in_game_server`: its HELLO is FLYING with SERVED; "CAPTURE FLAG: IN GAME, WAIT"
    under it). Joining it is its waiting room (`Duel.waiting_room`): WAITING ROOM, the
    server, GAME IN PROGRESS and the mode, how many wait and who (`Duel.waiters`: everyone
    heard sending JOIN to it). The server keeps the JOINs heard while flying in order
    (`Duel.waiting`) and `host()` makes them its next lobby's first guests (up to the mode's
    places), before the players coming back from the game. Player-hosted games aren't listed
    while on (a waiting room is a server's).
  - **Leaving a server's game part-way** (Esc twice), party or not, goes to that server's
    waiting room (`Duel.stop`; build 264's party rule still covers a game that ended). While
    the game it left is on (its id still in the server's guests), C: REJOIN GAME
    (`can_rejoin` / `rejoin`) sends HELLO with the new role **REJOIN (5)**: the server puts it
    back in its old slot (`_readmit`, guest index + 1) and sends START again; the player
    starts as at the beginning and the server's STATE gives it the match, time and scores;
    the other players and the spectator (`spectate._readmit`) take it back in on its FLYING
    HELLO. Not if it was out of the match when it left (disqualified at the field's edge, or
    out of lives: `left_out`), and the server checks again (`_may_return`). PROTOCOL.md: the
    role and section 5 step 9. No envelope change: older devices never send REJOIN.
  - `server.py`: hosts again only if `stop()` didn't (a party's stop does, with the waiting
    room; hosting twice emptied it).
  - Tests: `tests/test_waiting_room.py` (a server, three players and a latecomer: listed,
    waiting, kept in order, left and back in at its old slot with the server's score, the
    others take it back, disqualified can't, the next lobby takes the waiting room first, a
    player's game isn't listed); test_pi_spectate (the spectator takes it out and back in).
    Tried only on the PC, not on the Pi 500s or badges.
- **Build 266** (2026-12-22, Brian: "The adafruit controller should also be adding to the tufty
  build"): Adafruit's Mini I2C Gamepad with seesaw (5743) on the Tufty as well as the Qw/ST Pad.
  - `hosts/i2c_pads.py`: looks for a Pad (0x21, 0x23, 0x25, 0x27), then a gamepad (0x50-0x53, its
    chip and product number checked, so nothing else at those addresses is taken for one). START
    is +, SELECT is -; the stick past half way is the D-pad in menus, and in flight steers in
    proportion through `AceCommander.analog`, as the Pi's game pads do. Hints name START / SELECT.
    The driver is ours, from the seesaw's registers.
  - Tests: `tests/test_i2c_pads.py` and a section of test_tufty_host, on a stand-in I2C bus. Not
    yet tried with a real gamepad.
- **Build 267** (2026-12-22, Brian: "Write two new versions of ace commander, one for the Pimoroni
  presto and the Pimoroni Pico system. The presto will use Pimoroni i2c joypad or the adafruit"
  gamepad): `hosts/presto/`. The whole game but multiplayer on the platform layer, the badge's
  round layout at 240 x 240, sound on the buzzer (GPIO 43), the LED ring on the 7 back LEDs, "PLUG IN A
  PAD" until there is one (either can be swapped while it runs). No touch controls. The compiled
  build (331 KB) played in real MicroPython 1.29 on the PC with the firmware's calls stubbed: 475 KB
  of heap. Not yet run on a Presto.
- **Build 268** (2026-12-22): `hosts/picosystem/`, combat practice only. Asked, Brian chose to leave
  multiplayer out (it has no radio, and no room).
  - The firmware's heap is 204,160 bytes (from its link map), about 197 KB of it usable; the game's
    modules alone take more than that. `trim.py` cuts them as the build is made (game.py 150 to
    91 KB of source, cockpit.py 101 to 30), all compiled; 25 of the 31 ships are read one a line.
  - Measured in a 32-bit MicroPython 1.29: modules 76 KB, with the ships 122 KB, at most 168 KB in
    18,000 frames of three bots' fights (every ship flown, Thargoids, high waves), one of them in a
    178 KB heap.
  - Its own app: title (ship, level, volume, pitch), dashboard under a 120 x 92 view, menu on
    X + Y, best scores. Sounds are one `Voice` each, not `sfx.py`'s tunes.
  - Not yet run on a PicoSystem. **Its frame rate is the open question**: the RP2040 has no
    floating point hardware, and the firmware collects garbage every frame.
- **Build 269** (2026-12-22, Brian: "The Pico system version, what if the single player mode was
  dropped, only combat and some of the multiplayer modes with computer pilots"): DUEL, FREE FOR ALL,
  TEAMS and CAPTURE FLAG on the PicoSystem against 1 to 5 computer pilots (`pico_match.py`).
  - Not duel.py (170 KB of source, for keeping several devices in step) nor `hosts/pi/bots.py` (a Game
    a pilot): the pilots are ordinary ships in one Game, whose AI can already hunt another ship
    (`Obj.prey`). `Match` picks targets, credits kills (`Fight.now`: whose turn it is), brings back
    whoever was shot down and runs the flags. One pilot a side goes for the flag; everyone goes for
    whoever has theirs. Its rules are simpler than duel.py's (no lives, rounds or settings but MODE
    and how many); CONVOY and STATION are not there.
  - Pilots were too tame with practice's gunnery (a player sitting still was hardly ever shot down).
    `RELOAD`, `PUNCH` and `AIM` measured with bots on the PC, 4 matches each: a clumsy player's duels go
    3:0 on EASY, mostly won on NORMAL, lost on HARD. To be tuned by a person.
  - Lines are now cut 300 pixels off the screen (a shot from close by was 3000 pixels long).
  - 32-bit MicroPython 1.29: modules 85 KB, with the ships 134 KB, at most 171 KB in 21,000 frames of
    every mode, one run in a 180 KB heap. Not yet run on a PicoSystem.
- **Build 270** (2026-12-22, Brian: "Android phone, make the single file for the PicoSystem"):
  `build_picosystem.py --uf2 FIRMWARE`: one .uf2 with Pimoroni's own v2.0.0 firmware, unchanged, and a
  new littlefs drive (from 0x10100000) holding the game, its `main.py` and a `launcher.py`. Copied to
  the RPI-RP2 drive (X held at switch-on). It erases what was there. Made on a PC, not in git (`build/`).
  - `launcher.py` (which the firmware's boot.py imports if A is held at switch-on) is one of Pimoroni's
    examples, not part of the firmware: without it, holding A stopped at a blank screen, and the README
    said to hold A. The one file has a do-nothing one, and the README is put right.
  - Tried in an emulator (rp2040js, with the end of each screen transfer supplied by hand): the whole file
    starts, shows the title and flies. Practice 20-37 frames a second with one ship about, TEAMS 20 at the
    start. The emulator doesn't time the flash memory, so a real one will be slower. Its drive was also
    read and written by MicroPython 1.29's littlefs. **Not yet run on a PicoSystem.**
- **Build 271** (2026-12-22, Brian: "it working on the pico, menu text is cliping the boton line"): **the
  PicoSystem build runs on a real one**, from build 270's .uf2 put on with an Android phone. The title's
  settings moved up 6 pixels and BEST and "A: fly" 2 (the y lost its tail), its ship a little smaller and higher.
- **Build 272** (2026-12-22, Brian: "added the debug menu, plus in dual, shield and Energy. Seem to go very
  quick"): on the PicoSystem:
  - DEBUG on the X + Y menu (`pico_ace.CHEATS`): INVINCIBLE, DAMAGE HALF / NORMAL / DOUBLE, FULL SHIELDS,
    MISSILES, ADD A BOMB, KILL ENEMIES, ADD AN ENEMY, NEXT WAVE, FRAME RATE (with the memory free). No best
    score from a flight with a cheat. Take "DEBUG" out of `pico_ace.MENU` for a release without it.
  - The pilots hit too hard: `PUNCH` 1.6 / 1.9 / 2.2 to 1.2 on every level, `RELOAD` 0.55 / 0.4 to 0.6 / 0.5
    on NORMAL / HARD. A player who does nothing in a duel, from the first hit to the end (median of 60):
    NORMAL 18 to 32 s, HARD 3.3 to 16 s, EASY 73 to 113 s. Build 269's bots were seldom hit, so hid it.
  - On Brian's PicoSystem (2026-12-22): "seems better, working well fps is reported as 20" (which game mode
    not said). The emulator (build 270's note) showed 20 in TEAMS too, so it is a fair guide to the speed.
- **Build 273** (2026-12-22, Brian: "Is there a way to tell the battery status on the Pico"): bars on the
  PicoSystem's title screen, bars and voltage under the X + Y menu, and BATTERY LOW in flight. The
  firmware's `battery()` is the voltage on a straight line (2.8 to 4.1 V), so 46 is 3.4 V, nearly empty: the
  bars start at 3.45, 3.6, 3.75 and 3.9 V (`pico_ace.BARS`; from how lithium batteries usually
  discharge, not measured on a PicoSystem).
- **Build 274** (2026-12-22, Brian: "Pico will release as a uf2 file. No need to turn off the debug menu"):
  `make_release.py` makes `ace_commander-picosystem-V.uf2` in place of its zip, and its key guide as a PDF
  beside it (`make_key_guide.py --platform picosystem`). `build_picosystem.py --uf2` downloads Pimoroni's
  firmware itself (checksum fixed). The licences of the firmware's parts go on the .uf2's drive
  (`FIRMWARE_LICENSES.txt`). DEBUG stays on. The game is build 273's.
- **Build 275** (2026-12-22, Brian: "For the raspberry pi version, I would like a photo mode, where I can
  select and position ships and other objects. Launch missiles and fire lasers, play each shot in slow motion,
  and play forwards and backwards at a frame a time"): `run.py --photo`, `hosts/pi/photo.py`, and an "AC: Photo
  Mode" shortcut (`setup_pi.sh`). Pi and PC only; the game, the badges and the packets are unchanged.
  - A shot is a set-up and a list of events on a 20 s bar, 60 frames a second. The events are worked out once into
    paths, so backwards and slow motion (to 1/32, drawn between frames) are look-ups, the same every time.
  - Moving or turning something at a later frame changes the set-up so that it is there then.
  - F / M hit the target set with T, else the nearest thing straight ahead. Missiles destroy, lasers only hit;
    Shift swaps each. Stations, the freighter, rings, the planet and the sun can't be destroyed.
  - The 3D is worked out at 4 times the game's 240 lines while it draws (`SUB`): corners are whole pixels, which
    would jump about in slow motion.
  - About 3 ms a frame at 1280 x 720 on a cloud PC, no display. **Not yet run on a Pi.** No game pad controls.
- **Build 276** (2026-12-22, Brian: "Add controls for the ships including first person mode and their other view
  points, swap between ships by clicking on them. Should be able to select colours of ships and weapons, and type of
  ship on the fly also add a destroy button and able to turn on/off colour fill on shops and object plus play back
  mode for recorded games"): photo mode; still Pi and PC only, nothing in the game changed.
  - Flying: Enter takes the selected ship's controls (the game's turn rates) and the clock starts at the first
    touch. The controls are kept frame by frame, so moving or turning the ship later moves its whole flight. Flown
    again from the middle, the rest of that flight goes, with the shots fired in it.
  - Views: free, chase, front, rear, left, right. A laser from a side view goes that way. The crosshair isn't in the picture.
  - Buttons down the right side (F4 hides them): type, colours, speed, views, fly, fire, missile, destroy, fill.
  - Colour fill: each face in its own shade, lit from the sun in the shot (from above left with none). Off is
    the SHIP FILL setting, as before.
  - Recorded games: the spectator plays one through once, a little a frame, and the places are kept (48 bytes a
    thing a frame). Recorded ships can't be moved or flown: copy one (B) to fly the copy.
  - Camera down is Z now (V is the next view).
  - On a cloud PC: a Capture Flag game with the NORMAL field about 11 ms a frame at 1280 x 720, HUGE 30 ms
    (more with everything filled). **Not yet run on a Pi, nor with a game pad.**
- **Build 277** (2026-12-22, Brian, after trying photo mode on the Pi: "when add a ship or object, need to be able to
  change the position of the selected ship and its rotation in the 3rd person. should be able to remove objects, lasers
  should be able to miss"): photo mode only.
  - The chase camera went and turned with the ship, so turning it showed nothing, and it couldn't be dragged there.
    Now moving or turning it leaves the camera where it is (C goes behind it again).
  - MOVE / TURN: buttons for each way, going on while held; up by themselves after adding something. Ctrl + drag (or DRAG
    TURNS) turns it with the mouse. LEVEL puts it straight.
  - REMOVE is there while flying too; the planet and sun can be selected, so removed, from the chase view.
  - A laser went to its target whichever way the ship pointed, or to anything within 14 degrees. Now it always goes straight
    down the middle of the ship's sight (Brian: "the laser should be inline with the centre of the ships target sight") and
    hits only what it crosses (the box round the shape), at any time while it shows; so in recorded games too. FACE TARGET
    (Y), then fire, to hit. The beam is drawn from the middle of the ship, and under it (Brian, build 278). Missiles still find what is within 14 degrees.
- **Build 278** (2026-12-22, Brian: "also should be able to remove lasers added when selected, also add a history"): photo mode only.
  - A click on a laser or a missile in flight selects it (white, not in the saved picture); Delete or REMOVE takes it out.
  - HISTORY (F5): what was fired, by frame, with what it hit; a click goes there, X removes it. It isn't a list of every
    change: for those, UNDO and now REDO (Ctrl + Y).
- **Build 279** (2026-12-22, Brian's notes of 2026-12-11: "FREE FOR ALL: kills to win", "co-op games show pirate
  kills", "keep the pilot's name", "check all text in the lobbies; tiles centred in their column"):
  - KILLS TO WIN on the HOSTING page and the server's SETUP in free for all: 3, 5, 10 (as before), 15, 20, 25, 30, 50.
    It goes in the convoy options byte's bits 5-7, which only Capture Flag used (PROTOCOL.md 4.2.3): the envelope is
    still 0xA5. A 1.2.0 or 1.3.0 device can play; it ignores the setting, but the host decides who won.
    Said at the start (FIRST TO 5), on a guest's page and the spectator's scoreboard. A duel and TEAMS stay at 10.
  - Co-op's kills are the pirates you destroyed, as the host scores them (STATE): on the HUD beside the clock, at the end
    of a round and the game (PIRATES 4  DEATHS 1), in the server's results and YOUR RESULTS. None once the round is
    over. A team-mate shot down with FRIENDLY FIRE counted as a kill in the server's score: now a team kill.
  - PARTY's PLAYER page still comes up after a game, but with the name and colours it had (kept until the game is closed).
  - Lobbies: `tests/render_lobbies.py` draws all 448 pages. 18 had faults: joining with many players, the names ran
    into "waiting for the host" and off the round screen, worst in STATION RAID. The page now closes up to fit. The
    players' columns are centred, on the badge, the wide hosts and the server.
  - Only on a PC's stand-ins and this Pi, headless: **not yet on a badge or with real players.**
- **Build 280** (2026-12-23, Brian: the HDMI mirror stopped after the loading screen): the badge's I2S sound took the pins
  of the port the HDMI mirror was on (SOUND PORT 2, the default), so the picture froze as the game started.
  `platform_tildagon.mirror_on(port)` asks the firmware first (`display.is_mirror_active`): a mirror's port is left alone and
  the game is silent, with a line in the log. Asked again at each sound, so sound comes back when the mirror is detached.
  For both, set SOUND PORT to another port. Moving it to port 1 cured the freeze on the dev badge, and with the
  check the mirror keeps going with SOUND PORT 2 too (Brian, 2026-12-23).
- **Build 281** (2026-12-25, Brian's test sheet): two finds.
  - Options > SOUND PORT is silent as it changes, and **TEST SOUND** (Brian's idea) plays a tune on the port chosen. Each
    step used to beep, opening the I2S on every port passed; its data pin is the Keyboard Hexpansion's key interrupt, and
    the arrow keys and joystick stopped in the menus until a restart (the likely cause, not measured). A port where
    another hexpansion's app runs is left alone, as the mirror's is: IN USE (`platform_tildagon.port_used`).
  - What a match opens with (FREE FOR ALL: FIRST TO 5, RED TEAM, DEFEND THE CONVOY, ROUND 2) was never seen: since build
    184 the countdown's 3 took its place on the next frame. Now it is over the numbers (`Duel.opening`,
    `cockpit.draw_countdown`), on the badge, the Pi and the Tufty.
  - Free for all's score is of how many: 2 | 3/5 (yours, the best, KILLS TO WIN). The line along the top is centred in
    every mode: the raids' was 12 to the left, a duel's leaned at two digits.
- **Build 282** (2026-12-25, Brian: "was unable to dock with space station when shields were down, was playing as a
  pirate"): in STATION RAID a raider can dock. With the station's shield down, in front of the slot (as docking B:
  `SLOT_CONE_B`, `HEAD_B`; the roll doesn't matter) and at `DOCK_SPEED` or slower, it counts as a pirate docked: the
  fourth wins the round. The raider is back at its start, held and unhurt for the usual wait. Faster: SLOW DOWN TO
  DOCK, then a crash as before. Raiders are told SHIELDS DOWN: DOCK NOW. Before, only the computer's pirates docked.
  - CLAIM has a third kind, DOCK (PROTOCOL.md 4.9): the envelope is still 0xA5, but the host and the raider both
    need this build. The Pi's computer pilots don't dock.
- **Build 283** (2026-12-25, Brian, trying 1.4.0: "unable to see version"): OPTIONS' first page says VERSION 1.4.0 at the
  bottom. It was only on the DEBUG page, which is hidden unless DEBUG is on.
- **Build 284** (2026-12-26, Brian: relax the rules so it runs on a standard badge): Ace: HDMI no longer refuses to start on
  firmware without `display.attach_mirror`. `monitor.py` draws with its own ctx and sends with `machine.SPI` on SPI2; the badge's
  screen is on SPI3, and the mirror calls were already optional. No gamepad there (no `usbhost`). **Works on
  the stock badge** (64e833, firmware v2.2.1-rc1, hexpansion in port 1; Brian, 2026-12-26): title, COMBAT PRACTICE, F to quit.
  About 4 minutes, 4600 pictures, at 10 MHz without a freeze, so `_BAUD` stays; the 5 V boost was no trouble. A first run
  of 1073 pictures had 0 refused (not read after the long one). 25-33 pictures a second in lighter play, 15-20 for about
  half of the long run; the custom firmware's 32-42 wasn't measured in the same fights, so the two aren't compared.
