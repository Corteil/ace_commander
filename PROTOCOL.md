# Ace Commander multiplayer protocol

How badges, Tuftys, Pis, CardputerZeros and servers talk in a multiplayer game: every
layer, every packet byte by byte, the order things happen in, and the rules for changing it.

- **Describes:** envelope version **0xA5**, build 245, eight players (`config.max_players` 8).
- **Source of truth:** the code. `duel.py` (game packets), `netplay.py` (the pose packet),
  `net_espnow.py` and `hosts/pi/envelope.py` (the envelope). The spectator
  (`hosts/pi/spectate.py`) reads the same packets with its own copy of the unpacking.
- **Kept honest by** `tests/test_protocol_doc.py`: the packet table below (kinds and sizes)
  must match the code's formats, and the envelope version must match.
- **Change the code, change this file**, in the same commit. Section 9 says how to change
  the protocol without breaking older devices more than needed.

All numbers are little-endian. Sizes are in bytes. "Slot" is a player's place in a game:
slot 0 is the host (a server's slot 0 has no ship), the players are 1 on. Python `struct`
letters are given for each field (`B` unsigned byte, `h` / `H` signed / unsigned 16-bit, `i` /
`I` signed / unsigned 32-bit, `Ns` N bytes).

## 1. Layers

```
+--------------------------------------------------------------+
| transport: ESP-NOW broadcast | UDP broadcast | link badge    |  moves bytes, knows nothing
+--------------------------------------------------------------+
| envelope: version (1) + sender's player id (6)               |  who sent it, which version
+--------------------------------------------------------------+
| game packet: "AM" (2) + kind (1) + fields                    |  what happened
+--------------------------------------------------------------+
```

Every packet on every transport is one envelope holding one game packet. Nothing is ever
split across packets or joined together.

## 2. Transports

| Transport | Used by | How | Limit |
|---|---|---|---|
| ESP-NOW broadcast | Badge, and the link badge's radio | `net_espnow.py` (espnow_bridge's `radio.Link`), to FF:FF:FF:FF:FF:FF on the Wi-Fi channel in use | **250 bytes** a packet |
| UDP broadcast | Pi, computers, CardputerZero | `hosts/pi/net_udp.py`, port **47001**, to 255.255.255.255, SO_REUSEPORT | none that matters |
| Link badge | A Pi playing badges (`--bridge`) | `hosts/pi/net_bridge.py`: espnow_bridge's `host.Link`, hex lines over USB to a 2024 badge or ESP32 running the bridge, which sends and hears ESP-NOW | 250, as ESP-NOW |
| Relay | One Pi with both (`--bridge --duel`) | `hosts/pi/net_relay.py`: passes packets between the radio and the network unchanged | one relay a game, or packets go round twice |

**The 250-byte limit is the one that matters.** Take 7 for the envelope and a game packet can
be at most **243 bytes**. Every packet must fit on ESP-NOW, because a badge may be in any game.

Broadcasts come back to the sender on UDP. Each transport drops packets carrying its own
player id.

## 3. The envelope

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | Version, **0xA5** now |
| 1 | 6 | The sender's player id (the badge's radio address; a Pi makes its own) |
| 7 | ... | The game packet |

**Telling packets apart** (`envelope.Mismatch`):

- Version 0xA5, then an id, then "AM": a current packet. Read it.
- Another byte in 0xA0-0xAF, then an id, then "AM": the game on another version. Not read.
  Noted as older or newer, which shows UPDATE REQUIRED in the lobby.
- "AM" first, or 6 bytes then "AM": a game from before the envelope (build 174 or older).
  Noted as older.
- Anything else: not the game's. Skipped silently.

**Version history:** 0xA1 build 175 (the envelope), 0xA3 build 184 (servers), 0xA4 build 219
(friendly fire), 0xA5 build 238 (eight players; the HELLO bytes of builds 240, 243 and 245
went in with it, since nothing was released in between).

## 4. Game packets

Every game packet starts with `MAGIC` "AM" (2 bytes) and a kind (1 byte).

