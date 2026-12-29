"""The badge's Bluetooth tests (tools/ble_link.py) from a Raspberry Pi or a Linux PC.

    python3 -m venv ~/.local/share/venvs/ble && ~/.local/share/venvs/ble/bin/pip install bleak
    mpremote connect PORT exec "import ble_link; ble_link.serve(600)"      # on the badge
    ~/.local/share/venvs/ble/bin/python tools/ble_link_pi.py ping          # in another terminal

scan, ping, reconnect, bond and rebond, as described in ble_link.py. rebond is the exact
case of MicroPython issue 20083 (the Pi forgets the badge, the badge remembers the Pi): the
BADGE MAY FREEZE and need its reset button, so run it last. bond and rebond first remove this
computer's own pairing with the test badge, and nothing else's.
"""
import argparse
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ble_link as bl       # noqa: E402  the packets, names and sums (no badge imports)

HID = "00001812-0000-1000-8000-00805f9b34fb"


async def find(seconds=8):
    from bleak import BleakScanner
    d = await BleakScanner.find_device_by_filter(
        lambda dev, adv: adv.local_name == bl.NAME or bl.SERVICE in adv.service_uuids, timeout=seconds)
    if d is None:
        print("FAIL: %s not found. Is serve() running on the badge?" % bl.NAME)
    return d


async def scan(args):
    from bleak import BleakScanner
    found = await BleakScanner.discover(timeout=10, return_adv=True)
    for d, adv in sorted(found.values(), key=lambda x: -x[1].rssi):
        print("%s  %4d dBm  %s%s" % (d.address, adv.rssi, adv.local_name or "-",
                                     "  PAD/KEYBOARD" if HID in adv.service_uuids else ""))
    print("SCAN DONE: %d devices" % len(found))
    return True


async def pings(client, size, count):
    """Round trips (us) of count packets, answers matched by number."""
    loop = asyncio.get_running_loop()
    waiting = {}

    def heard(_, data):
        f = waiting.get(bl.read(data))
        if f is not None and not f.done() and len(data) == size:
            f.set_result(None)

    await client.start_notify(bl.TX, heard)
    rtts = []
    for seq in range(count):
        waiting.clear()
        f = waiting[seq] = loop.create_future()
        t0 = bl.now_us()
        await client.write_gatt_char(bl.RX, bytes(bl.packet(size, seq)), response=False)
        try:
            await asyncio.wait_for(f, bl.TIMEOUT_MS / 1000)
            rtts.append(bl.since_us(t0))
        except asyncio.TimeoutError:
            pass
        await asyncio.sleep(max(0, 1 / bl.RATE - bl.since_us(t0) / 1000000))
    await client.stop_notify(bl.TX)
    return rtts


async def ping(args):
    from bleak import BleakClient
    d = await find()
    if d is None:
        return False
    async with BleakClient(d) as c:
        print("connected to", d.address)
        for size in bl.SIZES:
            bl.report("ble %dB" % size, args.count, await pings(c, size, args.count))
    print("PING DONE")
    return True


async def reconnect(args):
    from bleak import BleakClient
    d = await find()
    if d is None:
        return False
    bad, took = 0, []
    for i in range(args.times):
        t0 = bl.now_us()
        try:
            async with BleakClient(d, timeout=10) as c:
                if not await pings(c, 20, 3):
                    raise ValueError("connected, no answers")
            took.append(bl.since_us(t0) // 1000)
        except Exception as err:
            bad += 1
            print("try %d: %r" % (i + 1, err))
        await asyncio.sleep(0.3)
    if took:
        print("connect, look up, 3 pings, disconnect: med %d ms, max %d ms" % (
            sorted(took)[len(took) // 2], max(took)))
    print("RECONNECT %s: %d of %d failed" % ("FAIL" if bad else "OK", bad, args.times))
    return not bad


async def pair_once(d, what, pair=True):
    """Connect, pair if asked, and check packets come back. True if they do."""
    from bleak import BleakClient
    try:
        async with BleakClient(d, timeout=15) as c:
            if pair:
                await asyncio.wait_for(c.pair(), 20)
                await asyncio.sleep(0.5)        # the badge stores its keys just after
            ok = bool(await pings(c, 20, 5))
            print("%s: %s" % (what, "answers" if ok else "no answers"))
            return ok
    except Exception as err:
        print("%s: %r" % (what, err))
        return False


async def forget(d):
    """This computer drops its own pairing with the test badge, if it has one."""
    from bleak import BleakClient
    try:
        await BleakClient(d).unpair()
    except Exception as err:
        print("nothing to forget (%r)" % (err,))
    await asyncio.sleep(1)


async def bond(args):
    d = await find()
    if d is None:
        return False
    await forget(d)
    d = await find()        # Linux forgets the device along with the pairing
    if d is None or not await pair_once(d, "pairing"):
        print("BOND FAIL: not paired")
        return False
    await asyncio.sleep(1)
    ok = await pair_once(d, "again, with the keys", pair=False)
    print("BOND %s. The badge's 'link over' lines must say encrypted True, bonded True, and keys"
          " with no 0 (19405)" % ("OK on this side" if ok else "FAIL"))
    return ok


async def rebond(args):
    if not await bond(args):
        print("REBOND SKIPPED: pairing itself fails")
        return False
    d = await find()
    if d is None:
        return False
    await forget(d)
    print("this computer has forgotten the pairing; the badge hasn't")
    d = await find()
    if d is None:
        return False
    ok = await pair_once(d, "pairing again")
    await asyncio.sleep(1)
    alive = await find() is not None
    if not alive:
        print("REBOND FAIL: the badge has gone quiet (20083): is it frozen? Reset it")
    else:
        print("REBOND", "OK" if ok else "FAIL: refused, but the badge is still running")
    return ok and alive


TESTS = {"scan": scan, "ping": ping, "reconnect": reconnect, "bond": bond, "rebond": rebond}


def main(argv=None):
    p = argparse.ArgumentParser(description="The badge's Bluetooth tests from a Pi: see ble_link.py")
    p.add_argument("test", choices=sorted(TESTS))
    p.add_argument("--count", type=int, default=bl.COUNT, help="packets a run (ping)")
    p.add_argument("--times", type=int, default=20, help="connections (reconnect)")
    args = p.parse_args(argv)
    return 0 if asyncio.run(TESTS[args.test](args)) else 1


if __name__ == "__main__":
    sys.exit(main())
