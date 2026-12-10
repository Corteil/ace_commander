"""The guide's screenshots: the real Pi game, headless, with computer pilots.
    cd tools/multiplayer_guide; python3 shots.py img ffa teams ctf coop station
(img/ keeps only the ones guide.html uses; the score-line crops are made at the end.)"""
import os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stage.py')).read())
which = sys.argv[2:]
IDENT = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]

if "ffa" in which:
    d, bs = stage(duel.FFA, 3)
    shot("lobby_host_ffa")
    go(d, bs); fly(bs, 20); shot("countdown")
    fly(bs, 200); shot("ffa_1")
    sc = list(d.scores); sc[d.slot] = duel.FFA_WIN
    d._set_state(d.match, 10 + d.slot, d.mtime, sc, d.team, d.carrier, d.hp)
    fly(bs, 10); shot("round_won")

if "teams" in which:
    d, bs = stage(duel.TEAMS, 5)
    shot("lobby_host_teams")
    go(d, bs); fly(bs, 75 + 260); shot("teams_1")
    fly(bs, 120); shot("teams_2")

if "ctf" in which:
    d, bs = stage(duel.CTF, 3, setup=lambda d: setattr(d, "field_pick", 1))
    shot("lobby_host_ctf")
    go(d, bs); fly(bs, 90)
    g = a.game
    t = d.team_of(d.slot); k = 1 - t
    zr = d.ring_z() * (1 if k else -1)
    s = 1 if k else -1
    fly(bs, 40); shot("ctf_start")
    ax = duel.spawn_pose(duel.CTF, 0, team=t)[3]      # facing the enemy's side
    g.set_anchor(0.0, 0.0, zr - s * 300.0, ax); fly(bs, 1)
    g.set_anchor(0.0, 0.0, zr + s * 300.0, ax); fly(bs, 6)
    print("carrier", d.carrier, d.slot)
    back = duel.spawn_pose(duel.CTF, 0, team=k)[3]    # facing home
    g.set_anchor(0.0, 200.0, zr + s * 1500.0, back); g.speed = 0.0
    fly(bs, 8); shot("ctf_carry")
    g.set_anchor(600.0, 300.0, -s * 1200.0, back); g.speed = 0.0
    fly(bs, 4); shot("ctf_home")

if "coop" in which:
    d, bs = stage(duel.COOP, 2)
    shot("lobby_host_coop")
    go(d, bs); fly(bs, 75 + 300)
    g = a.game
    cz = duel.convoy_z(d.mtime, d.guard_time())
    g.set_anchor(*duel._pose(900.0, 350.0, cz - 1500.0, -0.45, -0.18, 1.0)); g.speed = 0.0
    fly(bs, 3); shot("convoy_1")
    fly(bs, 120); shot("convoy_2")

if "station" in which:
    d, bs = stage(6, 2)
    go(d, bs); fly(bs, 75 + 400)
    g = a.game
    g.set_anchor(*duel._pose(900.0, 500.0, -3800.0, -0.22, -0.12, 1.0)); g.speed = 0.0
    fly(bs, 3); shot("station_1")
    fly(bs, 150); shot("station_2")

from PIL import Image
for n in ("ffa_1", "teams_1", "convoy_1", "station_1"):
    p = os.path.join(OUT, n + ".png")
    if os.path.exists(p):
        Image.open(p).crop((420, 0, 860, 60 if n == "ffa_1" else 96)).save(
            os.path.join(OUT, "top_" + n.split("_")[0] + ".png"))