| Kind | Name | Size | Sent by | When | Repeats |
|---|---|---|---|---|---|
| 1 | POSE | 32 | Everyone flying | 15 a second | No |
| 2 | HELLO | 100 | Everyone in the lobby or flying | Every 0.25 s in the lobby, 1 s flying | Steady |
| 3 | START | 100 | Host or server | Starting a game | Every 0.1 s for 1 s |
| 4 | END | 100 | Anyone | Leaving a game | 3 times |
| 5 | HIT | 7 | The shooter (or the host, for its pirates) | A laser hit on a player | No |
| 6 | MISSILE | 23 | The launcher | A missile fired at a player or a host's ship | 3 times |
| 7 | GONE | 6 | Whoever flew the missile | A missile is gone | 3 times |
| 8 | NEXT | 6 | Either duellist | A duel's next round | No |
| 9 | NPC_HIT | 6 | A player | A laser hit on one of the host's ships | No |
| 10 | KILLED | 6 | The player destroyed | Destroyed | 3 times |
| 11 | CLAIM | 7 | A player | Through a ring in Capture Flag, or a raider docked in Station Raid | 3 times |
| 12 | STATE | 44 | Host or server | Every 0.25 s flying, and at once on a change | Steady |
| 13 | NPCS | 4 + 22 each, at most 224 | Host or server | Every 0.1 s, when it has ships | Steady |
| 14 | RESULTS | 13 | Server | Game over, one per player | Every 0.1 s for 1 s |

Kinds 15-255 are free (section 9). Sizes are at eight players. HELLO, START, END and STATE
grow with `MAX_PLAYERS` (section 9.3).

### 4.1 POSE (1): where a ship is (`netplay.py`)

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 2 | 2s | "AM" |
| 2 | 1 | B | 1 |
| 3 | 1 | B | The sender's slot |
| 4 | 2 | H | Sequence number (wraps; `netplay.newer` drops older ones) |
| 6 | 12 | 3i | x, y, z in quarter units, in the shared world |
| 18 | 6 | 3h | Nose x, y, z × 16384 |
| 24 | 6 | 3h | Roof x, y, z × 16384 (side = roof × nose, made on arrival) |
| 30 | 1 | B | Speed (Elite units, 0-255) |
| 31 | 1 | B | Flags: 1 FIRING, 2 DEAD, bits 2-4 laser shots fired (wraps at 8), bits 5-6 the view firing (0 front, 1 rear, 2 left, 3 right; build 243), bit 7 free |

The view bits say which way a laser fires (`netplay.view_dir`), so a rear or side laser is drawn
going that way. Between poses each device moves the ship along its nose. A player not heard for 3 s
(`LOST`) disappears; 10 s (`GONE_END`) and they have left.

### 4.2 HELLO (2), START (3), END (4): who is here and the host's settings

One layout for all three. HELLO says who you are and what you are doing; a host's also carries
its game's settings. START is the host's HELLO saying "go"; a guest listed in it starts.
END says "I'm leaving".

