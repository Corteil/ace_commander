"""tools/ble_link.py on the PC, with a pretend Bluetooth: two "badges" in one program, one
running serve(), with aioble's own habits (one notification kept, a small MTU at first, pairing
keys on file) and the reported bugs switched on one at a time, to check each test
finds its bug. Proves the tests' own logic, not the radio: the results that matter
come from two badges and a Pi.

    python tests/test_ble_link.py
"""
import asyncio
import contextlib
import gc
import importlib.util
import io
import os
import types

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
gc.mem_alloc = lambda: 0


class Air:
    """What the two badges share: who is advertising, and which bugs are on."""

    def __init__(self, **bugs):
        self.server = None              # the serving badge, while it advertises
        self.bugs = bugs
        self.frozen = False
        self.esp = []                   # ESP-NOW receivers' queues
        self.air_n = 0


class Security:
    def __init__(self, files):
        self.files, self._secrets, self.path = files, {}, None

    def load_secrets(self, path=None):
        self.path = path or self.path
        self._secrets = dict(self.files.get(self.path, {}))

    def _save_secrets(self, arg=None):
        self.files[self.path] = dict(self._secrets)


class Conn:
    def __init__(self, dev=None):
        self.other = None
        self.up = True
        self.encrypted = self.bonded = False
        self.mtu, self.device = None, dev

    def is_connected(self):
        return self.up

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        self.up = self.other.up = False
        await asyncio.sleep(0.01)

    async def exchange_mtu(self, mtu=None, timeout_ms=1000):
        self.mtu = self.other.mtu = 23 if self.air.bugs.get("small_mtu") else mtu
        return self.mtu

    async def service(self, uuid):
        return self if uuid == self.far.service.uuid else None

    async def characteristic(self, uuid):
        return Client(self, uuid)

    async def pair(self, timeout_ms=0, **kw):
        mine, theirs = self.near.security, self.far.security
        known = {k[0] for k in theirs._secrets} >= {1, 2}
        have = {k[0] for k in mine._secrets} >= {1, 2}
        if known and not have and self.air.bugs.get("freeze"):
            self.air.frozen = True
        if self.air.frozen or self.air.bugs.get("refuse"):
            raise asyncio.TimeoutError()
        if not (known and have):
            self.air.pairings = getattr(self.air, "pairings", 0) + 1
            for s in (mine, theirs):
                for kind in (1, 2):
                    if not (self.air.bugs.get("no_keys") and s is mine):
                        s._secrets[kind, b"peer"] = self.air.pairings
                s._save_secrets()
        for c in (self, self.other):
            c.encrypted = c.bonded = True


class Client:
    def __init__(self, conn, uuid):
        self.conn, self.uuid = conn, uuid

    async def subscribe(self, notify=True):
        self.conn.queue = asyncio.Queue()

    async def write(self, data, response=None):
        air = self.conn.air
        air.n = getattr(air, "n", 0) + 1
        if not air.frozen and not (air.bugs.get("drop") and air.n % air.bugs["drop"] == 0):
            self.conn.far.rx.q.put_nowait((self.conn.other, bytes(data)))

    async def notified(self, timeout_ms=None):
        return await asyncio.wait_for(self.conn.queue.get(), timeout_ms / 1000)


class Aioble:
    """One badge's aioble."""

    def __init__(self, air, files):
        self.air, self.security, self.on, self.starts = air, Security(files), False, 0

    def config(self, *a, **kw):
        if not self.on:
            self.on, self.starts = True, self.starts + 1
        return (0, b"\1\2\3\4\5\6") if a else None

    def stop(self):
        self.on = False
        self.security._secrets, self.security.path = {}, None

    def Service(self, uuid):
        self.service = types.SimpleNamespace(uuid=uuid)
        return self.service

    def BufferedCharacteristic(self, s, uuid, max_len=20, **kw):
        q = asyncio.Queue()

        async def written(timeout_ms=None):
            who, data = await asyncio.wait_for(q.get(), timeout_ms / 1000)
            return who, data[:max_len]
        self.rx = types.SimpleNamespace(q=q, written=written)
        return self.rx

    def Characteristic(self, s, uuid, notify=False):
        def send(c, data):
            c.other.queue.put_nowait(bytes(data)[:c.mtu - 3])
        return types.SimpleNamespace(notify=send)

    def register_services(self, s):
        pass

    async def advertise(self, us, name=None, services=None, timeout_ms=None):
        self.came = asyncio.get_running_loop().create_future()
        self.air.server = self
        try:
            return await asyncio.wait_for(self.came, timeout_ms / 1000)
        finally:
            self.air.server = None

    def Device(self, addr_type, addr):
        async def connect(timeout_ms=0):
            for _ in range(50):
                if self.air.server and not self.air.frozen and not self.air.server.came.done():
                    break
                await asyncio.sleep(0.005)
            else:
                raise asyncio.TimeoutError()
            far = self.air.server
            c, o = Conn(d), Conn()
            c.other, o.other, c.air, c.near, c.far = o, c, self.air, self, far
            far.came.set_result(o)
            return c
        d = types.SimpleNamespace(addr_type=addr_type, addr=addr, connect=connect,
                                  addr_hex=lambda: "01:02:03:04:05:06")
        return d

    @contextlib.asynccontextmanager
    async def scan(self, ms, **kw):
        async def results():
            for _ in range(50):         # a whole scan is 0.25 s here
                if self.air.server and not self.air.frozen:
                    yield types.SimpleNamespace(device=self.Device(0, b"\1\2\3\4\5\6"), rssi=-40,
                                                name=lambda: "ACE-BLE", services=lambda: [])
                await asyncio.sleep(0.005)
        yield results()


