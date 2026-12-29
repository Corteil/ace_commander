"""Bluetooth LE link tests: is the badge's Bluetooth sound enough to build on (a game
pad, a phone page, another device's link)? Each test aims at a bug reported against
MicroPython's ESP32 port or aioble; the numbers in brackets are their issue numbers.

Runs on the badge (MicroPython; the firmware has `bluetooth` and `aioble`). Copy it to
the root of both badges, then from the Pi:

    mpremote connect PORT fs cp tools/ble_link.py :/ble_link.py
    mpremote connect PORT exec "import ble_link; ble_link.check()"

    # two badges: B answers, A asks (one test at a time, B left running)
    mpremote connect PORT_B exec "import ble_link; ble_link.serve(600)"
    mpremote connect PORT_A exec "import ble_link; ble_link.ping()"

- check(): Bluetooth starts and stops, and how much memory it takes.
- scan(): what is near. "PAD/KEYBOARD" marks a device offering BLE's input service (HID).
- serve(seconds, espnow): be the device: send back every packet. The other tests need it
  on the other badge; tools/ble_link_pi.py runs them from a Raspberry Pi instead.
- ping(): round trips at 15 a second, 20 bytes then 32 (a ship update, which needs a
  bigger MTU than Bluetooth starts with). BLE resends by itself, so "lost" is late or
  dropped by aioble, which keeps only the newest notification (micropython-lib 934).
- reconnect(): connect and disconnect over and over: failures, and memory not given back.
- bond(): pair, disconnect, connect again: are the keys kept and used? (19405, 19358)
- rebond(): this badge forgets the pairing and pairs again. The badge running serve() MAY
  FREEZE (20083) and need its reset button: run it last.
- coexist(): ESP-NOW losses with Bluetooth idle, then busy. Needs serve(600, espnow=True).

Reset the badges afterwards. No game code here, and nothing of the game's is touched: the
pairing keys go in their own file, SECRETS. tests/test_ble_link.py runs this on the PC with
pretend radios, which proves the tests' own logic and nothing about the badge.
"""
import asyncio
import gc
import struct
import time

NAME = "ACE-BLE"
SERVICE = "ace0b1e0-5a1e-4c0d-8b1e-26a5e1a60001"
RX = "ace0b1e0-5a1e-4c0d-8b1e-26a5e1a60002"     # written by whoever connects
TX = "ace0b1e0-5a1e-4c0d-8b1e-26a5e1a60003"     # the same packet back, as a notification
HID = 0x1812            # the service of BLE keyboards, mice and game pads
SECRETS = "/ble_link_secrets.json"
RATE = 15               # packets a second, about a game's ship updates
COUNT = 150             # packets a run (10 s at RATE)
SIZES = (20, 32)        # bytes: all the starting MTU (23) carries, and a ship update
MTU = 64
TIMEOUT_MS = 200        # an answer later than this counts as lost
KEYS = (1, 2)           # NimBLE's kinds of stored pairing key: ours and theirs
MAGIC = b"AB"           # first two bytes of a packet over Bluetooth
AIR = b"AE"             # and over ESP-NOW
CHANNEL = 1


# ---- shared with the Pi's script (no badge imports) -------------------------------------
def now_us():
    try:
        return time.ticks_us()
    except AttributeError:              # not MicroPython
        return time.perf_counter_ns() // 1000


def since_us(t0):
    try:
        return time.ticks_diff(time.ticks_us(), t0)
    except AttributeError:
        return time.perf_counter_ns() // 1000 - t0


def packet(size, seq, magic=MAGIC):
    b = bytearray(size)
    b[0:2] = magic
    struct.pack_into("<H", b, 2, seq & 0xFFFF)
    return b


def read(msg, magic=MAGIC):
    """The sequence number from a packet, or None if it isn't ours."""
    if msg is None or len(msg) < 4 or bytes(msg[0:2]) != magic:
        return None
    return struct.unpack_from("<H", msg, 2)[0]