| Offset | Size | Type | Field | Whose |
|---|---|---|---|---|
| 0 | 2 | 2s | "AM" | |
| 2 | 1 | B | Kind: 2, 3 or 4 | |
| 3 | 1 | B | Role: 0 LOBBY, 1 HOST, 2 JOIN, 3 FLYING, 4 SERVER, 5 REJOIN (a JOIN asking to go back into the game on, HELLO only; build 265) | sender |
| 4 | 1 | B | Ship colour (`cockpit.SHIP_COLOURS` number) | sender |
| 5 | 1 | B | Mode: 0 DUEL, 1 FREE FOR ALL, 2 TEAMS, 3 CAPTURE FLAG, 4 CONVOY CO-OP, 5 CONVOY RAID, 6 STATION CO-OP, 7 STATION RAID | host |
| 6 | 6 | 6s | Target id: the host a guest joins (JOIN, FLYING); a host's own id (FLYING); else zeros | sender |
| 12 | 16 | 16s | Name, ASCII capitals, padded with spaces | sender |
| 28 | 48 | 6 × 8 s | Guests' ids in slot order, zeros for none (`MAX_PLAYERS` × 6) | host |
| 76 | 1 | B | Team wanted: 0 red, 1 blue, 255 any | sender |
| 77 | 1 | B | Options (4.2.1) | host |
| 78 | 9 | 9 × B | Each slot's team, slot 0 first (`MAX_SLOTS`); 2 = not drawn yet | host |
| 87 | 1 | B | LIVES (0 unlimited) | host |
| 88 | 1 | B | Defenders' colour: 0 red, 1 blue | host |
| 89 | 1 | B | Team set-up (4.2.2) | host |
| 90 | 1 | B | ROUNDS (0 unlimited) | host |
| 91 | 1 | B | Laser colour (`cockpit.laser_rgb`; 255 standard) | sender |
| 92 | 1 | B | Convoy options (4.2.3) | host |
| 93 | 2 | H | Capture Flag field seed (`field.make`) | host |
| 95 | 1 | B | Device (bits 0-2) and FIELD (bits 3-4) (4.2.4) | device: sender; FIELD: host |
| 96 | 1 | B | Ship (`ships.PLAY_SHIPS` number, 4.2.5) | sender |
| 97 | 1 | B | LASER (bits 0-1) and FITTED (bits 2-3) for everyone (4.2.6) | host |
| 98 | 1 | B | SHIP for everyone: 0 the players choose, else `ships.PLAY_SHIPS` number + 1 (4.2.5); in a teamed mode team 0's (red, the defenders) | host |
| 99 | 1 | B | Team 1's SHIP in a teamed mode (blue, the raiders), as offset 98 (build 245) | host |

"Host" fields mean something only when the role is HOST, FLYING (hosting) or SERVER, and in
START. Others send zeros or defaults there.

#### 4.2.1 Options byte (offset 77)

| Bits | Meaning |
|---|---|
| 0 | Pirates on the raiders' side (`OPT_PIRATES`) |
| 1-2 | Pirates' level: 0 EASY, 1 NORMAL, 2 HARD |
| 3-4 | TIME: an index into the mode's list (`mode_times`: fights OFF/3/5/10 min, convoys 90/150/240 s, stations 2/3/5 min) |
| 5 | Waves grow (`OPT_GROW`, station modes) |
| 6-7 | Station: 0-3 (`STATIONS`) |

#### 4.2.2 Team set-up byte (offset 89)

| Bits | Meaning |
|---|---|
| 0-3 | SIDES: an index into `SIDES_CHOICES` (0 ANY, then 1v1 ... 4v4; 11 used of 16) |
| 4 | Teams drawn at random (`RANDOM_TEAMS`) |
| 5 | PARTY: every player asked for a name and colours (`PARTY`) |
| 6 | A server's game (`SERVED`) |
| 7 | FRIENDLY FIRE (`FRIENDLY_FIRE`) |

#### 4.2.3 Convoy options byte (offset 92)

