"""Run every test. From the repo folder:  python tests/run_all.py

Needs ship_data.py in the repo folder (make it with tools/import_ships.py), and
the repo folder itself must be called ace_commander, because the tests import the
app as the package `ace_commander`. render.py also needs Pillow.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 600       # seconds a test file may take: a hang fails it instead of stopping the run
failed = []


def run(path):
    """A test file in its own Python; one that runs over TIMEOUT is stopped and fails."""
    try:
        return subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return subprocess.CompletedProcess(e.cmd, 124, out + "\nSTOPPED after %d s" % TIMEOUT,
                                           "timed out (a hang?)")


for name in ("test_game.py", "test_app.py", "test_commander.py", "test_galaxy.py", "test_market.py",
             "test_equipment.py", "test_ships.py", "test_shipyard.py", "test_find.py", "test_equip_effects.py", "test_traffic.py", "test_witchspace.py", "test_loader.py", "test_describe.py", "test_missions.py", "test_original_ships.py", "test_original_data.py", "test_install.py",
             "test_leds.py", "test_hardcore.py", "test_lock_waves.py", "test_options.py", "test_views.py", "test_keys.py", "test_analog.py",
             "test_bench.py", "test_run.py", "test_pi_controls.py", "test_build_mpy.py",
             "test_sound.py", "test_espnow_link.py", "test_ble_link.py", "test_net_pose.py", "test_duel.py", "test_duel_combat.py",
             "test_multiplayer.py", "test_field.py", "test_net_espnow.py", "test_protocol_doc.py",
             "test_int_masters.py", "test_waiting_room.py", "test_lobbies.py", "test_i2c_pads.py"):
    r = run(os.path.join(HERE, name))
    lines = [l for l in r.stdout.strip().split("\n") if not l.startswith(("PERF", "BENCH"))]
    print("%-14s %s" % (name, "ok" if r.returncode == 0 else "FAILED"), "-", lines[-1] if lines else "")
    if r.returncode:
        failed.append(name)
        print(r.stdout[-1500:])
        print(r.stderr[-3000:])
# the Raspberry Pi host (hosts/pi), where pygame is installed
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    import pygame  # noqa: F401
    for host, pi_name, label in (("pi", "test_pi_host.py", "pi host"), ("pi", "test_pi_trip.py", "pi trip"),
                                  ("pi", "test_pi_pad.py", "pi pad"), ("pi", "test_pi_elite.py", "pi elite"), ("pi", "test_pi_wide.py", "pi wide"), ("pi", "test_pi_micro.py", "pi micro"), ("pi", "test_pi_bridge.py", "pi bridge"), ("pi", "test_pi_relay.py", "pi relay"), ("pi", "test_pi_links.py", "pi links"), ("pi", "test_pi_spectate.py", "pi spectate"), ("pi", "test_pi_spectate_view.py", "pi spectate view"), ("pi", "test_pi_server.py", "pi server"), ("pi", "test_pi_desk.py", "pi desk"), ("pi", "test_pi_replay.py", "pi replay"), ("pi", "test_pi_photo.py", "pi photo"), ("pi", "test_pi_tally.py", "pi tally"), ("pi", "test_pi_fakes.py", "pi fakes"), ("pi", "test_pi_bots.py", "pi bots"),
                                  ("cardputerzero", "test_cz_host.py", "cardputerzero"), ("cardputerzero", "test_cz_tilt.py", "cz tilt")):
        pi_test = os.path.join(os.path.dirname(HERE), "hosts", host, "tests", pi_name)
        r = run(pi_test)
        lines = [l for l in r.stdout.strip().split("\n") if l and not l.startswith(("pygame ", "Hello from"))]
        print("%-14s %s" % (label, "ok" if r.returncode == 0 else "FAILED"), "-", lines[-1] if lines else "")
        if r.returncode:
            failed.append("hosts/%s/tests/%s" % (host, pi_name))
            print(r.stdout[-1500:])
            print(r.stderr[-3000:])
except ImportError:
    print("pi host, trip  skipped - no pygame")
# the Tufty's buzzers (builds 140, 146)
bz = os.path.join(os.path.dirname(HERE), "hosts", "tufty", "tests", "test_buzzer_tufty.py")
r = run(bz)
lines = r.stdout.strip().split("\n")
print("%-14s %s" % ("tufty buzzer", "ok" if r.returncode == 0 else "FAILED"), "-", lines[-1] if lines else "")
if r.returncode:
    failed.append("hosts/tufty/tests/test_buzzer_tufty.py")
    print(r.stdout[-1500:])
    print(r.stderr[-3000:])
# the Tufty 2350 host (hosts/tufty), on Badgeware v3 stand-ins drawn with Pillow
tufty_test = os.path.join(os.path.dirname(HERE), "hosts", "tufty", "tests", "test_tufty_host.py")
r = run(tufty_test)
lines = [l for l in r.stdout.strip().split("\n") if l and not l.startswith("PERF")]
print("%-14s %s" % ("tufty host", "ok" if r.returncode == 0 else "FAILED"), "-", lines[-1] if lines else "")
if r.returncode:
    failed.append("hosts/tufty/tests/test_tufty_host.py")
    print(r.stdout[-1500:])
    print(r.stderr[-3000:])
# the Presto and the PicoSystem (builds 267, 268), on stand-ins drawn with Pillow
for host in ("presto", "picosystem"):
    r = run(os.path.join(os.path.dirname(HERE), "hosts", host, "tests",
                         "test_presto_host.py" if host == "presto" else "test_picosystem.py"))
    lines = [l for l in r.stdout.strip().split("\n") if l and not l.startswith("PERF")]
    print("%-14s %s" % (host, "ok" if r.returncode == 0 else "FAILED"), "-", lines[-1] if lines else "")
    if r.returncode:
        failed.append("hosts/%s" % host)
        print(r.stdout[-1500:])
        print(r.stderr[-3000:])
sys.exit(1 if failed else 0)