def report(name, sent, rtts):
    """Print a run's round trips (us); returns the per cent lost."""
    got = len(rtts)
    loss = 100.0 * (sent - got) / sent if sent else 0.0
    line = "%-12s sent %3d  got %3d  lost %5.1f%%" % (name, sent, got, loss)
    if got:
        s = sorted(rtts)
        line += "  rtt ms min %.1f med %.1f p95 %.1f max %.1f" % (
            s[0] / 1000, s[got // 2] / 1000, s[min(got - 1, got * 95 // 100)] / 1000, s[-1] / 1000)
    print(line)
    return loss


class Gaps:
    """Packets lost from a numbered stream, by the gaps in the numbers."""

    def __init__(self):
        self.first = self.last = None
        self.got = 0

    def add(self, seq):
        if self.first is None:
            self.first = self.last = seq
        elif (seq - self.last) & 0xFFFF < 0x8000:
            self.last += (seq - self.last) & 0xFFFF
        self.got += 1

    def sent(self):
        return 0 if self.first is None else self.last - self.first + 1

    def show(self, name):
        n = self.sent()
        if not n:
            print("%-26s nothing heard" % name)
            return 100.0
        loss = 100.0 * (n - self.got) / n
        print("%-26s sent %3d  got %3d  lost %5.1f%%" % (name, n, self.got, loss))
        return loss


# ---- the badge's side -------------------------------------------------------------------
def _aioble():
    import aioble
    import aioble.security      # so pairing keys are kept: aioble leaves it out until asked
    return aioble


def _uuid(u):
    import bluetooth
    return bluetooth.UUID(u)


def _idf():
    """(free, largest free block) of the memory outside Python's heap: Bluetooth's."""
    try:
        import esp32
        areas = esp32.idf_heap_info(esp32.HEAP_DATA)
        return sum(a[1] for a in areas), max(a[2] for a in areas)
    except (ImportError, AttributeError):
        return 0, 0


def _mem():
    gc.collect()
    free, largest = _idf()
    return "python used %d  system free %d (largest %d)" % (gc.mem_alloc(), free, largest)


def _start():
    """Bluetooth on, with our own key file, and pairing that asks nobody anything."""
    a = _aioble()
    a.security.load_secrets(SECRETS)            # before Bluetooth starts, or it isn't read
    a.config(mtu=MTU)                           # this turns Bluetooth on
    a.config(bond=True, le_secure=True, mitm=False, io=3)
    return a


def _keys(a):
    """How many of our own and of others' pairing keys are stored."""
    kinds = [k[0] for k in a.security._secrets]
    return tuple(kinds.count(k) for k in KEYS)


def _forget(a):
    """Drop every pairing key here, on file too (the other side keeps its own)."""
    for k in [k for k in a.security._secrets if k[0] in KEYS]:
        del a.security._secrets[k]
    a.security._save_secrets()


def _run(coro):
    try:
        return asyncio.run(coro)
    finally:
        try:
            _aioble().stop()
        except Exception as err:
            print("stopping Bluetooth:", repr(err))
        if hasattr(asyncio, "new_event_loop"):
            asyncio.new_event_loop()


def check(times=3):
    """Bluetooth starts and stops, and the memory it takes. True if all is well."""
    try:
        a = _aioble()
    except ImportError as err:
        print("CHECK FAIL: no Bluetooth in this firmware:", err)
        return False
    print("before      ", _mem())
    for i in range(times):
        a = _start()
        if i == 0:
            print("address", ":".join("%02x" % b for b in a.config("mac")[1]))
        print("on  (%d)     " % (i + 1), _mem())
        a.stop()
        print("off (%d)     " % (i + 1), _mem())
    print("CHECK OK")
    return True


async def _find(a, ms=8000, whole=False):
    """The badge running serve(), or None. whole: scan for all of ms, found or not."""
    want = _uuid(SERVICE)
    found = None
    async with a.scan(ms, interval_us=30000, window_us=30000, active=True) as scanner:
        async for r in scanner:
            if r.name() == NAME or want in r.services():
                found = r.device
                if not whole:
                    break
    return found


async def _scan(seconds):
    a = _start()
    seen = {}
    hid = _uuid(HID)
    async with a.scan(seconds * 1000, interval_us=30000, window_us=30000, active=True) as scanner:
        async for r in scanner:
            old = seen.get(r.device)
            seen[r.device] = (r.rssi, r.name() or (old[1] if old else ""),
                              hid in r.services() or bool(old and old[2]))
    for d, (rssi, name, pad) in sorted(seen.items(), key=lambda x: -x[1][0]):
        print("%s  %4d dBm  %s%s" % (d.addr_hex(), rssi, name or "-", "  PAD/KEYBOARD" if pad else ""))
    print("SCAN DONE: %d devices" % len(seen))
    return len(seen)


def scan(seconds=10):
    return _run(_scan(seconds))


def _radio():
    """ESP-NOW on, ready to broadcast."""
    import espnow
    import network
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    if not sta.isconnected():
        try:
            sta.disconnect()        # stop it hunting for a network on every channel
        except Exception:
            pass
        sta.config(channel=CHANNEL)
    sta.config(pm=sta.PM_NONE)      # power saving drops packets, as in the game's link
    e = espnow.ESPNow()
    e.active(True)
    try:
        e.add_peer(b"\xff" * 6)
    except OSError:
        pass                        # already there from an earlier run
    print("esp-now on channel", sta.config("channel"))
    return e


async def _air_send(e):
    seq = 0
    while True:
        try:
            e.send(b"\xff" * 6, packet(32, seq, AIR), False)
        except OSError:
            pass
        seq += 1
        await asyncio.sleep(1 / RATE)


async def _serve(seconds, espnow):
    a = _start()
    s = a.Service(_uuid(SERVICE))
    rx = a.BufferedCharacteristic(s, _uuid(RX), write=True, write_no_response=True,
                                  capture=True, max_len=MTU)
    tx = a.Characteristic(s, _uuid(TX), notify=True)
    a.register_services(s)
    sender = asyncio.create_task(_air_send(_radio())) if espnow else None
    print("serving as %s for %d s  %s" % (NAME, seconds, _mem()))
    t0 = time.time()
    links = 0
    while time.time() - t0 < seconds:
        try:
            c = await a.advertise(100000, name=NAME, services=[_uuid(SERVICE)], timeout_ms=5000)
        except asyncio.TimeoutError:
            continue
        links += 1
        n = 0
        while c.is_connected():
            try:
                who, data = await rx.written(timeout_ms=500)
            except asyncio.TimeoutError:
                continue
            if read(data) is None:
                continue
            try:
                tx.notify(c, data)
                n += 1
            except (OSError, TypeError):    # out of buffers, or gone since
                pass
        print("link %d over: %d packets, encrypted %s, bonded %s, keys %s" % (
            links, n, bool(c.encrypted), bool(c.bonded), _keys(a)))
    if sender:
        sender.cancel()
    print("SERVE DONE: %d links  %s" % (links, _mem()))
    return links


def serve(seconds=600, espnow=False):
    """Answer the other badge or the Pi, for this long."""
    return _run(_serve(seconds, espnow))


async def _open(c):
    """Bigger packets, then the two characteristics, ready to use: (rx, tx, mtu)."""
    try:
        mtu = await c.exchange_mtu(MTU)
    except (OSError, asyncio.TimeoutError) as err:     # the other side did it first (7584)
        print("mtu exchange:", repr(err))
        mtu = c.mtu or 23
    s = await c.service(_uuid(SERVICE))
    if s is None:
        raise ValueError("service not found")
    rx = await s.characteristic(_uuid(RX))
    tx = await s.characteristic(_uuid(TX))
    await tx.subscribe(notify=True)
    return rx, tx, mtu


async def _pings(rx, tx, size, count):
    rtts = []
    for seq in range(count):
        t0 = now_us()
        try:
            await rx.write(packet(size, seq), response=False)
        except OSError:
            pass                        # no buffer free: counts as lost
        while True:                     # this one's answer (an older one is late: lost)
            left = TIMEOUT_MS - since_us(t0) // 1000
            if left <= 0:
                break
            try:
                msg = await tx.notified(timeout_ms=left)
            except asyncio.TimeoutError:
                break
            if read(msg) == seq:
                if len(msg) == size:    # cut short: the MTU didn't grow
                    rtts.append(since_us(t0))
                break
        wait = 1 / RATE - since_us(t0) / 1000000
        if wait > 0:
            await asyncio.sleep(wait)
    return rtts


async def _connected(work):
    """Find the other badge, connect, and do work(aioble, device); None if it isn't there."""
    a = _start()
    d = await _find(a)
    if d is None:
        print("FAIL: %s not found. Is serve() running on the other badge?" % NAME)
        return None
    return await work(a, d)


async def _ping(a, d, count=COUNT):
    c = await d.connect(timeout_ms=5000)
    async with c:
        rx, tx, mtu = await _open(c)
        print("connected to %s  mtu %d  %s" % (d.addr_hex(), mtu, _mem()))
        worst = 0
        for size in SIZES:
            worst = max(worst, report("ble %dB" % size, count, await _pings(rx, tx, size, count)))
    print("PING DONE")
    return worst


def ping(count=COUNT):
    return _run(_connected(lambda a, d: _ping(a, d, count)))


async def _reconnect(a, d, times):
    bad = 0
    took = []
    print("before ", _mem())
    for i in range(times):
        t0 = now_us()
        d = a.Device(d.addr_type, d.addr)   # a new one: aioble gives a failed one's dead link again
        try:
            c = await d.connect(timeout_ms=5000)
            async with c:
                rx, tx, mtu = await _open(c)
                if len(await _pings(rx, tx, 20, 3)) == 0:
                    raise ValueError("connected, no answers")
            took.append(since_us(t0) // 1000)
        except Exception as err:
            bad += 1
            print("try %d: %r" % (i + 1, err))
        await asyncio.sleep(0.3)
    print("after  ", _mem())
    if took:
        print("connect, look up, 3 pings, disconnect: med %d ms, max %d ms" % (
            sorted(took)[len(took) // 2], max(took)))
    print("RECONNECT %s: %d of %d failed" % ("FAIL" if bad else "OK", bad, times))
    return bad


def reconnect(times=20):
    return _run(_connected(lambda a, d: _reconnect(a, d, times)))


async def _pair_once(a, d, what):
    """Connect and pair (or, with keys kept, use them): (went well, keys stored)."""
    ok = False
    try:
        c = await d.connect(timeout_ms=5000)
        async with c:
            t0 = now_us()
            await c.pair(bond=True, le_secure=True, mitm=False, io=3, timeout_ms=10000)
            await asyncio.sleep(0.5)            # the keys arrive just after
            ok = bool(c.encrypted and c.bonded)
            print("%s: encrypted %s, bonded %s, %d ms" % (
                what, bool(c.encrypted), bool(c.bonded), since_us(t0) // 1000 - 500))
    except Exception as err:                    # aioble says only "timed out" when it is refused
        print("%s: %r" % (what, err))
    print("  keys stored (ours, theirs):", _keys(a))
    return ok, _keys(a)


async def _bond(a, d):
    _forget(a)
    ok, keys = await _pair_once(a, d, "pairing")
    if not ok or 0 in keys:
        print("BOND FAIL: %s" % ("not paired" if not ok else "paired, but the keys weren't kept (19405)"))
        return False
    await asyncio.sleep(1)
    a.stop()                                    # as a restart would: the keys come from the file
    a = _start()
    if 0 in _keys(a):
        print("BOND FAIL: the keys didn't come back from", SECRETS)
        return False
    d = a.Device(d.addr_type, d.addr)
    ok, after = await _pair_once(a, d, "again, with the keys")
    if ok and after != keys:
        print("BOND FAIL: the keys changed: it paired again instead of using them")
        return False
    print("BOND", "OK" if ok else "FAIL")
    return ok


def bond():
    return _run(_connected(_bond))


async def _rebond(a, d):
    if 0 in _keys(a):
        ok, keys = await _pair_once(a, d, "pairing first")
        if not ok or 0 in keys:
            print("REBOND SKIPPED: pairing itself fails, see bond()")
            return None
        await asyncio.sleep(1)
    _forget(a)
    a.stop()
    a = _start()
    print("this badge has forgotten the pairing; the other hasn't")
    ok, keys = await _pair_once(a, a.Device(d.addr_type, d.addr), "pairing again")
    await asyncio.sleep(1)
    alive = await _find(a) is not None
    if not alive:
        print("REBOND FAIL: the other badge has gone quiet (20083): is it frozen? Reset it")
    else:
        print("REBOND", "OK" if ok else "FAIL: refused, but the other badge is still running")
    return ok and alive


def rebond():
    return _run(_connected(_rebond))


async def _air_listen(e, gaps):
    while True:
        while True:
            who, msg = e.irecv(0)
            if who is None:
                break
            seq = read(msg, AIR)
            if seq is not None:
                gaps[0].add(seq)
        await asyncio.sleep(0.01)


async def _coexist(seconds):
    e = _radio()
    gaps = [Gaps()]
    listener = asyncio.create_task(_air_listen(e, gaps))
    out = []
    try:
        await asyncio.sleep(seconds)
        if not gaps[0].got:
            print("COEXIST FAIL: no ESP-NOW heard. Is serve(600, espnow=True) running, same channel?")
            return None
        out.append(gaps[0].show("esp-now, bluetooth idle"))
        a = _start()
        gaps[0] = Gaps()
        d = await _find(a, 5000, True)
        out.append(gaps[0].show("esp-now, while scanning"))
        if d is None:
            print("COEXIST FAIL: %s not found" % NAME)
            return None
        c = await d.connect(timeout_ms=5000)
        async with c:
            rx, tx, mtu = await _open(c)
            gaps[0] = Gaps()
            report("ble 20B", seconds * RATE, await _pings(rx, tx, 20, seconds * RATE))
            out.append(gaps[0].show("esp-now, bluetooth busy"))
    finally:
        listener.cancel()
    print("COEXIST DONE")
    return out


def coexist(seconds=10):
    return _run(_coexist(seconds))