| Bits | Meaning |
|---|---|
| 0-1 | CONVOY: 0 EASY, 1 NORMAL, 2 HARD (the convoy's energy) |
| 2-3 | PIRATES MAX: an index into 2 / 4 / 6 / 8 |
| 4 | Free for all's STARTS: 3D (`COPT_3D`) |
| 5-7 | CAPTURE FLAG: RINGS 3 (4.2.4): bits 0-2 of the step number (`COPT_RING_SHIFT`, build 262). FREE FOR ALL: KILLS TO WIN (`COPT_KILLS_SHIFT`, `KILLS_CHOICES`, build 279): 0 to 7 = 10, 3, 5, 15, 20, 25, 30, 50. Devices before build 279 ignore it, and the host decides who won |

#### 4.2.4 Device and field byte (offset 95)

| Bits | Meaning |
|---|---|
| 0-2 | The sender's device: 0 badge, 1 Tufty (RP2350), 2 Pi 4, 3 CardputerZero / Pi Zero 2 class, 4 Pi 5 / computer; 5-7 free |
| 3-4 | The host's FIELD: 0 NORMAL, 1 DENSE, 2 NONE, 3 HUGE |
| 5-6 | The host's RINGS (Capture Flag, build 261): 0 NORMAL (5000 from the middle), 1 NEAR (3000), 2 FAR (7500), 3 a server's own distance (build 262: `RING_MIN` 2500 + 500 × the step number in 4.2.3 bits 5-7 and bit 7 here; `duel.ring_code` / `ring_from`). Devices before build 262 read 3 as NORMAL |
| 7 | RINGS 3: bit 3 (the high bit) of the step number (`DEV_RING_HI`) |

A host offers a field only when every player can draw it: any rocks need every player on a
Pi or computer, HUGE needs every player and a server on a Pi 5 class (`duel.field_now`).

#### 4.2.5 Ship (offset 96)

The sender's ship in multiplayer, an index into `ships.PLAY_SHIPS`:

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Cobra Mk III | Cobra Mk I | Python | Boa | Anaconda | Moray | Sidewinder | Mamba | Krait |

| 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|
| Adder | Gecko | Worm | Asp Mk II | Fer de Lance | Viper | Constrictor | Thargoid | Thargon |

If the host's SHIP (offset 98) isn't 0, everyone flies that ship instead (build 243). In a
teamed mode (TEAMS, CAPTURE FLAG, CONVOY RAID, STATION RAID) offset 98 is team 0's and offset 99
team 1's, each 0 for the players' own choice (build 245). Each
flies as that ship does in the main game (build 242): its speed, turning and toughness,
every pylon loaded, and the host's LASER on each laser mount it has. The Anaconda, Thargoid and
Thargon, which the Shipyard doesn't sell, take Elite's missile counts and four mounts. Others hit
it at its model's size (the Cobra Mk III's hit size scaled by size). Only the number is sent:
each device works the rest out from it. A number this device doesn't know, or a ship it hasn't got, is drawn as a Cobra Mk III.
The game's own ships (DATA: OWN) fill the same roles, so the number means the same on both.

#### 4.2.6 LASER and FITTED (offset 97)

The host's choices for everyone. Guests take them from START.

| Bits | Meaning |
|---|---|
| 0-1 | LASER: 0 PULSE, 1 BEAM, 2 MILITARY, 3 MINING (`duel.LASER_KINDS`) |
| 2-3 | FITTED: 0 the ship's own mounts, 1 front only, 2 front and rear, 3 all four views (`ships.FIT_NAMES`) |
| 4-7 | Free | 

### 4.3 HIT (5): a laser hit on a player

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 5 |
| 3 | 1 | B | Target slot |
| 4 | 1 | B | By: a slot, or 254 the host's pirates |
| 5 | 2 | H | Damage × 16 |

The shooter's device decides the hit and the damage; only the target acts on it.

