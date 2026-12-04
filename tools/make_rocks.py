#!/usr/bin/env python3
"""Make rock_ships.py: Capture Flag's asteroid field (duel.py, field.py,
plans/MULTIPLAYER_EXTRAS.md section 4). Three original designs, each in three sizes,
made with tools/shipmaker.py as the original ships are:

  LUMP      a rounded lump: an icosahedron's corners pushed in and out
  SPLINTER  a long splinter: a twisted six-sided rod with a point at each end
  CHUNK     a cratered chunk: a squat block with its corners knocked off, rims
            (a smaller copy of the face) on its three biggest faces

Sizes (across): SMALL ~150 (about half a Cobra Mk III), MEDIUM ~600, LARGE ~2000.
Rocks are convex, so a rock hides itself by its faces and, filled, hides what is
behind it (cockpit.py). The shapes come from a fixed seed: running this again
makes the same file.

Usage:  python3 tools/make_rocks.py [-o rock_ships.py]
"""
import argparse
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shipmaker import Ship

SIZES = (("SMALL", 150), ("MEDIUM", 600), ("LARGE", 2000))
DESIGNS = ("LUMP", "SPLINTER", "CHUNK")


def _norm(p):
    ln = math.sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2])
    return (p[0] / ln, p[1] / ln, p[2] / ln)


def lump_points(rnd):
    """An icosahedron's twelve corners, each pushed out or in (a radius of 1 on average)."""
    t = (1 + math.sqrt(5)) / 2
    base = []
    for a in (-1, 1):
        for b in (-t, t):
            base += [(0, a, b), (a, b, 0), (b, 0, a)]
    pts = []
    for p in base:
        n = _norm(p)
        k = rnd.uniform(0.82, 1.08)
        pts.append((n[0] * k, n[1] * k * 0.9, n[2] * k))
    return pts


def splinter_points(rnd):
    """A six-sided rod along z, twisting, thinner at one end; a point at each end."""
    pts = []
    for z, w, twist in ((-0.72, 0.22, 0.0), (0.0, 0.30, 0.35), (0.62, 0.20, 0.8)):
        for k in range(6):
            a = 2 * math.pi * k / 6 + twist
            r = w * rnd.uniform(0.85, 1.1)
            pts.append((r * math.cos(a), r * math.sin(a) * 0.8, z + rnd.uniform(-0.05, 0.05)))
    pts.append((0.04, -0.03, -1.0))
    pts.append((-0.03, 0.05, 1.0))
    return pts


def chunk_points(rnd):
    """A squat block (wider than tall) with each corner cut off as a small triangle."""
    pts = []
    sx, sy, sz = 0.78, 0.5, 0.66
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                c = (x * sx, y * sy, z * sz)
                cut = rnd.uniform(0.25, 0.4)
                pts.append((c[0] * (1 - cut), c[1], c[2]))
                pts.append((c[0], c[1] * (1 - cut * 1.2), c[2]))
                pts.append((c[0], c[1], c[2] * (1 - cut)))
    return pts


def _scaled(pts, size):
    """pts scaled so that the furthest is size / 2 from the middle."""
    far = max(math.sqrt(x * x + y * y + z * z) for x, y, z in pts)
    k = size / 2.0 / far
    return [(x * k, y * k, z * k) for x, y, z in pts]


def _craters(s, faces, n):
    """Rims on the n biggest of faces: the face's own outline at 40%, round its middle."""
    def area(f):
        loop = s.faces[f][0]
        pts = [s.verts[i] for i in loop]
        c = [sum(p[j] for p in pts) / len(pts) for j in range(3)]
        a = 0.0
        for k in range(len(pts)):
            u = [pts[k][j] - c[j] for j in range(3)]
            v = [pts[(k + 1) % len(pts)][j] - c[j] for j in range(3)]
            x = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            a += math.sqrt(x[0] ** 2 + x[1] ** 2 + x[2] ** 2) / 2
        return a
    for f in sorted(faces, key=area, reverse=True)[:n]:
        loop = s.faces[f][0]
        pts = [s.verts[i] for i in loop]
        c = [sum(p[j] for p in pts) / len(pts) for j in range(3)]
        rim = [s.vertex(tuple(c[j] + 0.4 * (p[j] - c[j]) for j in range(3))) for p in pts]
        for k in range(len(rim)):
            s.line(rim[k], rim[(k + 1) % len(rim)], f)


def rock(design, size_name, size, rnd_seed):
    rnd = random.Random(rnd_seed)
    pts = {"LUMP": lump_points, "SPLINTER": splinter_points, "CHUNK": chunk_points}[design](rnd)
    s = Ship("ROCK %s %s" % (size_name[0], design), "%s %s" % (size_name, design))
    faces = s.hull(_scaled(pts, size))
    if design == "CHUNK":
        _craters(s, faces, 3 if size >= 600 else 1)
    far = max(math.sqrt(x * x + y * y + z * z) for x, y, z in s.verts)
    # (canisters, hit area, gun, explosions, bounty, visibility, energy, speed, laser, missiles)
    area = int((far * 0.85) ** 2)
    return s.blueprint((0, area, 0, 4, 0, 120, 255, 0, 0, 0))


def all_rocks():
    out = []
    for d, design in enumerate(DESIGNS):
        for size_name, size in SIZES:
            out.append(rock(design, size_name, size, 1700 + d))  # one shape per design, each size
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", "--output", default="rock_ships.py")
    args = ap.parse_args()
    rocks = all_rocks()
    out = ['"""Capture Flag\'s rocks (field.py), made by tools/make_rocks.py: three designs (lump,',
           "splinter, chunk), each SMALL, MEDIUM and LARGE, in that order.",
           "",
           "Original designs, free to use with the game: (role, vertices, edges, face normals,",
           "stats, title) each, see tools/shipmaker.py.",
           '"""',
           "ROCKS = ("]
    for e in rocks:
        out.append("    %r," % (e,))
    out.append(")")
    with open(args.output, "w") as f:
        f.write("\n".join(out) + "\n")
    for e in rocks:
        print("%-18s %2d vertices %2d edges %2d faces" % (e[5], len(e[1]), len(e[2]), len(e[3])))


if __name__ == "__main__":
    main()