class Esp:
    """One badge's ESP-NOW: every nth packet from the other goes missing."""

    def __init__(self, air):
        self.air, self.q = air, []
        air.esp.append(self)

    def send(self, mac, msg, sync):
        self.air.air_n += 1
        if self.air.air_n % self.air.bugs.get("esp_drop", 10 ** 9):
            for e in self.air.esp:
                if e is not self:
                    e.q.append(bytes(msg))

    def irecv(self, ms):
        return (b"m", self.q.pop(0)) if self.q else (None, None)


def badge(air, files):
    spec = importlib.util.spec_from_file_location("ble_link_%d" % id(files), os.path.join(TOOLS, "ble_link.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    a = Aioble(air, files)
    m._aioble, m._uuid, m._idf = lambda: a, str, lambda: (0, 0)
    m._radio = lambda: Esp(air)
    m.RATE, m.TIMEOUT_MS = 200, 30
    m.fake = a
    return m


def play(test, espnow=False, files=None, **bugs):
    """Run one of A's tests against B's serve(); (its result, what was printed)."""
    air = Air(**bugs)
    files = files or ({}, {})
    A, B = badge(air, files[0]), badge(air, files[1])

    async def both():
        srv = asyncio.create_task(B._serve(60, espnow))
        await asyncio.sleep(0)
        try:
            return await test(A)
        finally:
            srv.cancel()
            await asyncio.gather(srv, return_exceptions=True)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        r = asyncio.run(asyncio.wait_for(both(), 30))
    return r, out.getvalue()


# ---- the sums
bl = badge(Air(), {})
assert bl.read(bl.packet(20, 70000)) == 70000 & 0xFFFF and len(bl.packet(32, 1)) == 32
assert bl.read(b"XX\1\2") is None and bl.read(None) is None
g = bl.Gaps()
for n in (65534, 65535, 1, 2):          # 0 lost, over the wrap
    g.add(n)
assert (g.sent(), g.got) == (5, 4)

# ---- ping
r, out = play(lambda A: A._connected(lambda a, d: A._ping(a, d, 20)))
assert r == 0 and "PING DONE" in out, out
r, out = play(lambda A: A._connected(lambda a, d: A._ping(a, d, 20)), drop=5)
assert r == 20, out
r, out = play(lambda A: A._connected(lambda a, d: A._ping(a, d, 20)), small_mtu=True)
assert r == 100 and "ble 20B" in out and "got  20" in out, out       # 20 bytes pass, 32 are cut short

# ---- reconnect
r, out = play(lambda A: A._connected(lambda a, d: A._reconnect(a, d, 4)))
assert r == 0 and "RECONNECT OK" in out, out

# ---- pairing, and each reported bug found
r, out = play(lambda A: A._connected(A._bond))
assert r is True and "BOND OK" in out, out
r, out = play(lambda A: A._connected(A._bond), no_keys=True)
assert r is False and "19405" in out, out
r, out = play(lambda A: A._connected(A._bond), refuse=True)
assert r is False and "not paired" in out, out
r, out = play(lambda A: A._connected(A._rebond))
assert r is True and "REBOND OK" in out, out
r, out = play(lambda A: A._connected(A._rebond), freeze=True)
assert not r and "20083" in out, out

# ---- ESP-NOW beside it
r, out = play(lambda A: A._coexist(1), espnow=True)
assert r == [0, 0, 0] and "COEXIST DONE" in out, out
r, out = play(lambda A: A._coexist(1), espnow=True, esp_drop=4)
assert len(r) == 3 and all(20 < x < 30 for x in r), out
r, out = play(lambda A: A._coexist(1))
assert r is None and "no ESP-NOW heard" in out, out

# ---- nobody serving
air = Air()
A = badge(air, {})
out = io.StringIO()
with contextlib.redirect_stdout(out):
    assert asyncio.run(A._connected(A._bond)) is None
assert "not found" in out.getvalue()

print("BLE LINK TESTS OK (pretend radios)")