### 4.4 MISSILE (6): a missile fired

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 6 |
| 3 | 1 | B | Missile number (1-255, the launcher's own count; repeats are dropped) |
| 4 | 1 | B | Target: a slot, or 0x80 + the host's ship id |
| 5 | 12 | 3i | Where, in quarter units |
| 17 | 6 | 3h | Its way, × 16384 |

The target's device flies the real missile (the host for its own ships). Everyone else flies
a harmless copy to draw.

### 4.5 GONE (7): a missile is gone

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 7 |
| 3 | 1 | B | Missile number |
| 4 | 1 | B | Why: 1 hit, 2 ECM, 3 into a rock |
| 5 | 1 | B | Whose (the launcher's slot) |

### 4.6 NEXT (8): a duel's next round

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 8 |
| 3 | 1 | B | 0 |
| 4 | 2 | H | Round number. A higher one than yours: both back to the start |

### 4.7 NPC_HIT (9): a hit on one of the host's ships

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 9 |
| 3 | 1 | B | The host's ship id |
| 4 | 2 | H | Damage × 16 |

Only the host acts on it.

### 4.8 KILLED (10): I was destroyed

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 10 |
| 3 | 1 | B | By: a slot, 254 the host's pirates, 253 left the playing field, 255 nobody (the sun, a crash) |
| 4 | 2 | H | My death number (repeats are dropped) |

The host scores it and says so in STATE.

### 4.9 CLAIM (11): through a ring (Capture Flag), or docked (Station Raid)

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 11 |
| 3 | 1 | B | 1 TAKE (their flag), 2 CAPTURE (home with it), 3 DOCK (a raider docked, build 282) |
| 4 | 1 | B | The ring's team (0 for DOCK) |
| 5 | 2 | H | Claim number (repeats are dropped) |

Only the host decides whether it counts. A host before build 282 ignores DOCK.

### 4.10 STATE (12): the host's score and match

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 12 |
| 3 | 1 | B | Match number |
| 4 | 1 | B | Result: 0 playing, 1 + team won, 10 + slot won, 9 draw |
| 5 | 2 | H | Match time × 10 |
| 7 | 18 | 9h | A score per slot (`MAX_SLOTS`) |
| 25 | 4 | 2h | Team scores: red, blue |
| 29 | 2 | 2B | Flag carriers: red's flag, blue's (a slot, 255 nobody) |
| 31 | 1 | B | Convoy or station energy, 0-255 |
| 32 | 1 | B | Pirates docked (station modes) |
| 33 | 1 | B | Station shield, 0-255 |
| 34 | 9 | 9B | Matches won per slot (team modes: by team in [0] and [1]) |
| 43 | 1 | B | FINAL: 1 on the last match, then everyone goes back to the lobby |

### 4.11 NPCS (13): the host's ships

A 4-byte head, then up to 10 ships (`NPC_SLOTS`: up to 8 alive and 2 just destroyed).

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 13 |
| 3 | 1 | B | How many ships follow |

Each ship, 22 bytes:

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 1 | B | Ship id (the host's) |
| 1 | 1 | B | Type: an index into `game.PIRATES` |
| 2 | 1 | B | Flags: 1 FIRING, 2 DEAD, 4 DOCKED |
| 3 | 1 | B | Speed |
| 4 | 6 | 3h | x, y, z / 8 in the shared world |
| 10 | 6 | 3h | Nose × 16384 |
| 16 | 6 | 3h | Roof × 16384 |

A ship not listed for 1.5 s has gone. A destroyed one is listed with DEAD for 0.5 s so
everyone sees it explode.

### 4.12 RESULTS (14): a server's results for one player

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 3 | | "AM", 14 |
| 3 | 1 | B | Slot |
| 4 | 1 | B | Kills |
| 5 | 1 | B | Deaths |
| 6 | 1 | B | Elite rating 0-9 |
| 7 | 2 | h | Score |
| 9 | 4 | I | Awards: a bit each, in `awards.py`'s order |

## 5. A game, step by step

1. **Lobby.** Everyone sends HELLO every 0.25 s: LOBBY, or HOST with its settings. A player
   not heard for 3 s leaves the list.
2. **Joining.** A guest sends HELLO as JOIN with the host's id as target. The host adds it to
   its guests (up to the mode's limit) and lists it in its own HELLO.
3. **Starting.** The host sends START every 0.1 s for 1 s. Each listed guest takes the
   settings from it and starts. Slots follow the list: host 0, guests 1 on. A server is slot 0
   with no ship.
4. **Countdown.** 3 s, the same on every screen. Nobody can fire.
5. **Flying.** POSE 15 times a second; HELLO once a second (role FLYING, so the lobby sees who
   is busy); the host's STATE every 0.25 s and NPCS every 0.1 s. Hits, missiles, kills and
   claims as they happen.
6. **Match end.** The host's STATE gives the result. The result shows 10 s, then the next match.
7. **Game end.** After ROUNDS matches, STATE says FINAL; the last result shows 12 s, then
   everyone goes back to the lobby. A server sends RESULTS.
8. **Leaving.** END 3 times. Others take the player out.
9. **Waiting room (build 265).** While a server's game is on (its HELLO: FLYING, SERVED), a
   player may JOIN it: the server keeps the JOINs in the order heard and lists them first in
   its next lobby. A player who left that game part-way (its id still in the server's
   guests) and wasn't out of the match may send REJOIN: the server puts it back in its old
   slot (guest index + 1) and sends START again; the others, already flying, ignore START and
   take it back in when they hear its FLYING HELLO.

## 6. Who decides what

The protocol trusts every device. There is no checking against cheating.

| Thing | Decided by |
|---|---|
| Whether my laser hit, and how hard | The shooter |
| Whether a missile hit me | Me (I fly it) |
| My death and who killed me | Me (KILLED) |
| Scores, flags, results, match end | The host (STATE) |
| The host's pirates, convoy, station | The host (NPCS, STATE) |
| Where I am | Me (POSE) |

## 7. Lost packets

ESP-NOW broadcast has no acknowledgement. The protocol copes like this:

- **Steady packets** (POSE, HELLO, STATE, NPCS) are sent again and again, so one lost doesn't matter.
- **Packets that matter** (MISSILE, GONE, KILLED, CLAIM, END) go 3 times (`AGAIN`, `END_TIMES`).
  Each but END carries a number so repeats are dropped. All three can still be lost.
- **START and RESULTS** repeat for 1 s.

## 8. Replays (`hosts/pi/replay.py`)

A `.acr` file is `ACEREPLAY\n`, one line of JSON (format version 1, the envelope version,
`MAX_PLAYERS`, and more), then records: `<I6sH` (ms since the start, the sender's id, the
length) and the game packet. A replay is refused if its envelope version or player count
differ from this build's, so any packet change makes old replays unplayable.

## 9. Changing the protocol, and room for the future

### 9.1 What forces every device to update

A change to an existing packet's layout does, and needs a new envelope version (0xA6 next;
0xA0-0xAF is the range a device recognises as the game's). Everyone on the old version sees
UPDATE REQUIRED. Changes like this are cheapest just before a release, when nobody has the
last version yet.

### 9.2 What doesn't

- **A new packet kind** (15 on). Older devices skip kinds they don't know.
- **A new value in a free bit** (none left in 4.2.3 or 4.2.4 since build 262) whose "off" (0) means what
  older devices already do.
- **A new number at the end of a list** (`PLAY_SHIPS`, `LASER_KINDS`, `SIDES_CHOICES`, awards),
  as long as older devices fall back safely on a number they don't know. Ships and lasers do
  (Cobra Mk III, PULSE). Never reorder or remove: the number is what goes on the air.

### 9.3 The size budget

Every packet must fit 243 bytes (section 2).

| Packet | 4 players | 8 players (now) | 16 players |
|---|---|---|---|
| HELLO / START / END | 72 | 100 | 156 |
| STATE | 32 | 44 | 68 |
| NPCS (full) | 224 | 224 | 224 |

HELLO grows 7 bytes a player (6 id, 1 team), STATE 3 (2 score, 1 wins). Sixteen players would
still fit. NPCS is the tightest: more than 10 ships in one packet won't fit, so more pirates
would need two NPCS packets or a smaller ship record.

### 9.4 Planned

- **Commander profile (option).** A host switch to fly each player's own commander's ship and
  kit (what they bought) instead of the standard fit of build 242. It would add a second set of fields, sent only
  when the switch is on: probably a new packet kind (LOADOUT) so HELLO stays as it is. Fields:
  ship (as 4.2.5), laser per view (4 × 4 bits), missiles, equipment bits (ECM, energy unit,
  bomb ...). Rules to decide first: whether missiles used come off the career commander, and
  whether specs (speed, toughness) follow the ship.
- **Tidying (no date).** Things that work but read badly, to fix together in one version
  change:
  - HELLO carries both a player's details and the host's settings; a guest sends the host
    fields as padding. Split into a short HELLO and a host-only SETTINGS packet.
  - Settings are spread over spare bits of several bytes (4.2.1-4.2.4) in the order they were
    added. Give the host's settings their own block, grouped by meaning, with spare bytes.
  - The spectator unpacks packets with its own code: one shared `protocol.py` for packing and
    unpacking would mean one place to change.
  - Readers could accept a shorter packet (older, missing new fields at the end, given
    defaults) as well as a longer one (newer, extra fields ignored). Today a reader skips a
    packet shorter than it expects, and that is what makes every new field a forced update.
