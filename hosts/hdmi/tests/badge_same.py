"""On the badge: the compiled parts of monitor.py and globe.py against their plain versions, on
random numbers.  badge dev cp badge_same.py; then: go()"""
import random
from array import array


def go(n=1500):
    import apps.ace_cockpit.monitor as M
    import apps.ace_cockpit.globe as G
    R = random.randint
    bad = {}
    for m, names in ((M, ("_rect", "_poly", "_lines", "_top", "_copy", "_text", "_cmd", "_sum", "_box", "_near")), (G, ("_edge",))):
        for name in names:
            assert getattr(m, name) is not getattr(m, name + "_py"), name + " isn't the compiled one"

    def check(name, a, b, what):
        if a != b:
            bad[name] = bad.get(name, 0) + 1
            if bad[name] < 4:
                print("DIFFERENT", name, a, b, what)
    a, b, c = bytearray(1200), bytearray(1200), bytearray(1200)
    pa, pb = array("i", bytes(28)), array("i", bytes(28))
    qa, qb = array("i", bytes(640)), array("i", bytes(640))
    for i in range(n):
        f = array("f", [R(-4000, 4000) / R(1, 40), R(-4000, 4000) / 8, R(0, 5) and R(-900, 900) / 7,
                        R(0, 300) * 0.1, R(-700, 700), R(-9, 9) * 0.5, (1, 2, 4)[i % 3]])
        ra, rb = M._rect(f, pa), M._rect_py(f, pb)
        # (fractions within 1/8192 of a whole pixel may go either way)
        near = any([abs(v - round(v)) < 0.002 for v in (
            f[0] * f[6] + f[4], f[1] * f[6] + f[5], (f[0] + f[2]) * f[6] + f[4], (f[1] + f[3]) * f[6] + f[5])])
        check("rect", bool(ra), bool(rb), list(f))
        if ra and not near:
            check("rect px", list(pa)[:4], list(pb)[:4], list(f))
        k = 2 * R(3, 64)
        pts = array("i", [R(-40000, 40000) if j % 5 == 0 else R(-900, 900) for j in range(k)])
        for name, x, y in (("poly", M._poly, M._poly_py), ("lines", M._lines, M._lines_py)):
            for z in (a, b):
                z[:] = c
            args = (3, pts, 0, k) if name == "poly" else (3, pts, k, 2)
            check(name + " end", x(a, *args), y(b, *args), k)
            check(name, bytes(a), bytes(b), k)
        check("top", M._top(pts, 0, k), M._top_py(pts, 0, k), k)
        t = bytes([R(0, 255) for _ in range(R(0, 60))])
        for name, x, y in (("copy", M._copy, M._copy_py), ("text", M._text, M._text_py)):
            check(name, x(a, 5, t, len(t)), y(b, 5, t, len(t)), t)
            check(name, bytes(a), bytes(b), t)
        v = [R(-32000, 32000) for _ in range(4)]
        check("cmd", M._cmd(a, 7, 9, *v), M._cmd_py(b, 7, 9, *v), v)
        check("cmd", bytes(a), bytes(b), v)
        p = array("i", [R(-9000, 9000), R(-9000, 9000), R(13000, 16000)] + [R(-1500, 1500) for _ in range(5)] + [416])
        args = (p, G.COS, R(-200000, 200000), R(100, 9000), R(2, 64))
        G._edge(qa, *args)
        G._edge_py(qb, *args)
        check("edge", list(qa), list(qb), list(p))
    print("SAME: %s" % (bad or "all, %d rounds" % n))


def wires(n=300):
    """wire.py's: on made-up shapes."""
    import apps.ace_cockpit.wire as V
    assert V._wire is not V._wire_py
    R = random.randint
    wa, wb = array("i", bytes(4 * 576)), array("i", bytes(4 * 576))
    qa, qb = array("i", bytes(4 * 512)), array("i", bytes(4 * 512))
    bad = 0
    for _ in range(n):
        nv, nn, ne = R(4, 80), R(1, 90), R(1, 128)
        s = array("i", [nv, nn, ne] + [R(-200, 200) for _ in range(nv * 3)])
        for _ in range(nn):
            k = R(0, 9) and 590
            s.extend(array("i", [R(-k, k), R(-k, k), R(-k, k), R(-1, nv - 1)]))
        for _ in range(ne):
            s.extend(array("i", [R(0, nv - 1), R(0, nv - 1), R(0, nn - 1), R(0, nn - 1)]))
        z = R(30, 60000)
        p = array("i", [R(-z, z), R(-z, z), z] + [R(-4096, 4096) for _ in range(9)] + [320, 180, 416, 120])
        a, b = V._wire(p, s, wa, qa), V._wire_py(p, s, wb, qb)
        if a != b or list(qa)[:a] != list(qb)[:a]:
            bad += 1
            if bad < 4:
                print("DIFFERENT wire", a, b, list(p))
    print("WIRES: %s" % ("%d bad" % bad if bad else "all the same, %d rounds" % n))
